# Acceptance-test pipeline

## TL;DR

```bash
pip install -e ".[dev]"                                        # from the repo root
pytest tests/claude_agents/test_acceptance -q                  # verify the logic, no API key

cp .env.example .env                                           # set ANTHROPIC_API_KEY=sk-ant-...
python examples/lesson_3_acceptance_agent.py --review none     # run the demo, writes report.md
```

The demo reads 4 login requirements from `examples/acceptance_demo/requirements.md`, tests
them against `the-internet.herokuapp.com`, and writes `report.md`. ~40–90s, ~1¢.
One of the four (AC-4, "greet the user by name") is a requirement the demo site does
*not* meet — it's there to show a real FAIL, so the demo's overall result is FAIL by
design.
Point it at your own site by editing that file and `_BASE_URL` in the lesson script — see
[Point it at your own requirements](#point-it-at-your-own-requirements).

---

Reads acceptance requirements written in plain English, drives a website to test each one,
and produces a report. An LLM does three specific jobs — turning prose into test cases,
turning a test case into browser steps, and judging whether the result actually met the
requirement — and ordinary code wraps and checks each of those.

```
requirements.md
      │  fetch          FileRequirementsSource
      ▼
  parse               RequirementsParser        ← LLM call
      │  list[TestCase]
      ▼
  for each test case:                                          ← machine runs the whole
      plan            ActionPlanner              ← LLM call       run unattended
      execute         Executor + WebSession                    → Trace
      verify          Verifier (assertions + OutcomeJudge)     ← LLM call → Verdict
      ▼
  aggregate           RunReport
      ▼
  human review        ConsoleReviewer / AutoReviewer           → Decision per case
      ▼
  report              console summary + report.md
```

**Forward-only.** There is no "the plan looks wrong, regenerate it" loop. A bad plan
executes, produces a failing `Trace`, the verifier flags `needs_human`, and the one
end-of-run review resolves it. The verify step is *after* execute — there's nothing to
verify before there's an outcome. Both of these would change with an expensive executor;
see [Architecture decisions](#architecture-decisions).

---

## Prerequisites

- Python 3.9+
- An Anthropic API key (only to run the demo; the tests don't need one)
- Internet access (the demo tests a public site over HTTP)

No browser or extra system packages — the "web driver" here is plain `urllib` from the
standard library.

## Setup

```bash
git clone <this repo>
cd claude_agents

python -m venv .venv
# Windows:        .venv\Scripts\activate
# macOS / Linux:  source .venv/bin/activate

pip install -e ".[dev]"

cp .env.example .env          # then edit .env and set ANTHROPIC_API_KEY=sk-ant-...
```

## Step 1 — run the tests (no API key needed)

```bash
pytest
```

Every test fakes the LLM and the network, so this runs offline in about a second. If this
passes, the pipeline logic is intact. ~110 tests.

## Step 2 — run the demo (needs the API key)

```bash
python examples/lesson_3_acceptance_agent.py --review none
```

This:

1. reads `examples/acceptance_demo/requirements.md` (4 login requirements),
2. asks the model to break it into test cases,
3. for each case, asks the model to plan browser steps, runs them against
   `https://the-internet.herokuapp.com/login`, checks the literal assertions, asks the
   model to judge the outcome,
4. prints a summary and writes `report.md`.

Expected output:

```
ACCEPTANCE RUN - requirements.md
  PASS    successful-login - User with valid credentials is logged in successfully
  PASS    unknown-username-rejected - Login is rejected for unregistered username
  PASS    wrong-password-rejected - Login is rejected for incorrect password
  FAIL    secure-area-greets-user-by-name - Secure area page displays personalized greeting
  3/4 passed   (1 failed, 0 error, 0 human overrides)
  RESULT: FAIL
```

The FAIL on the last case is expected — see the note above. It takes ~40–90s (nine model
calls on the 4-case demo). The exact wording of the test cases and steps varies run to
run — that's the model.

Every stage logs one `INFO` line before it starts (`fetch` → `parse` → `plan` → `execute`,
one line per browser step → `verify` → `review`), so you can watch the run progress
instead of staring at a silent terminal. Set `LOG_LEVEL=DEBUG` in `.env` to also see each
HTTP request. `LOG_LEVEL` is read by `examples/lesson_3_acceptance_agent.py`; the library
modules just log to their own `logging` channels and stay silent until something
configures the root logger.

## Step 3 — read `report.md`

Per case it shows: the requirement, every step and whether it worked, the model judge's
verdict and reasoning, and how the final decision was made. Example:

```markdown
## successful-login - pass

> A user who submits valid credentials is taken to a secure area page that confirms the
> login succeeded and offers a way to log out.

- [ok] navigate `https://the-internet.herokuapp.com/login`
- [ok] fill `#username` = 'tomsmith'
- [ok] fill `#password` = 'SuperSecretPassword!'
- [ok] click `button[type='submit']`
- [ok] assert_text `You logged into a secure area!`
- [ok] assert_text `Logout`

judge: pass (98%) - The user was redirected to the secure area with a success message
and a visible Logout link, matching the requirement.
decision note: accepted without review
```

## Step 4 — see the human-review step

```bash
python examples/lesson_3_acceptance_agent.py --review all
```

The run completes on its own first, then `--review all` walks you through every case:

```
REVIEW  successful-login - Successful login with valid credentials
requirement:  A user who submits valid credentials is taken to a secure area ...
machine says: pass  (needs_human=False)
    - assertions passed
    - judge: pass (98%) - ...
final url:    https://the-internet.herokuapp.com/secure
  [a]ccept  [p]ass  [f]ail  >
```

Press `a` (or Enter) to accept, `p`/`f` to override. The default policy
(`--review when_unsure`) only surfaces a case when the literal assertions and the model
judge **disagree**, or the judge isn't confident — so on the demo it usually asks you
nothing, even though AC-4 fails (the assertions and the judge agree it failed).
`--review none` skips review entirely (the machine verdict stands).

## Point it at your own requirements

Two things to change:

1. **`examples/acceptance_demo/requirements.md`** — write your acceptance criteria in
   plain English (outcomes, not click-by-click steps). One `##` heading per criterion.
2. **`_BASE_URL`** in `examples/lesson_3_acceptance_agent.py` — the page under test.

Constraints of the demo's HTTP driver: it can load a page, fill **the first `<form>` on
it**, and submit that form. That covers a classic server-rendered login. It cannot run
JavaScript, so single-page apps and JS-only forms won't work — that's what a real browser
driver (Playwright) would be for. See "Not included" below.

---

## How each stage works

| Stage | File | What it does |
| --- | --- | --- |
| 1. fetch | `requirements_source.py` | Reads the `.md` file into a `RequirementsDoc`. |
| 2. parse | `parser.py` | One model call: doc → JSON array → `list[TestCase]`. `extract_json` (in `claude_agents/utils`) recovers the JSON even when the model wraps it in ``` fences or prose. |
| 3. plan | `planner.py` | One model call per case: `TestCase` → JSON steps → `list[Step]`. Every step's `action` is checked against the `StepAction` enum, so an invented action is rejected here, not mid-run. The base URL is injected so the model can't hallucinate it. |
| 4. execute | `executor.py`, `web_session.py` | Runs the steps. `WebSession` is the HTTP driver behind a 5-method `Session` interface. A failed *interaction* stops the run; a failed *assertion* is recorded and the run continues. Output is a `Trace`. |
| 5. verify | `verifier.py` | Combines the literal assertion results with a model judge (`{verdict, confidence, reason}`). The judge's reply is validated first — an unknown verdict or a non-numeric confidence raises a clear `ValueError` rather than crashing mid-combine. If the two agree confidently → done. If they disagree or the judge is unsure → keep the concrete verdict but set `needs_human`. A run that broke → `ERROR`, and the judge isn't consulted. |
| — aggregate | `pipeline.py` | Every case's `CaseReport` (case, plan, trace, verdict — no decision yet) is collected into a `RunReport`. This is the point where the *machine's* work is finished. |
| 6. review | `human_review.py` | One pass over the aggregated report. Per case, `needs_review(policy, verdict)` decides whether to ask a person; `ConsoleReviewer` asks, `AutoReviewer` accepts the machine verdict (unattended runs, tests). Each `Decision` records who decided and whether they overrode, and is attached to its `CaseReport`. |
| 7. report | `pipeline.py` | `print_summary` / `to_markdown` render the reviewed `RunReport`. |

### The seams

Three things that touch the outside world are passed in as parameters rather than created
inside the stages, which is what makes the whole thing testable offline:

- **`ask: Callable[[str], str]`** — "prompt in, reply out". The entry point supplies a real
  Agent call; tests supply a canned string. `Pipeline` also takes optional per-stage
  `parse_ask` / `plan_ask` / `judge_ask`; the demo passes a `MeteredAsk` for each so it
  can report what every stage cost (see [Cost](#cost)).
- **`Session` Protocol** — `WebSession` is one implementation; tests use a `FakeSession`; a
  Playwright wrapper would be a third.
- **`HumanReviewer` Protocol** with `input_fn` on `ConsoleReviewer` — tests feed canned
  answers.

## Architecture decisions

The reference flow we're working against:

```
fetch → parse into test cases → plan action sequence
      → verify outcome (if ambiguous → back to parse/plan)
      → execute in app → aggregate & report → human review
```

Ours matches it with two conscious edits:

```
fetch → parse → plan → execute → verify → aggregate & report → human review
```

**Verify runs after execute, not before.** "Verify *outcome*" needs an outcome, so it
can't precede execution. A separate *pre-execution* check — "is this plan coherent / does
it actually test the requirement / is it safe to run?" — is a real thing, but it earns
its place only when execution is expensive (a real browser: slow, flaky, rate-limited) or
has side effects (creates accounts, sends mail). Against a read-only HTTP login it saves
nothing, so "is the plan any good?" is folded into the single post-execution verify: a
bad plan just executes, fails, and gets flagged.

**No feedback loop.** The pipeline is forward-only — it never regenerates a plan or a
test case. Ambiguity (`needs_human`) is a flag the verifier sets and the end-of-run
review resolves, not a trigger to loop back. A regenerate-on-ambiguity loop trades
simplicity (loop bounds, an "ambiguous enough?" threshold, an infinite-loop guard) for a
benefit that's only real when re-running is costly.

**Human review is one pass at the end, over the assembled report** — not a per-case
interruption during the run. The machine finishes the entire run on its own; then a
person resolves the flagged cases in one sitting. `CaseReport.decision` is `None` until
that pass. This keeps unattended runs (`--review none`, CI) genuinely unattended and fits
a scheduled "run overnight, review the report in the morning" model. The trade-off: you
can't watch a case get decided the moment it finishes.

All three of these would be worth revisiting with the Playwright executor from the
`lesson-3-reference` branch, where an execution is slow and flaky enough that catching a
bad plan early, and retrying, both pay for themselves.

## Cost

**How these numbers are produced.** Every run prints a cost table. `MeteredAsk`
(`cost.py`) wraps each of the three model seams and, after every call, reads the real
`usage` off the API response — `input_tokens` / `output_tokens`, no estimation —
and adds it to a per-stage `CostMeter`. Dollars come from the list prices in
[`claude_agents/usage.py`](../usage.py) (`$1 / $5` per 1M in/out for
`claude-haiku-4-5`, captured 2026-08-27 from the
[model table](https://docs.claude.com/en/docs/about-claude/models); list price, no
batch discount, no caching in this pipeline). Run it yourself:

```bash
python examples/lesson_3_acceptance_agent.py --review none
```

One measured run of the 4-case demo on `claude-haiku-4-5` (thinking off — these calls
just emit JSON):

| stage | calls | in tok | out tok | cost |
| --- | --- | --- | --- | --- |
| parse | 1 | 317  | 399 | $0.0023 |
| plan  | 4 | 1184 | 732 | $0.0048 |
| judge | 4 | 1352 | 265 | $0.0027 |
| **total** | 9 | 2853 | 1396 | **$0.0098** |

So **~1¢ per run**. Token counts vary ±a few percent run to run with the model's
wording; two back-to-back runs came in at $0.0099 each.

### Is the small model actually cheaper — and does it cost quality?

Same demo, same prompts, `--review none`, two runs per config:

| config | in / out tok | cost/run | case outcomes |
| --- | --- | --- | --- |
| `claude-haiku-4-5`, thinking off | ~2890 / ~1405 | **$0.0099** | 3 pass, AC-4 fail |
| `claude-sonnet-5`, thinking off | ~4180 / ~1660 | $0.0250 | 3 pass, AC-4 fail |
| `claude-sonnet-5`, adaptive thinking | ~4210 / ~1725 | $0.0257 | 3 pass, AC-4 fail |

**~2.5× cheaper** than `claude-sonnet-5`. Two things drive that, and neither is
"the big model thinks a lot":

- **Price:** `claude-sonnet-5` is $2 / $10 per 1M — 2× `claude-haiku-4-5` on both
  input and output.
- **Tokenizer:** `claude-sonnet-5` counts ~1.4× more tokens for the *identical*
  prompts (~4180 vs ~2890 input) — a newer tokenizer, not more work.
- **Adaptive thinking is not a factor here:** turning it on raised the
  `claude-sonnet-5` cost by ~3% ($0.0250 → $0.0257). On structured-output prompts
  the model barely thinks. (An earlier version of this note guessed the previous
  Sonnet-5-with-thinking setup cost ~1.8¢ and the swap saved ~2.4×; the ratio was
  close but the reasoning — "thinking made it expensive" — was wrong.)

**Quality:** across all 6 runs above, every config produced the same four case
verdicts (including correctly failing AC-4). That's reassuring but it's a weak test —
4 easy login cases, 2 runs each, no labelled gold set. Treat "no quality loss" as
"nothing broke in a handful of runs", not a measured equivalence.

### Why a small model for these three calls

Parse, plan and judge are **structured-output** tasks — read some text, emit JSON in a
fixed shape. That doesn't need a frontier model. And each call is already backstopped by
ordinary code: the planner's output is validated against the `StepAction` enum, a bad
plan is caught by the executor and the assertions, and the judge is only a *second*
opinion sitting next to the deterministic checks — a disagreement escalates to a human
either way. The design already treats the model as a component, not the authority, so it
doesn't need to be the strongest one.

Set with `ACCEPTANCE_MODEL` in `.env` (default `claude-haiku-4-5`).

### Why not merge parse + plan into one call

A reasonable-sounding cost idea: have one call produce the test cases *with* their steps,
instead of 1 parse call + N plan calls. It saves the repeated prompt boilerplate on the
plan calls — from the table above the plan stage is ~40% of input tokens and most of
that is the fixed instructions + action vocabulary resent 4×, so a merge might save
very roughly **~10–15%** of the run (not measured — the merged prompt isn't built).
And it costs you:

- **coupling** — "what to test" and "how to test it in this UI" become one prompt; a
  change to the action vocabulary forces re-parsing
- **fragility** — one malformed step in case 3 can lose the whole batch, where today it
  only loses that case
- **re-plan granularity** — regenerating one bad plan means regenerating all of them
  (matters once retry exists — see the reference branch)
- `TestCase`s stop being a clean, cacheable, inspectable artifact

The model swap is a bigger lever (~2.5× measured vs ~1.1× estimated) with none of that.
If call *count* still matters after the swap, the low-cost move is to **batch the
plans** — one call for all cases' steps — which keeps parse and plan as separate prompts.

### Other levers not taken

- **Prompt-cache the parse call** — its input only changes when `requirements.md` does.
- **Trim the judge's page-text budget** (2000 chars now) — irrelevant on this tiny site,
  significant on a real one.

## Not included

Deliberately left out to keep the pipeline's shape clear. A fuller version lives on the
`lesson-3-reference` branch:

- retry with backoff when a network action flakes
- a real headless browser (Playwright) with element resolution, for JS apps
- repair loops that re-prompt the model when its JSON is malformed
- screenshots, JSON reports, richer HTML/Markdown output
- case-level retry and an "agentic" executor that drives the browser turn by turn

## Running the tests for just this package

```bash
pytest tests/claude_agents/test_acceptance tests/claude_agents/test_utils -q
```
