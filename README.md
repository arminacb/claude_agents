# claude-agents

Learning project for building AI agents with the Anthropic API. Three lessons, each a
runnable script that builds on the last: one API call → a tool-use loop → a multi-stage
acceptance-test pipeline.

## TL;DR

```bash
pip install -e ".[dev]"                       # 1. install
cp .env.example .env                          # 2. add your key: ANTHROPIC_API_KEY=sk-ant-...
python examples/lesson_1_first_call.py        # 3. run a lesson
```

`pytest` runs the whole test suite with **no API key** (the LLM and network are faked).
Only the lesson scripts themselves call the real API.

## Setup

Requires Python 3.9+.

```bash
python -m venv .venv
# Windows:        .venv\Scripts\activate
# macOS / Linux:  source .venv/bin/activate

pip install -e ".[dev]"

cp .env.example .env          # then edit .env and set ANTHROPIC_API_KEY=sk-ant-...
```

Get a key from <https://console.anthropic.com/>. Every lesson script reads `.env`
automatically.

## Lessons

Run each from the repo root. All three need a valid `ANTHROPIC_API_KEY` in `.env`.

| # | Command | What it shows |
| --- | --- | --- |
| 1 | `python examples/lesson_1_first_call.py` | A single API call — request in, text + token counts out. |
| 2 | `python examples/lesson_2_tool_use.py "what is 12 * (3-4)?"` | A tool-use loop: Claude decides whether to call a calculator tool, and you see every step. Try `"what's the capital of France?"` to see it answer without the tool. |
| 3 | `python examples/lesson_3_acceptance_agent.py --review none` | A multi-stage pipeline that reads acceptance requirements, drives a website, and writes `report.md`. |

### Lesson 3: an acceptance-test pipeline

`claude_agents.acceptance` reads acceptance requirements from a file, drives a website to
test them, and reports:

```
fetch → parse into test cases → plan browser steps → execute →
verify (literal assertions + an LLM judge) → aggregate → human review → report
```

Three of the stages call the model (parse, plan, judge); the rest is plain code wrapping
them. The machine runs the whole thing unattended, then a single human-review pass
resolves anything the verifier flagged. The demo tests the login at
`the-internet.herokuapp.com` over plain HTTP and writes `report.md`. It takes ~40–90s and
costs about 1¢ in API usage (the run prints a per-stage cost table; one of the four demo
requirements fails by design).

```bash
python examples/lesson_3_acceptance_agent.py               # stop for input only when unsure (default)
python examples/lesson_3_acceptance_agent.py --review none # never stop — fully unattended
python examples/lesson_3_acceptance_agent.py --review all  # walk through every case at the end
```

**Full walkthrough and internals:** [`src/claude_agents/acceptance/README.md`](src/claude_agents/acceptance/README.md)

## Tests

```bash
pytest                 # everything; the LLM and the network are faked, so no API key needed
```
