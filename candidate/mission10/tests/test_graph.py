import copy
import json
import unittest
from graph import build, pinned_sources, query, strict_load, canonical, digest, GraphError, VERSION, PREFIX, topo, validate_snapshot
from hashlib import sha1

def pin(repo,d):
    b=canonical(d)
    return dict(repository=repo,revision="1"*40,path="CONCEPT_DEPENDENCIES.json",git_blob_sha=sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()),b

def synth(nodes,edges=()):
    return pin("mathematics",dict(nodes=[dict(id="math.test."+n) for n in nodes],edges=[dict(**{"from":"math.test."+a,"to":"math.test."+b}) for a,b in edges]))

def spec(s,op,cid,depth=64,limit=100,**kw):
    return dict(contract_id=PREFIX+"query-spec.v0.1",schema_version=VERSION,snapshot_sha256=s["snapshot_sha256"],operation=op,concept_id=cid,max_depth=depth,max_results=limit,**kw)

class GraphAcceptance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src=pinned_sources();cls.s=build(cls.src)
    def check_error(self,code,call):
        with self.assertRaises(GraphError) as e:call()
        self.assertEqual(e.exception.code,code)
    def test_KG_01(self):
        self.assertEqual((len(self.s["nodes"]),len(self.s["edges"]),len(self.s["topological_order"])),(96,188,96))
        validate_snapshot(self.s)
        position={n:i for i,n in enumerate(self.s["topological_order"])}
        self.assertTrue(all(position[e["prerequisite_id"]]<position[e["dependent_id"]] for e in self.s["edges"]))
    def test_KG_02(self):
        own={r:0 for r in [x[0]["repository"] for x in self.src]}
        for n in self.s["nodes"]:own[n["owning_repository"]]+=1
        self.assertEqual(set(own.values()),{6})
        a,b=pin("mathematics",{"nodes":[{"id":"math.test.a","prerequisites":[]},{"id":"math.test.b","prerequisites":[]}],"edges":[{"from":"math.test.a","to":"math.test.b"}]})
        self.check_error("MANIFEST_INTERNAL_CONFLICT",lambda:build([(a,b)]))
        self.check_error("INVALID_EDGE_DIRECTION",lambda:build([pin("mathematics",{"nodes":[{"id":"math.test.a"}],"edge_direction":"dependent_to_prerequisite"})]))
    def test_KG_03(self):
        e=next(e for e in self.s["edges"] if (e["prerequisite_id"],e["dependent_id"])==("math.algebra.linear-equations","math.functions.linear-functions"))
        self.assertEqual(len(e["declaration_refs"]),3)
        self.assertEqual(len(set(x["source_ref_id"] for x in e["declaration_refs"])),2)
    def test_KG_04(self):
        self.check_error("OWNERSHIP_CONFLICT",lambda:build([synth(["a","a"])]))
    def test_KG_05(self):
        self.check_error("MISSING_ENDPOINT",lambda:build([synth(["a"],[("a","b")])]))
    def test_KG_06(self):
        self.check_error("SELF_LOOP_DETECTED",lambda:build([synth(["a"],[("a","a")])]))
    def test_KG_07(self):
        for edges in [[("a","b"),("b","a")],[("a","b"),("b","c"),("c","a")]]:
            self.check_error("CYCLE_DETECTED",lambda:build([synth(["a","b","c"],edges)]))
    def test_KG_08(self):
        nodes=["root","z-branch","a-branch","m-branch","sink"]
        es=[("root",n) for n in nodes[1:4]]+[(n,"sink") for n in nodes[1:4]]
        for order in (nodes,nodes[::-1]):
            self.assertEqual(build([synth(order,es[::-1])])["topological_order"],["math.test."+n for n in ["root","a-branch","m-branch","z-branch","sink"]])
    def test_KG_09(self):
        self.assertEqual(canonical(self.s),canonical(build(reversed(self.src))))
        a=synth(["a"]);p,b=a;changed=json.dumps(json.loads(b),indent=4).encode();p2=dict(p,git_blob_sha=sha1(b"blob "+str(len(changed)).encode()+b"\0"+changed).hexdigest())
        self.assertNotEqual(build([a])["snapshot_sha256"],build([(p2,changed)])["snapshot_sha256"])
    def test_KG_10(self):
        p,b=self.src[0]
        self.check_error("SOURCE_BLOB_SHA_MISMATCH",lambda:build([(p,b+b" ")]))
        self.check_error("MUTABLE_REVISION_REJECTED",lambda:build([(dict(p,revision="main"),b)]))
        s=copy.deepcopy(self.s);s["snapshot_id"]="kg-snapshot.changed"
        self.assertEqual(query(s,spec(self.s,"get_node","math.algebra.linear-equations",0,1))["status"],"INVALID_SNAPSHOT")
    def test_KG_11(self):
        s=build([synth(["root","leaf"],[("root","leaf")])])
        for op,n,state in [("prerequisites","root","OK_EMPTY"),("dependents","leaf","OK_EMPTY"),("prerequisites","unknown","UNKNOWN_CONCEPT")]:
            self.assertEqual(query(s,spec(s,op,"math.test."+n))["status"],state)
    def test_KG_12(self):
        z=query(self.s,spec(self.s,"prerequisites","quantum.fundamentals.entanglement"))
        self.assertEqual(z["ordered_concept_ids"],["quantum.fundamentals.measurement","quantum.fundamentals.qubits","math.probability.discrete-intro","quantum.fundamentals.superposition","math.algebra.linear-equations","math.geometry.vectors-2d","quantum.fundamentals.quantum-states","chemistry.fundamentals.atomic-structure","physics.measurement.si-units"])
        z2=query(self.s,spec(self.s,"learning_order","quantum.fundamentals.entanglement",include_target=True))
        self.assertEqual(set(z2["ordered_concept_ids"]),set(z["ordered_concept_ids"])|{"quantum.fundamentals.entanglement"})
        self.assertEqual(z2["ordered_concept_ids"][-1],"quantum.fundamentals.entanglement")
    def test_KG_13(self):
        z=query(self.s,spec(self.s,"dependents","physics.mechanics.energy-conservation",1,50))
        expected=sorted(e["dependent_id"] for e in self.s["edges"] if e["prerequisite_id"]=="physics.mechanics.energy-conservation")
        self.assertEqual(z["ordered_concept_ids"],expected);self.assertEqual(len(expected),12)
        self.assertEqual(z["status"],"OK_TRUNCATED")
    def test_KG_14(self):
        cid="physics.mechanics.energy-conservation"
        for d,l,reason in [(1,50,"MAX_DEPTH_REACHED"),(64,5,"MAX_RESULTS_REACHED"),(1,5,"BOTH_LIMITS_REACHED")]:
            z=query(self.s,spec(self.s,"dependents",cid,d,l));self.assertEqual(z["status"],"OK_TRUNCATED");self.assertEqual(z["diagnostics"]["truncation_reason"],reason)
            self.assertLessEqual(len(z["ordered_concept_ids"]),l)
    def test_KG_15(self):
        for b,code in [(b"{","MALFORMED_JSON"),(b'{"a":1,"a":2}',"DUPLICATE_JSON_KEY"),(b'{"a":NaN}',"NONFINITE_NUMBER_REJECTED"),(b" "*1000001,"INPUT_SIZE_LIMIT_EXCEEDED")]:
            self.check_error(code,lambda:strict_load(b))
        p,b=self.src[0];self.check_error("UNSAFE_PATH_REJECTED",lambda:build([(dict(p,path="../x"),b)]))
    def test_KG_16(self):
        q=spec(self.s,"get_node","engineering.fundamentals.statics",0,1)
        z=query(self.s,q);self.assertEqual(z["status"],"OK");self.assertEqual(z["provenance"]["validation_level"],"L0")
        self.assertEqual(z["provenance"]["source_refs"][0]["revision"],"61f838a349dd2790f669644f6f86080a7750f0d3")
        self.assertEqual(query(self.s,dict(q,schema_version="9.0.0"))["status"],"UNSUPPORTED_SCHEMA")
if __name__=="__main__":unittest.main()
