# Task-Aware Chatbot

A small demo of a **task-aware LLM router** built on the [LiteLLM](https://docs.litellm.ai/) gateway. Each incoming question is first classified by a cheap, fast model, then sent to the provider best suited to that kind of task — Groq, Google Gemini, or Sarvam AI. If the first choice fails, the request falls back down a chain instead of erroring out.

The point of the demo is the routing layer, not the UI: one `completion()` interface, three providers, and per-request latency and cost reporting.

## How it works

```
user query
    |
    v
classify_task()          groq/openai/gpt-oss-20b, max_tokens=5
    |                    -> "code" | "summary" | "general"
    v
routing table            picks an ordered fallback chain
    |
    v
call_with_fallbacks()    tries each model in order, returns first success
    |
    v
completion_cost()        -> task, model used, latency, cost, answer
```

Three functions do the work:

| Function | Role |
|---|---|
| `classify_task(user_query)` | Sends the query to `groq/openai/gpt-oss-20b` with `max_tokens=5` and asks for exactly one word: `code`, `summary`, or `general`. Cheap enough to run on every request. |
| `call_with_fallbacks(model_chain, messages)` | Walks the chain in order, catching exceptions and printing which model failed before trying the next. Raises the last error if every model fails. |
| `smart_chat(user_query)` | Ties it together: classify, route, call, time the request, look up the cost, and return a result dict. |

## Routing table

Defined in `smart_chat()` in `main.py`:

| Detected task | Fallback chain (in order) |
|---|---|
| `code` | `gemma-4 variants` → `gemini-4-hydrogen` → `groq/openai/gpt-oss-20b` |
| `summary` | `gemini-3.8-flash` → `sarvam-105b` → `groq/openai/gpt-oss-20b` |
| `general` | `sarvam-105b` → `groq/openai/gpt-oss-20b` |

Any query that classifies into something unexpected falls through to the `general` chain via `routing.get(task, routing["general"])`.

> **These model IDs are placeholders.** Only the Groq entries are real LiteLLM model strings. The Google and Sarvam entries need correcting before the routing will work — see [Known issues](#known-issues).

## Requirements

- Python 3.14 (pinned in `.python-version`)
- [uv](https://docs.astral.sh/uv/) for dependency management
- API keys for all three providers

## Setup

```bash
git clone https://github.com/Pawankumarsani/Taskwaware_chatbot.git
cd Taskwaware_chatbot

uv sync
```

Create a `.env` file in the project root. It is already listed in `.gitignore`, so it will not be committed:

```env
GROQ_API_KEY=your_groq_key
GOOGLE_API_KEY=your_google_key
SARVAM_API_KEY=your_sarvam_key
```

`main.py` loads these with `python-dotenv` and copies them into `os.environ`, which is where LiteLLM looks for provider credentials.

## Usage

```bash
uv run main.py
```

The script runs three sample queries — a coding task, a summarisation task, and a general-knowledge question — and prints the detected task, the model that answered, the latency in seconds, the cost in USD, and the first 200 characters of the answer.

To use it as a library, import `smart_chat` and call it with any string:

```python
from main import smart_chat

result = smart_chat("Write a Python function to compute Fibonacci numbers.")
print(result["detected_task"])   # code
print(result["model_used"])      # the model that actually answered
print(result["cost_usd"])        # e.g. $0.000042
```

## Cost tracking

`completion_cost(completion_response=response)` reads token usage off the response object and prices it against LiteLLM's model cost map. It is wrapped in a `try`/`except` because pricing is not available for every model, and the cost is reported as `n/a` when the lookup fails.

## Project structure

```
Taskwaware_chatbot/
├── main.py            # classifier, router, fallback chain, demo queries
├── pyproject.toml     # dependencies (uv)
├── requirements.txt   # same dependencies, for pip users
├── uv.lock           # locked dependency versions
├── .python-version   # 3.14
└── .env              # your API keys, git-ignored
```

## Why LiteLLM

Each provider has its own SDK, its own parameter names, and its own idea of what a model ID looks like. LiteLLM flattens all three behind one `completion()` call, so the router only ever deals with a string:

```python
completion(model="groq/openai/gpt-oss-20b", messages=[...])
completion(model="sarvam/sarvam-105b", messages=[...])
completion(model="gemini/<model-id>", messages=[...])
```

The prefix before the first `/` is the provider, and LiteLLM uses it to pick the right SDK, the right base URL, and the right API key environment variable. A model string without a recognised prefix fails with `LLM Provider NOT provided`, and a parameter the provider does not accept — such as `max_token` instead of `max_tokens` — is rejected by the provider as a bad request.

## Known issues

- **Placeholder model IDs.** `gemma-4 variants`, `gemini-4-hydrogen`, and `gemini-3.8-flash` are not valid LiteLLM model strings, and `sarvam-105b` is missing its `sarvam/` prefix. Only the `groq/...` entries resolve. Replace them with current IDs from each provider's model list, keeping the `gemini/` and `sarvam/` prefixes.
- **The demo block never runs.** The three sample queries at the bottom of `main.py` are indented inside `smart_chat()`, after its `return` statement, so they are unreachable and `uv run main.py` produces no output. Dedent them to module level.
- **Missing keys crash at import.** `os.environ["GROQ_API_KEY"] = os.getenv("GROQ_API_KEY")` raises a `TypeError` if the variable is absent from `.env`, because `os.environ` rejects `None`. LiteLLM reads these keys from the environment directly, so the three assignment lines can be deleted.
- **Classification is not validated.** `classify_task()` returns whatever the model produced, lowercased and stripped. An answer like `general.` or a stray explanation will not match a routing key and will fall back to `general`, which is a safe failure but hides the mismatch.
- **No retry backoff.** `call_with_fallbacks()` moves to the next model immediately on any exception, including rate limits. A short delay between attempts would handle transient 429s better.

## Possible next steps

- Add streaming output with `stream=True`.
- Log every request to CSV — task, model, latency, tokens, cost — for comparison across providers.
- Replace the fixed routing table with per-provider health checks so a failing provider drops out of the chain.
- Add a Streamlit or FastAPI front end.

## License

Not specified.