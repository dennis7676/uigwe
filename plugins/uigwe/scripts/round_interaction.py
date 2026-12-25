"""Offline answer controls and a hash-authorized script for the existing form."""
import base64
import hashlib
import json
from html import escape

import canonicalize
import question_round as Q

WORDS = {
    'ko': {'copy': '복사', 'save': 'answers-round-{n}.txt 내려받기',
           'count': '답 {n}/{total} 고름', 'stored': '브라우저에 임시 보관함',
           'unavailable': '브라우저에 보관할 수 없습니다. 답 파일로 저장하십시오.',
           'copied': '답안 복사함', 'copy_failed': '복사할 수 없습니다. 아래 답안을 직접 복사하십시오.',
           'saved': '답 파일로 저장함', 'output': '내보낼 답안', 'export': '답 내보내기'},
    'en': {'copy': 'Copy', 'save': 'Download answers-round-{n}.txt',
           'count': '{n}/{total} answers selected', 'stored': 'Saved temporarily in this browser',
           'unavailable': 'Browser storage unavailable. Save the answer file.',
           'copied': 'Answers copied', 'copy_failed': 'Cannot copy. Copy the answer text below.',
           'saved': 'Saved as an answer file', 'output': 'Answers to export', 'export': 'Export answers'},
}


def radio(candidate, value, label):
    """An unselected answer choice, separate from the question navigation radios."""
    n = candidate['n']
    suffix = str(value) if isinstance(value, int) else 'none'
    identifier = 'answer-' + (str(n) + '-' if n != 1 else '') + suffix
    return ('<label class="answer-choice"><input type="radio" id="%s" data-answer="choice" '
            'data-item="%s" name="answer-%s" value="%s"> %s</label>' %
            (identifier, n, n, escape(str(value), quote=True), label))


def text_field(candidate, field, lang):
    n = candidate['n']
    return ('<label class="answer-text">%s<textarea data-answer="%s" data-item="%s" '
            'rows="2"></textarea></label>' % (escape(Q.FORM[lang][field]), field, n))


def export_bar(contract, lang, navigation=''):
    pl = Q.plan(contract)
    if not pl['ask']:
        return ''
    w = WORDS[lang]
    return ('<div id="answer-export" class="answer-export export js-only">'
            '<div class="progress" data-region="progress"><p id="answer-count" role="status" tabindex="-1"></p>%s</div>'
            '<h2>%s</h2><div class="answer-actions">'
            '<button type="button" id="answer-copy">%s</button>'
            '<button type="button" id="answer-save">%s</button></div>'
            '<p id="answer-storage" role="status"></p><p id="answer-feedback" role="status"></p>'
            '<details><summary>%s</summary><textarea id="answer-output" aria-label="%s" readonly rows="8"></textarea>'
            '</details></div>' % (navigation, w['export'], w['copy'], w['save'].format(n=pl['round']), w['output'], w['output']))


SCRIPT = r'''
(() => {
  "use strict";
  const data = __DATA__;
  const strip = document.querySelector('.flow-strip');
  function connectPin() {
    const selected = document.querySelector('input[name="brief-decision"]:checked');
    const pin = strip && selected && strip.querySelector('label[for="' + selected.id + '"]');
    if (!pin) return;
    const bounds = pin.getBoundingClientRect();
    strip.style.setProperty('--branch-end', (bounds.left + bounds.width / 2 -
      strip.getBoundingClientRect().left) + 'px');
  }
  if (strip) {
    document.addEventListener('change', connectPin);
    window.addEventListener('resize', connectPin);
    const observer = new ResizeObserver(connectPin);
    observer.observe(strip);
    strip.querySelectorAll('.flow-pin').forEach(pin => observer.observe(pin));
    connectPin();
  }
  const controls = Array.from(document.querySelectorAll('[data-answer]'));
  const output = document.getElementById('answer-output');
  if (!output) return;
  document.documentElement.classList.add('answers-enabled');
  const storage = document.getElementById('answer-storage');
  const feedback = document.getElementById('answer-feedback');
  const key = data.key;
  let storageOK = true;
  function unavailable() { storageOK = false; storage.textContent = data.words.unavailable; }
  try {
    const saved = JSON.parse(localStorage.getItem(key) || '{}');
    controls.forEach(control => {
      const value = saved[control.dataset.item + ':' + control.dataset.answer];
      if (typeof value !== 'string') return;
      if (control.type === 'radio') control.checked = control.value === value;
      else control.value = value;
    });
    localStorage.setItem(key, JSON.stringify(saved));
    storage.textContent = data.words.stored;
  } catch (error) { unavailable(); }
  function update() {
    const state = {};
    controls.forEach(control => {
      if (control.type !== 'radio' || control.checked)
        state[control.dataset.item + ':' + control.dataset.answer] = control.value;
    });
    const lines = data.template.split('\n');
    data.fields.forEach(field => {
      const value = state[field.item + ':' + field.name] || '';
      const encoded = value.split('\n').map((line, i) => i ? '  ' + line : line).join('\n');
      lines[field.line - 1] += value ? ' ' + encoded : '';
    });
    output.value = lines.join('\n');
    const answered = data.items.filter(n => ['choice', 'answer', 'comment'].some(
      field => (state[n + ':' + field] || '').trim())).length;
    document.getElementById('answer-count').textContent = data.words.count
      .replace('{n}', answered).replace('{total}', data.items.length);
    feedback.textContent = '';
    if (storageOK) {
      try { localStorage.setItem(key, JSON.stringify(state)); }
      catch (error) { unavailable(); }
    }
  }
  controls.forEach(control => control.addEventListener('input', update));
  document.getElementById('answer-copy').addEventListener('click', async () => {
    let copied = false;
    try {
      await navigator.clipboard.writeText(output.value);
      copied = true;
    } catch (error) {
      const active = document.activeElement;
      const temporary = document.createElement('textarea');
      temporary.value = output.value;
      temporary.setAttribute('readonly', '');
      temporary.style.position = 'fixed';
      temporary.style.opacity = '0';
      document.body.appendChild(temporary);
      try {
        temporary.select();
        copied = document.execCommand('copy');
      } catch (fallbackError) { copied = false; }
      finally {
        temporary.remove();
        if (active) active.focus({preventScroll: true});
      }
    }
    if (copied) feedback.textContent = data.words.copied;
    else {
      output.closest('details').open = true;
      output.focus(); output.select();
      feedback.textContent = data.words.copy_failed;
    }
  });
  document.getElementById('answer-save').addEventListener('click', () => {
    const url = URL.createObjectURL(new Blob([output.value], {type: 'text/plain;charset=utf-8'}));
    const link = document.createElement('a');
    link.href = url; link.download = data.filename;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    feedback.textContent = data.words.saved;
  });
  const navigation = Array.from(document.querySelectorAll('input[name="brief-decision"]'));
  const previous = document.getElementById('round-prev');
  const next = document.getElementById('round-next');
  const exportAnswers = document.getElementById('round-export');
  function position() {
    const index = navigation.findIndex(input => input.checked);
    document.getElementById('round-position').textContent = (index + 1) + '/' + navigation.length;
    connectPin();
    previous.disabled = index <= 0;
    const last = index === navigation.length - 1;
    next.hidden = last;
    exportAnswers.hidden = !last;
  }
  function move(offset) {
    const index = navigation.findIndex(input => input.checked) + offset;
    if (!navigation[index]) return;
    navigation[index].checked = true;
    position();
    document.querySelector('#' + navigation[index].getAttribute('aria-controls') + ' h3').focus();
  }
  if (previous && next && exportAnswers) {
    navigation.forEach(input => input.addEventListener('change', position));
    previous.addEventListener('click', () => move(-1));
    next.addEventListener('click', () => move(1));
    exportAnswers.addEventListener('click', () => {
      document.getElementById('answer-export').scrollIntoView({block: 'start'});
      document.getElementById('answer-count').focus({preventScroll: true});
    });
    position();
  }
  update();
})();
'''


def script(contract, lang):
    pl = Q.plan(contract)
    template = Q.form_text(contract, pl, lang)
    parsed = Q.parse_form(template)
    fields = [dict(item=n, name=name, line=f['line'])
              for n, item in parsed['items'].items() for name, f in item['fields'].items()]
    data = dict(key='uigwe:' + canonicalize.contract_hash(contract) + ':' + str(pl['round']),
                template=template, fields=fields, items=[c['n'] for c in pl['ask']],
                filename='answers-round-%d.txt' % pl['round'], words=WORDS[lang])
    if pl['ask']:
        data['words'] = dict(WORDS[lang], stored=(
            '고른 답은 이 브라우저에만 남습니다. 복사하거나 내려받아 전달하십시오.' if lang == 'ko' else
            'Selected answers stay only in this browser. Copy or download them to pass them on.'))
    payload = json.dumps(data, ensure_ascii=True, sort_keys=True).replace('<', '\\u003c')
    body = SCRIPT.replace('__DATA__', payload)
    if pl['ask']:
        body = body.replace("  function position() {", """  try {
    const savedPosition = localStorage.getItem(key + ':position');
    if (savedPosition && /^\\d+$/.test(savedPosition) && navigation[Number(savedPosition)])
      navigation[Number(savedPosition)].checked = true;
  } catch (error) { unavailable(); }
  function position() {""")
        body = body.replace("    connectPin();\n    previous.disabled", """    connectPin();
    if (storageOK) {
      try { localStorage.setItem(key + ':position', String(index)); }
      catch (error) { unavailable(); }
    }
    previous.disabled""")
        body = body.replace("document.querySelector('#' + navigation[index].getAttribute('aria-controls') + ' h3').focus();",
                            "document.querySelector('#' + navigation[index].getAttribute('aria-controls') + ' h2').focus();")
    digest = base64.b64encode(hashlib.sha256(body.encode('utf-8')).digest()).decode('ascii')
    return body, digest


CSS = '''
:root{--control-edge:#91899f}
@media (prefers-color-scheme:light){:root{--control-edge:#80768f}}
.js-only,[data-answer]{display:none}
.answers-enabled .js-only{display:block}
.answers-enabled [data-answer]{display:initial}
.option-outcome dl{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px}
.option-outcome dd{margin:4px 0;overflow-wrap:anywhere}
.answer-choice{display:block;padding:8px 0;min-height:44px;cursor:pointer}
.answer-choice input{margin-inline-end:8px;accent-color:var(--accent)}
.exec-decision .answer-choice{font-size:16px;font-weight:650;color:var(--fg);padding-top:12px;padding-bottom:4px}
.exec-decision .answer-choice + p.m{margin-top:0}
.exec-decision .opts > li{font-size:14px}
.exec-decision .q .m{font-size:13px}
.exec-decision .opts > li:has(> .answer-choice){border:1px solid var(--control-edge);border-radius:5px;padding:8px 10px}
.exec-decision .opts > li:has(> .answer-choice input:checked){border-color:var(--accent);
 border-width:3px;padding:6px 8px;background:var(--selected)}
.answer-text{display:none;margin-block:12px}
.answers-enabled .answer-text{display:block}
.answer-text textarea,#answer-output{display:block;width:100%;box-sizing:border-box;
 background:var(--bg);color:var(--fg);border:1px solid var(--control-edge);padding:8px;font:inherit}
.exec-decision .answer-text textarea{font-size:16px}
.answer-export{border-block:1px solid var(--line);padding:12px 0;margin-block:16px}
.round-nav{margin-block:12px}
.answers-enabled .round-nav{display:flex;flex-wrap:wrap;align-items:center;gap:8px}
.round-nav button:disabled{color:var(--muted);border-style:dashed;cursor:default}
.decision-options{flex-basis:100%;min-width:0}
.exec-decision h3,.answer-choice{white-space:normal;overflow:visible;text-overflow:clip;overflow-wrap:anywhere}
.question-tabs b{white-space:nowrap;flex-shrink:0}
.answer-actions{display:flex;flex-wrap:wrap;gap:12px}
.answer-actions button,.round-nav button{min-height:44px;padding:8px 16px;background:var(--band);
 color:var(--fg);border:1px solid var(--control-edge);font:inherit;cursor:pointer}
.answer-actions button:hover,.round-nav button:enabled:hover{background:var(--selected)}
.answer-actions button:focus-visible,.round-nav button:focus-visible,[data-answer]:focus-visible{
 outline:2px solid var(--focus);outline-offset:3px}
'''
