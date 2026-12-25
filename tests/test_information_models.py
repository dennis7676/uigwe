import unittest
from pathlib import Path

from helpers import ROOT, case_dir, keys, load_contract, run

import render_contract


CASE = "async-processing"


class InformationModelChecks(unittest.TestCase):
    def setUp(self) -> None:
        self.contract = load_contract(CASE, "contract.information-model.json")
        self.screens = self.contract["walk"]["components"]["screens"]
        self.relation = self.contract["picture"]["relations"][0]

    def test_legacy_contract_without_models_passes(self) -> None:
        for case in (CASE, "tool-lending-ko"):
            with self.subTest(case=case):
                contract = load_contract(case, "contract.good.json")
                self.assertNotIn("frames", contract["walk"]["components"])
                self.assertNotIn("entities", contract["picture"])
                self.assertNotIn("relations", contract["picture"])
                self.assertEqual(run(contract, case)["exit_code"], 0)

    def test_example_pages_match_their_contracts(self) -> None:
        for case in (CASE, "tool-lending-ko"):
            with self.subTest(case=case):
                contract = load_contract(case, "contract.information-model.json")
                self.assertEqual(run(contract, case)["exit_code"], 0)
                output = Path(ROOT, "examples", f"{case}.information-model.html")
                self.assertEqual(output.read_text(encoding="utf-8"), render_contract.render(contract, case_dir(case)))

    def test_rejects_missing_frame_parent_and_entity(self) -> None:
        self.screens[1].update(frame="FRAME-999", parent="SCR-999")
        self.relation.update({"from": "ENT-999", "to": "ENT-998"})
        self.assertEqual(keys(run(self.contract, CASE)["violations"]), [
            ("DANGLING_REF", "REL-1", "from"),
            ("DANGLING_REF", "REL-1", "to"),
            ("DANGLING_REF", "SCR-2", "frame"),
            ("DANGLING_REF", "SCR-2", "parent"),
        ])

    def test_rejects_parent_cycles(self) -> None:
        for parent in ("SCR-1", "SCR-2"):
            with self.subTest(parent=parent):
                self.screens[0]["parent"] = parent
                self.assertEqual(keys(run(self.contract, CASE)["violations"]),
                                 [("SCREEN_PARENT_CYCLE", "SCR-1", "parent")])

    def test_rejects_invalid_cardinality(self) -> None:
        self.relation["cardinality"] = "many-to-many"
        self.assertEqual(keys(run(self.contract, CASE)["violations"]),
                         [("SCHEMA_ERROR", "$.picture.relations[0].cardinality", None)])

    def test_confirmed_placement_and_relation_need_evidence(self) -> None:
        del self.screens[0]["placement_refs"]
        self.relation["refs"] = ["EX-999"]
        violations = keys(run(self.contract, CASE)["violations"])
        self.assertIn(("MODEL_UNSOURCED", "SCR-1", "placement_refs"), violations)
        self.assertIn(("DANGLING_REF", "REL-1", "refs"), violations)
        self.relation["refs"] = ["EX-20"]
        excerpt = next(item for item in self.contract["excerpts"] if item["id"] == "EX-20")
        excerpt["quote"] += " Altered."
        self.assertIn(("MODEL_UNSOURCED", "REL-1", "refs"), keys(run(self.contract, CASE)["violations"]))

    def test_only_pending_relations_can_omit_cardinality(self) -> None:
        del self.relation["cardinality"]
        self.assertEqual(keys(run(self.contract, CASE)["violations"]),
                         [("RELATION_CARDINALITY_MISSING", "REL-1", "cardinality")])
        for evidence in ("OPEN-1", "DEC-7"):
            with self.subTest(evidence=evidence):
                self.relation["refs"] = [evidence]
                self.assertEqual(run(self.contract, CASE)["violations"], [])

    def test_page_exposes_placement_and_distinct_relationship_states(self) -> None:
        self.screens[1]["route"] = "/recipe?view=progress&lang=en"
        self.contract["picture"]["entities"][0]["identifier"] = "Recipe key"
        for number, evidence in ((2, "DEC-7"), (3, "OPEN-1")):
            pending = dict(self.relation, id=f"REL-{number}", refs=[evidence], cardinality="N:M")
            self.contract["picture"]["relations"].append(pending)
        page = render_contract.render(self.contract, case_dir(CASE))
        tree = page.split('id="fig-screen-tree"', 1)[1].split("</section>", 1)[0]
        graph = page.split('id="fig-relations"', 1)[1].split("</section>", 1)[0]
        self.assertLess(tree.index('id="placement-SCR-1"'), tree.index('id="placement-SCR-2"'))
        self.assertIn('id="placement-SCR-2" style="--depth:1"', tree)
        self.assertIn("/recipe?view=progress&amp;lang=en", tree)
        self.assertRegex(tree, r'class="model-mark" href="#p[0-9]+"')
        self.assertIn("Recipe key", graph)
        self.assertIn('<span>1</span><span>1</span>', graph)
        self.assertIn('<span>N</span><span>M</span>', graph)
        self.assertIn('class="model-edge proposed" id="REL-2"', graph)
        self.assertIn('class="model-edge question" id="REL-3"', graph)
