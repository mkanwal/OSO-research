#!/usr/bin/env python3
"""Turn a firm project's board and board log into the progress dashboard's data files.

    python3 board_to_data.py --board boards/<x>-board.md --log boards/<x>-board-log.md \
        --focus "Phase 1" --out <dir> [--project "Name"]

Reads only the two records; writes four JSON files (each one array of rows) into <dir>:
  about.json     one row: project, goal, focus section, when the data was made
  sections.json  one row per board section with a task table: counts by state
  tasks.json     one row per task: section, name, owner, state, status text, id
  updates.json   the board log's last 12 dated lines, newest first
The board stays the master: the dashboard never holds anything the board does not.
"""
import argparse, datetime, json, os, re, sys

STATES = ["active", "client", "blocked", "ready", "later", "done"]

def clean(s):
    s = re.sub(r"`([^`]*)`", r"\1", s)
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    return s.replace("**", "").strip()

def name_of(cell):
    m = re.search(r"\*\*(.+?)\*\*", cell)
    n = clean(m.group(1) if m else cell)
    n = n.rstrip(".")
    return n if len(n) <= 110 else n[:107].rstrip() + "…"

def short(s, n=160):
    s = clean(s)
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"

def state_of(status, owner):
    """done / active / client (waiting on the client now) / blocked / ready / later."""
    s = clean(status).lower()
    o = clean(owner).lower()
    if re.match(r"(done|dropped|closed)\b", s):
        return "done"
    if re.match(r"in (progress|review)\b", s):
        return "active"
    if re.search(r"at the very end|not scheduled|asked for later", s):
        return "later"
    if s.startswith("ready for the client") or o.startswith("the client"):
        return "client"
    if re.match(r"(blocked|waiting)\b", s):
        return "client" if "the client" in s else "blocked"
    if re.match(r"(ready|open|owed)\b", s):
        return "ready"
    return "later"

def cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]

def parse_board(text):
    goal, sections, tasks = "", [], []
    m = re.search(r"\*\*Current goal:\*\*\s*(.+)", text)
    if m:
        goal = short(m.group(1), 400)
    heading, parent, header = None, None, None
    for line in text.splitlines():
        h = re.match(r"^(#{2,3})\s+(.+)", line)
        if h:
            title = clean(h.group(2))
            if h.group(1) == "##":
                parent = title
                heading = title
            else:
                heading = f"{parent}: {title}" if parent else title
            header = None
            continue
        if not line.startswith("|"):
            header = None if not line.strip() else header
            continue
        row = cells(line)
        if header is None:
            header = [c.lower() for c in row]
            continue
        if all(re.fullmatch(r":?-+:?", c) for c in row if c):
            continue
        if "task" not in header or heading is None:
            continue
        get = lambda k: row[header.index(k)] if k in header and header.index(k) < len(row) else ""
        status = get("status") or get("how it closed")
        owner = get("owner")
        tid = clean(get("id"))
        if not status and not tid:
            continue
        if heading not in [s["section"] for s in sections]:
            sections.append({"section": heading, "order": len(sections) + 1})
        tasks.append({
            "section": heading, "order": len(tasks) + 1, "task": name_of(get("task")),
            "owner": short(owner, 80), "state": state_of(status, owner),
            "status": short(status), "id": tid or f"row-{len(tasks)+1}",
        })
    for s in sections:
        rows = [t for t in tasks if t["section"] == s["section"]]
        s["total"] = len(rows)
        for st in STATES:
            s[st] = sum(1 for t in rows if t["state"] == st)
        s["plan"] = bool(re.match(r"(phase|stage|milestone|step)\b", s["section"], re.I))
        s["open"] = s["total"] - s["done"]
        s["pct_done"] = round(100 * s["done"] / s["total"]) if s["total"] else 0
    return goal, sections, tasks

def parse_log(text, keep=12):
    out = []
    for i, line in enumerate(text.splitlines()):
        m = re.match(r"^- \*\*(\d{4}-\d{2}-\d{2})([^*]*)\*\*\s*(.+)", line)
        if m:
            when = (m.group(1) + " " + m.group(2).strip(" ,:")).strip()
            t = re.search(r"(\d{1,2}):(\d{2})", m.group(2))
            key = (m.group(1), f"{int(t.group(1)):02d}:{t.group(2)}" if t else "", i)
            out.append((key, {"when": when, "text": short(m.group(3), 260)}))
    out = [r for _, r in sorted(out, key=lambda x: x[0], reverse=True)[:keep]]
    for i, r in enumerate(out):
        r["order"] = i + 1
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", required=True)
    ap.add_argument("--log", required=True)
    ap.add_argument("--focus", required=True, help="start of the board section being executed now")
    ap.add_argument("--out", required=True)
    ap.add_argument("--project", default="")
    a = ap.parse_args()
    board = open(a.board, encoding="utf-8").read()
    goal, sections, tasks = parse_board(board)
    focus = next((s["section"] for s in sections if s["section"].lower().startswith(a.focus.lower())), None)
    if not focus:
        sys.exit(f"no board section starts with {a.focus!r}; sections: " + "; ".join(s["section"] for s in sections))
    for s in sections:
        s["focus"] = s["section"] == focus
    project = a.project or re.sub(r":.*", "", board.splitlines()[0].lstrip("# ")).strip()
    made = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    about = [{"project": project, "goal": goal, "focus": focus, "made": made,
              "client_waiting": sum(1 for t in tasks if t["state"] == "client")}]
    os.makedirs(a.out, exist_ok=True)
    for name, rows in [("about", about), ("sections", sections), ("tasks", tasks),
                       ("updates", parse_log(open(a.log, encoding="utf-8").read()))]:
        with open(os.path.join(a.out, name + ".json"), "w", encoding="utf-8") as f:
            f.write("[\n" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n]\n")
    print(f"{len(sections)} sections, {len(tasks)} tasks, focus {focus!r}, made {made} -> {a.out}")

if __name__ == "__main__":
    main()
