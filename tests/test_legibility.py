"""Generated page contracts for legibility; painting is checked separately."""
import json
import re
import unittest
from pathlib import Path

from helpers import ROOT
from test_t_fix import Element, Tree
import render_contract as R


def declarations(page: str, selector: str) -> dict:
    rules = re.findall(r'(?:^|[{},])\s*' + re.escape(selector) + r'\s*\{([^}]+)\}', page)
    return dict(part.strip().split(':', 1) for rule in rules
                for part in rule.split(';') if ':' in part)


def contrast(first: str, second: str) -> float:
    def luminance(color: str) -> float:
        channels = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        linear = [c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4
                  for c in channels]
        return sum(c * weight for c, weight in zip(linear, (.2126, .7152, .0722)))
    a, b = sorted((luminance(first), luminance(second)))
    return (b + .05) / (a + .05)


class Legibility(unittest.TestCase):
    def setUp(self) -> None:
        self.base = Path(ROOT, 'examples/pet-vaccination-ko')
        self.contract = json.loads((self.base / 'contract.option-outcomes.json').read_text())
        self.page = R.render(self.contract, str(self.base))

    def test_l1_option_body_helper_and_input_type_hierarchy(self) -> None:
        label = declarations(self.page, '.exec-decision .answer-choice')
        body = declarations(self.page, '.exec-decision .opts > li')
        helper = declarations(self.page, '.exec-decision .q .m')
        field = declarations(self.page, '.exec-decision .answer-text textarea')
        sizes = [float(rule.get('font-size', '0px').removesuffix('px'))
                 for rule in (label, body, helper, field)]
        self.assertGreaterEqual(sizes[0], 16)
        self.assertGreater(sizes[0], sizes[1])
        self.assertGreaterEqual(sizes[1], 14)
        self.assertGreaterEqual(sizes[2], 13)
        self.assertLessEqual(sizes[2], sizes[1])
        self.assertGreaterEqual(sizes[3], 16)
        for background, muted in [('#000000', '#bcb8ce'), ('#f8f7fc', '#5b576e')]:
            self.assertGreaterEqual(contrast(muted, background), 4.5)

    def test_l2_selection_changes_card_border_without_script_styling(self) -> None:
        base = declarations(self.page, '.exec-decision .opts > li:has(> .answer-choice)')
        selected = declarations(self.page, '.exec-decision .opts > li:has(> .answer-choice input:checked)')
        self.assertIn('border', base)
        self.assertIn('border-width', selected)
        self.assertGreater(float(selected['border-width'].removesuffix('px')),
                           float(base['border'].split()[0].removesuffix('px')))
        self.assertEqual(selected.get('border-color'), 'var(--accent)')
        for background, accent in [('#000000', '#cdbbff'), ('#f8f7fc', '#574187')]:
            self.assertGreaterEqual(contrast(accent, background), 3)
        cards = Tree(self.page).root.descendants('article', 'exec-decision')
        for card in cards:
            labels = card.descendants('label', 'answer-choice')
            self.assertEqual(labels[-1].descendants('input')[0].attrs['value'], '맞는 안 없음')

    def test_l3_control_edges_contrast_in_both_themes(self) -> None:
        values = re.findall(r'--control-edge\s*:\s*(#[0-9a-fA-F]{6})', self.page)
        self.assertEqual(len(values), 2)
        for color, background in zip(values, ('#000000', '#f8f7fc')):
            self.assertGreaterEqual(contrast(color, background), 3)
        for selector in ('.exec-decision .opts > li:has(> .answer-choice)',
                         '.answer-text textarea,#answer-output',
                         '.answer-actions button,.round-nav button'):
            self.assertIn('var(--control-edge)', declarations(self.page, selector).get('border', ''))

    def test_l4_no_blank_line_after_choice_and_touch_height_retained(self) -> None:
        for card in Tree(self.page).root.descendants('article', 'exec-decision'):
            for item in card.descendants('li'):
                for i, child in enumerate(item.children[:-1]):
                    if isinstance(child, Element) and child.attrs.get('class') == 'answer-choice':
                        following = item.children[i + 1]
                        self.assertFalse(isinstance(following, Element) and following.tag == 'br')
        label = declarations(self.page, '.answer-choice')
        self.assertGreaterEqual(float(label['min-height'].removesuffix('px')), 44)
        self.assertEqual(label['padding'], '8px 0')

    def test_l5_export_control_localization_and_accessible_target(self) -> None:
        for lang, text in [('ko', '답 내보내기'), ('en', 'Export answers')]:
            with self.subTest(lang=lang):
                tree = Tree(R.render(self.contract, str(self.base), lang)).root
                buttons = [n for n in tree.descendants('button') if n.attrs.get('id') == 'round-export']
                self.assertEqual(len(buttons), 1)
                self.assertEqual(buttons[0].text(), text)
                self.assertIn('hidden', buttons[0].attrs)
                target = next(n for n in tree.descendants() if n.attrs.get('id') == 'answer-count')
                self.assertEqual(target.attrs.get('tabindex'), '-1')
                self.assertEqual(target.attrs.get('role'), 'status')
        disabled = declarations(self.page, '.round-nav button:disabled')
        self.assertEqual(disabled.get('border-style'), 'dashed')
        self.assertEqual(disabled.get('color'), 'var(--muted)')
        nav = declarations(self.page, '.answers-enabled .round-nav')
        self.assertEqual(nav.get('display'), 'flex')
        self.assertEqual(nav.get('flex-wrap'), 'wrap')

    def choice_trailing_space(self, lines: int) -> float:
        """CSS line-box budget; glyph bounds still require browser measurement."""
        label = declarations(self.page, '.answer-choice')
        label.update(declarations(self.page, '.exec-decision .answer-choice'))
        padding = label['padding'].split()
        top = float(label.get('padding-top', padding[0]).removesuffix('px'))
        bottom = float(label.get('padding-bottom', padding[0]).removesuffix('px'))
        size = float(label['font-size'].removesuffix('px'))
        leading = float(declarations(self.page, 'body')['font'].split('/')[1].split()[0])
        minimum = float(label['min-height'].removesuffix('px'))
        height = max(minimum, top + size * leading * lines + bottom)
        self.assertGreaterEqual(height, 44)
        return height - top - size * leading * lines

    def test_r1_choice_spacing_budget_for_one_and_wrapped_lines(self) -> None:
        # Reserve 6px for the glyph/line-box inset (5.8px measured).
        for lines in (1, 2, 4):
            with self.subTest(lines=lines):
                self.assertLessEqual(self.choice_trailing_space(lines) + 6, 16)

    def test_r2_none_fit_spacing_budget_and_matching_card_radius(self) -> None:
        paragraph = declarations(self.page, 'p')
        paragraph.update(declarations(self.page, '.exec-decision .answer-choice + p.m'))
        margin = float(paragraph.get('margin-top', paragraph['margin'].split()[0]).removesuffix('px'))
        for lines in (1, 2, 4):
            with self.subTest(lines=lines):
                self.assertLessEqual(self.choice_trailing_space(lines) + margin + 6, 16)
        option = declarations(self.page, '.q .option-effects li')
        card = declarations(self.page, '.exec-decision .opts > li:has(> .answer-choice)')
        self.assertEqual(card.get('border-radius', '0px'), option['border-radius'])
