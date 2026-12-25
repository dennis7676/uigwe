"""Record answers, validate a revision, and atomically replace the contract last.

Python 3.9 standard library only. No network or LLM calls. Saved answer sources
remain immutable even when validation refuses the candidate revision.
"""
import argparse
import json
import os
from pathlib import Path
import sys
import tempfile

import answer_application
import check_contract
import question_round as Q
import record_answers
import render_contract


def apply(contract_path, filled_path):
    contract_path = Path(contract_path).resolve()
    base = contract_path.parent
    original = contract_path.read_bytes()
    contract = json.loads(original)
    if any(r.get('mode') == 'interview' and 'version' not in r for r in contract.get('rounds', [])):
        raise ValueError('Finish the active interview before applying a form round.')
    raw = Path(filled_path).read_bytes()
    parsed = record_answers.record(contract, raw.decode('utf-8'), 'answers-round-%d.md' % Q.current_round(contract))
    if not any(entry['answered'] for entry in parsed['answers']):
        raise ValueError('No answered items; choose an option or enter an answer before applying.')
    outcome_errors = [v for v in check_contract.check(contract, str(base))['violations']
                      if v['code'] == 'OPTION_OUTCOMES_INVALID']
    if outcome_errors:
        raise ValueError('; '.join(v['code'] + ': ' + v['message'] for v in outcome_errors))
    raw_path = base / ('answers-round-%d.original.txt' % Q.current_round(contract))
    if raw_path.exists() and raw_path.read_bytes() != raw:
        raise ValueError('The original answer bytes already exist with other content: ' + str(raw_path))
    raw_path.write_bytes(raw)
    md, record_path = record_answers.save(str(contract_path), str(filled_path))
    record = json.loads(Path(record_path).read_text(encoding='utf-8'))
    candidate, pending, review = answer_application.build(contract, record)
    result = check_contract.check(candidate, str(base))
    if result['exit_code']:
        raise ValueError(check_contract.format_text(result, str(contract_path)))
    page = render_contract.render(candidate, str(base), result=result)
    form = Q.form_text(candidate, Q.plan(candidate))
    backup = base / ('contract-before-round-%d.json' % record['round'])
    if backup.exists() and backup.read_bytes() != original:
        raise ValueError('The previous contract backup already contains other bytes: ' + str(backup))
    outputs = {
        backup.name: original,
        contract_path.with_suffix('.html').name: page.encode('utf-8'),
        'answer-form-round-%d.txt' % Q.current_round(candidate): form.encode('utf-8'),
        contract_path.name: (json.dumps(candidate, ensure_ascii=False, indent=2) + '\n').encode('utf-8'),
    }
    with tempfile.TemporaryDirectory(prefix='.apply-answers-', dir=str(base)) as temporary:
        stage = Path(temporary)
        for name, content in outputs.items():
            (stage / name).write_bytes(content)
        if contract_path.read_bytes() != original:
            raise ValueError('Contract changed during application; retry with a fresh answer form.')
        for name in outputs:
            os.replace(str(stage / name), str(base / name))
    return candidate, pending, review


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('contract')
    parser.add_argument('answers')
    args = parser.parse_args(argv)
    try:
        candidate, pending, review = apply(args.contract, args.answers)
    except (OSError, ValueError) as exc:
        print('uigwe apply answers: %s' % exc, file=sys.stderr)
        return 1
    print('계약 버전 %d를 저장했습니다.' % candidate['version']['number'])
    print('에이전트가 처리할 답: ' + (', '.join(pending) or '없음'))
    print('에이전트가 다시 쓸 곳: ' + ('; '.join(review) or '없음'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
