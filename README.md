# claude-agents

Learning project for building AI agents with the Anthropic API.

## Setup

```bash
pip install -e ".[dev]"
cp .env.example .env
# then edit .env and set ANTHROPIC_API_KEY
```

## Lessons

```bash
python examples/lesson_1_first_call.py                       # one API call
python examples/lesson_2_tool_use.py "what is 12 * (3-4)?"   # a tool-use loop
python examples/lesson_3_acceptance_agent.py                 # a multi-stage pipeline
```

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
`the-internet.herokuapp.com` over plain HTTP and writes `report.md`.

```bash
python examples/lesson_3_acceptance_agent.py --review none   # never stop for input
```

**Full walkthrough and internals:** [`src/claude_agents/acceptance/README.md`](src/claude_agents/acceptance/README.md)

## Tests

```bash
pytest                 # everything; the LLM and the network are faked, so no API key needed
```
