# Acceptance-test pipeline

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
  for each test case:
      plan            ActionPlanner              ← LLM call    → list[Step]
      execute         Executor + WebSession                    → Trace
      verify          Verifier (assertions + OutcomeJudge)     ← LLM call → Verdict
      review          ConsoleReviewer / AutoReviewer           → Decision
      ▼
  aggregate           RunReport                  → console summary + report.md
```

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

1. reads `examples/acceptance_demo/requirements.md` (3 login requirements),
2. asks the model to break it into test cases,
3. for each case, asks the model to plan browser steps, runs them against
   `https://the-internet.herokuapp.com/login`, checks the literal assertions, asks the
   model to judge the outcome,
4. prints a summary and writes `report.md`.

Expected output:

```
ACCEPTANCE RUN - requirements.md
  PASS    successful-login - Successful login with valid credentials
  PASS    invalid-username-rejected - Unknown username is rejected
  PASS    invalid-password-rejected - Wrong password is rejected for a registered user
  3/3 passed   (0 failed, 0 error, 0 human overrides)
  RESULT: PASS
```

It takes ~30–60s (several model calls). The exact wording of the test cases and steps
varies run to run — that's the model.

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

`--review all` stops at every case and asks you to confirm:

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
(`--review when_unsure`) only stops when the literal assertions and the model judge
**disagree**, or the judge isn't confident — so on a clean run it never interrupts you.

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
| 5. verify | `verifier.py` | Combines the literal assertion results with a model judge (`{verdict, confidence, reason}`). If they agree confidently → done. If they disagree or the judge is unsure → keep the concrete verdict but set `needs_human`. A run that broke → `ERROR`, and the judge isn't consulted. |
| 6. review | `human_review.py` | `needs_review(policy, verdict)` decides whether to ask a person. `ConsoleReviewer` asks; `AutoReviewer` accepts the machine verdict (unattended runs, tests). Output is a `Decision` that records who decided and whether they overrode. |
| 7. report | `pipeline.py` | `Pipeline` wires stages 1–6 together; `RunReport` aggregates; `print_summary` / `to_markdown` render. |

### The seams

Three things that touch the outside world are passed in as parameters rather than created
inside the stages, which is what makes the whole thing testable offline:

- **`ask: Callable[[str], str]`** — "prompt in, reply out". The entry point supplies a real
  Agent call; tests supply a canned string.
- **`Session` Protocol** — `WebSession` is one implementation; tests use a `FakeSession`; a
  Playwright wrapper would be a third.
- **`HumanReviewer` Protocol** with `input_fn` on `ConsoleReviewer` — tests feed canned
  answers.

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
