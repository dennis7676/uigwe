"""Generated CSS contracts for two connector regressions."""
import json
import re
import unittest
from pathlib import Path

from helpers import ROOT
import render_contract as R


class ConnectorRegressions(unittest.TestCase):
    def setUp(self) -> None:
        base = Path(ROOT, 'examples/pet-vaccination-ko')
        contract = json.loads((base / 'contract.option-outcomes.json').read_text())
        self.page = R.render(contract, str(base))

    def test_r1_archived_flow_keeps_fallback_without_a_connector_to_the_new_question(self) -> None:
        rule = re.search(r'\.flow-strip::before\{([^}]+)\}', self.page)
        self.assertIsNotNone(rule)
        declarations = dict(part.strip().split(':', 1)
                            for part in rule[1].split(';') if ':' in part)
        width = re.sub(r'\s+', '', declarations['width'])
        self.assertEqual(width, 'calc(var(--branch-end,calc((var(--branch-stage)-.5)'
                         '*100%/var(--stages)))+12px+var(--rail)/2)')
        self.assertIn('class="opening-archive"', self.page)
        self.assertNotRegex(self.page, r'--branch-display:block;--branch-stage:[1-4]')
        self.assertIn('class="stage-aside"', self.page)

    def test_r2_generated_pin_connector_keeps_rail_gap_and_center(self) -> None:
        rule = re.search(r'\.flow-pin::after\{([^}]+)\}', self.page)
        self.assertIsNotNone(rule)
        declarations = dict(part.strip().split(':', 1)
                            for part in rule[1].split(';') if ':' in part)
        self.assertEqual(declarations['box-sizing'], 'content-box')
        self.assertEqual(declarations['width'], 'var(--rail)')
        self.assertEqual(declarations['border-inline'], 'var(--hair) solid var(--wire-front)')
        self.assertEqual(declarations['left'], '50%')
        self.assertEqual(declarations['transform'], 'translateX(-50%)')
