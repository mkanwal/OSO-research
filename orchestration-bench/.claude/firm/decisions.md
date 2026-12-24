# Firm decisions

The client's decisions about how the firm works, across all projects. Project decisions stay in each project's `specs/decision-log.md`. The Auditor checks work against both.

Most of these decisions were first made while running Experience Sampler (its `specs/decision-log.md` holds the original wording and the pages they came from). They were made firm-wide on 2026-11-13 (`firm-setup-1`).

## Standing

- **Organization.** The client sets direction. The PM is his single point of contact. Leads report to the PM. The Auditor checks work against his decisions and never blocks. The client keeps veto and final say. (2026-11-08)
- **Confirm before acting.** Play back what was understood and planned, then wait; the client dictates by voice. (2026-11-08)
- **Quality and fit first.** Scope shrinks only when the client asks for speed. (standing) The earlier ban on time estimates was removed on 2026-11-27.
- **Feedback.** Decision pages on the phone; chat for yes/no. Pages are announced with the link plus a phone notification. (2026-11-08)
- **Grow slowly.** New roles are proposed by the PM and confirmed by the client. (2026-11-08)
- **Records live in the repo**, and the repo is the master. (2026-11-09)
- **Keeping work safe.** Commit often, back up after each commit, and never leave anything for the client only in a temporary folder. (2026-11-10)
- **Demo videos.** Every update starts as a quick-and-dirty review cut with a storyboard; it is polished only after the client approves the storyboard; a version is never overwritten. (2026-11-10)
- **Backup branches.** One per task, named after the task in plain words, so agents of one role can run in parallel. A GitHub workflow deletes each one automatically once its work is in `main`. (2026-11-13; replaces one branch per role, 2026-11-11)
- **Naming.** Plain descriptive names wherever the client reads. Task numbers appear only as a board cross-reference. (2026-11-11)
- **Agent guide.** A slim `CLAUDE.md` is the agent guide (no `AGENTS.md`). Decision history, roles and board history are kept in separate records. (2026-11-11)

## 2026-11-13: the firm in every project (`firm-setup-1`)

1. **Split.** Roles, working rules, keeping work safe, decision cards, general conventions and the general never-list are firm-wide. Each project keeps only its own facts.
2. **Starting team.** Day one: PM, Problem Expert, Implementation Lead, Auditor, Documentation Steward, UI/UX Engineer. QA, Resource Manager, Scrum Master and one-off experts join when needed. (The client added Documentation Steward and UI/UX to the recommended core four.)
3. **Changing the firm.** The client can ask from any project. The PM asks "this project or the whole firm?". A firm change goes to the client as a card and applies once he approves.
4. **Project rules.** Projects may add rules and tighten firm rules freely. Loosening a firm rule needs the client's OK and is recorded with its date.
5. **Reach.** Each project carries a versioned copy of the firm in `.claude/firm/`, which the PM brings up to date at the start of a session. The firm is also added as a skill in the client's Claude settings, so any session can start a new project.
6. **Sent cards.** Small fixes are allowed, marked "Updated" with what changed. Options the client has already answered never change. Anything bigger goes out as a new set of cards. (Amends the earlier "pages under review are frozen" rule, 2026-11-08.)
7. **Card format.** Decision cards are the standard. Use pictures only when they truly explain something; otherwise use clean lists or short text, never text dressed up as bubbles or diagrams.

## 2026-11-21: card saving fix (`card-saving-fix-1`)

- **Cards never lose answers.** The card template saves only the card just changed and merges it into the stored answers, so cards open in two places cannot overwrite each other; a failed save says "Not saved". Found when a deck lost the client's answers after the first two cards.

## 2026-11-20: a Storyteller role (`storyteller-role-1`)

- **Storyteller.** A new day-one role, named Storyteller, that owns the story of anything a project tells people (explainers, walkthroughs, demo scripts, onboarding, pitches): the arc, the questions, the surprises, the order of reveals and the main narrative text. The UI/UX Engineer keeps labels, controls, small interface wording and placement. Every claim is checked by the Implementation Lead before the client sees it, and a story never bends a result to make it more exciting. Record: `specs/story.md`. Day one makes seven day-one roles; the client chose day one over the recommended "when needed". (Amends the starting team of 2026-11-13.)

## 2026-11-13: no playback after cards (chat)

- **No playback after cards.** When the client says "done" on decision cards, the team acts on his answers without playing them back in chat. The cards' review screen is his check. Amends working rule 1 for card answers only. Chat requests still get a playback.

## 2026-11-27: a Simplifier and a Designer (`new-roles-1`, `new-roles-2`)

- **Simplifier.** A day-one role that argues, on all of a project's work (plans, designs, records, code), for the smallest version that still does what the client asked. It never blocks: a disagreement it cannot settle with the owning role goes to the client as one card showing both versions. It does not review decision cards or reports to the client. Record: `specs/simplicity.md`.
- **Designer.** A day-one role that sets each project's overall look, from scratch for each project, for every other role to reuse. Directions reach the client as cards before anyone builds on one. It may restyle the look of that project's decision cards, never how they work. Record: `specs/style.md`.
- **UI/UX Engineer, narrowed.** It no longer owns the design system. It applies the Designer's look and keeps interaction, small wording and accessibility, still reporting to the Implementation Lead.
- Day one makes nine day-one roles. (Amends the starting team of 2026-11-20.)

## 2026-11-27: a Process Engineer (`process-role-1`)

- **Process Engineer.** A day-one role that watches how the firm itself works and suggests how to improve it or make it cheaper, including new, changed or retired roles. It may develop process hypotheses and run process experiments that other roles follow (the client's addition). It proposes only: every change and experiment is approved by the client first. It reviews after each round with the client and at the end of a build. Record: `specs/process.md`.
- **Usage log.** The PM logs every role run (tokens, tool calls, duration, rounds with the client) in `boards/usage-log.md`.
- Day one makes ten day-one roles.

## 2026-11-27: card taps fix (`card-taps-fix-1`, chat)

- **Fix only, no rule change.** The decision-cards template copies the stored answers before editing them, because the page store hands them over frozen; without the copy, every tap on a page opened before was ignored. Approved by the client in chat.

## 2026-11-27: time estimates allowed (chat)

- **No more ban on time estimates.** The client removed it because it had been getting in the way. Agents may give time estimates where they help; the usage log may inform them. The rest of rule 2 stays: work is judged by quality and fit, and scope shrinks for speed only when the client asks. Replaces "no time estimates, ever" (standing since 2026-11-08).

## 2026-11-28: long runs (decision cards)

- **Relaunch, never resume as it stood.** A run that stops (usage limit, restart, crash) is relaunched: the remaining steps get a written brief naming the step's job, the client's recorded go-ahead and what earlier steps produced, and the PM checks each result before the next. Proposed by a Process Engineer review, after resumed steps took the client's latest chat message as their whole instruction.
- **Start and stop lines.** For runs the PM expects to take over an hour, the client gets a chat line at the start (with an estimate from the usage log) and at each stop (what stopped, why, when it resumes).
- **Estimates in the usage log.** The usage log records the estimate given beforehand beside the actual, so estimates improve.

## 2026-11-29: card answers from cloud sessions (`cloud-answers-1`)

- **Copy answers button.** Every card set's sent screen has a Copy answers button that copies the client's choices, notes and photo links as plain text and also shows it for manual copying. The PM asks for a paste only when its session can't read the answer store.
- **Pasted answers need no playback**, the same as stored card answers (extends the 2026-11-13 exception in rule 1).
- **Wording fix.** The sent screen says "Your PM has your answers. Tell them 'done' in chat." instead of promising a playback.

## 2026-11-30: progress the client can see (`visible-progress-1`)

- **Rule 8, as written.** The client asked to be kept in the loop more frequently with plots, tables and the like, instead of a dump of updates after a lot of work. Approved for every project.
- **How often:** each milestone, and at least about hourly while work is active.
- **Where:** in chat, with the picture attached; each visual committed to the project.
- **Phone notifications:** only for results and anything that needs the client.

## 2026-11-30: rehearsals and logged updates (`firm-process-1`)

- **Rehearse before any paid or frozen run**, as worded on the card: every job stage end to end at a tiny configuration from a clean export of the launch commit, plus machine steps needing no GPU, weights or paid service in machine-like conditions; 30-minute commits in builder briefs; capacity fallbacks agreed at launch. From a project Process Engineer review: four of five defects found on paid machines were reproducible locally.
- **Rule 8, "Logged"**: one board-log line per update sent to the client; milestones listed when a stage is announced; gaps reported by the Process Engineer at each stage end.

## 2026-11-30: unmerged branches and restart logs (`firm-process-2`)

- **"Keeping work safe" item 5**, approved as written: after every restart and at each stage end the PM lists every remote branch not merged into the working branch (backups aside) and merges it or notes in the board log why not; every restart gets one board-log line (time, what was running, what was recovered). From a project Process Engineer review: a finished, reviewed branch sat unmerged across a restart.

## 2026-12-01: execution speed (`firm-process-3`)

- **The Process Engineer's role**, approved as written: owns how fast the team executes; finds bottlenecks and gets them solved; fixes tooling itself with the Lead reviewing code; proposes rule and role changes as cards; at a blocker, asks first whether the blocked thing is still needed. The client's words: "The process engineer really needs to be taking responsibility for identifying execution bottlenecks and solving those so that we can iterate faster."
- **Constraints keep their reasons:** approved. At each stage end every role lists the client constraints its evidence bears on, and the Auditor checks them; when a reason has gone, the client gets a card. From a project's GPU-only constraint, whose reason had gone a day before it blocked a launch.
- **One owner per review fix:** approved.
- **The launcher works through the agreed stock-out options itself:** approved, as an ordered list agreed at launch; the client is asked only when it runs out.

## 2026-12-02: estimates only from measured records (`estimates-1`)

- **Rule 2's time estimates**, approved as written: every time estimate given to the client is based on logged data on how long related or similar work took, and names that record; with no comparable record, no estimate. The client's words: "Whenever you give me time estimates for work, they must be based on past data you've logged on how long related/similar things have taken to execute or run. Otherwise, do not give a time estimate."

## 2026-12-04: scarce hardware launches apart (`machine-allocation-1`)

- **GPU work always on its own launch, so other work never waits for it:** approved for the whole firm ("Yes, for the whole firm"). It is written as §3's "Scarce hardware launches apart". From a project where the GPU was granted for 3 of 65 machine requests, every CPU machine came at once, and CPU work packed with GPU work lost hours waiting.

## 2026-12-04: length by reader (`firm-length-1`)

- **Short for people, as long as needed for agents:** approved for the whole firm, as written ("Yes, as written"). The client's words in chat: "Human-facing documentation is different from general documentation. Human facing should be made shorter in general, but it's not necessary for general documentation that helps LLMs work." Written as §4's "Length by reader"; the Documentation Steward's role notes it.

## 2026-12-04: the client's steps, whole, when they are ready (`firm-client-steps-1`)

- **Complete steps when ready, never a pointer back:** approved for the whole firm, as written ("Yes, as written"). The client's words in chat: "When a set of tasks accumulate for me to do, sometimes they get explained far back in the chat and I don't want to scroll back looking for it. Please just give me the steps when you are ready for me to do them." Written as rule 9 (`FIRM.md` §2); the PM's role notes it.

## 2026-12-04: fewer settings skill files (`firm-skill-file-1`)

- **A new skill file only when the skill's own instructions change:** approved for the whole firm, as written ("Yes, as written"). The client keeps the firm repo attached to his cloud sessions, and the skill reads it first, so a file sent for a rule change did nothing for him. Written into §6 step 3.

## 2026-12-04: notify before waiting, and waiting in short steps (`stage-c-close-1`)

- **Notify before waiting:** approved for the whole firm ("Yes, firm-wide"). From a project's Process Engineer review: in one stage the PM's session sat blocked 15.3 h in six calls waiting on the client (page publishes awaiting his approval, tap questions), mostly unseen, with about 8.4 h of finished work held behind them; calls sent after a phone notification were answered in 1–32 min. Written into rule 7.
- **Wait in short steps:** approved for the whole firm ("Yes, firm-wide"), after a one-stage experiment in a project: agents told to wait in steps under 5 minutes cost 75% less to resume per waiting hour, and redone work fell from 28.5% to 2% of the stage's cost (about 19% saved). The wording adds the three gaps the experiment found (a check run in the foreground, a long foreground test run, an agent ending its turn to wait) and the PM's 5-minute limit on reusing a handed-back agent. Written as §3's "Wait in short steps".

## 2026-12-04: the live progress dashboard (`firm-dashboard-1`)

- **One live dashboard per project, routine progress there only:** approved for the whole firm, as written ("Yes, as written", in chat, answering the card set's first question). The client's words: "I'm tired of asking for constant status updates and would prefer to simply view a live dashboard that is pretty and automatically updated. You'll have to decide on the right scope for any given dashboard and whether one is warranted … high-level plans/milestones overview on the dashboard … along with a more focused part as the main content" and "Add this new practice to the engineering firm." Written into rule 8 (`FIRM.md` §2) and the `progress-dashboard` skill; the PM's role notes it.

## 2026-12-04: the progress dashboard without the Dashboard type (`firm-dashboard-fix-1`)

- **A plain-page dashboard where the Dashboard type is not offered, and no project's name in the skill:** approved for the whole firm ("Yes, make both fixes", card `firm-dashboard-fix-1`, 2026-12-04). From a project where the quickstart listed no Artifact types, so the skill's steps could not run, and whose installed `page.html` carried another project's name.

## 2026-12-07: the progress dashboard in plain words (`firm-dashboard-2`)

- **The live dashboard in plain words, the client's tasks first:** approved for the whole firm on the card `firm-dashboard-2`, 2026-12-07: "Yes, make it the firm standard". From a project's trial, approved in chat on 2026-12-07: "This new dashboard is perfect. Let's finalize this for the engineering firm." His words that shaped it: "I'd really like the live dashboard to be ELI5-level explanations… human-centric… the what and why in simple terms… the VERY big picture and a medium-level picture, and not so much low level tasks… links to cards and collapses steps for whatever I need to do. This is a job for the documentation steward." and then "Reverse the order. Give me the tasks I need to do first, near term picture next, big picture last. Please also include progress bars for pieces, along with what's done and what's next. … translate everything in terms of functionality rather than implementation details. Make every word count." Written into rule 8 (`FIRM.md` §2), the Documentation Steward's role (`roles.md`, §1's table) and the `progress-dashboard` skill; the older task-by-task view stays optional as "Every task".

## 2026-12-07: waiting steps on the dashboard (`firm-steps-dashboard-1`)

- **Steps sent once; the dashboard keeps them:** approved for the whole firm on the card `firm-steps-dashboard-1`. The client's words in a project's chat: "Please stop telling me to review the old files. I can now see it in the dashboard", and his tap for every firm project. Amends rule 9 (`FIRM.md` §2): with a live dashboard, a step is sent in chat once, complete, and kept on the dashboard; later messages do not repeat it.

## 2026-12-08: work resumes by itself after a usage limit (`firm-auto-resume-1`)

- **Resume at the reset, without the client asking:** approved for the whole firm on the card `firm-auto-resume-1`, 2026-12-08: "Yes, as worded". The client's words in a project's chat: "Please always make it a point to automatically resume jobs immediately after a usage limit resets. This should be engineering firm wide." What prompted it: five role runs stopped at a usage limit; the limit reset 90 minutes later, but the work sat idle for about eight hours, because the limit had stopped the PM too and its one scheduled check reached the session late. Adds to `FIRM.md` §3 "Long runs": a recurring scheduled task into the PM's session, set up when long work is launched and run as often as the platform allows (hourly at the least); a one-off task at the reset time when a stop names it; the PM saves, backs up and relaunches what is left and tells the client once; the task is deleted when the work is done; a late delivery is logged with both times and reported by the Process Engineer. What it cannot promise, as the card said: a scheduled task the platform delivers late still resumes late. The settings skill's own instructions are unchanged, so no skill file is sent.

## 2026-12-16: times in Pacific time for the client (`firm-pacific-time-1`)

- **Pacific time for what the client reads, UTC for records:** approved for the whole firm on the card `firm-pacific-time-1`, 2026-12-16: "Yes, as worded". The client's words in a project's chat: "Can we universally report times in pacific time in the engineering firm?"; his taps chose what he reads only (chat, cards, dashboards, reports, phone notifications, his steps), records and tools staying in UTC. In `FIRM.md` §4.
