"""Execute the shipped offline script at clipboard and layout API boundaries.

Node is optional for contributors; no third-party JavaScript packages are used.
Browser painting and clipboard permissions still require the acceptance run.
"""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

from helpers import ROOT
import round_interaction as UI


@unittest.skipUnless(shutil.which('node'), 'Node is needed to execute the inline JavaScript')
class InteractionFixes(unittest.TestCase):
    def run_script(self, setup, assertions):
        contract = json.loads(Path(ROOT, 'examples/pet-vaccination-ko/contract.json').read_text())
        body, _ = UI.script(contract, 'ko')
        program = "const assert = require('node:assert/strict');\n" + setup
        program += '\n' + body + '\n' + assertions
        proc = subprocess.run(['node', '-e', program], capture_output=True, text=True, timeout=15)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_l5_last_question_exports_and_navigation_restores_next(self):
        for total in (1, 3, 10):
            with self.subTest(total=total):
                self.run_script('const total = %d;\n' % total + r'''
const handlers = {};
let focused = null, scrolled = null;
const elements = {};
for (const id of ['answer-output', 'answer-count', 'answer-storage', 'answer-feedback',
                  'answer-copy', 'answer-save', 'answer-export', 'round-prev', 'round-next',
                  'round-export', 'round-position']) {
  elements[id] = {value:'', textContent:'', hidden:id === 'round-export', disabled:false,
    addEventListener: (event, fn) => handlers[id] = fn,
    focus: () => focused = id, scrollIntoView: () => scrolled = id};
}
let selected = 0;
const navigation = Array.from({length:total}, (_, i) => ({
  get checked() {return selected === i;},
  set checked(value) {if (value) selected = i;},
  getAttribute: () => 'question-' + i,
  addEventListener: (event, fn) => handlers['question-' + i] = fn
}));
const control = {type:'radio', value:'1', checked:false,
  dataset:{item:'1', answer:'choice'}, addEventListener() {}};
const document = {documentElement:{classList:{add() {}}},
  querySelector: selector => selector === '.flow-strip' ? null : {focus() {}},
  querySelectorAll: selector => selector === '[data-answer]' ? [control] : navigation,
  getElementById: id => elements[id], addEventListener() {}};
const localStorage = {getItem: () => '{"1:choice":"1"}', setItem() {}};
const window = {addEventListener() {}};
''', r'''
assert.equal(control.checked, true);
assert.equal(elements['round-prev'].disabled, true);
assert.equal(elements['round-next'].hidden, total === 1);
assert.equal(elements['round-export'].hidden, total !== 1);
for (let i = 1; i < total; i++) handlers['round-next']();
assert.equal(elements['round-position'].textContent, total + '/' + total);
assert.equal(elements['round-next'].hidden, true);
assert.equal(elements['round-export'].hidden, false);
assert.equal(elements['round-export'].disabled, false);
handlers['round-export']();
assert.equal(scrolled, 'answer-export');
assert.equal(focused, 'answer-count');
assert.match(elements['answer-count'].textContent, /답 1\//);
if (total > 1) {
  handlers['round-prev']();
  assert.equal(elements['round-next'].hidden, false);
  assert.equal(elements['round-export'].hidden, true);
  navigation[total - 1].checked = true;
  handlers['question-' + (total - 1)]();
  assert.equal(elements['round-export'].hidden, false);
  assert.equal(elements['round-next'].hidden, true);
}
''')

    def test_position_restores_and_persists_separately_from_answer_values(self):
        self.run_script(r'''
const handlers = {};
const elements = {};
for (const id of ['answer-output', 'answer-count', 'answer-storage', 'answer-feedback',
                  'answer-copy', 'answer-save', 'answer-export', 'round-prev', 'round-next',
                  'round-export', 'round-position'])
  elements[id] = {value:'', textContent:'', addEventListener: (event, fn) => handlers[id] = fn};
let selected = 0;
const navigation = Array.from({length:3}, (_, i) => ({
  id:'select-q' + (i + 1),
  get checked() {return selected === i;},
  set checked(value) {if (value) selected = i;},
  getAttribute: () => 'brief-q' + (i + 1),
  addEventListener: (event, fn) => handlers['question-' + i] = fn
}));
const control = {type:'radio', value:'1', checked:false, dataset:{item:'1', answer:'choice'},
  addEventListener() {}};
let focusTarget;
const document = {documentElement:{classList:{add() {}}},
  querySelector: selector => selector === '.flow-strip' ? null : {focus() {focusTarget = selector;}},
  querySelectorAll: selector => selector === '[data-answer]' ? [control] : navigation,
  getElementById: id => elements[id], addEventListener() {}};
const writes = new Map();
const localStorage = {
  getItem: key => key.endsWith(':position') ? '1' : '{"1:choice":"1"}',
  setItem: (key, value) => writes.set(key, value)
};
const window = {addEventListener() {}};
''', r'''
assert.equal(selected, 1);
assert.equal(elements['round-position'].textContent, '2/3');
assert.equal(control.checked, true);
assert.equal(elements['round-export'].hidden, true);
handlers['round-next']();
assert.equal(selected, 2);
assert.equal(elements['round-export'].hidden, false);
assert.equal(focusTarget, '#brief-q3 h2');
const positionEntry = [...writes].find(([key]) => key.endsWith(':position'));
const answersEntry = [...writes].find(([key]) => !key.endsWith(':position'));
assert.equal(positionEntry[1], '2');
assert.deepEqual(JSON.parse(answersEntry[1]), {'1:choice':'1'});
navigation[0].checked = true;
handlers['question-0']();
assert.equal(writes.get(positionEntry[0]), '0');
assert.equal(elements['round-prev'].disabled, true);
assert.equal(elements['round-next'].hidden, false);
''')

    def test_f3_connector_tracks_selected_pin_center_after_resize(self):
        self.run_script(r'''
const properties = {};
const handlers = {};
let pinRect = {left: 208, width: 46};
let stripRect = {left: 16, width: 358};
const pin = {getBoundingClientRect: () => pinRect};
const strip = {style: {setProperty: (key, value) => properties[key] = value},
  getBoundingClientRect: () => stripRect,
  querySelector: () => pin,
  querySelectorAll: () => [pin]};
const selected = {id: 'select-q14'};
const document = {
  querySelector: selector => selector === '.flow-strip' ? strip : selected,
  querySelectorAll: () => [], getElementById: () => null,
  addEventListener: (name, fn) => handlers[name] = fn};
let resized;
const ResizeObserver = class {constructor(fn) {resized = fn;} observe() {}};
const window = {addEventListener: (name, fn) => handlers[name] = fn};
''', r'''
assert.equal(parseFloat(properties['--branch-end']), 215);
pinRect = {left: 70, width: 62};
stripRect = {left: 10, width: 1200};
resized();
assert.equal(parseFloat(properties['--branch-end']), 91);
pinRect = {left: 300, width: 36};
handlers.change();
assert.equal(parseFloat(properties['--branch-end']), 308);
''')

    def test_f4_copy_fallback_preserves_drawer_and_exports_exact_text(self):
        setup = r'''
const handlers = {};
const drawer = {open: false};
let copied = '', legacyOK = true, throwLegacy = false;
const controls = [{type:'radio', value:'1', checked:true,
  dataset:{item:'1', answer:'choice'}, addEventListener() {}}];
const output = {value:'', closest: () => drawer, focus() {}, select() {}};
const elements = {'answer-output':output};
for (const id of ['answer-copy','answer-save','answer-feedback','answer-storage','answer-count'])
  elements[id] = {textContent:'', addEventListener: (name, fn) => handlers[id] = fn};
const body = {appendChild(el) {el.remove = () => {};}};
const document = {body, activeElement:{focus() {}},
  documentElement:{classList:{add() {}}},
  querySelector: () => null,
  querySelectorAll: selector => selector === '[data-answer]' ? controls : [],
  getElementById: id => elements[id] || null,
  addEventListener() {},
  createElement: () => ({style:{}, setAttribute() {}, select() {copied = this.value;}}),
  execCommand: () => {if (throwLegacy) throw Error('unavailable'); return legacyOK;}};
const localStorage = {getItem: () => '{}', setItem() {}};
const navigator = {clipboard: {writeText: async () => {throw Error('denied');}}};
const window = {addEventListener() {}};
'''
        self.run_script(setup, r'''
(async () => {
  await handlers['answer-copy']();
  assert.equal(elements['answer-feedback'].textContent, '답안 복사함');
  assert.equal(drawer.open, false);
  assert.equal(copied, output.value);
  delete navigator.clipboard;
  drawer.open = true;
  await handlers['answer-copy']();
  assert.equal(elements['answer-feedback'].textContent, '답안 복사함');
  assert.equal(drawer.open, true);
  drawer.open = false;
  legacyOK = false;
  await handlers['answer-copy']();
  assert.equal(drawer.open, true);
  assert.match(elements['answer-feedback'].textContent, /직접 복사/);
  drawer.open = false;
  throwLegacy = true;
  await handlers['answer-copy']();
  assert.equal(drawer.open, true);
  assert.match(elements['answer-feedback'].textContent, /직접 복사/);
})().catch(error => {console.error(error); process.exitCode = 1;});
''')
