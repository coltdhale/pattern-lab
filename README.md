# Pattern Lab

A local research starter for experimenting with tiny model chains and online pattern learning. Input passes through a deterministic chain of lightweight detector models. Each fired model emits a symbolic output which feeds the next node; the learner records ordered model firing sequences across observations and compresses recurring adjacent activations into named patterns.

## Layout

- `pattern_lab/`: API, detector chain, activation-sequence learner, SQLite store, and web panel.
- `labs/online_pattern_tools.py`: supplied digit-by-digit simulator, runnable standalone.
- `labs/live_pattern_lab.py`: available excerpt of the first lab. The prompt ended in the middle of `observe_and_learn`; the missing source is explicitly called out rather than guessed.
- `data/`: local SQLite database (created on first run; ignored by Git).

## Run locally

Python 3.10+ is required.

```sh
python -m venv .venv
. .venv/bin/activate
pip install -e .
uvicorn pattern_lab.api:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000. Start the lab in the panel before sending inputs. `POST /api/restart` resets in-memory learned patterns and starts a fresh session; SQLite history is retained. REST API docs are at `/docs`.

## Input options

- REST JSON: `POST http://127.0.0.1:8000/api/input` with `{"text":"hello, are there 3?"}`.
- Path: `POST http://127.0.0.1:8000/api/input/137137` (URL encode arbitrary text).
- WebSocket: connect to `ws://127.0.0.1:8000/ws` and send `{"text":"hello, are there 3?"}`.
- Browser form: available in the panel.

All inputs are limited to 10,000 characters. `/api/history` returns up to 500 recent submissions. `/api/status` reports current runtime state.

## Run the isolated container

```sh
docker compose up --build
```

The Compose setup binds only to loopback, drops Linux capabilities, sets `no-new-privileges`, uses a read-only root filesystem plus a dedicated data volume, disables outbound network access inside the container, and applies PID, memory, and CPU limits. These are defense-in-depth controls, not a substitute for a hardened VM or dedicated host when executing untrusted model code. The current chain uses local deterministic detector functions; it does not execute model-generated code, download weights, or connect to model providers. To experiment with learned models later, add a bounded `ModelNode` implementation with a fixed input/output contract; keep model execution isolated from the API process.

## Standalone simulator

```sh
python labs/online_pattern_tools.py --digits 5000 --seconds 15 --damage-mode restore
```

Outputs go to `online_pattern_results/`. The default nodes detect question marks, greetings, digits, and approximate input length. The chain is a safe wiring prototype, not a generative model runtime. Pattern frequencies are exploratory signals, not statistical significance, prediction accuracy, or compression benchmarks.
