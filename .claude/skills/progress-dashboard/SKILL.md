---
name: progress-dashboard
description: Make and refresh a project's live progress dashboard, the private claude.ai page where the client sees, in plain words, what he needs to do, how the stage now is going and the big picture, with progress bars counted from the task board. Use when a project's board has a plan of several stages, when the PM reaches a milestone or changes the board, and when the client asks how the work stands.
---

# Progress dashboard

The client follows a project on one live page instead of asking for status. Firm rule 8 says when it is refreshed; this skill says how. The page is in plain words: what people can do, never how it is built. The board is the master: every bar is counted from it, and the page says nothing the board, board log and the project's `CLAUDE.md` do not.

The client asked for it in these words (2026-12-07): "ELI5-level explanations… human-centric… the what and why in simple terms… Give me the tasks I need to do first, near term picture next, big picture last. Please also include progress bars for pieces, along with what's done and what's next. … translate everything in terms of functionality rather than implementation details. Make every word count."

## When a project has one

- **Warranted:** once the board holds a plan of several stages (sections named Phase, Stage, Milestone or Step), or work that runs over a day with more than one role.
- **Not warranted:** a single role run, a fix, a one-off question. Chat covers those.
- **One per project**, never one per task. Its middle part follows the stage being executed now, so a new stage needs no new page.

## What it shows, in this order

1. **Top:** the project's name, when the facts were last updated (and which board-log line they reach), and two pills: how many things need the client, and the stage now.
2. **What I need from you** (firm rule 9): every step the client can take now, each a block that opens on a tap, numbered. Closed, it shows a short title, one line of summary and any due date. Open, it shows why (what it unblocks), a button to the cards when it is cards, and every step in order: every line to paste with a Copy button, what he should see, and what to send back. Then two short lists without steps: **Also open** (open with him, steps not on this page) and **Later** (not ready yet; steps come when they are).
3. **Now: <the stage>:** one line on where it stands, then the stage in a handful of parts (about 4 to 9). Each part has its name, a state chip, a progress bar with "n of m done", one **Done:** line and one **Next:** line.
4. **The big picture:** a one-line headline, what it is and why, who it is for (one line each, the client last), and the route: every stage of the plan in order, each with a state, a bar, and Done and Next lines.
5. **Lately:** the last week or so of changes, newest first (about 6 to 8 lines, a date, a title and a few words).
6. **Links:** the decision cards (with "Waiting on you" or "Answered"), any other live page, and **Every task** (the detailed task view, below) when the project has one.

## The words

- **What people can do, not how it is built.** Each Done and Next line says what users, the client or the team can now do or will be able to do. No implementation words: no names of tools, services, code, databases, cloud parts or processes (pull request, branch, build, migration, deploy script, bucket, rate limit and the like). Paste lines in the client's steps are the one place code appears, and they stay whole.
- **Every word counts.** Cut every word that is not needed. A few words of why only where it is not obvious. Never shorten a step or a paste line.
- **Plain names only.** No task IDs on the page (they stay in the record's `tasks` lists, which the page never shows). No email addresses, people's names, secrets or other people's details.
- **Never more than the board says.** No invented dates or estimates (rule 2); a state or count the board does not support is not shown.

## Who keeps it

- **The Documentation Steward** owns its words and the mapping of board tasks to parts and stages: writes the record when the dashboard is made, rewrites the parts when a new stage starts, and checks the words against the rules above whenever they change much.
- **The PM** refreshes it at each milestone and whenever the board changes (rule 8): updates the facts in the record, places each new board row in its part or stage (or asks the Documentation Steward when it is not obvious), runs `count.py`, commits, and republishes the same file path so the link stays. New client steps go onto it in the same refresh in which they become ready (rule 9).

## The files

Next to this file:

- `plain.html`: the page. It holds no facts: it loads `plain-picture.json` by relative URL and draws everything from it. Its colours are neutral tokens; when the project has a style kit (`specs/style.md`), the Designer's tokens and font replace them, in light and dark.
- `plain-picture.example.json`: a made-up record to copy from.
- `count.py`: recounts every bar from the board into the record.

In a project they live in `docs/dashboard/`: `docs/dashboard/plain/index.html` (the page) and `docs/dashboard/plain-picture.json` (the record).

### The record (`plain-picture.json`)

| Field | What it holds |
|---|---|
| `title` | Shown as the page heading: "<Project> progress" |
| `updated`, `updatedNote` | The date of the facts, and which board-log line they reach |
| `links.everyTask` | The detailed task view's link, when there is one; shown as "Every task" |
| `links.more[]` | Other live pages: `name`, `link`, `state` (for example "Live") |
| `needFromYou.now[]` | Each step ready now: `id` (a plain slug), `title`, `summary` (one line), `why` (what it unblocks), optional `due`, optional `link` and `linkText` (the cards), and `steps[]`, each `text` with an optional `code` (one line to paste) |
| `needFromYou.alsoOpen[]`, `needFromYou.later[]` | `title`, `why`, optional `link` and `linkText`; never steps |
| `medium` | The stage now: `stage` (its name), `summary` (one line), optional `alongside` (work running beside it, one line), `parts[]` |
| `medium.parts[]` | `name`, `state`, `done`, `next`, `tasks` (board IDs, never shown), `count` (written by `count.py`) |
| `bigPicture` | `headline`, `what`, `why`, `routeNote` (one line above the route), `who[]` (`name`, `what`), `stages[]` |
| `bigPicture.stages[]` | `name`, `state`, `done`, `next`, `tasks`, `count`; the stage now also has `"includesParts": true`, so its bar counts its parts' tasks too |
| `changes[]` | `date` (short, such as "5 Dec"), `title`, `text`; newest first |
| `cards[]` | Each decision card set: `name`, `state` ("Waiting on you" or "Answered"), `link` |
| `notCounted` | `why` and `tasks`: board rows that serve no part or stage (for example rows closed with an old plan, or the dashboard's own task) |

`state` is one of `done`, `now`, `next`, `later`, `you` (waiting on the client), `waiting` (waiting on something else) or `tidy` (finished, leftovers open). `done` and `next` may each be left out when there is nothing to say; a piece with no tasks shows "Not started" instead of a bar.

### The counts (`count.py`)

```bash
python3 .claude/skills/progress-dashboard/count.py --board boards/board.md --record docs/dashboard/plain-picture.json
```

- A task is done when its board status starts with Done, Dropped or Closed. Each piece's `count` becomes `{"done": n, "total": m}`.
- Every board task must sit in exactly one part, one stage or `notCounted`. When a board row is in none, or in two, or the record names an ID the board lacks, the script lists each problem, exits with 1 and writes nothing. Fix the record and run it again.
- It reads the board template's tables: the "ID" column (or the last column) and the "Status" column (or, in a table without one, the column after the ID); an ID cell may hold a range ("DP-012 to DP-015"). `--prefix DP` reads only that project's IDs.
- It writes the record with two-space indents; if the project formats JSON with its own tool, run that on the record afterwards.

## Make one (once per project)

1. The Documentation Steward copies `plain.html` to `docs/dashboard/plain/index.html` and `plain-picture.example.json` to `docs/dashboard/plain-picture.json`, sets the page's `<title>` to "<Project> progress", applies the style kit's tokens if there is one, and writes the record from the board, board log and `CLAUDE.md`: the client's steps, the stage now in parts, the big picture, recent changes, the cards. Every board row goes in one part or stage, or `notCounted`.
2. Run `count.py`; fix anything it names.
3. Commit, then publish the page with its record beside it: `Artifact` publish with `file_path: docs/dashboard/plain/index.html`, `files: {"plain-picture.json": "docs/dashboard/plain-picture.json"}`, icon `chart`.
4. Record the link in the project's `CLAUDE.md` §4 ("Progress dashboard") and in the resource index.
5. Tell the client in chat with the link, in two lines.

## Refresh (at each milestone and whenever the board changes)

1. Read the board, the board log's newest lines and `CLAUDE.md`'s open items. Change only what moved: the client's steps (remove one the moment it is done), the parts' and stages' states and Done and Next lines, `changes`, `cards`, `updated` and `updatedNote`. When a new stage starts, the Documentation Steward replaces `medium` with that stage's parts and moves the `"includesParts"` flag.
2. Place each new board row in its part or stage (or `notCounted`).
3. Run `count.py`.
4. Check the words against "The words" above.
5. Commit, and publish again with the same `file_path` and `files`; the link stays.
6. Note it in the same board-log line as the milestone ("dashboard refreshed").

## Every task (optional)

The older detailed view, one row per board task, can stay beside the plain page as "Every task" (`links.everyTask`). It is made entirely by script from the board, so it needs no words kept: `board_to_data.py` makes its four data files, and `page.html` draws them.

States there come from each row's status words and owner (`board_to_data.py`, `state_of`): Done, Dropped or Closed are done; In progress or In review are in progress; a row owned by the client, "Ready for the client", or Blocked or Waiting with the client named, waits on the client; "at the very end" or "Not scheduled" is later; other Blocked or Waiting rows are blocked; Ready, Open or Owed are up next. Its "Latest" shows the board log's dated lines, which must start with the date in bold (`- **2026-12-04 11:39 UTC:** …`).

- **As a plain page** (always possible): commit `standalone_head.html` (the tokens `page.html` uses, and a small stand-in for the Dashboard type's runtime that loads `about.json`, `sections.json`, `tasks.json` and `updates.json` by relative URL), with its `<title>` changed to "<Project> tasks", followed by `page.html` with its `<h1>` changed the same way, as `docs/dashboard/index.html`. Make the data with `board_to_data.py` (below) and publish that page with the four JSON files as `files`. To refresh, remake the files and publish the same file path again.
- **With the Dashboard ("Data") type**, where the account offers it (`Artifact` `quickstart`, `intent: "other"`): publish with its `type_url`, `title: "<Project> tasks"`, `auto_open: "after_first_write"`; upload the four files (`asset: true`, one JSON file per call); one `ArtifactData` `batch` that sets `dash/meta` (`{title}`), the four `datasets/<name>` documents (`{title, description, source: {kind: "file", url: "/_blob/<id>", name, format: "json"}, updated: {at, by}, schedule, staleAfterHours: 24}`) and `files/index.html` (`{text}` holding `page.html`); then read `data/users/me/check` until it reaches `passed`. To refresh, upload the new files, `update` each dataset's `source.url` and `updated.at` (pinned with `if_version`), and delete the old uploads. Before changing its page, read `files/index.html` first: the client may have edited words with the page's pencil.

```bash
python3 .claude/skills/progress-dashboard/board_to_data.py --board boards/<board>.md --log boards/<board-log>.md --focus "<start of the section being executed, e.g. Phase 1>" --out <scratchpad>/dash
```

## Rules

- **Nothing private on it.** The page is private until the client shares it, and everyone he shares it with can read its files, the record included. The board and record keep out email addresses, people's names and secrets.
- **No estimates invented.** It shows counts and the board's own facts. Any time on it comes from the board or log (rule 2).
- **Chat still carries** results, anything that needs the client (with its complete steps, rule 9, sent once when ready; the dashboard keeps them, and later chat messages do not repeat them) and long-run start and stop lines; routine progress goes to the dashboard only (rule 8).
