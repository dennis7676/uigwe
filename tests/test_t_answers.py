"""The exported page preserves the answer protocol and its offline trust boundary."""
import base64
import hashlib
import html
import json
import re
import unittest
from pathlib import Path

from helpers import ROOT, SCRIPTS
import sys
sys.path.insert(0, SCRIPTS)
import question_round as Q
import record_answers
import render_contract as R
import round_interaction as UI


class AnswerPage(unittest.TestCase):
    def setUp(self):
        self.base = Path(ROOT, 'examples', 'pet-vaccination-ko')
        self.contract = json.loads((self.base / 'contract.json').read_text())

    def test_script_hash_covers_exact_body_and_cannot_close_script(self):
        self.contract['project']['name'] += '</script><script>alert(1)</script>'
        page = R.render(self.contract, str(self.base))
        bodies = re.findall(r'<script>(.*?)</script>', page, re.S)
        self.assertEqual(len(bodies), 1)
        digest = base64.b64encode(hashlib.sha256(bodies[0].encode()).digest()).decode()
        self.assertIn("script-src 'sha256-%s'" % digest, page)
        self.assertIn("connect-src 'none'", page)
        self.assertEqual(page, R.render(self.contract, str(self.base)))

    def test_controls_start_empty_and_fallback_matches_parser(self):
        page = R.render(self.contract, str(self.base))
        controls = re.findall(r'<input[^>]+data-answer="choice"[^>]*>', page)
        self.assertTrue(controls)
        self.assertTrue(all('checked' not in c for c in controls))
        form = html.unescape(re.search(r'id="round-form">(.*?)</pre>', page, re.S)[1])
        self.assertEqual(form, Q.form_text(self.contract, Q.plan(self.contract)))
        body, _ = UI.script(self.contract, 'ko')
        data = json.loads(re.search(r'const data = (.*);', body)[1])
        lines = data['template'].split('\n')
        for field in data['fields']:
            if field['name'] == 'choice':
                lines[field['line'] - 1] += ' 1'
        recorded = record_answers.record(self.contract, '\n'.join(lines), 'answers-round-1.md')
        self.assertTrue(all(a.get('choice') == 1 for a in recorded['answers']))
