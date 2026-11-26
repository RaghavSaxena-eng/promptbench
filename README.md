# PromptBench

A small evaluation dashboard for LLM prompts. Write two or more versions of a prompt, run them against the same test cases on one or more Gemini models, and compare them side by side: how many checks they pass, how an LLM judge scores them, how fast they are, and what they cost.

The point is to choose prompts with evidence instead of by eyeballing a couple of outputs.

![Results view](docs/screenshot.png)

## Features

- **Test suites** as JSON files: cases with an input, a reference answer, and rule-based checks
- **Prompt versions**: edit the system instruction and prompt template in the UI, add up to 4 versions
- **Multiple models** in one run (Gemini Flash and Flash-Lite by default)
- **Two kinds of scoring**
  - Rule-based checks: `contains`, `not_contains`, `regex`, `max_words`, `json_valid`, `json_keys`
  - Optional **LLM-as-judge**: a second model scores each answer 1–5 against the reference, with a one-line reason
- **Latency, token usage and estimated cost** per version and model
- Every run is saved and can be reopened from the history menu
- Runs calls in parallel with a small thread pool; one failed call is recorded as an error instead of failing the run

## How a run works

```
for each prompt version × model × test case:
    prompt = template with {input} and {context} filled in
    call Gemini  ─► output, latency, input/output tokens
    run rule-based checks on the output
    (optional) ask the judge model for a 1–5 score + reason

group results by (version, model):
    pass rate, average judge score, average latency, total tokens, estimated cost
rank by pass rate, then judge score
```

Design notes:

- **Rule-based checks run first** because they're free, instant and deterministic. The LLM judge is optional since it doubles the number of API calls, and judges have their own biases. Having both shows when they disagree.
- **Thinking tokens are counted as output tokens**, because they are billed as output.
- **Templates use simple `{input}` / `{context}` replacement** instead of Python's `str.format`, so prompts can contain literal braces such as JSON examples.
- **JSON checks strip Markdown code fences** before parsing, since models often wrap JSON in ```` ```json ```` even when told not to. The check reports when that happened.
- Prices live in `backend/prices.json` so they can be updated without touching code.

## Test suite format

```json
{
  "id": "support-replies",
  "name": "Customer support replies",
  "context": "Store policy: returns within 30 days ...",
  "variants": [
    { "name": "Basic", "system": "You are a customer support agent.", "template": "{context}\n\nCustomer: {input}" }
  ],
  "cases": [
    {
      "input": "How long will my refund take?",
      "expected": "5-7 business days.",
      "checks": [
        { "type": "regex", "value": "5\\s*(-|to)\\s*7" },
        { "type": "max_words", "value": 60 }
      ]
    }
  ]
}
```

Two suites are included: **Customer support replies** (tone, length, policy facts) and **Extract order details as JSON** (structured output). Add a suite by dropping a new JSON file into `backend/suites/`.

## Tech stack

- **Backend:** Python 3.11+, FastAPI, Pydantic, `concurrent.futures`
- **AI:** Google Gemini API (`google-genai`): completions, token usage metadata, JSON-mode judge
- **Frontend:** React 18, Vite, plain CSS
- **Tests:** pytest with a fake model client

## Running locally

Get a free Gemini API key at [Google AI Studio](https://aistudio.google.com/apikey).

```bash
# backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                # add your key
uvicorn app.main:app --reload       # http://localhost:8000

# frontend (new terminal)
cd frontend
npm install
npm run dev                         # http://localhost:5173
```

Tests: `cd backend && pytest`

On the free tier, keep runs small (one model, judge off) to stay under the rate limits.

## API

| Method | Path | |
|---|---|---|
| `GET` | `/api/config` | available models and judge model |
| `GET` | `/api/suites` | test suites |
| `POST` | `/api/runs` | `{ suite_id, variants[], models[], use_judge }` → full run with results and summary |
| `GET` | `/api/runs` | run history |
| `GET` | `/api/runs/{id}` | one saved run |

## Project structure

```
backend/
  app/
    main.py      routes and settings
    models.py    Pydantic models (suite, case, run, results)
    checks.py    rule-based checks
    llm.py       Gemini calls: completion with timing/tokens, judge
    runner.py    runs all combinations in parallel, summarizes, saves
  suites/        test suites (JSON)
  prices.json    model prices for cost estimates
frontend/src/
  components/Setup.jsx     suite, prompt versions, models
  components/Summary.jsx   ranked comparison table
  components/CaseGrid.jsx  outputs per case with check results
```

## Ideas for later

- Stream results into the table as calls finish instead of waiting for the whole run
- Repeat each case N times to measure consistency at higher temperatures
- Export a run as CSV
- Support other providers behind the same `complete()` interface
