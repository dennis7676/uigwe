from math import ceil
from unicodedata import east_asian_width

from question_map import QuestionMap


def text_width(text: str, size: int = 13) -> float:
    return sum(size if east_asian_width(c) in ('W', 'F') else size * .6 for c in text)


def lines(text: str, width: float, size: int = 13) -> int:
    return max(1, ceil(text_width(text, size) / (width * .9)))


NAME_MIN, NAME_MAX, BAR, GAPS, ASIDE = 128, 200, 56, 16, 503


def label_width(model: QuestionMap, row: tuple) -> float:
    _, name, steps = row
    current = model.is_current(steps)
    tag = text_width(model.words['current_tag']) + 8 if current else 0
    return text_width(name) * (1.08 if current else 1) + tag


def stacked(model: QuestionMap, row: tuple) -> bool:
    return len(row[2]) > 6 or label_width(model, row) > NAME_MAX


def name_column(model: QuestionMap) -> int:
    widths = [label_width(model, row) for row in model.rows if not stacked(model, row)]
    return min(NAME_MAX, max(NAME_MIN, 8 * ceil(max(widths, default=NAME_MIN) / 8)))


def row_height(model: QuestionMap, row: tuple) -> int:
    _, name, steps = row
    if stacked(model, row):
        name_width = ASIDE - (text_width(model.words['current_tag']) + 8 if model.is_current(steps) else 0)
        return 18 * lines(name, name_width) + 4 + max(20 * ceil(len(steps) / 10) - 4,
                                                    18 * lines(model.summary(steps), 297))
    summary_width = ASIDE - name_column(model) - BAR - GAPS
    return max(18, 20 * ceil(len(steps) / 3) - 4, 18 * lines(model.summary(steps), summary_width))


def folded_boxes(model: QuestionMap) -> list:
    waiting = [s for s in model.boxes if model.box_kind(s) == 'waiting']
    return waiting if len(waiting) > 1 else []


def box_group_height(model: QuestionMap, steps: list) -> int:
    later = folded_boxes(model)
    selected = [s for s in steps if s in model.boxes and s not in later]
    if not selected:
        return 0
    width = ASIDE - 20 if len(selected) == 1 else (ASIDE - 40) / 2 - 20
    noted = lambda s: model.still_waiting(s) or model.box_kind(s) == 'waiting'
    return 24 + max(30 + 24 * lines(s['label'], width, 20) +
                    (20 + 18 * lines(model.waiting_reason(s, model.box_kind(s) == 'waiting'), width) if noted(s) else 0)
                    for s in selected)


def estimated_height(model: QuestionMap, rows: list) -> int:
    height = sum(row_height(model, row) + 4 for row in rows)
    current = [s for _, _, steps in rows if model.is_current(steps) for s in steps]
    height += 46 if len(current) > 6 else sum(18 * lines(s['label'] + model.state_label(s), 503) for s in current)
    legend_rows, legend_width = 1, 0
    for state in ('ready', 'this', 'other'):
        width = text_width(model.words[state]) + 20
        if legend_width and legend_width + 12 + width > 503:
            legend_rows += 1
            legend_width = 0
        legend_width += width + (12 if legend_width else 0)
    height += 28 + (20 * lines(model.conditions(), 503) + 8 if model.conditions() else 0) + 24 * legend_rows + 4 + 54
    if model.remainder():
        height += 8 + 20 * lines(model.remainder(), 503)
    height += 80 if len(model.boxes) > 6 else (sum(box_group_height(model, steps) for _, _, steps in model.rows)
                                               + (52 if folded_boxes(model) else 0))
    return height


def folded_rows(model: QuestionMap) -> list:
    if len(model.rows) <= 6 and len(model.steps) <= 12:
        return []
    return ([row for row in model.rows if not model.is_current(row[2])]
            if estimated_height(model, model.rows) > 680 else [])
