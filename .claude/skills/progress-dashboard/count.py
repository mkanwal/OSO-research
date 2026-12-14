#!/usr/bin/env python3
"""Recount the plain dashboard's progress bars from the task board.

Each stage of the big picture (bigPicture.stages[]) and each part of the stage
now (medium.parts[]) lists the board task IDs behind it in "tasks". A stage with
"includesParts": true also counts every part's tasks. A task is done when its
status starts with Done, Dropped or Closed. The result goes into each piece's
"count": {"done": n, "total": m}; a piece with no tasks gets {"done": 0,
"total": 0}, which the page shows as "Not started".

Every task on the board must be in exactly one piece or in "notCounted". The
script lists any task that is in none or in two, and any ID in the record that
the board lacks, and then exits with 1 without writing.

The board is read the way the firm's board template writes it: Markdown tables
whose header names an "ID" column (the last column when none is named "ID")
and a "Status" column (when none is named "Status", the column after the ID,
as in a closed-rows table | Task | ID | How it closed |). An ID cell holds one
ID (DP-012) or a range (DP-012 to DP-015). Rows whose ID cell holds no ID are skipped.

Usage (from the project's root):
  python3 .claude/skills/progress-dashboard/count.py \\
      --board boards/board.md --record docs/dashboard/plain-picture.json
Add --prefix DP to read only that project's IDs (the default reads any
LETTERS-123 ID). The record is written back with two-space indents; if the
project formats JSON with its own tool, run it on the record afterwards.
"""

import argparse
import json
import re
import sys
from pathlib import Path

DONE = ('done', 'dropped', 'closed')


def id_pattern(prefix):
    p = re.escape(prefix) if prefix else r'[A-Z][A-Z0-9]*'
    return re.compile(r'^(%s)-(\d+)(?:\s+to\s+(%s)-(\d+))?$' % (p, p))


def cells_of(line):
    return [c.strip() for c in line.strip().strip('|').split('|')]


def board_tasks(text, pattern):
    """Map each task ID on the board to its status cell."""
    tasks = {}
    status_col = id_col = None
    prev = None
    for line in text.splitlines():
        if not line.lstrip().startswith('|'):
            status_col = id_col = prev = None
            continue
        cells = cells_of(line)
        if any(cells) and all(re.fullmatch(r':?-{2,}:?', c) for c in cells if c) and prev is not None:
            # The row above was the header.
            names = [c.lower().strip('*_ ') for c in prev]
            id_col = names.index('id') if 'id' in names else len(names) - 1
            if 'status' in names:
                status_col = names.index('status')
            elif id_col + 1 < len(names):
                status_col = id_col + 1  # e.g. | Task | ID | How it closed |
            else:
                status_col = None
            prev = None
            continue
        prev = cells
        if status_col is None or id_col is None or id_col >= len(cells) or status_col >= len(cells):
            continue
        m = pattern.match(cells[id_col].strip('`* '))
        if not m:
            continue
        prefix, first_s, _, last_s = m.groups()
        width = len(first_s)
        first = int(first_s)
        last = int(last_s) if last_s else first
        for n in range(first, last + 1):
            tasks[f'{prefix}-{n:0{width}d}'] = cells[status_col]
    return tasks


def is_done(status):
    return status.strip('*_ ').lower().startswith(DONE)


def main(argv=None):
    ap = argparse.ArgumentParser(description='Recount the plain dashboard from the task board.')
    ap.add_argument('--board', required=True, help='the task board (Markdown)')
    ap.add_argument('--record', required=True, help="the dashboard's record (JSON), rewritten in place")
    ap.add_argument('--prefix', help="the project's task-ID prefix, e.g. DP")
    args = ap.parse_args(argv)

    board = Path(args.board)
    record_path = Path(args.record)
    tasks = board_tasks(board.read_text(encoding='utf-8'), id_pattern(args.prefix))
    if not tasks:
        print(f'Not written: no task IDs found on {board}.', file=sys.stderr)
        return 1
    record = json.loads(record_path.read_text(encoding='utf-8'))
    stages = record['bigPicture']['stages']
    parts = record['medium']['parts']

    seen = {}
    problems = []

    def claim(ids, where):
        for i in ids:
            if i in seen:
                problems.append(f'{i} is in both "{seen[i]}" and "{where}"')
            seen[i] = where
            if i not in tasks:
                problems.append(f'{i} ("{where}") is not on the board')

    def count(ids):
        done = sum(1 for i in ids if i in tasks and is_done(tasks[i]))
        return {'done': done, 'total': len(ids)}

    for p in parts:
        claim(p.get('tasks', []), p['name'])
        p['count'] = count(p.get('tasks', []))
    part_ids = [i for p in parts for i in p.get('tasks', [])]
    for s in stages:
        claim(s.get('tasks', []), s['name'])
        ids = list(s.get('tasks', []))
        if s.get('includesParts'):
            ids += part_ids
        s['count'] = count(ids)
    claim(record.get('notCounted', {}).get('tasks', []), 'notCounted')

    for i in sorted(set(tasks) - set(seen)):
        problems.append(f'{i} is on the board but in no piece (add it to one, or to notCounted)')

    if problems:
        print('Not written:', file=sys.stderr)
        for p in problems:
            print('  ' + p, file=sys.stderr)
        return 1

    record_path.write_text(json.dumps(record, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    for s in stages:
        c = s['count']
        print(f"stage  {c['done']:>3} of {c['total']:<3} {s['name']}")
    for p in parts:
        c = p['count']
        print(f"part   {c['done']:>3} of {c['total']:<3} {p['name']}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
