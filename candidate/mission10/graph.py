"""Bounded read-only graph candidate. Input is inert JSON; no network or mutation."""
from collections import defaultdict, deque
from hashlib import sha1, sha256
import heapq
import json
import math
from pathlib import Path
import re
from jsonschema import Draft202012Validator

ROOT = Path(__file__).parent
VERSION = "0.1.0"
PREFIX = "knowledge-graph."
ID = re.compile(r"^[a-z][a-z0-9-]*(\.[a-z][a-z0-9-]*){2,}$")
HEX40 = re.compile(r"^[0-9a-f]{40}$")
GOVERNANCE = dict(status="RESEARCH_ONLY", validation_level="L0", license="NOASSERTION",
                  scientific_review="PENDING", rights_review="DEFERRED",
                  limitations=["Structural prerequisite metadata only; not independent scientific review."])
VALIDATORS = {name: Draft202012Validator(json.loads((ROOT / "contracts" / f"{PREFIX}{name}.v0.1.schema.json").read_text()))
              for name in ("snapshot", "query-spec", "query-result")}

class GraphError(ValueError):
    def __init__(self, code, detail=""):
        self.code = code
        super().__init__(f"{code}: {detail}")

def require(condition, code, detail=""):
    if not condition:
        raise GraphError(code, detail)

def canonical(obj):
    try:
        return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")
    except (TypeError, ValueError, UnicodeError, RecursionError) as e:
        raise GraphError("INVALID_JSON_VALUE") from e

def digest(obj, exclude=None):
    return sha256(canonical({k:v for k,v in obj.items() if k!=exclude} if exclude else obj)).hexdigest()

def strict_load(raw, limit=1_000_000):
    require(isinstance(raw, bytes) and len(raw)<=limit,"INPUT_SIZE_LIMIT_EXCEEDED")
    def pairs(items):
        d={}
        for k,v in items:
            require(k not in d,"DUPLICATE_JSON_KEY",k)
            d[k]=v
        return d
    def invalid(value):
        raise GraphError("NONFINITE_NUMBER_REJECTED",value)
    try:
        def finite(value):
            x=float(value)
            require(math.isfinite(x),"NONFINITE_NUMBER_REJECTED")
            return x
        x=json.loads(raw.decode("utf-8"),object_pairs_hook=pairs,parse_constant=invalid,parse_float=finite)
        canonical(x)  # rejects overflowed floats, invalid Unicode
        return x
    except GraphError: raise
    except (ValueError,UnicodeError,RecursionError) as e: raise GraphError("MALFORMED_JSON") from e

def validate(kind, obj):
    require(isinstance(obj,dict), "INVALID_SCHEMA")
    require(obj.get("schema_version")==VERSION and obj.get("contract_id")==PREFIX+kind+".v0.1","UNSUPPORTED_SCHEMA_VERSION")
    err=next(VALIDATORS[kind].iter_errors(obj),None)
    require(err is None,"INVALID_SCHEMA",str(err.message)[:200] if err else "")

def concept(value):
    require(isinstance(value,str) and ID.fullmatch(value),"INVALID_CONCEPT_ID",str(value)[:80])
    return value

def topo(ids, edges):
    indeg={n:0 for n in ids}; children=defaultdict(list)
    for a,b in edges:
        require(a in indeg and b in indeg,"MISSING_ENDPOINT",f"{a} -> {b}")
        require(a!=b,"SELF_LOOP_DETECTED",a)
        indeg[b]+=1; children[a].append(b)
    ready=[n for n in indeg if indeg[n]==0];heapq.heapify(ready);order=[]
    while ready:
        a=heapq.heappop(ready);order.append(a)
        for b in children[a]:
            indeg[b]-=1
            if indeg[b]==0:heapq.heappush(ready,b)
    require(len(order)==len(indeg),"CYCLE_DETECTED")
    return order

def build(sources):
    """sources: iterable of (trusted pin dictionary, exact raw bytes); max 128 sources."""
    refs={}; nodes={}; edge_refs=defaultdict(set); external=set(); repos=set()
    for pin,raw in sources:
        repo=pin["repository"]; rev=pin["revision"];path=pin["path"];blob=pin["git_blob_sha"]
        require(isinstance(repo,str) and re.fullmatch(r"[a-z][a-z0-9-]*",repo),"INVALID_REPO")
        require(repo not in repos and len(repos)<128,"OWNERSHIP_CONFLICT",repo);repos.add(repo)
        require(isinstance(rev,str) and HEX40.fullmatch(rev),"MUTABLE_REVISION_REJECTED")
        require(path=="CONCEPT_DEPENDENCIES.json","UNSAFE_PATH_REJECTED")
        require(isinstance(blob,str) and HEX40.fullmatch(blob),"SOURCE_BLOB_SHA_MISMATCH")
        d=strict_load(raw)
        require(sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==blob,"SOURCE_BLOB_SHA_MISMATCH",repo)
        require(isinstance(d,dict),"INVALID_MANIFEST")
        require(d.get("edge_direction","prerequisite_to_dependent") in ("prerequisite_to_dependent","prerequisite -> dependent"),"INVALID_EDGE_DIRECTION")
        keys=[k for k in ("internal_concepts",repo+"_concepts","concepts","nodes") if k in d]
        require(len(keys)==1 and isinstance(d[keys[0]],list),"INVALID_MANIFEST")
        k=keys[0]; key=f"src:{repo}:{rev}:{path}";prefix=("math" if repo=="mathematics" else repo)+"."
        refs[key]=dict(source_ref_id=key,repository=repo,revision=rev,path=path,git_blob_sha=blob,raw_sha256=sha256(raw).hexdigest(),manifest_variant=k)
        def add(a,b,kind):edge_refs[(concept(a),concept(b))].add((key,kind))
        own_count=0; per_manifest=set(); owned_preds={}
        for n in d[k]:
            require(isinstance(n,dict) and "id" in n,"INVALID_MANIFEST")
            cid=concept(n["id"]);require(cid not in per_manifest,"OWNERSHIP_CONFLICT",cid);per_manifest.add(cid)
            own=cid.startswith(prefix)
            require(own or k=="nodes","OWNERSHIP_CONFLICT",cid)
            if own:
                require(cid not in nodes and not n.get("external",False),"OWNERSHIP_CONFLICT",cid)
                node=dict(concept_id=cid,owning_repository=repo,owning_source_ref=key)
                if isinstance(n.get("version"),str) and re.fullmatch(r"\d+\.\d+\.\d+",n["version"]):node["concept_version"]=n["version"]
                nodes[cid]=node;own_count+=1
            else:external.add(cid)
            pre=n.get("prerequisites",[])
            require(isinstance(pre,list),"INVALID_MANIFEST")
            if own and "prerequisites" in n:owned_preds[cid]=set(pre)
            for a in pre:add(a,cid,"owned_node_prerequisites" if own else "external_node_prerequisites")
            if own:
                for b in n.get("enables",[]):add(cid,b,"owned_node_enables")
        require(own_count==pin.get("own_count",own_count) and own_count>0,"OWNERSHIP_COUNT_MISMATCH")
        explicit=[k for k in ("edges","directed_edges") if k in d];require(len(explicit)<=1,"MANIFEST_INTERNAL_CONFLICT")
        if explicit:
            field=explicit[0];require(isinstance(d[field],list),"INVALID_MANIFEST")
            declared=defaultdict(set)
            for e in d[field]:
                require(isinstance(e,dict) and "from" in e and "to" in e,"INVALID_MANIFEST")
                add(e["from"],e["to"],"explicit_edges" if field=="edges" else "explicit_directed_edges")
                declared[e["to"]].add(e["from"])
            for cid,ps in owned_preds.items():require(ps==declared[cid],"MANIFEST_INTERNAL_CONFLICT",cid)
        for n in d.get("preserved_external_prerequisites",[]):
            if isinstance(n,dict) and "required_by" in n:
                external.add(concept(n["id"]))
                for b in n["required_by"]:add(n["id"],b,"external_node_required_by")
        require(len(nodes)<=1000 and len(edge_refs)<=10000,"GRAPH_SIZE_LIMIT_EXCEEDED")
    require(all(n in nodes for n in external),"MISSING_ENDPOINT")
    order=topo(nodes,edge_refs)
    snap=dict(contract_id=PREFIX+"snapshot.v0.1",schema_version=VERSION,snapshot_id="kg-snapshot.mission10",
        edge_direction="prerequisite_to_dependent",canonicalization_policy="azworx-kg-json-canon-v0.1",
        governance=GOVERNANCE.copy(),source_refs=[refs[k] for k in sorted(refs)],nodes=[nodes[k] for k in sorted(nodes)],
        edges=[dict(prerequisite_id=a,dependent_id=b,declaration_refs=[dict(source_ref_id=r,declaration_kind=k) for r,k in sorted(edge_refs[a,b])]) for a,b in sorted(edge_refs)],
        topological_order=order)
    snap["snapshot_sha256"]=digest(snap);validate_snapshot(snap);return snap

def validate_snapshot(s):
    validate("snapshot",s)
    require(s["snapshot_sha256"]==digest(s,"snapshot_sha256"),"SNAPSHOT_DIGEST_MISMATCH")
    require(s["governance"]==GOVERNANCE,"GOVERNANCE_MISMATCH")
    refs={r["source_ref_id"]:r for r in s["source_refs"]}
    require(len(refs)==len(s["source_refs"]) and list(refs)==sorted(refs),"SOURCE_REF_CONFLICT")
    for k,r in refs.items():
        require(k==f"src:{r['repository']}:{r['revision']}:{r['path']}" and r["path"]=="CONCEPT_DEPENDENCIES.json","INVALID_SOURCE_REF")
    nodes={n["concept_id"]:n for n in s["nodes"]}
    require(len(nodes)==len(s["nodes"])<=1000 and list(nodes)==sorted(nodes),"OWNERSHIP_CONFLICT")
    for cid,n in nodes.items():
        r=refs.get(n["owning_source_ref"]); require(r is not None and r["repository"]==n["owning_repository"] and cid.startswith(("math" if r["repository"]=="mathematics" else r["repository"])+ "."),"OWNERSHIP_CONFLICT")
    ee=[(e["prerequisite_id"],e["dependent_id"]) for e in s["edges"]]
    require(ee==sorted(set(ee)) and len(ee)<=10000,"EDGE_CONFLICT")
    for e in s["edges"]:
        pairs=[(r["source_ref_id"],r["declaration_kind"]) for r in e["declaration_refs"]]
        require(pairs==sorted(set(pairs)) and all(k in refs for k,_ in pairs),"INVALID_DECLARATION_REF")
    require(s["topological_order"]==topo(nodes,ee),"INVALID_TOPOLOGICAL_ORDER")

def query(s,q):
    op=None; qhash=None; shash=None; ids=[]; edges=[]; refout=[]; ownership=[]; snapid=None
    reason="NONE";errors=[];visited=0; depth=None;limit=None; total=None;status="OK"
    try:
        validate("query-spec",q);op=q["operation"];qhash=digest(q);depth=q["max_depth"];limit=q["max_results"]
    except GraphError as e:
        status="UNSUPPORTED_SCHEMA" if e.code=="UNSUPPORTED_SCHEMA_VERSION" else "INVALID_INPUT";errors=[dict(code=e.code,message=str(e)[:500],field_path=None)]
    if not errors:
        try:
            validate_snapshot(s);shash=s["snapshot_sha256"];snapid=s["snapshot_id"]
            require(q["snapshot_sha256"]==shash,"SNAPSHOT_DIGEST_MISMATCH")
        except GraphError as e:
            status="UNSUPPORTED_SCHEMA" if e.code=="UNSUPPORTED_SCHEMA_VERSION" else "INVALID_SNAPSHOT";errors=[dict(code=e.code,message=str(e)[:500],field_path=None)]
    if not errors:
        nodes={n["concept_id"]:n for n in s["nodes"]};cid=q["concept_id"]
        if cid is not None and cid not in nodes:
            status="UNKNOWN_CONCEPT";errors=[dict(code="CONCEPT_NOT_FOUND",message="Unknown concept identifier",field_path="concept_id")]
        else:
            adj=defaultdict(set)
            for e in s["edges"]:
                a,b=e["prerequisite_id"],e["dependent_id"]
                if op=="dependents":adj[a].add(b)
                else:adj[b].add(a)
            if op=="get_node": matches=[cid];depthcut=False;visited=1
            elif op=="learning_order" and cid is None:matches=s["topological_order"][:];depthcut=False;visited=len(matches)
            else:
                dist={cid:0};todo=deque([cid]);depthcut=False
                while todo:
                    a=todo.popleft()
                    if dist[a]>=depth:
                        continue
                    for b in sorted(adj[a]):
                        if b not in dist:dist[b]=dist[a]+1;todo.append(b)
                depthcut=any(b not in dist for a in dist if dist[a]==depth for b in adj[a]);visited=len(dist)
                subset=set(dist)-{cid}
                if op=="learning_order":
                    if q.get("include_target",False):subset.add(cid)
                    matches=[x for x in s["topological_order"] if x in subset]
                else:matches=sorted(subset,key=lambda x:(dist[x],x))
            resultcut=len(matches)>limit;ids=matches[:limit];total=None if depthcut else len(matches)
            if depthcut or resultcut:
                status="OK_TRUNCATED";reason="BOTH_LIMITS_REACHED" if depthcut and resultcut else "MAX_DEPTH_REACHED" if depthcut else "MAX_RESULTS_REACHED"
            else:status="OK" if ids else "OK_EMPTY"
            selected=set(ids)
            if ids and cid is not None:selected.add(cid)
            if op!="get_node":edges=[e for e in s["edges"] if e["prerequisite_id"] in selected and e["dependent_id"] in selected]
            ownership=[{k:v for k,v in nodes[n].items() if k!="concept_version"} for n in sorted(selected)]
            used={n["owning_source_ref"] for n in ownership}|{r["source_ref_id"] for e in edges for r in e["declaration_refs"]}
            refout=[{k:r[k] for k in ("source_ref_id","repository","revision","path","git_blob_sha")} for r in s["source_refs"] if r["source_ref_id"] in used]
    result=dict(contract_id=PREFIX+"query-result.v0.1",schema_version=VERSION,snapshot_sha256=shash,query_digest=qhash,operation=op,status=status,
       ordered_concept_ids=ids,edges=edges,provenance=dict(snapshot_id=snapid,edge_direction="prerequisite_to_dependent",validation_level="L0",license="NOASSERTION",source_refs=refout,node_ownership=ownership),
       truncated=status=="OK_TRUNCATED",diagnostics=dict(truncation_reason=reason,max_depth_applied=depth,max_results_applied=limit,nodes_visited=visited,total_unbounded_matches=total,errors=errors))
    validate("query-result",result);return result

def pinned_sources():
    pins=strict_load((ROOT/"fixtures/pins.json").read_bytes())
    return [(p,(ROOT/"fixtures"/(p["repository"]+".json")).read_bytes()) for p in pins]
