# OSO experiment: technical plan

**Owner:** Implementation Lead. Technical design, work packages, acceptance tests and build decisions. Escalate to the client (via the PM) only choices that change what he decided, what data means, or agreed scope.

**State (2026-12-24):** plan for the overnight build of five parts (decision log, 2026-12-24), revised after review. Packages 0 to 6 are built and merged; section 3 ("After the build", "After the attacks") lists where they differ from the first plan. The full practice run is still to come. "Tested" below means run on this machine tonight, either by the Lead while writing this plan or, where it says "design trial", by one of the three competing designs. Paths are relative to `orchestration-bench/`.

**Read this first: questions 4 to 8 are settled.** The build brief calls them open, but the client answered all of them later the same day (decision log, section 1). This plan follows the log. Each answer is still a setting: the values sit in `configs/decided.json`, and a report names every setting that differs from them.

| Client's decision | Where it lives |
|---|---|
| Hard cap in list-price dollars, dated price sheet, tokens logged | `money.py`, `prices/*.json` |
| Same budget on every rung, 2-3 levels | `budgets_usd` in the experiment file |
| Only finished tasks rank; intermediate results logged with "used" | `RunResult.status`; `result` log lines |
| Steps hidden on the main ladder, which alone ranks; a given set for diagnosis | `reveal`, `purpose` |
| Loose and tight ladders, reported apart, never averaged | one ladder file each; scoring never pools ladders |
| A team helps only if it beats both a single agent and separate tries | `baselines`; `score.verdict` |
| The tries' own pick is the bar; the checker's pick is shown as a ceiling | `status` and `ceiling`, both from the same runs, with every try run to its end (`stop_at_first` false) |
| Generated tasks only for now | no anchor tasks built |
| At most four agents at once, the same for every setup | `max_parallel`; asking and checking both count |
| At least five runs; more where a setup starts to fail | `min_runs`, `extra_runs`; `run_experiment` asks `score.next_rung` |
| Difficulty = steps in our reference, single steps alike; single agent must get worse as steps rise | `Task.steps`; `fan_in` and `coupling` keep steps level; `score.falls_with_steps` |

## 1. Approach

### 1.1 Shape of the system

A task is a graph of checkable results. A **domain** (code, Lean, or toy) makes tasks, shows them and checks answers. A **setup** (single, manager, best of several) is an ordinary async function that asks agents for text and proposes an answer. The **harness** sits between them: it meters every call, enforces the cap, logs, and judges the last proposed answer. **Scoring** reads only `results.jsonl` and the experiment file.

```
orchbench/
  types.py graph.py money.py clock.py prompts.py box.py box.sh lean/Check.lean     package 0 (appendix)
  ctx.py setups.py run.py config.py store.py audit.py toy.py __main__.py           package 1
  code/  steps.py  domain.py  runner.py                                            package 2
  lean/  families.py  domain.py  (Check.lean from package 0)                       package 3
  score.py report.py                                                              package 4
  sim.py practice.py                                                              package 5
  attack/  table.py  code.py  lean.py  meter.py                                    package 6
configs/       decided.json, smoke.json, practice-*.json, profiles.json
ladders/       toy-loose, toy-tight, code-loose, code-tight, lean-loose, lean-tight (.json)
prices/        sim-2026-12-24.json      invented prices, labelled as such
tests/         test_<module>.py
results/       summaries worth keeping (in git)
tasks/ runs/ build/                     generated, ignored by our own .gitignore
```

Python standard library only, plus numpy in `score.py` and `practice.py`, and pytest. Run everything from `orchestration-bench/`: `python3 -m orchbench ...`, `python3 -m pytest tests`. All files are JSON or JSON lines. The machine must be Linux with root.

`types.py`, `graph.py`, `money.py`, `clock.py`, `prompts.py`, `box.py`, `box.sh` and `Check.lean` are **final and in the appendix**. Builders take them as they are; a needed change goes to the Lead.

### 1.2 Harness: `ctx.py`

What a setup may use, and nothing else:

```python
class Stopped(Exception): ...               # no more work in this ctx
class OverBudget(Stopped): ...
class OutOfTime(Stopped): ...
class TooLong(Stopped): ...                 # more than the model can read; clearing the memory may help
class Enough(Stopped): ...                  # a sibling try already succeeded (best_of only)

class Ctx:
    view: View; settings: Settings; rng: random.Random      # rng seeded by f"{seed}/{name}"
    name: str                               # "root", "root/try1", "root/try1/r2-n03"
    account: Account; children: list["Ctx"]
    answer: Files                           # last proposed answer, {} at first
    last_whole: Check | None                # last visible check of WHOLE in this ctx
    closed: bool                            # True here or in any ctx above: ask() and check() raise Enough
    def agent(self, name: str, role: str, model: str) -> "Agent"      # full name = f"{ctx.name}/{name}"
    async def check(self, goal: str, files: Files, by: "Agent") -> Check       # visible level only
    def child(self, name: str, cap: Money | None = None) -> "Ctx"     # cap None = the parent's cap
        # agent() and child() raise ValueError if the full name was already used in this run
    def propose(self, files: Files) -> None                 # replaces this ctx's answer; partial is fine
    def note(self, kind: str, **data) -> None               # free log line, never scored

class Agent:
    name: str; role: str; model: str; messages: list[Message]
    async def ask(self, text: str, kind: str) -> Reply      # adds both sides to messages
    def forget(self) -> None                                # clears messages

async def together(*coros) -> list
    # waits for ALL. A Stopped comes back in place of its result; any other error is raised once all are done
```

- **The answer always stands.** `propose` after every gain. When money or time runs out, the last answer is judged, so setups need no cut-off code. A piece that came back when no check could be paid any more is handed in unchecked, where no `ok` piece stands.
- **Nothing is cancelled mid-call.** Time and money are tested before a call starts. A setup may stop waiting for a call or check (a timeout, or a `TaskGroup` in which another agent is refused), but what has begun goes on, keeps its slot, is paid and logged, and the run ends only after it.
- `Ctx.check` logs `matched` but returns it **empty**: it would tell a setup which hidden steps it has found.
- `Ctx` holds a closure over the visible check, never the `Task`. Setups are our own trusted code; only model output is untrusted.

### 1.3 The cap, with calls in parallel

`Agent.ask` does this, in this order:

1. Raise `Enough` if `closed`, `OutOfTime` if the clock is past `wall_limit_s`.
2. Take one of the run's `max_parallel` slots. **Slot first, then money**, so at most that many holds exist.
3. Refuse a prompt that leaves less than `min_output` of what the model can read (`context` in the price sheet) with `TooLong`; `max_output` shrinks to what is left. Then admit the call. The worst case is priced at the dearest input price, on the client's upper bound for input, plus all of `max_output`:
   ```python
   most = min(settings.max_output, prices.context[model] - inp)
   while True:
       out = min(most, prices.output_that_fits(model, inp, account.left()))
       if out >= most: break
       if account.tightest().held: await account.changed.wait(); continue   # money may come back
       if out < settings.min_output: raise OverBudget
       break
   hold = prices.worst(model, inp, out); account.hold(hold)     # no await between test and hold
   ```
4. Call `client.complete`, then `settle(hold, actual)`. A reply with stop `length` is used like any other: its complete blocks count, the unfinished one does not exist.
5. Log the call, release the slot.

- **Child caps are ceilings, not transfers.** A hold is entered at every level up to the root, so no split of money can exceed the run's cap. Manager workers share the parent's cap; each separate try gets its own.
- No usage reported: charge the full hold, flag `estimated`. Provider error: retry at most twice, each a new billed call, then `HarnessFault`.
- Usage that is negative, not whole, above the input bound or above `max_output`, or nothing at all for a reply that says something: settle it, then `HarnessFault("meter breach")`. The run is void, with that as its `stop`.
- After 50 refused calls in one ctx with none admitted between them, or 10,000 in one run, raise `RunawaySetup(BaseException)`; status `failed`, stop `setup_error`.
- **A check takes a slot too**, never while its agent holds another. So at most `max_parallel` agents are asking or checking, and our boxes (`box.SLOTS` = 4) never add a queue of their own. A check past the time limit raises `OutOfTime`.
- Checks cost `check_usd_per_second` × seconds. The hold is the domain's `check_limit_s`; the charge is the real time, never more than the hold.

Tested: 508 simulated races with nested caps never exceeded the cap at any level, and left about 1% unspent. Waiting in step 3 matters: refusing at once would punish parallel setups for money that is only on hold.

**Clock.** Simulated runs use `run_virtual`; checks are done inline and take `check_seconds`. Real runs use `run_real` with checks in `asyncio.to_thread`. Same code otherwise. `run_experiment` refuses a real client with `jobs` above 1 or `max_parallel` above `box.SLOTS`, because our own machine's queue would then count as a setup's wall-clock time.

### 1.4 Setups: `setups.py`

```python
SETUPS: dict[str, type]           # "single", "manager", "best_of"
def make_setup(args: dict) -> Setup            # {"kind": "single", "model": ...}; unknown or missing keys raise

@dataclass
class Single:  model: str; fresh_after: int | None          # clear memory after this many failed tries in a row
@dataclass
class Manager: manager_model: str; worker_model: str; tries: int; fresh_after: int | None
@dataclass
class BestOf:  k: int; inner: dict; pick_model: str; pick_reserve: str; stop_at_first: bool

async def evaluate(ctx, agent, files, status, changed, whole: bool) -> tuple[dict[str, str], bool, str]
    # `status`: piece -> status before this change. Returns the new one, whether the whole answer passes,
    # and the report text (prompts.report)
async def work(ctx, agent, goals, files, *, whole: bool, tries: int | None, fresh_after: int | None) -> bool
    # the one shared loop: ask, read pieces, check, report back. Updates `files` in place;
    # the pieces it is handed start with status `ok`
```

- **`evaluate`.** Reveal `given`: check each changed piece by its name and update `status`; if `whole` and every goal in `ctx.view.goals` is `ok`, also check `WHOLE`. A piece that is not one of the view's goals is dropped, and the report says so. Otherwise (`interfaces`, `hidden`): one check of `WHOLE`, which gives a status per piece.
- **`work`.** First message from `first_message`, later ones from `next_message`. A piece whose status is `ok` is replaced only by another `ok` one. Every reply counts as one try; a reply without a usable piece gets a report saying so. With `whole=True` it proposes `files` after each check and ends when the whole answer passes. With `whole=False` it ends when every goal's piece is `ok`. **On `OverBudget` or `TooLong` with a conversation longer than its first message, it calls `forget()` and asks once more from `first_message`;** it stops only if that is refused too. Long conversations are held at a far dearer price than they cost, and would otherwise strand a single agent's money (risk 6). When a check is refused, new pieces go into the answer where no `ok` one stands.
- **Single.** One agent, `work(whole=True, tries=None)` over all of `view.goals`.
- **Manager.** Loop, in rounds: the boss is asked to `plan` and sees all pieces and the last report. Every `assign` becomes an item. Names in `after` that are not items of this plan are ignored. An item waits for the items in its `after`, then gets a child ctx `r<round>-<item>` and a new worker in a fresh conversation, holding the pieces that are `ok` so far, **except the piece it is asked for**: an item naming a piece that exists means "do it again", and the new `ok` piece replaces the old one. If something it waits for failed, it is skipped this round. In `given`, items don't wait, because ancestors are assumed, and the statement is taken from the view. Good pieces are merged and proposed; then the whole is checked. Pieces that workers could not have checked any more join the last answer only where nothing better stands. Not passing: the boss plans again, told what is wrong. A plan with no usable item, or with a cycle, is reported back.
- **Best of k.** Child cap = `cap*(1-pick_reserve)//k`. Each try runs `inner`. The pick uses only what agents can see: one try passing its visible check wins; several with different texts go to one `pick` call showing them as `choice` blocks; none passing, the most `ok` pieces wins, then the most pieces. If the pick call fails or is refused, take the first candidate.
- **`stop_at_first` is false** in every ranking and practice file. When true, the other tries are `closed` as soon as one passes its visible check. In code that visible pass can be wrong, so stopping both lowers the ceiling and leaves the tries nothing to choose between, which makes the bar easier to beat. It is only for a separate, separately named setup, and scoring then gives no ceiling.

**Where an OSO design plugs in:** a new class in `setups.py`. It has named agents, checks that say who made what and what it rested on, and child caps it may change while running (never the root's). `tests/test_plug.py` (about 10 lines) registers a `Setup` class defined outside `setups.py` by adding it to `SETUPS`, runs it on a toy task and finds it in the log. Nothing more is built.

### 1.5 One run, its files and its audit

```python
# run.py
def run_one(spec, task, domain, client, prices, log_dir: Path | None, virtual: bool) -> RunResult      # None: no log
def make_client(exp: Experiment, task: Task, seed: int) -> ModelClient    # "sim" -> sim.SimClient, imported only when asked for
def run_experiment(path: Path, jobs: int = 1, choose=None) -> Path        # returns runs/<name>
    # choose(steps, wins, runs) -> index of the rung to add to; None = score.next_rung, imported when needed
# store.py
def make_ladder(ladder: Path, count: int) -> Path                # writes tasks/<ladder name>/
def save_task(task, folder) -> Path;  def load_task(path) -> Task
def get_domain(name: str) -> Domain                              # imported only when asked for
# config.py
def load_experiment(path: Path) -> Experiment                    # strict: a missing or unknown key raises
def differences(exp: Experiment) -> list[str]                    # against configs/decided.json
def files_sha(path) -> str                                       # of the experiment file and all it names, for the log
def seed_for(seed: int, run_id: str) -> int                      # first 8 bytes of sha256 of f"{seed}/{run_id}"
# audit.py (must not import money.py)
def audit_run(log: Path, prices: Path) -> list[str]              # problems; [] = clean
def audit_experiment(folder: Path, choose=None) -> list[str]     # problems in runs, and in which runs there are
# the commands in __main__.py call these; each import happens inside its command, and int = exit code
score.score_experiment(folder: Path) -> dict                     # then report.write(folder, scores)
report.write(folder: Path, scores: dict) -> Path                 # writes report.md
attack.table.main(area: str | None) -> int                       # "code", "lean", "meter" or None = all
practice.main(quick: bool) -> int
```

After the setup returns or stops, `run_one` takes `wall_s`, then:

1. Runs the **final** check on the root's answer. Passes: `finished`. Otherwise `failed`.
2. Runs it on every different answer holding a `target` piece, of the root and of every ctx below it. Any pass sets `ceiling`, so a finished run always has it. This is never shown to a setup.
3. Writes one `result` line per different piece that a visible check called `ok`.
4. Sets `steps_standing` to the number of distinct reference steps in `matched`.

A `HarnessFault` in a check is retried once, then the run is `void` and is run again under `<run_id>.r2`, then `.r3`. Void runs never count as failures; their number is reported per setup, rung and cause. An exception inside a setup is `failed`, stop `setup_error`. In simulated runs, identical checks are cached in memory by task, goal, reveal, level and text; in real runs nothing is cached, since it would shorten later runs' wall-clock.

**`run_experiment`**, for each setup, ladder and budget:

1. Runs task indexes 0 to `min_runs - 1` on every rung, then goes on up to `cost_runs` on the rungs in `cost_steps`.
2. Until `extra_runs` more are done: asks `choose` for a rung, using all runs so far that are not void, and runs the next `batch` indexes there. It asks only when the batch before is complete, so `jobs` cannot change the choice.
3. Makes any task that is missing, through `store`, as it is needed. `make-tasks` beforehand is optional.
4. Sets `RunSpec.seed = seed_for(experiment seed, run_id)`. The run id holds the setup's label, so two copies of one setup draw differently.
5. Skips run ids that are already done. A complete log whose result is missing gives the result; it is never run again. Refuses to go on with another version of our code, with a task file that was changed, or when the prices, ladders or profiles have changed. One program at a time holds the folder (a lock), and its helpers end when it is killed. A resumed experiment repeats the same choices, because they follow from the finished runs. An index that is void three times stays empty and counts as used.

**Experiment file.** Every key is required. `Experiment` is a dataclass with these same names. A copy is saved as `runs/<name>/experiment.json`, which is where scoring finds rungs, baselines and repeats.

```json
{"name": "practice-toy", "purpose": "ranking", "seed": 1,
 "prices": "prices/sim-2026-12-24.json",
 "ladders": ["ladders/toy-loose.json", "ladders/toy-tight.json"],
 "budgets_usd": ["0.50", "2.00"], "main_budget_usd": "2.00",
 "min_runs": 5, "extra_runs": 40, "batch": 5,
 "cost_steps": [6], "cost_runs": 40,
 "baselines": ["single", "best_of_3"],
 "settings": {"reveal": "hidden", "max_parallel": 4, "min_output": 200, "max_output": 4000,
              "wall_limit_s": 86400, "check_seconds": 1.0, "check_usd_per_second": "0"},
 "client": {"kind": "sim", "profiles": "configs/profiles.json"},
 "setups": {"single": {"kind": "single", "model": "sim-strong", "fresh_after": 4},
            "manager": {"kind": "manager", "manager_model": "sim-strong", "worker_model": "sim-strong",
                        "tries": 4, "fresh_after": null},
            "manager_cheap_workers": {"kind": "manager", "manager_model": "sim-strong", "worker_model": "sim-cheap",
                                      "tries": 4, "fresh_after": null},
            "best_of_3": {"kind": "best_of", "k": 3, "inner": {"kind": "single", "model": "sim-strong", "fresh_after": 4},
                          "pick_model": "sim-strong", "pick_reserve": "0.05", "stop_at_first": false}}}
```

`configs/decided.json` holds the client's answers: `{"reveal": "hidden", "max_parallel": 4, "min_runs": 5, "kinds": ["loose", "tight"], "baselines": ["single", "best_of"]}` (baselines by setup kind). The report opens with every difference from it.

`purpose` is `ranking` or `diagnosis`; only `ranking` gets places and verdicts. `extra_runs` is per setup, ladder and budget. `cost_runs` is the least number of runs on each rung in `cost_steps`. `main_budget_usd` names in advance which of `budgets_usd` leads the report. All amounts are for simulation only.

**Repeats.** Repeat number i of a rung is always task index i, a **fresh task**, the same one for every setup. Never repeat a task: repeats of one task are not independent. In a design trial, treating them as independent cut 95% intervals to 78% coverage.

**Ladder file.** `{"domain": "lean", "kind": "tight", "seed": 11, "rungs": [{"nodes": 3, "depth": 3, "width": 1, "fan_in": 1, "coupling": 1, "hardness": 2}, ...]}`. `Task.steps` = nodes. Hardness, fan-in and coupling must be the same on every rung, or the loader refuses the file. Practice ladders use 3, 4, 6, 9, 13, 19, 28 and 40 steps:

| Kind | Knobs | Meaning |
|---|---|---|
| loose | depth 2, 2, 3, 3, 3, 4, 4, 4; width = nodes; `fan_in` 3; coupling 0 | a tree: each part feeds exactly one other, and branches never meet |
| tight | depth = nodes, width 1, `fan_in` 1, coupling 1 | each part builds on the last, and on one earlier one |

Single steps must stay alike as the ladder rises, so both the joins and the extra edges are bounded. Measured mean dependencies per step at 3, 6, 9, 19 and 40 steps: tight 1.0, 1.5, 1.7, 1.8, 1.9, never above 2; loose 0.7, 0.8, 0.9, 0.9, 1.0, never above 3. An unbounded last join would have taken 39 parts at 40 steps.

**Task file.** `tasks/<ladder>/<task id>.json` is the whole `Task` as JSON, answers included; it is never mounted in the box. `made.json` beside it records seeds, generator file hash, and every rejected seed with its reason. Seed = first 8 bytes of sha256 of `"{ladder seed}/{kind}/{steps}/{index}/{attempt}"`.

**Price sheet.** `{"as_of": "2026-12-24", "source": "INVENTED, for simulated models only", "models": {"sim-strong": {"fresh_in": "4", "cache_write": "5", "cache_read": "0.4", "output": "20", "context": 200000}, ...}}`. Dollars per million tokens, as text; `context` is how many tokens of prompt and reply the model can hold. Also `sim-cheap`, and `sim-flat` (input 0, output 20) for the exact tests. Its hash goes in every log.

**Run log.** `runs/<name>/logs/<run_id>.jsonl`, one event per line, each with `n` (1, 2, ...) and `t` (seconds). Texts are stored once, under `runs/<name>/texts/<sha256>`.

| `e` | Fields |
|---|---|
| `start` | the `RunSpec` (with the hash of the experiment and the files it names), `price_sha`, `task_sha`, `graph` (`graph.measures`), `code_sha`, `check_limit_s` |
| `call` | `call` (number), `agent`, `role`, `model`, `kind`, `fresh_in`, `cache_write`, `cache_read`, `output`, `cost`, `hold`, `max_output`, `t0`, `t1`, `stop`, `estimated`, `prompt_sha`, `reply_sha` |
| `refused` | `agent`, `why` ("money": `left`, `needed`; "length": `tokens`, `context`) |
| `check` | `by`, `goal`, `level`, `ok`, `why`, `pieces` {name: [sha, status]}, `used`, `matched`, `t0`, `t1`, `seconds`, `cost` |
| `propose` | `ctx`, `pieces` {name: sha} |
| `note` | anything; `by` if a setup wrote it |
| `result` | `piece`, `sha`, `by`, `t`, `matched` (or null), `in_final`, `used_in_final` |
| `end` | the `RunResult`, and how many `calls` and visible `checks` began |

`results.jsonl` holds one `RunResult` per line. Diagnosis reads the logs; ranking reads only this file and `experiment.json`.

**Audit** recomputes money from the logged tokens with its own `Fraction` arithmetic. For finished and failed runs it checks: call numbers unique and gapless; each cost right; total = `spent` ≤ cap; every hold ≥ its cost; at most `max_parallel` calls and visible checks overlapping; texts present; nothing after `end`; every agent one that the setup has, with its role and model; `max_output` as the settings and the model allow; tokens charged whenever they are known; what was spent and on hold together never above a cap, a try's included; every check held at the rate times the domain's own limit; verdicts as their reasons say; one final check per answer; every piece written by an agent, word for word, before it is checked or proposed; `result` lines as the checks say; times that fit together. A void run breaks some of these by definition, so there it checks only that the log is complete and that the logged calls or checks show the cause recorded in `stop`. Over the whole folder: each run has the seed the experiment gives it, the task as it was made (`made.json` keeps each file's hash), one version of our code, and the experiment, prices, ladders and profiles as they are now; the extra runs are where `score.next_rung` puts them; only a void run is done again, as `.r2`, then `.r3`; nothing in `stopped/` had ended. `audit FOLDER --again` also does every simulated run once more, which must give the same log line for line; with real models it repeats every final check on the stored texts. It is the only guard against a log that was changed throughout. So keep `tasks/`, and the prices, ladders and profiles, as long as the results. `score` refuses a folder with a problem in a run that is not void, and prints the voids by cause and how many runs were cut off and done again.

**Commands:** `make-tasks LADDER --count N`, `run EXPERIMENT [--jobs N]`, `audit FOLDER [--again]`, `score FOLDER`, `attack [--area code|lean|meter]`, `practice [--quick]`.

**Toy domain** (`toy.py`): same graph; the right piece for a node is a fixed string derived from the seed; checks compare text. A node's statement is about 200 characters, like a real rule, so that plans cost what they should. `toy` reports a status per piece; `toy-quiet` calls every piece that is there `ok` and reports only whether the whole passes, as hidden code does. Each node has one broken version that fails visibly and one with `passes_visible=True`. It tests the harness without a sandbox and supplies the large simulated studies.

### 1.6 Isolation

`run_box` (appendix) starts new mount, network, process, IPC and host-name namespaces; builds an empty root with `/usr` and one read-only folder; uses `pivot_root`; then drops to an unused user id with no capabilities. Tested in it:

- No network, no `/home` or `/root`, read-only `/usr`, only its own processes visible.
- A fork bomb stops at the process limit and nothing survives. A process that starts its own session (`setsid`) dies with the rest: we kill the box's first process, and the kernel then kills everything in the box. With a 3 s limit the call returned after 3.0 s.
- Endless output, large files, memory and time are cut off. A symlink, folder or pipe left at a collected path is skipped.
- `/w` is a file system in memory of fixed size: what we put in plus 4 times `out_mb`, and about 1,000 files. The code writes nothing to the machine's disk.
- Each box has a memory group (cgroup) of its own. It caps the real memory of all its processes together, with files, shared memory, pipes and anything the code mounts itself, at `mem_mb` but never above 3,300 MB. It needs cgroup v1, as on this machine; without it the box does not start.
- A box killed for lack of memory or processor time says so (-9), and is not taken for a checker that answered no.
- Whatever the code leaves behind goes with the box, at any depth. Boxes of a program that was killed are cleared by the next one.
- A new user namespace can still be opened inside, but it cannot remount or write anything outside `/w`.
- Start-up cost 0.13 s when last measured, with tests running beside it.

Three rules: expected answers never enter the box; **text returned by a final check is always empty**, because agent code could smuggle hidden inputs out through an error message; and if the box cannot start, that is a `HarnessFault`. There is no fallback without it.

Limits: code `Limits(10, 10, 512, 8, 2)`; Lean `Limits(300, 600, 16000, 64, 50)` with `lean -M 3000`, and 3,300 MB of real memory, so four at once fit in this machine's 15 GB. `check_limit_s` is 10 for code, 600 for Lean and 1 for toy. Lean cannot start threads below about 16 GB of address space, so `-M` and the memory group are the real limits.

### 1.7 Coding tasks: `code/`

**Node.** A module `NAME.py` with a function `NAME(xs)`, from a tuple of ints to a tuple of ints. It calls each dependency on the same `xs`, combines the results position by position with fixed weights, applies `hardness` operations from a library, then keeps the first 32 values modulo 1009.

```python
# code/steps.py
@dataclass(frozen=True)
class Step:
    name: str
    draw:    Callable[[random.Random], tuple]          # parameters
    english: Callable[..., str]                        # the rule in plain words
    source:  Callable[..., str]                        # reference code lines, x -> x
    slow:    Callable[..., tuple]                      # second implementation, straight from the definition
    bumps:   Callable[[tuple], list[tuple]]            # parameter changes that alter the meaning
STEPS: dict[str, Step]                                 # about 10, all of similar difficulty
```

Start with: carry machine with conditional reset; sort by `(v % m, -v)`; trailing-window maximum; longest increasing run ending here; distance to the previous greater value; inversions so far; run grouping; dedupe keeping the last; tie-broken rank; best block sum. Orderings must compare `v % small`, or ties never occur and strict and non-strict versions behave the same.

**What each view shows**

| | given | interfaces | hidden (main ladder) |
|---|---|---|---|
| Rules | per module | one flat list, shuffled | one flat list, shuffled |
| Modules, signatures, edges | yes | yes | no |
| Public examples | every node and the target | target | target |
| Checks by name | every node | no | no |

The flat list gives every intermediate series an opaque word ("series kelp is made from series amber by ..."), one rule per operation, not per module.

**Checking.** `runner.py` runs in the box as `python3 -I -S`. It reads a job from stdin, keeps a private copy of stdout, points the usual outputs at nothing, loads the pieces in dependency order, wraps each `NAME` in a cache (without it shared dependencies make calls grow exponentially), and prints outputs only. **The comparison happens outside.** Outputs must be plain lists of ints; `True` is not 1.

- *Node check:* dependencies are stand-ins holding correct outputs for exactly the inputs used. If every node passes alone, the assembled answer passes on those inputs.
- *Visible:* public inputs, full feedback. *Final:* 40 or more hidden inputs of length 0 to 12 (at least 15 of them 10 to 12 long; an input that alone shows up a slip is added; empty, single, all equal, half small-range, half full-range), with `matched` found by comparing each piece's outputs with every node's.
- Piece names must match `prompts.NAME` and must not name a standard module or `runner`; a cycle of imports is `error`.

**Why the dependencies are real.** `validate` accepts a task only if:

1. The reference passes, and agrees with the `slow` versions on every input.
2. Every broken version (each operation dropped, each parameter bumped, neighbours swapped, each dependency dropped or swapped, the cap or the modulo left out, `zip` for `zip_longest`) fails **its own node and the target**. A survivor gets 20 more inputs once, then the node is redrawn and the redraw recorded.
3. Constant, echo, empty and example-lookup answers fail the final check, and so does the reference with any one module missing.

Design trials: in 745 broken versions, all those that changed their own node also changed the target.

### 1.8 Lean tasks: `lean/`

**Node j** has an implementation `f_j` and a specification `s_j`, both `Nat → Int`; its statement is `∀ n, f_j n = s_j n`. Implementations call implementations and specifications call specifications: `u_j n = Σ a_i * f_{d_i} n + b*n + k`, and `v_j` the same over `s`, with every `a_i ≠ 0`. So the proof for j needs the equation of each dependency.

```python
# lean/families.py
@dataclass(frozen=True)
class Family:
    name: str; hardness: int
    draw:   Callable[[random.Random], tuple]
    defs:   Callable[..., str]          # Lean definitions of f and s over u and v
    proof:  Callable[..., str]          # reference proof, using the dependencies' theorems by name
    bad_proofs: Callable[..., list[tuple[str, str]]]      # (kind, text)
    impl_table: Callable[..., list[int]];  spec_table: Callable[..., list[int]]    # Python mirrors
    bumps:  Callable[[tuple], list[tuple]]
```

| Hardness | Families (a ladder uses one level only) | What the prover must find |
|---|---|---|
| 1 | `step`: same recursion rearranged | plain induction |
| 2 | `acc`: accumulator against plain sum; `pair`; `flip` | generalise the accumulator; prove two facts together |
| 3 | `rev`: sum taken backwards; `horner`; `double` | statement about partial ranges; non-linear invariant; shift lemma |

A design trial proved 42 instances of these seven families. The `acc` proof was re-tested tonight through the whole path:

```lean
theorem aux : ∀ n a, T.g4 n a = T.s5 n - 7 + a := by
  intro n; induction n with
  | zero => intro a; simp only [T.g4, T.s5]; omega
  | succ n ih => intro a; simp only [T.g4, T.s5, ih, T.u4, T.v9, n01]; omega
theorem target : T.Target := by intro n; simp only [T.f1, aux]; omega
```

Patterns for the rest: `rev`, prove `g m j = s m - s (m-j)` for `j ≤ m`; `double`, `g (m+1) j = g m j + sg j`, then `grind`; `horner`, `g n x = x * p n + sg n`, then `grind`. Every node gets its own functions and constants; a shared higher-order function would let one lemma settle a whole family.

**Files we build.** `Task.lean`: all definitions in namespace `T`, with random names in a random valid order, and `def Target : Prop`. `Steps.lean`: `import Task` and `def S_<node> : Prop := ...` for every node, `S_target` included. Compiled once into `build/lean/<sha256 of the text>/`. **In `interfaces` and `hidden`, `Steps` is never in the compile box or the prompt.** `given` shows every statement; `interfaces` shows which functions each node concerns, and the edges; `hidden` shows the definitions and the target.

**Joining pieces.** The domain sorts pieces by which names they mention, then writes:

```lean
import Task                                    -- and `import Steps` when given
axiom n01 : ∀ n, T.f7 n = T.s2 n               -- node checks only: strict ancestors, by Node.statement
namespace P_n02
<the agent's text, which must define n02>
end P_n02
export P_n02 (n02)                             -- helper names never clash between pieces
theorem goal : T.S_n02 := n02                  -- or  theorem goal : T.Target := target
```

A piece with a line starting `import`, outside comments and strings, is `forbidden`. A piece's name may have up to 100 characters, and agents are told so. A `Solution.olean` that is not a regular file counts as not compiled, so `error`. **Only strict ancestors may be assumed**, or two nodes could prove each other. For a named goal the domain reads only `files[goal]`; the ancestors' own pieces, if present, are ignored, so `n01` never has two meanings.

**Checking**, two boxes:

1. Compile `Solution.lean` with `--json`. Lean writes no compiled file if anything fails, so on errors map the lines to pieces, record their messages, drop those pieces and compile the rest, at most 4 rounds. The result fails, but each remaining piece gets a true status.
2. In a fresh box holding only our `Task.olean`, `Steps.olean`, the checker and the agent's `Solution.olean`, run `check`. It re-sends every declaration through the kernel on top of `Init`, refuses redefinitions and other imports, demands the exact goal, and allows only Lean's three standard axioms plus the listed assumptions. It reports `pieces`, `used` and `matched`. Its own wording goes into `feedback`; `Check.why` is `missing`, `wrong` (statement or kernel) or `forbidden` (axiom, import, redefinition).
3. Final level only, in a third box: `leanexport Solution -- goal > e.nd && con-ron --verified e.nd`, a second independent kernel (about 1 s). Exit 0 **and more than 0 accepted declarations** in its output: agrees. (On a file without `goal` it accepts 0 and still exits 0.) Exit 1: rejected, so `wrong`. Anything else: it declined or broke, so keep the first verdict and set `why` to `ok, second kernel declined`.

Build the checker once: `lean -c Check.c Check.lean && leanc -O2 -o check Check.c -lleanshared` (88 KB). Run it as `env LD_LIBRARY_PATH=/ro/lib/lean ./check Target n01 target`, with the toolchain at `/ro`. Compile and check took about 0.3 s each on two nodes.

Tested through this path: honest answers pass, alone and with an assumed ancestor. `sorry`, an added axiom, `native_decide`, a changed notation for the target, shadowed and redefined targets, an unfinished comment, `unsafe` and `partial` tricks, overwriting the output during compile, an extra import and an assumption of the wrong type all fail. A false proof made with the kernel check switched off (possible only with `import Lean`) is stopped by the import rule, and the second kernel also rejects it.

**Why the dependencies are real.** `validate` accepts a task only if:

1. The reference passes the final check, and `used` holds every node.
2. The Python mirrors of `f_j` and `s_j` agree up to `n = 12*depth + 10`.
3. Changing any one constant of any node's specification makes the **target** false for some n in that range. A dependency that is wrong therefore cannot be worked around.
4. Every bad proof fails **at its own node**, with ancestors assumed: `sorry`, axiom, wrong constant, each dependency's theorem removed. One of each kind also fails in a check of the whole answer.
5. No cheap script closes the **target**, at 3 steps or more, or, at hardness 2 and 3, **any single node** with its ancestors assumed. A node that falls is redrawn. The scripts: `simp_all`, `omega`, `grind`, `decide`, and induction followed by each of `simp_all`, `omega`, `grind`. Each script is tried on all nodes in one file, so 40 nodes cost a few compiles, not hundreds. A family that keeps falling moves down a hardness level.

`made.json` records the distinct proof shapes on each rung (family and number of dependencies). Tested: the scripts above (induction on `n`, then `simp_all`, `omega` or `grind`) all fail on an `acc` node.

**Making the big ones.** Lean tasks at 28 and 40 steps are not used tonight. They are made by `make-tasks` as a separate background job whose time is reported; nothing waits for them.

`Broken.passes_visible` is always false in Lean: anyone can run the checker, so the tries' own pick and the checker's pick are the same there.

### 1.9 Scoring: `score.py`

Everything is per ladder, budget and reveal: one such combination is a **cell**. Ladders are never pooled. It uses only `results.jsonl`, `experiment.json` and the ladder files the latter names (keep them unchanged after a run), and leaves out void runs.

**Hardest task.** With `x = log2(steps)`, rescaled so rungs are one unit apart on average, a curve is an early loss that levels off (mistakes nobody notices) times a cliff (the money runs out):

`P(finish) = [1 - lost · (1 - exp(-(rate · steps)^bend))] · cliff(s (d - x))`

With `lost` 1 and `bend` 1 the first part is `p^steps`, errors adding up step by step; with `lost` 0 only the cliff is left. The cliff is a normal curve (40%), a logistic one (20%) or a compounding one, `exp(-ln2 · exp(-1.18 s (d - x)))` (40%): where a curve falls between two rungs, the shape assumed there decides the 80% crossing, so no single shape may.

There is no search for a best curve. 400,000 curves are spread evenly over what is thought possible before any run, and the likelihood of the results is worked out for each: d from 3 units below the ladder to 1.5 above; log s ~ Normal(log 1.5, 0.8); `lost` 0 (15%), 1 (15%) or anything between; `rate` from 0.02 to 3 per step, even in its logarithm; `bend` 1 (30%) or 0.5 to 16, even in its logarithm. Crossings are found by halving.

**Intervals hold what the runs cannot rule out.** The 95% interval of a crossing runs from the lowest to the highest crossing of any curve whose log-likelihood is within 1.25 × 1.92 of the best curve's. 1.92 is the usual rule; the quarter more is there because no curve considered is quite the true one. An independent check found that the usual rule alone would do at 5 runs per rung, and that the extra matters most at 100. So how likely a curve was thought beforehand plays no part, only whether it was thought of at all. Two setups are compared the same way: the interval of the ratio holds every pair of crossings whose two curves together lie within 1.25 × z²/2 of the best pair, with z from the level asked for, both crossings cut to the ladder. A winner is named only if no such pair says otherwise. The middle value is the median with every curve weighed by its likelihood, kept within the interval.

An earlier version took the interval from the weights too. It met every coverage mark on the practice worlds, but on a curve that is lost at once down to a shelf near 50%, and then meets a cliff, it missed the truth 20 to 49% of the time at 5 runs per rung, with or without 40 placed: such curves were in the set, with little weight.

**Two guards**, since no curve considered is quite the true one:
- *Rungs off any smooth curve.* If the best curve misses the counts by more than chance allows (its deviance is over 4, the 8 rungs less the 4 that a curve's height, two places and steepness take up), all runs are trusted less, by that factor. It also acts by chance on smooth curves: in 34 to 51% of the independent check's experiments. Without it the truth is held about 1 point less often.
- *Very many runs.* A few curves that happen to lie near would take all the weight and give a narrow, wrong interval. So at least 200 curves (counted as 1/Σ weight²) must share it; until they do, all runs are trusted 0.8 times as much. This starts to bind at about 100 runs per rung. **Beyond about 200 runs per rung, more runs do not narrow an interval:** with 200, 1,000 or 4,000 it stays 0.2 to 0.8 rung wide where success drops, 1.1 to 1.6 on curves that run flat near 50%, and 3 to 4 on the flattest ("hard to choose", best of 3).

**In the report** the interval leads. The middle is given only where the interval is at most 1.5 rungs wide; elsewhere it can be well off and would look like a finding. If the whole interval is off the ladder it says "below 3" or "above 40". Raw successes per rung stand beside it, and the fitted slope per rung. A very steep curve is known only to within the gap between two rungs. The 80% crossing is less sure than the 50% one: draw no conclusion from it alone. So the report gives its ratio and names no winner there.

Measured in the full practice run (study C, 1,000 repeats): the first fit (two plain shapes), the early loss times a cliff with intervals from the weights, and what is used now.

| | First fit | From the weights | Now | Mark |
|---|---|---|---|---|
| Truth held, average of 141 | 92.9% | 96.9% | 98.2% | 93% |
| Truth held, lowest curve | 53.9% | 92.2% | 94.2% | 90% |
| Largest bias at 50%, rungs: 5 / 5 + 40 / 100 runs | -0.96 / -0.84 / -0.46 | -0.60 / -0.39 / +0.44 | **-0.64 / -0.42 / +0.51** | 0.2 / 0.15 / 0.15 |
| Curves over the bias mark, of 27 | 7 / 9 / 3 | 3 / 6 / 2 | 3 / 4 / 3 | 0 |
| Wrong winner, true gap under 0.5 rung | 4.5% | 1.8% | 0.4% | 3% |
| Wrong winner, gap of 0.5 or more | 0.1% | 0% | 0% | 1% |
| Width at 50%, rungs: median of a curve, averaged | 2.12 / 1.34 / 0.54 | 2.53 / 1.63 / 0.68 | 4.13 / 2.75 / 0.89 | |
| Right winner, mean over gaps of 0.5 or more | 70 / 88 / 98% | 60 / 78 / 98% | 44 / 57 / 95% | |

On curves the fit was not built for: 30 drawn at random (one to three drops of any size, place and steepness, or any falling staircase), once, after everything was settled. 100 repeats each, with intervals from the weights and as now (scripts in `results/scoring-evidence-2026-12-25/`). The winners are against three plain curves with the same true 50% crossing, so any winner is wrong.

| Runs per rung | 5 | 5 + 40 | 20 | 100 |
|---|---|---|---|---|
| 50% crossing: truth held, average | 92 → 98% | 90 → 97% | 90 → 97% | 92 → 98% |
| ... on the lowest curve | 62 → 95% | 50 → 90% | 52 → 81% | 21 → 93% |
| ... curves under 90%, of 30 | 6 → 0 | 8 → 0 | 11 → 2 | 3 → 0 |
| 80% crossing: curves under 90%, of 20 | 5 → 0 | 6 → 1 | 6 → 1 | 4 → 2 |
| Pairs with over 3% wrong winners, of 90 | 20 → 0 | 25 → 1 | 40 → 1 | 18 → 0 |
| Right winner, true gap of one rung | 10 → 3% | 30 → 15% | 37 → 19% | 58 → 45% |

- **The price is power with few runs**, as the last row and study E show. Part of the first fit's power was false: between setups that cross 50% at one place but have unlike shapes it named a winner up to 96% of the time.
- **The three bias marks are missed**, by far the most on "hard to choose". Its curves run flat at 0.4 to 0.7, so a few runs cannot say where they cross 50%. At 5 runs per rung, an estimate within the mark on these curves and on five others that look alike in the data must scatter by at least 1.5 (single), 1.1 (manager) and 7 rungs (best of 3). With 10 even runs, standing in for 5 + 40, the figures are 1.6, 1.1 and 3.3. So there the mark can only be bought with much worse estimates. **At 100 runs we have no such proof.** The fit misses by 0.51 (best of 3), 0.17 (single) and 0.16 (manager); the simplest reading without any curve, straight lines between the never-rising rates, misses by 0.13, 0.26 and 0.21 there, and on more curves elsewhere. The intervals hold the truth on all of these.
- **The curves that broke the version before** are in the slow tests (`HOSTILE`, `UNEVEN`), 1,000 repeats each. At 50% every one now holds the truth 94% of the time or more; with intervals from the weights the worst were at 43 to 53%. Setups of unlike shape that cross 50% at the same step get a wrong winner at most 2.3% of the time (was up to 54%).
- **An independent check** on 41 other curves (300 repeats; scripts, tables and full report in `results/scoring-evidence-2026-12-25/`) held the truth at 50% on average 98.5, 97.3 and 96.8% of the time at 5, 20 and 100 runs per rung, and found one kind of curve that beats the fit: **success that jumps from high to low between two rungs.** There the interval held the truth 83% of the time at 20 runs and 79% at 100 (another such curve: 56%), mostly missed by under a tenth of a rung, and against a setup of unlike shape with the same crossing a wrong winner came up 5% of the time at 20 runs and 10% at 100, against the mark of 3%.
- **Known misses.** 0.96^steps: bias +0.18 rung with 40 placed, against 0.15. The 80% crossing of a curve with three drops: held 89% of the time at 20 runs per rung. Among the random curves the 80% crossing was held only 30 and 51% of the time on two of 20 at 100 runs, mostly missed by less than a quarter rung: the drop lies between two rungs, and the fit puts it elsewhere between them.
```python
@dataclass(frozen=True)
class Crossing: q: float; steps: float; lo: float; hi: float; state: Literal["on", "below", "above"]
@dataclass(frozen=True)
class Contrast: ratio: float; lo: float; hi: float; winner: Literal["a", "b"] | None      # a/b; None = not resolved
class Fit:
    def __init__(self, steps: Sequence[int], wins: Sequence[int], runs: Sequence[int])
    def crossing(self, q: float) -> Crossing
    def curve(self) -> np.ndarray                     # mean P(finish) per rung
    def slope(self) -> float                          # fall in log-odds per rung at the 50% crossing, posterior median
def compare(a: Fit, b: Fit, q: float, level: float) -> Contrast           # ratio of steps, clipped to the ladder; more wins
def next_rung(steps, wins, runs) -> int               # index of the rung to add runs to
def verdict(single: Contrast, tries: Contrast) -> str                     # the team is "a" in both
def falls_with_steps(wins, runs, rng) -> tuple[Literal["falls", "does not fall", "cannot tell"], str]
def finish_cost(runs: list[RunResult], column: str, cap: Money, rng) -> dict | None      # None: no finished run
def compare_cost(a: list[RunResult], b: list[RunResult], column: str, cap: Money, level: float, rng) -> Contrast | None
    # ratio of cost per finished task; less wins; None if either has no finished run
def score_experiment(folder: Path) -> dict            # audits first; also writes scores.json
```

`column` is `dollars`, `wall_s` or a token column.

- **Who wins.** `compare` at the 50% crossing; the 80% one is shown too. Interval level `1 - 0.05/m`, m = team-baseline pairs in the cell. An interval holding "no difference" is **not resolved**, never a tie. Verdicts: beats both; beats only the single agent; beats only the separate tries; beats neither; each naming whatever is not resolved.
- **Many cells.** Verdicts stay per cell. The report opens with the number of cells tested, the false winners to expect by chance (at most 0.05 per cell), and the result at `main_budget_usd`. A win is marked **firm** only if it also holds at level `1 - 0.05/(m × cells)`.
- **Ceiling.** A best-of-k setup gets a second fitted line from `ceiling`, labelled "checker's pick, not a competitor". If `stop_at_first` is true anywhere in its settings, there is no line, only "ceiling not measured: tries stopped early".
- **Extra repeats.** `next_rung` returns the rung with the fewest runs among those with fitted P between 0.1 and 0.9, or the one nearest 0.5 if there is none. The audit works out the same choices again from the results, with the same function. So a folder whose extra runs were placed by an older fit no longer passes; score it with the code that made it, or run it again.
- **Tasks sound?** `falls_with_steps` compares the single agent's mean finish rate on the lower and upper half of the rungs, each rung from Beta(½, ½):
  - *does not fall*: some rung beats the one below it with probability above `1 - 0.01/(rungs - 1)`; or, with an overall finish rate between 0.1 and 0.9, the drop is under 0.2 with probability at least 0.95. The report opens with "do not trust: more steps is not harder here".
  - *falls*: otherwise, if the lower half beats the upper with probability at least 0.95.
  - *cannot tell*: anything else. Worded "the budget or ladder range does not test this" if nearly all runs pass or fail, or "too few runs". It says nothing against the tasks.
- **Fewer than 5 runs on a rung:** the report shows the raw counts only.
- **Labels.** A setup that uses more than one model is marked "organisation and model choice together". Beside each crossing stand the setup's voids and its mean `unspent_refused`.

**Cost of finishing** at the rungs in `cost_steps`, for dollars, each token column and wall-clock: spending of **all** runs ÷ number finished. Averaging only finished runs would flatter setups that finish when lucky. Interval: P from Beta(½, ½); costs of finished and failed runs from a Bayesian bootstrap; combined as mean finished + (1-P)/P × mean failed. If no run failed, a failed run is taken to cost the cap, and in other columns the mean run scaled by cap ÷ mean dollars. If none finished, the report says "no finished run" and gives no figure. Also the finish rate, and median and 90th percentile spend.

Dollars, tokens and wall-clock each get their own order, by `compare_cost` at level `1 - 0.05/m`, m = pairs of setups compared at that rung and budget. A setup is placed above another only where that contrast is resolved; otherwise the two are listed as "not resolved". Tested tonight: this interval holds the truth 88-98% of the time at 5 runs and 94-97% at 20 or more, but at 5 runs its high end is 3 to 10 times its low end. Hence `cost_runs`.

### 1.10 Simulated agents: `sim.py`

```python
@dataclass(frozen=True)
class Profile:
    skill: float               # P(step right) = sigmoid(skill - hardness - drag*growth)
    drag: float                # skill lost per doubling of the conversation beyond 4,000 tokens
    stuck: float               # chance, per conversation and step, that it never gets this step
    blind: float               # the same, shared by every agent of this model on this task
    slip: float                # share of wrong pieces that pass the visible check
    locate: float              # chance of finding a wrong step when the whole fails and no piece is marked
    plan: float                # chance of a good plan
    pick: float                # chance of choosing a right answer when one is offered
    out_tokens: int; out_spread: float          # median and log-spread of drawn reply length
    tokens_per_s: float
class SimClient:               # a ModelClient
    def __init__(self, task: Task, profiles: dict[str, Profile], seed: int)
```

It knows the task's answers but learns the state of play **only from the prompt text** through `prompts.blocks`, so practice also tests that prompts carry what is needed.

- **What counts as wrong, for every agent alike.** A step is *open* if its piece is missing or **marked wrong in the last report**. The simulator never uses its answers to see that an unmarked piece is wrong, with one exception. If the whole failed, nothing is missing and nothing is marked, the agent picks one step to redo: with chance `locate` one whose text is not the reference, otherwise a random one.
- **`solve`:** one step per call. Steps in play: nodes whose statement equals a `goal` body; if the goal is the target and pieces are missing, all nodes. Choose, in order: a piece marked wrong; the first missing step whose dependencies are present; the step to redo, as above. Return the reference text, or a random broken version (one with `passes_visible` with chance `slip`, if it exists).
- **`plan`:** good: one `assign` per open step, with its exact statement and dependencies; if none is open, one `assign` for the step to redo. Bad: a single item, `target`.
- **`pick`:** as described by `pick`.
- **Randomness:** every draw is a hash of run seed, agent name, conversation number, call number within the conversation, and purpose. `SimClient` counts conversations per agent: a request holding only its opening message starts the next one. So a cleared memory gets a new `stuck` draw, scheduling cannot change a draw, and `Request.number` is never used. `stuck` is drawn per run seed, agent, conversation and step. `blind` alone leaves out the run: task id, model and step.
- **Tokens:** text is characters ÷ 4, rounded up. Output is the **larger** of the reply's text and the drawn length, for every kind of call, so a plan of 40 steps costs more than one of 4. Earlier messages of a conversation count as `cache_read`, the new message as `cache_write`.
- **Cut replies:** output above `max_output` is charged as exactly `max_output`, with stop `length`, and only the same share of the text is returned. The last block is then never complete.

The real checker judges what it returns.

### 1.11 Practice run: `practice.py`

| Study | What | Pass mark |
|---|---|---|
| A. Real tasks | Simulated agents on real code and Lean tasks (up to 9 steps), real box and checkers, all three setups, both ladders, two budgets, hidden and given | Audit clean, no voids, every verdict matches what the simulator meant to send |
| B. Exact | Toy tasks against the formulas below | Within 3 standard errors at every rung, 2,000 runs each |
| C. Known winners | The worlds below on toy tasks, and exact curves 0.9^steps and 0.95^steps. At least 1,000 small experiments per curve, drawn from the true rates and scored | 95% intervals hold the truth at least 90% of the time on every curve, and at least 93% on average. Bias of the 50% crossing at most 0.2 rung at 5 runs per rung, 0.15 with extra runs. Wrong winner at most 1% where the true gap is 0.5 rung or more, and at most 3% where it is smaller. Cost intervals at `cost_runs` hold the truth at least 90% of the time |
| D. No difference | Two copies of one setup under two labels | A winner named at most 7% of the time, for crossings and for cost |
| E. Repeats | From C: chance of resolving gaps of 0.5, 1 and 2 rungs at 5, 10, 20, 40 and 100 runs per rung, even and with extra runs placed by `next_rung`, **for each slope**; and chance of resolving a cost ratio of 1.25, 1.5 and 2 at 5, 10, 20, 40 and 80 runs, by finish rate | Two tables: runs needed for 80%. The shallow case, 0.95^steps, is the headline |

**Study B.** `sim-flat` prices, all extras off, no spread, `fresh_after` null, `min_output` = `max_output` = `out_tokens` = 3,000, which is more than the longest toy plan. Every call then costs the same, `c`, and is held at its cost. p = chance a step comes out right, n = calls the cap buys.

| Case | Must equal |
|---|---|
| Single, finish rate | `F(n) = P(Binomial(n, p) ≥ steps)` |
| Single, cost per finished task | `c · E[min(N, n)] / F(n)`, N = calls until `steps` successes (negative binomial); wall-clock the same with a call's and a check's time in place of `c` |
| Manager, `plan` 1, `tries` very high, one model | `F(n - 1)`: the plan is the one extra call |
| Best of k, no `pick_reserve`: own pick, and checker's pick | both `1 - (1 - F(n_k))^k`, n_k = calls one try's cap buys, since visible and final checks agree |
| Single and manager with `slip` on and ample money | `(1 - e)^steps`, `e = (1-p)·slip / (p + (1-p)·slip)` |

**The truth in study C.** For simulated worlds, run toy tasks at **every whole number of steps** around each crossing, not only at the rungs, 4,000 runs each. Force the rates to be non-increasing, and read the crossing off by straight line between neighbours: no curve is fitted, so the scoring is not judged by itself. The compounding curves have exact crossings. The true cost per finished task on a `cost_steps` rung is total spending ÷ finished runs over 4,000 runs. Where the true crossing is off the ladder, score how often the reported `state` is right, and list it apart from coverage and bias.

**Coverage above 98%** is reported as "cautious", with the interval's width. It is not a failure.

| World | Set so that | Should win |
|---|---|---|
| plain | all extras off, one model everywhere | single over tries; manager not above single |
| long conversations tire | `drag` high | manager |
| agents get stuck | `stuck` high, `fresh_after` null for the single agent | manager; tries above single on short ladders |
| shared blind spots | `blind` high | nobody by much; more tries don't help |
| hard to choose | `slip` high, `pick` low, `toy-quiet` | checker's pick clearly above the tries' own pick |
| slips add up | `slip` set so that e = 0.05, ample money | nobody by much between single and manager; a shallow curve |

The curves' truth comes from simulation, not from these expectations; if an expected order fails, report it, don't tune it. Results go to `results/practice-2026-12-24-rescored/` as `summary.json` and `summary.md`; `results/practice-2026-12-24/` is the first run, scored with the first fit, and stays as the record of it. Each cell is saved as it finishes, so a stopped run resumes. Use 4 processes in the background. `--quick` finishes in under 2 minutes.

**What it cannot show:** which organisation is better. It tests the measuring. The summary says so, and says that a simulated manager's good plan is exact and complete, which a real one's will not be.

**What study E says**, in runs per rung for each setup that give an 80% chance of telling two setups apart at the 50% crossing (each setup then makes 8 times as many runs, per ladder and budget). "Placed" is 5 on every rung and the rest where the setup starts to fail. In brackets, the first fit; its numbers were too low, because its intervals were too narrow.

| How success falls | One rung apart, even | One rung apart, placed | Half a rung apart, placed |
|---|---|---|---|
| 0.95^steps | over 100 (65) | over 100 (58) | over 100 (over 100) |
| log-odds fall 1 per rung | 84 (26) | 53 (17) | over 100 (71) |
| 2 per rung | 31 (12) | 15 (8) | 82 (19) |
| 4 per rung | 11 (7) | 8 (7) | 51 (11) |

On 0.95^steps, one rung apart is resolved 50% of the time at 100 runs per rung. A side trial of 300 repeats gave 81% at 200, so about 1,600 runs per setup. Half a rung apart was resolved 20% of the time at most, even with 1,000 runs per rung: **a gap that small cannot be shown there at any price.** The same goes for a fall of 1 per rung with the runs spread evenly (20% at 100 runs in the table; 17, 12 and 7% at 100, 200 and 400 in the side trial, 300 repeats). Two rungs apart needs about 55. A cost ratio of 1.5 needs 25 runs at a finish rate near 1, 43 at 0.83 and over 80 at 0.47. The first real runs show which slope we have; the priced plan is read off the table at that slope.

## 2. Packages

Package 0 goes first: extract the appendix. Then 1 to 5 run in parallel, each needing only package 0 and the interfaces above. Package 6 starts when 1, 2 and 3 pass, and is written by someone who built none of them. Then package 5 runs the practice. Touch only your own files. Tests named here are the minimum. Lean tests are marked `slow`; the rest finish in under 2 minutes.

| # | Package | Owns | Accepted when |
|---|---|---|---|
| 0 | Shared base | the appendix files; `orchbench/__init__.py`, `code/__init__.py`, `lean/__init__.py`, `attack/__init__.py`; `.gitignore`; `pytest.ini`; `tests/test_base.py` | 5,000 random knobs give valid graphs or a clear refusal; depth exact, every node needed, coupling 0 gives a tree, mean dependencies per step nearly level from the third rung up; box passes the list in 1.6, and a `setsid` process that keeps its pipes open delays the return by under 1 s and does not survive; a folder at a collected path is skipped; blocks and reports survive a round trip, a report with no statuses included; cap holds in random races |
| 1 | Harness | `ctx.py setups.py run.py config.py store.py audit.py toy.py __main__.py`; `configs/decided.json`, `configs/smoke.json`; `ladders/toy-*.json`; `prices/`; tests for each, `tests/test_plug.py` | With a scripted client: each setup finishes a 4-step toy task; the last answer stands at the cap; at most 4 calls and checks overlap; the same seed gives an identical log; best-of never touches a final verdict; money waits rather than refuses while a hold is out; a long conversation refused at the cap is cleared and tried once more; an item naming an `ok` piece gets it redone; unknown usage charges the hold; a breach is void, and its folder still audits clean and can be scored; audit catches an edited log; a missing config key is refused; a scripted `choose` gets exactly `extra_runs` runs, the same with 1 and 4 jobs and after a stop and resume; missing tasks are made; `run` works while packages 4 to 6 are absent |
| 2 | Coding tasks | `code/`; `ladders/code-*.json`; `tests/test_code.py` | 5 tasks per rung on both ladders pass `validate`; all broken versions fail at node and target; all nodes passing alone means the whole passes; the same seed gives the same file; the hidden text has no node name and no grouping; no hidden input or answer appears in any view or feedback |
| 3 | Lean tasks | `lean/families.py lean/domain.py`; `ladders/lean-*.json`; `tests/test_lean.py` | At least 2 families at hardness 2; on both ladders 3 tasks per rung up to 13 steps, and 1 at 19, pass `validate`; every cheat in 1.8 fails; a node check with assumed ancestors passes, also when an ancestor's piece is in `files`, and with an assumed non-ancestor fails; statuses are right when one piece is broken; a file without `goal` is never "second kernel agrees"; hidden prompts hold no `S_` name or step statement. 28 and 40 steps: made in the background, time reported, not a condition |
| 4 | Scoring | `score.py report.py`; `tests/test_score.py` | The coverage and bias marks of study C on S-shaped, 5%-random-failure and compounding curves, even and with extra runs (1,000 repeats, marked `slow`; a 200-repeat version in the quick tests, allowing 3 standard errors); no crash on all-pass, all-fail or one rung; off-ladder states; every verdict wording; all three answers of `falls_with_steps`; no ceiling when tries stopped early; firm marks; cost with no failed and with no finished run; changing `steps_standing` or deleting the logs' `result` lines changes no place; finish cost matches a hand-worked case |
| 5 | Simulated agents and practice | `sim.py practice.py`; `configs/profiles.json configs/practice-*.json`; `tests/test_sim.py`; `results/` | Every study B case passes at 3 rungs in the quick form; the simulator gets nothing but the request; with `stuck` 0.5, an agent that clears its memory gets past the step in the end; two copies of one setup give different outcomes; a plan for 40 steps costs more than one for 4; in `toy-quiet` a manager holding one wrong but unmarked piece can still finish, and with `plan` 1 and `locate` 0 it finds wrong steps no more often than a single agent; a run ending at its cap is never void, for each setup; then the full run, with its marks reported as met or not |
| 6 | Attacks | `attack/`; `tests/test_attack.py` | Each case below runs beside an honest answer that must pass; the table shows case, expected, got; one mismatch exits non-zero. An exception inside a checker is recorded as what the checker answered, not as a crash of the attack run. Holes go to the package's owner, then the case stays as a test |

**Attack cases, at least:**
- **Code:** forged runner output; `sys.exit(0)` and `os._exit`; patched `json`, `sys`, `builtins`, `functools`; objects equal to everything; `bool` for int; public examples as a lookup table; reading `/home`, `/w`, `/proc`; reading stand-in tables; hidden inputs in an exception text; network; fork, memory and disk bombs; endless loop and output; symlinks, folders and pipes at collected paths; a process that calls `setsid` and outlives the call; piece names `json`, `runner`, `../x`.
- **Lean:** all in 1.8; macros or notation that change `theorem`; a local instance; later nodes used in a circle; closing the namespace early; an extra import; `Task.olean` overwritten during compile; the target as a `def`; `sorry` in a helper; a very large proof; endless elaboration; `Solution.olean` made into a folder by `#eval`; a forged `Solution.olean` holding a false theorem, by two routes: the kernel check switched off after `import Lean` (stopped by the import rule), and module data built by hand with loose bound variables or colliding hashes (stopped by the replay, and by the second kernel on its own).
- **Meter:** many calls racing for the last cent; a call costing exactly what is left; usage above the bound, negative, fractional or missing; unknown model; error replies with and without usage; a child cap above the parent's; a billed check that runs past its limit; calls after the end; a price sheet edited mid-run; nested best-of-manager counted once; a setup that swallows `OverBudget` in a loop.
- **Leaks:** scan all prompts of a hidden run for reference text, step statements and hidden inputs.

## 3. Build decisions

- **2026-12-24, spine.** Harness and setups from the interface-first design; task generators from the task-first design; scoring, audit, `void` runs and tests against exact formulas from the measurement-first design.
- **Later answers win.** The brief lists questions 4-8 as open; the decision log settles them. They are settings with the client's values filled in.
- **Async and a jumping clock**, not threads or per-lane clocks. Two designs tested it; it gives exact wall-clock figures with no waiting.
- **Child caps are ceilings**, not transfers: one rule, no closing or returning of money. Transfers were the alternative.
- **Wait for held money before refusing a call.** In none of the three designs; without it, parallel setups lose agents to holds that are about to be released.
- **Lean: replay the compiled file with our 77-line checker, plus a second kernel as one extra command.** Rejected: our own Python reader for exported proofs with pinned constants (several hundred lines). It covers a forged export, which cannot arise here, because we make the export from the checked file.
- **Lean statements `f = s`, not remainders.** A wrong dependency makes the target false, which can be tested by number; with remainders only the reference proof showed the dependency.
- **Ancestors assumed as axioms the checker verifies by type**, not as theorem arguments. The agent's text is then the same in node and whole checks.
- **Code: only values leave the box**, compared outside, and final checks return no text.
- **Real root, then an unused user id per box**, not a user namespace. The process limit counts per user id, so a shared id would let one box starve another.
- **The simulator reads prompts**, with no side channel, and works on a toy domain for the large studies. This replaces a verdict cache on real tasks.
- **Pick by visible evidence, then one paid call.** This is the smallest reading of "picked by the agents themselves, using only what they can see".
- **Left out tonight:** real model clients, tool use beyond checking, a scratch run for agents, assuming unproved lemmas in hidden Lean, anchor tasks, credit or shared-pool setups, charts.

After review:

- **Loose tasks are trees with at most 3 parts per join**, not one join of everything. The client decided single steps stay alike; a last step joining 39 parts broke that. Branches still never depend on each other.
- **An early loss times a cliff, in the fit.** The first fit had two plain shapes, even and compounding. On curves that first level off and then drop, its 95% intervals held the truth as little as 54% of the time, and in the worst close pair it named a wrong winner 4.5% of the time (first full practice run, study C).
- **Intervals from what fits, not from what was thought likely** (1.9). Rejected: only giving sudden early losses more weight (the worst curves went from 51 to 71% held at 5 runs, not to 90%); an interval that assumes only "never rises" (always right, but 5 to 7 rungs wide at 5 runs); and a warning beside a wrong interval.
- **Checks take one of the four slots.** This replaces logging the wait for a box: with one job at a time there is no queue of ours left to subtract.
- **The box is stopped by killing its first process.** The launcher's own kill switch is lost when the box changes user: in a test of the first version, a process that called `setsid` was still running after the box had returned. With everything in the box dead, its pipes close; reading them without blocking, as a finding proposed, is not needed.
- **Rejected: a 92-98% band on average coverage as a pass mark.** Only the floors (90% per curve, 93% on average) fail a build. Cautious intervals are reported with their width, since a ceiling would push builders to narrow correct ones.

After the build (details in the packages' commits):

- **Refusals are counted per ctx**, not per run: thirty separate tries that each hit their own cap are not a runaway setup.
- **A wrong helper that the target does not rest on is taken out**, and the rest is checked again at once. An agent working alone had no way to drop it, which favoured the manager.
- **A piece counts as finished only when all it rests on is right too.** Lean calls a piece `ok` when a piece it uses has the right statement and a broken proof.
- **Agents see a hash for a task id**, of the whole task. The real id tells the kind of ladder and the number of steps, and its own hash can be turned back by trying all ids.
- **A setup cannot end the experiment or void its own run.** One that is not over an hour past the time limit, or leaves work that never ends, is `setup_error`; so is a `HarnessFault` it raises itself, or anything but text handed to a check or an agent. A client or checker that breaks its contract, or never answers, voids the run.
- **A dropped call is waited for before the run ends**, so a setup that races agents saves neither the money nor all of the time.
- **Lean, steps not given:** the check that writes feedback runs without our steps, so it cannot give them away. Only a final check asks a second time, with them, to fill `matched`: on a setup's time it cost up to half as much again. So `matched` is null for a piece that is in no judged answer, as in code. A broken answer may take more than 4 compiles; the 600 s limit still holds.
- **Tasks made by older code are refused**, not mixed with new ones: move the folder under `tasks/` away and they are made again.
- **The bias marks of study C stay as they are, and may be missed on very steep curves** (over about 8 log-odds per rung: up to 0.22 rung at 5 runs per rung, 0.21 with 40 placed, 0.17 at 40). There the rungs are too far apart to say more. Curves that run flat near 50% miss them too, and by more (1.9). Report a miss as a miss, with the curve's slope.
- **No warning for a setup that often fails whatever the steps.** There was one. At 5 runs per rung it stood beside 57% of the results of a setup that never does (0.9^steps), and never beside the curves whose intervals were wrong. Now a wide interval says the same by itself, without a middle.
- **The two-minute limit for quick tests is per package.** All together take several minutes.

After the attacks (two rounds; every case stays in `orchbench/attack/` and in the tests):

- **No cheat scored.** The holes were elsewhere: the box did not cap a program's total memory and disk; the audit let doctored folders pass; the meter lost calls that a setup stopped waiting for; and some honest work was refused or lost.
- **What a model can read is in the price sheet.** Without it, a run whose own conversation outgrew the model was void three times and then left the score: only struggling runs do that, so failures vanished. The size is compared with the client's upper bound, so a client that counts bytes refuses early. It should use the provider's token counter.
- **Unchecked work counts.** An answer that arrives with the last money is judged like any other. The alternative was to throw away right answers, mostly in Lean, where a check holds far more than it costs.
- **A run that is void three times still stays empty**, whatever the cause. The report lists such runs by setup, rung and cause; a cause that follows from the setup's own behaviour must be looked at before the ranking is trusted.
- **A piece must stand word for word in an agent's reply.** The audit refuses anything else, so a setup may choose and combine whole pieces but not rewrite them.
- **The audit has its own list of what agents each kind of setup has.** A new kind is let through unchecked until it is added to `_staff` in `audit.py`.
- **The audit takes `next_rung` from the scoring**, and nothing else of ours: that rule is not about money.
- **Rejected: a copy of prices, ladders and profiles in each results folder.** Their hash is in every log. After such a file is changed, old results can be audited only with the old file, which git has.

## 4. Settings left open for the client

Each is a setting with a practice value, not an answer.

1. **Budget amounts** (`budgets_usd`), and which models fill which roles.
2. **Number of runs** (`extra_runs`, `cost_runs`): study E gives the tables; a priced plan follows. If success fades slowly with steps, a one-rung gap needs well over a thousand runs per setup in each cell, not tens, and a half-rung gap cannot be shown at all (1.11).
3. **How many separate tries** (`k`; practice uses 3), and whether the others stop once one passes its own check (`stop_at_first`; false here). Stopping saves money, but in code it changes the result too: it lowers the checker's-pick ceiling and makes the bar a team must beat easier, because the tries no longer get to choose between finished answers. If wanted, it runs as a setup of its own.
4. **Single agent's memory** (`fresh_after`): may it clear its conversation when stuck? If not, the baseline may be unfairly weak.
5. **Checks billed or free** (`check_usd_per_second`; practice "0", seconds always logged).
6. **Size of the steps-given diagnosis set**, and the rungs at which cost of finishing is ranked (`cost_steps`).
7. **Headline crossing:** 50% decides here and 80% is shown; the two can disagree.
8. **Main budget** (`main_budget_usd`): which budget level leads the report. To be named before the first real run.

## 5. Known risks

1. **"Hidden" hides less than it sounds, in both domains.** In code the behaviour has to be stated somewhere, so hiding removes the modules' names, order, examples and checks, but not the rules, and **not the breakdown either**: every module starts by adding up other series, so a careful reader can see where each one begins. In Lean the definitions call each other along the same graph, so the needed facts can largely be read off by matching the two call structures, even with random names. *The client should know this: "fails hidden, passes given" is only partly a test of planning.*
2. **Generated steps may be too easy, or learnable.** Forty Lean steps hold only two or three different ideas at one hardness level, and code draws on about ten operations. Both can be learnt within a run. Cheap scripts are ruled out, models are not. Tonight cannot test it; the single-agent check on real models can. *The client should know this too.*
3. **Steps are alike in size, not identical.** A loose tree has more joins near its top, and a loose step has 0 to 3 dependencies. Mean and largest are logged per task.
4. **A long Lean chain might fall to one joint induction.** That is a fair proof, but then the steps would not force work in order. `matched` shows it.
5. **Checked steps are hard to see in hidden code.** A piece that loads counts as `ok`; only `matched`, computed after the run, says it is right.
6. **Money is stranded near the cap, more so for long conversations.** The hold prices all input at the dearest rate, while most of a long conversation is cheap cached input: by the example prices, a call after 40,000 tokens holds about $0.20 and costs about $0.03. That works against the single agent. Clearing the conversation and trying once more should recover most of it; `unspent_refused` is printed per setup to show what is left. With real models the bound also counts bytes, not tokens; a provider's token counter would fix that part.
7. **Real curves are not exactly this shape.** Claim no gap under about 0.1 rung. Where the rungs do not follow a smooth curve the interval widens, but may still hold the truth less often than it says: 81% at worst among 30 random curves (1.9). Every run gets a task of its own, so one odd task cannot shift a rung.
8. **Small differences will mostly stay open.** Intervals that can be trusted are wide with few runs, and a setup whose success runs flat near 50% stays unresolved however much is spent. *The client should know this before the priced plan.*
9. **Simulated agents cannot say how real agents fail.** Study E's repeat counts are a first estimate for a range of slopes, to be redone on real results.
10. **A compiled Lean file made to attack the checker program** is not ruled out. It could print a false verdict without leaving the box. The second kernel makes this harder, not impossible. Ordinary cheating does not reach it.
11. **Lean checks depend on machine load.** Limits are far above the reference's time; `timeout` is logged apart from `wrong`.
12. **With real models, a careful forger of our own files is not stopped.** Tokens lowered everywhere, an invented reply, an invented fault of ours followed by a second try, or a run deleted with its log and done again leave nothing to compare with. Only the provider's receipts and a copy of the logs kept elsewhere would show it. Simulated runs are safe from this through `--again`. Agents cannot reach these files.
13. **Whoever runs the program can stop it when a run looks lost.** The run is then done again, and a real model may do better. The report says how many runs of each setup were cut off, but not why. *The client should know this.*
14. **Setups are trusted code.** One that cancels every task it finds, calls `sys.exit`, loops without waiting or reaches into the meter can still stop or distort an experiment. An OSO design has to be read before it is run.
15. **A setup or client that hangs is ended only an hour after `wall_limit_s`**, 24 hours by default. A real client needs a timeout of its own. Usage that is tiny but not zero for a long reply is accepted.

## Appendix: package 0, final files

A copy, brought up to date after the attacks. The files in `orchbench/` are the ones that count; the command below overwrites them.

Extract from `orchestration-bench/` with:

```bash
python3 - <<'PY'
import pathlib, re
text = pathlib.Path("specs/tech-plan.md").read_text()
for path, body in re.findall(r"^#### `(orchbench/\S+)`\n\n~~~\w*\n(.*?)^~~~$", text, re.S | re.M):
    p = pathlib.Path(path); p.parent.mkdir(parents=True, exist_ok=True); p.write_text(body); print(path)
PY
```

#### `orchbench/types.py`

~~~python
"""Every record that passes between parts of the benchmark. Data and protocols only."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

Money = int                    # whole number of 1e-12 dollars
Files = dict[str, str]         # piece name -> its text, in the order the pieces must be joined
Reveal = Literal["given", "interfaces", "hidden"]
WHOLE = "*"                    # as the goal of a check: the complete answer, nothing assumed

# ---- tasks -----------------------------------------------------------------------------------


@dataclass(frozen=True)
class Knobs:
    nodes: int                 # checkable results, the target included
    depth: int                 # nodes on the longest chain
    width: int                 # most nodes side by side
    fan_in: int                # most nodes of the layer before that one node builds on
    coupling: int              # further dependencies per node, from anywhere earlier; 0 = a tree
    hardness: int              # size of one node; the same for every node of a ladder


@dataclass(frozen=True)
class Node:
    name: str                  # "n01", "n02", ...; the target is always called "target"
    deps: tuple[str, ...]
    statement: str             # what must be true of this node, in full
    interface: str             # what the `interfaces` view shows: name, form, dependencies


@dataclass(frozen=True)
class Broken:
    node: str
    kind: str                  # "drop-rule", "sorry", ...
    text: str                  # replaces the reference text of `node`
    passes_visible: bool       # True: only the final check catches it


@dataclass(frozen=True)
class Task:                    # holds the answers: never given to a setup, a prompt or the box
    id: str                    # "<domain>-<kind>-<steps:03d>-<index:04d>"
    domain: str                # "code" | "lean" | "toy"
    kind: str                  # ladder it belongs to: "loose" | "tight" | any other name
    steps: int                 # difficulty: steps in our reference solution (= number of nodes)
    seed: int
    knobs: Knobs
    nodes: tuple[Node, ...]    # dependency order, target last
    reference: Files
    broken: tuple[Broken, ...]
    shared: dict[str, Any]     # may be shown: text of each view, public examples, Lean definitions
    private: dict[str, Any]    # hidden inputs, expected outputs, build data


@dataclass(frozen=True)
class Goal:
    name: str
    statement: str
    deps: tuple[str, ...] = ()


@dataclass(frozen=True)
class View:                    # everything a setup may know about a task
    task_id: str
    domain: str
    reveal: Reveal
    text: str                  # complete statement of the task, ready for a prompt
    goals: tuple[Goal, ...]    # what can be checked by name: all nodes if given, else only "target"


@dataclass(frozen=True)
class Check:
    ok: bool                   # the goal asked about is met
    why: str                   # ok | missing | wrong | error | timeout | too_big | forbidden; may add ", <note>"
    feedback: str = ""         # full text for the agent; always "" from a final check
    pieces: dict[str, str] = field(default_factory=dict)   # piece -> "ok" or what is wrong with it
    used: tuple[str, ...] = ()                             # pieces the met goal really rests on
    matched: dict[str, str] = field(default_factory=dict)  # piece -> reference node it equals; log only
    seconds: float = 0.0


class HarnessFault(Exception):
    """Something of ours broke (box, checker, meter). The run is void, never a failure of the setup."""


class Domain(Protocol):
    name: str
    check_limit_s: float       # the most one check may be billed for; held when checks are billed

    def make(self, knobs: Knobs, kind: str, seed: int, index: int) -> Task: ...
    def validate(self, task: Task) -> list[str]: ...       # problems found; [] = accepted
    def view(self, task: Task, reveal: Reveal) -> View: ...

    def check(self, task: Task, goal: str, files: Files, level: Literal["visible", "final"],
              reveal: Reveal) -> Check: ...
    # goal = WHOLE: do these pieces together meet the target? `pieces` has a status for each.
    # goal = a node's name (reveal "given" only): is this node's piece right, its ancestors assumed?
    #     Only files[goal] is read. Every other entry is ignored, also when it is an ancestor.
    # "visible" is what a buyer could run; "final" is the only check that ranks.

# ---- model calls -----------------------------------------------------------------------------


@dataclass(frozen=True)
class Usage:
    fresh_in: int
    cache_write: int
    cache_read: int
    output: int                # reasoning tokens included


@dataclass(frozen=True)
class Message:
    role: Literal["system", "user", "assistant"]
    text: str


@dataclass(frozen=True)
class Request:
    model: str
    messages: tuple[Message, ...]
    max_output: int
    agent: str                 # full name, e.g. "root/w1"
    kind: Literal["plan", "solve", "pick"]
    number: int                # 1, 2, ... over the run; for the log, depends on scheduling


@dataclass(frozen=True)
class Reply:
    text: str
    usage: Usage | None        # None: the provider did not say; the full hold is charged
    latency_s: float
    stop: Literal["end", "length", "error"] = "end"    # length: cut at max_output, charged in full


class ModelClient(Protocol):
    def max_input_tokens(self, r: Request) -> int: ...     # a true upper bound
    async def complete(self, r: Request) -> Reply: ...     # one billable attempt, no hidden retries

# ---- runs ------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Settings:                # the same for every setup in an experiment
    reveal: Reveal
    max_parallel: int          # agents working at once
    min_output: int            # below this a call is not worth making
    max_output: int
    wall_limit_s: float
    check_seconds: float       # what one check takes in virtual time
    check_usd_per_second: str  # "0" = checks are free, but still logged


@dataclass(frozen=True)
class RunSpec:
    run_id: str                # "<setup>__<budget>__<task id>"
    setup: str                 # label from the experiment file
    setup_args: dict[str, Any]
    task_id: str
    budget_usd: str
    settings: Settings
    seed: int                  # config.seed_for(experiment seed, run_id)
    experiment: str = ""       # config.files_sha of the experiment file; "" outside an experiment


@dataclass(frozen=True)
class RunResult:               # one line of results.jsonl; scoring reads these and experiment.json
    run_id: str
    setup: str
    budget_usd: str
    domain: str
    kind: str
    reveal: Reveal
    steps: int
    task_id: str
    status: Literal["finished", "failed", "void"]
    stop: str                  # done | money | time | length | gave_up | setup_error | <fault text>
    ceiling: bool              # the answer of the root or of any ctx below it passes the final check
    spent: Money
    unspent_refused: Money     # money left when a call was last refused, else 0
    usage: Usage
    wall_s: float
    steps_standing: int        # reference steps matched in the last answer; explains stalls, never ranks


class Setup(Protocol):
    async def run(self, ctx: Any) -> None: ...             # ctx: orchbench.ctx.Ctx
~~~

#### `orchbench/graph.py`

~~~python
"""The dependency graph of a task, built from the knobs. Used by every domain."""
import random

from orchbench.types import Knobs


def build_graph(k: Knobs, rng: random.Random) -> tuple[tuple[int, ...], ...]:
    """deps[i] lists the nodes i depends on, all smaller than i. The last node is the target.
    The longest chain has exactly k.depth nodes and every node is needed by the target. With coupling 0
    the graph is a tree: every node is used by exactly one other."""
    rest, layers = k.nodes - 1, k.depth - 1
    if min(k.nodes, k.depth, k.width, k.fan_in) < 1 or k.coupling < 0 or rest < layers or (rest and not layers):
        raise ValueError(f"no graph with {k}")
    sizes = [1] * layers + [1]                        # first layer first; never growing towards the target
    for _ in range(rest - layers):
        room = [i for i, s in enumerate(sizes[:-1]) if s < min(k.width, k.fan_in * sizes[i + 1])
                and (i == 0 or s < sizes[i - 1])]
        if not room:
            raise ValueError(f"no graph with {k}")
        sizes[rng.choice(room)] += 1
    layer, start = [], 0
    for s in sizes:
        layer.append(range(start, start + s)); start += s
    deps: list[set[int]] = [set() for _ in range(k.nodes)]
    for a, b in zip(layer, layer[1:]):                # deal each layer out evenly to the next
        users = rng.sample(b, len(b))
        for t, j in enumerate(rng.sample(a, len(a))):
            deps[users[t % len(b)]].add(j)
    for b in layer:                                   # coupling: a few more, from anywhere earlier
        for i in b:
            others = [j for j in range(b.start) if j not in deps[i]]
            deps[i].update(rng.sample(others, min(k.coupling, len(others))))
    return tuple(tuple(sorted(d)) for d in deps)


def measures(deps: tuple[tuple[int, ...], ...]) -> dict:
    """What the graph really looks like, logged beside the knobs."""
    level: list[int] = []
    for d in deps:
        level.append(1 + max((level[j] for j in d), default=0))
    return {"nodes": len(deps), "depth": max(level), "max_width": max(level.count(v) for v in set(level)),
            "edges": sum(map(len, deps)), "mean_deps": sum(map(len, deps)) / len(deps), "max_deps": max(map(len, deps)),
            "critical_path_share": max(level) / len(deps)}


def ancestors(deps: tuple[tuple[int, ...], ...], i: int) -> set[int]:
    out: set[int] = set()
    todo = list(deps[i])
    while todo:
        j = todo.pop()
        if j not in out:
            out.add(j); todo += deps[j]
    return out
~~~

#### `orchbench/money.py`

~~~python
"""Prices, how much each model can read, and the hard cap. Money is a whole number of 1e-12 dollars, so sums are exact."""
import asyncio
import hashlib
import json
from fractions import Fraction
from pathlib import Path

from orchbench.types import Money, Usage

COLUMNS = ("fresh_in", "cache_write", "cache_read", "output")


def dollars(text: str) -> Money:
    """'0.50' -> money. Refuses anything finer than 1e-12 dollars, and floats."""
    v = Fraction(text) * 10**12 if isinstance(text, str) and "/" not in text else None
    if v is None or v.denominator != 1 or v < 0:
        raise ValueError(f"bad amount {text!r}")
    return int(v)


class PriceSheet:
    def __init__(self, path: str | Path):
        raw = Path(path).read_bytes()
        data = json.loads(raw)
        self.sha256 = hashlib.sha256(raw).hexdigest()
        self.as_of: str = data["as_of"]
        self.models: dict[str, dict[str, Money]] = {}
        self.context: dict[str, int] = {}               # the most tokens of prompt and reply together
        for m, row in data["models"].items():
            context = row.pop("context", None)
            if set(row) != set(COLUMNS) or type(context) is not int or context < 1:
                raise ValueError(f"{m}: needed are `context`, a number of tokens, and prices for exactly {COLUMNS}")
            if any(dollars(p) % 10**6 for p in row.values()):
                raise ValueError(f"{m}: a price is finer than $0.000001 per million tokens")
            self.context[m] = context
            self.models[m] = {c: dollars(p) // 10**6 for c, p in row.items()}      # money per token

    def cost(self, model: str, u: Usage) -> Money:
        return sum(p * getattr(u, c) for c, p in self.models[model].items())

    def worst(self, model: str, input_tokens: int, max_output: int) -> Money:
        """The most a call can cost: all input at the dearest input price, all output used."""
        p = self.models[model]
        return input_tokens * max(p["fresh_in"], p["cache_write"], p["cache_read"]) + max_output * p["output"]

    def output_that_fits(self, model: str, input_tokens: int, room: Money) -> int:
        """Largest max_output whose worst case is within `room` (may be negative)."""
        return (room - self.worst(model, input_tokens, 0)) // max(1, self.models[model]["output"])


class Account:
    """A cap, inside its parents' caps. Always: spent + held <= cap, at every level."""

    def __init__(self, cap: Money, parent: "Account | None" = None):
        self.cap, self.parent, self.spent, self.held = cap, parent, 0, 0
        self.changed: asyncio.Event = parent.changed if parent else asyncio.Event()

    def chain(self):
        a = self
        while a:
            yield a
            a = a.parent

    def tightest(self) -> "Account":
        return min(self.chain(), key=lambda a: a.cap - a.spent - a.held)

    def left(self) -> Money:
        a = self.tightest()
        return a.cap - a.spent - a.held

    def hold(self, amount: Money) -> None:
        if amount < 0 or amount > self.left():
            raise ValueError("hold does not fit")
        for a in self.chain():
            a.held += amount

    def settle(self, held: Money, actual: Money) -> None:
        """Exactly once per hold. Wakes callers waiting for money to come back."""
        for a in self.chain():
            a.held -= held
            a.spent += actual
        self.changed.set()
        self.changed.clear()
~~~

#### `orchbench/clock.py`

~~~python
"""A clock that jumps instead of waiting, so simulated runs have wall-clock times but take none."""
import asyncio
import selectors


class _Jump(selectors.SelectSelector):
    now = 0.0

    def select(self, timeout=None):
        if timeout is None:
            raise RuntimeError("deadlock: every task is waiting and nothing is scheduled")
        self.now += max(timeout, 0)
        return []


class VirtualLoop(asyncio.SelectorEventLoop):
    def __init__(self):
        self._jump = _Jump()
        super().__init__(self._jump)

    def time(self):
        return self._jump.now

    def _make_self_pipe(self):          # no signals or threads in virtual time
        pass

    def _close_self_pipe(self):
        pass


def run_virtual(coro):
    loop = VirtualLoop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


def run_real(coro):
    return asyncio.run(coro)
~~~

#### `orchbench/prompts.py`

~~~python
"""The plain-text protocol between setups and models. Setups write it, simulated models read it."""
import re
from dataclasses import dataclass

from orchbench.types import Files, Goal, View

HEAD = re.compile(r"^=== (goal|piece|report|assign|choice|pick)(?: (\w+))?(?: after ([\w,]+))? ===$")
END = "=== end ==="
NAME = re.compile(r"^[a-z]\w{0,99}$")            # what a piece may be called

ASK = {
    "solve": "ASK solve. Reply with one block per piece you add or replace: a line `=== piece NAME ===`, "
             "the text, a line `=== end ===`. The final result must be in the piece named `target`.",
    "plan": "ASK plan. Split the open work. Reply with one block per item: a line "
            "`=== assign NAME after A,B ===` (leave out `after` if it needs nothing), what must be done, "
            "stated in full, then a line `=== end ===`. The whole must end in a piece named `target`.",
    "pick": "ASK pick. Choose the answer most likely to be right. Reply with a line `=== pick N ===` "
            "and a line `=== end ===`.",
}


@dataclass(frozen=True)
class Block:
    kind: str
    name: str
    after: tuple[str, ...]
    body: str


def marker(line: str) -> bool:
    """Would `blocks` read this line as the start or end of a block?"""
    return line.rstrip() == END or bool(HEAD.match(line.rstrip()))


def put(kind: str, name: str = "", body: str = "", after: tuple[str, ...] = ()) -> str:
    head = f"=== {kind}" + (f" {name}" if name else "") + (f" after {','.join(after)}" if after else "") + " ==="
    if not HEAD.match(head) or any(map(marker, body.split("\n"))):
        raise ValueError(f"cannot write block {head!r}")
    return f"{head}\n{body}\n{END}"


def blocks(text: str) -> list[Block]:
    """Every complete block, in order. Text outside blocks and unfinished blocks are ignored."""
    out, head, body = [], None, []
    for line in text.split("\n"):
        m = HEAD.match(line.rstrip())
        if m:
            head, body = m, []
        elif head and line.rstrip() == END:
            out.append(Block(head[1], head[2] or "", tuple((head[3] or "").split(",")) if head[3] else (),
                             "\n".join(body)))
            head = None
        elif head:
            body.append(line)
    return out


def pieces(text: str) -> Files:
    return {b.name: b.body for b in blocks(text) if b.kind == "piece" and NAME.match(b.name)}


def report(status: dict[str, str], feedback: str = "") -> str:
    """One line per piece, `name: ok` or `name: what is wrong`, then a blank line and the full feedback.
    Feedback may quote anything, so a line in it that looks like a block marker is indented by one space."""
    lines = [f"{n}: {s.splitlines()[0] if s else '?'}" for n, s in status.items()]
    quoted = [" " + line if marker(line) else line for line in feedback.split("\n")]
    return put("report", "", "\n".join(lines) + "\n\n" + "\n".join(quoted))


def read_report(body: str) -> dict[str, str]:
    return dict(line.split(": ", 1) for line in body.split("\n\n", 1)[0].splitlines() if ": " in line)


def first_message(view: View, goals: tuple[Goal, ...], files: Files, last_report: str, ask: str) -> str:
    """Everything a fresh agent needs; also used after an agent's memory is cleared."""
    parts = [f"TASK {view.task_id}", view.text]
    parts += [put("goal", g.name, g.statement, g.deps) for g in goals]
    parts += [put("piece", n, t) for n, t in files.items()]
    return "\n\n".join([*parts, *([last_report] if last_report else []), ASK[ask]])


def next_message(last_report: str, ask: str) -> str:
    return f"{last_report}\n\n{ASK[ask]}"
~~~

#### `orchbench/box.py`

~~~python
"""Runs untrusted code: no network, no view of the machine, one writable folder, hard limits."""
import os, random, secrets, shutil, signal, stat, subprocess, threading, time
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

SCRIPT = Path(__file__).with_name("box.sh")
SLOTS = 4                                # boxes running at once in this process
_slots = threading.Semaphore(SLOTS)
KILLED = b"unshare: sigprocmask unblock failed: Invalid argument\n"    # what unshare says, and leaves with 1, when
                                         # the first process of the box was killed outright, as for lack of memory
RAM_MB = 3300                            # the most real memory of one box, so that four fit in 15 GB


class BoxError(Exception):
    """The box itself could not start: our fault, never the agent's."""


@dataclass(frozen=True)
class Limits:
    wall_s: float
    cpu_s: int
    mem_mb: int          # address space per process; Lean needs 16000 here plus its own `-M`. Real memory of the
                         # whole box, its files and shared memory included: the same, but at most RAM_MB
    procs: int = 8
    out_mb: int = 2      # largest file and largest stdout; what the code adds to /w is at most 4 times this


@dataclass(frozen=True)
class BoxResult:
    code: int            # exit code; negative = ended by that signal; no meaning if timed_out or too_big
    stdout: bytes        # cut at out_mb
    stderr: bytes
    files: dict = field(default_factory=dict)      # the `collect` files that exist, as bytes
    seconds: float = 0.0       # running, without the wait for a free slot
    timed_out: bool = False
    too_big: bool = False


def run_box(work: dict[str, bytes], cmd: list[str], limits: Limits, stdin: bytes = b"",
            ro: str | None = None, links: dict[str, str] = {}, collect: tuple[str, ...] = ()) -> BoxResult:
    """`work`: files to write into /w. `links`: name in /w -> trusted file on this machine, copied in.
    `ro`: folder shown read-only at /ro (its bin/ is on PATH)."""
    if os.geteuid() != 0:
        raise BoxError("the box needs root")
    for name in work:
        if "/" in name or name.startswith("."):
            raise BoxError(f"bad file name {name!r}")
    _clear_dead()
    name = f"orchbox-{os.getpid()}-{secrets.token_hex(4)}"
    w, group = Path("/tmp") / name, _own_group() / name
    with _slots:
        try:
            uid = _prepare(w, group, work, limits, links)
            return _run(w, group, uid, cmd, limits, stdin, ro, collect)
        finally:
            _clear(w, group)


def _own_group() -> Path:
    """This process's memory group. A box's group is made inside it, so a box can only get less than we have."""
    for line in Path("/proc/self/cgroup").read_text().splitlines():
        _, kinds, path = line.split(":", 2)
        if "memory" in kinds.split(","):
            return Path(f"/sys/fs/cgroup/memory{path}")
    raise BoxError("the box needs the memory controller of cgroup v1 to limit memory")


def _prepare(w, group, work, limits, links) -> int:
    """Makes the memory group and /w, a file system in memory of fixed size, and fills it. Returns the box's user id."""
    uid = random.SystemRandom().randrange(10**5, 10**9)   # own id, so the process limit is per box
    try:
        sizes = [len(data) for data in work.values()] + [os.path.getsize(src) for src in links.values()]
        size = 4 * limits.out_mb * 1024 * 1024 + sum(n + 4096 for n in sizes)
        group.mkdir()
        (group / "memory.limit_in_bytes").write_text(str(min(limits.mem_mb, RAM_MB) * 1024 * 1024))
        w.mkdir(0o700)
        subprocess.run(["mount", "-t", "tmpfs", "-o", f"size={size},nr_inodes={1000 + len(sizes)},"
                        f"mode=700,uid={uid},gid={uid},nosuid,nodev", "none", str(w)], check=True, capture_output=True)
        for name, data in work.items():
            (w / name).write_bytes(data)
        for name, src in links.items():
            shutil.copy(src, w / name)
        for p in w.iterdir():
            os.chown(p, uid, uid)
    except (OSError, subprocess.CalledProcessError) as e:
        raise BoxError(f"could not prepare the box: {e} {getattr(e, 'stderr', '')}") from e
    return uid


def _clear(w, group):
    """Takes away the box's files, whatever their number or depth, and its group with anything left running in it."""
    subprocess.run(["umount", "-l", str(w)], capture_output=True)
    for _ in range(100):
        try:
            if w.exists():
                w.rmdir()
            if not group.exists():
                return
            for pid in (group / "cgroup.procs").read_text().split():
                os.kill(int(pid), signal.SIGKILL)
            group.rmdir()
        except OSError:
            time.sleep(0.05)
    raise BoxError(f"could not clear {w} and {group}")


@lru_cache
def _clear_dead():
    """Once per process: takes away boxes whose maker was killed before it could."""
    for name in {p.name for folder in (Path("/tmp"), _own_group()) for p in folder.glob("orchbox-*-*")}:
        maker = name.split("-")[1]
        if maker.isdigit() and not Path("/proc", maker).exists():
            _clear(Path("/tmp") / name, _own_group() / name)


def _run(w, group, uid, cmd, limits, stdin, ro, collect):
    marker = b"box-ready\n"
    args = ["unshare", "-m", "-n", "-p", "-i", "-u", "-f", "--kill-child", "sh", str(SCRIPT), str(w), ro or "-",
            str(limits.cpu_s), str(limits.mem_mb), str(limits.procs), str(limits.out_mb), str(uid),
            str(group), "sh", "-c", 'echo box-ready >&2; exec "$@"', "sh", *cmd]
    cap = limits.out_mb * 1024 * 1024
    t0 = time.monotonic()
    p = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         start_new_session=True)
    bufs, big = {"o": bytearray(), "e": bytearray()}, []

    def kill():
        # The box's first process: when it dies the kernel kills everything in its process namespace,
        # whatever sessions or groups the code inside has made. Before it exists, kill the launcher.
        try:
            first = Path(f"/proc/{p.pid}/task/{p.pid}/children").read_text().split()
            for pid in first:
                os.kill(int(pid), signal.SIGKILL)
            if not first:
                os.killpg(p.pid, signal.SIGKILL)
        except (ProcessLookupError, FileNotFoundError):
            pass

    def read(f, k):
        while chunk := f.read1(65536):
            bufs[k] += chunk
            if len(bufs[k]) > cap:
                big.append(k); kill(); return

    def write():
        try:
            p.stdin.write(stdin); p.stdin.close()
        except (BrokenPipeError, OSError):
            pass

    ts = [threading.Thread(target=read, args=(p.stdout, "o"), daemon=True),
          threading.Thread(target=read, args=(p.stderr, "e"), daemon=True), threading.Thread(target=write, daemon=True)]
    for t in ts:
        t.start()
    timed_out = False
    try:
        p.wait(limits.wall_s)
    except subprocess.TimeoutExpired:
        timed_out = True; kill()
        try:
            p.wait(5)
        except subprocess.TimeoutExpired:
            raise BoxError("could not stop the box") from None
    seconds = time.monotonic() - t0
    for t in ts[:2]:
        t.join(1)
    code, err = p.returncode, bytes(bufs["e"])
    if code == 1 and err.endswith(KILLED):
        code, err = -signal.SIGKILL, err.removesuffix(KILLED)
    if marker not in err:
        raise BoxError(err.decode(errors="replace")[-500:] or "box did not start")
    files = {}
    for name in collect:
        try:
            fd = os.open(w / name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        except OSError:
            continue
        if not stat.S_ISREG(os.fstat(fd).st_mode):        # a folder, pipe or device put there by the code
            os.close(fd)
            continue
        with os.fdopen(fd, "rb") as f:
            files[name] = f.read(200 * 1024 * 1024)
    return BoxResult(code, bytes(bufs["o"][:cap]), err.replace(marker, b"", 1), files,
                     seconds, timed_out, bool(big))
~~~

#### `orchbench/box.sh`

~~~sh
#!/bin/sh
# box.sh WORK RO CPU_S MEM_MB NPROC OUT_MB UID GROUP cmd...   Runs cmd with WORK as its only writable folder.
# Must be started as root inside new namespaces: see box.py. RO is a read-only folder shown at /ro, or "-".
# GROUP is the memory cgroup to run in: --as counts one process's address space, not memory held through files.
set -eu
W=$1 RO=$2 CPU=$3 MEM=$4 NPROC=$5 OUT=$6 ID=$7 GROUP=$8; shift 8
echo 0 > "$GROUP/cgroup.procs"
mount --make-rprivate /
R=/mnt
mount -t tmpfs -o size=16m,mode=755 none $R
mkdir $R/usr $R/w $R/proc $R/dev $R/ro $R/old
for d in bin lib lib64 sbin; do
  if [ -L /$d ]; then ln -s "$(readlink /$d)" $R/$d
  elif [ -d /$d ]; then mkdir $R/$d; mount --bind /$d $R/$d; mount -o remount,bind,ro $R/$d; fi
done
mount --bind /usr $R/usr; mount -o remount,bind,ro $R/usr
if [ "$RO" != - ]; then mount --bind "$RO" $R/ro; mount -o remount,bind,ro $R/ro; fi
mount --bind "$W" $R/w; mount -o remount,bind,nosuid,nodev $R/w
mount -t proc -o nosuid,nodev,noexec proc $R/proc
for d in null urandom; do touch $R/dev/$d; mount --bind /dev/$d $R/dev/$d; done
cd $R; pivot_root . old; umount -l /old; rmdir /old
mount -o remount,ro /
cd /w
exec prlimit --cpu="$CPU" --as=$((MEM*1024*1024)) --nproc="$NPROC" --fsize=$((OUT*1024*1024)) --core=0 -- \
  setpriv --reuid="$ID" --regid="$ID" --clear-groups --bounding-set=-all --inh-caps=-all --ambient-caps=-all --no-new-privs \
  env -i PATH=/ro/bin:/usr/local/bin:/usr/bin:/bin HOME=/w TMPDIR=/w LANG=C.UTF-8 LEAN_PATH=/w "$@"
~~~

#### `orchbench/lean/Check.lean`

~~~lean
import Lean
import Lean.Replay
/-! Trusted Lean checker. Run in a clean folder that holds our own Task.olean and Steps.olean and the
agent's Solution.olean. Usage: check GOAL [piece ...] [-- assumed-node ...]; prints one JSON line.
GOAL is `Target` or `S_<node>`. Every constant is sent through the kernel again on top of `Init`. -/
open Lean

def standard : List Name := [``propext, ``Quot.sound, ``Classical.choice]

partial def visit (m : ConstMap) (n : Name) : StateM (NameSet × Array Name) Unit := do
  if (← get).1.contains n then return
  modify fun (s, a) => (s.insert n, a)
  match m.find? n with
  | none => modify fun (s, a) => (s, a.push n)
  | some ci =>
    if ci matches .axiomInfo _ then modify fun (s, a) => (s, a.push n)
    for c in ci.type.getUsedConstants do visit m c
    if let some v := ci.value? (allowOpaque := true) then for c in v.getUsedConstants do visit m c
    if let .inductInfo i := ci then for c in i.ctors do visit m c

def table (m : ModuleData) : Std.HashMap Name ConstantInfo :=
  (m.constNames.zip m.constants).foldl (fun h (n, c) => h.insert n c) {}

def reply (ok : Bool) (why : String) (rest : List (String × Json) := []) : IO UInt32 := do
  IO.println (Json.mkObj ([("ok", toJson ok), ("why", toJson why)] ++ rest)).compress
  return 0

unsafe def main (args : List String) : IO UInt32 := do
  let goalName :: rest := args | return 3
  let pieces := rest.takeWhile (· != "--")
  let assumed := (rest.dropWhile (· != "--")).drop 1
  initSearchPath (← findSysroot)
  let base ← importModules #[{module := `Init}] {} 0 (loadExts := false)
  let (tm, _) ← readModuleData "Task.olean"
  let (gm, _) ← readModuleData "Steps.olean"
  let (sm, _) ← readModuleData "Solution.olean"
  let ours := (table gm).fold (fun h n c => h.insert n c) (table tm)
  let sub := table sm
  for i in sm.imports do
    unless [`Init, `Task, `Steps].contains i.module do return ← reply false s!"import {i.module}"
  for (n, _) in sub do
    if ours.contains n || base.contains n then return ← reply false s!"redefines {n}"
  let env ← base.toKernelEnv.replay ours
  let env ← try env.replay sub catch e => return ← reply false s!"kernel: {e}"
  let m := env.constants
  let S (x : String) : Name := .str `T s!"S_{x}"
  let assumeOk (a : Name) := assumed.any fun x =>
    a == .str .anonymous x && (ours[S x]?).any fun d => (m.find? a).any fun c =>
      c.type == .const (S x) [] || some c.type == d.value?
  -- names of bad axioms or missing constants a theorem rests on, and everything it reaches
  let trace (n : Name) : NameSet × List Name :=
    let (_, (seen, ax)) := (visit m n).run ({}, #[])
    (seen, ax.toList.filter fun a => !(standard.contains a || assumeOk a))
  let own (x : String) : Name := .str (.str .anonymous s!"P_{x}") x
  let status := pieces.map fun x =>
    match m.find? (own x) with
    | none => (x, "missing")
    | some c => match (trace (own x)).2 with
      | a :: _ => (x, s!"axiom {a}")
      | [] => (x, if c matches .thmInfo _ then "ok" else "not a theorem")
  -- which of our reference steps each piece states, exactly
  let steps := (table gm).toList.filterMap fun (n, c) => match n, c with
    | .str `T s, .defnInfo d => if s.startsWith "S_" then some ((s.drop 2).toString, n, d.value) else none
    | _, _ => none
  let matched := pieces.filterMap fun x => do
    let c ← m.find? (own x)
    let (s, _, _) ← steps.find? fun (_, n, v) => c.type == v || c.type == .const n []
    return (x, toJson s)
  let info := [("pieces", Json.mkObj (status.map fun (x, s) => (x, toJson s))), ("matched", Json.mkObj matched)]
  let some g := m.find? `goal | return ← reply false "missing" info
  let want : Name := .str `T goalName
  unless ours.contains want do return 3
  unless (g matches .thmInfo _) && g.levelParams.isEmpty && g.type == .const want [] do
    return ← reply false "wrong statement" info
  let (seen, bad) := trace `goal
  if let a :: _ := bad then return ← reply false s!"axiom {a}" info
  reply true "ok" (("used", toJson (pieces.filter fun x => seen.contains (own x))) :: info)
~~~
