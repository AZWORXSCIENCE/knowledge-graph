import json
import unittest
from graph import ROOT,build,canonical,query

class CrossLaneFixture(unittest.TestCase):
    def test_rebuild_immutable_synthetic_fixture(self):
        f=json.loads((ROOT/"fixtures/graph-interop.json").read_text())
        snapshot=build([(f["source_pin"],canonical(f["source_manifest"]))])
        self.assertEqual(snapshot,f["snapshot"])
        for q in f["queries"]:
            self.assertEqual(query(snapshot,q["spec"]),q["result"])
