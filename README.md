# Show Your Work: a bank assistant you can audit

Built for the ContextCon hackathon. Three agents share memory through [Meko](https://mekodata.ai), and a dashboard shows
**why** each answer was given: which agent acted, what the bank said, what was remembered and which rule applied.

**Everything here is invented.** The bank is simulated, no money is moved and there are no real customers.

## The agents

| Agent | What it does |
|---|---|
| Reception | Reads the message and passes it on |
| Operations | Balance and Bizum (instant payments). Nothing is sent without the customer's "yes" |
| Advisor | Product conditions and loan requests. A person decides every loan |

Code, not the model, checks amounts and balance and performs actions. Models are Claude Haiku 5.5 through LangChain.

## Setup

You need Python 3.10 or newer, an [Anthropic API key](https://console.anthropic.com) and a Meko account with an API key.

1. In Meko, create a new, empty datapack and copy its id.
2. Install and configure:

       python3 -m venv .venv && . .venv/bin/activate
       pip install -r requirements.txt
       cp .env.example .env      # then fill in the three values

## Run

    python main.py --seed    # first time only: stores the 30 bank rules in Meko, then chats
    python main.py           # chat with the bank; type "exit" to finish
    python -m web.server     # web at http://127.0.0.1:8765: chat, traces, comparison and shared memory

Try: "¿Cuánto saldo tengo?", "Envía un Bizum de 20 euros al 600000001", "Quiero un préstamo de 8000 euros para un coche".

## Traces

Every step is an OpenTelemetry span written to `data/spans.jsonl`: model calls (messages, answer, tokens, time), Meko
calls, bank reads and actions, and the customer's confirmation. One customer message is one trace. Everything is kept,
which is only acceptable because the data is invented.

## Correct a rule

On the **Shared memory** page, press **Edit** on a bank rule and save: it is overwritten in Meko and the before and after
are recorded. Ask again and the agents answer with the new rule. The benchmark expects the original rules and `--seed`
adds the original ones again, so put a rule back after trying it.

## Benchmark

    python benchmark.py      # 8 questions x 10 runs, with and without Meko; resumes if it stops

Without Meko the 30 rules are pasted into every message; with Meko the agents search for them. Meko is only read during
the benchmark, so every attempt starts the same. Run `--seed` first. The Comparison page shows the results.

Our run (Claude Haiku 5.5, 80 tasks per mode):

| | Without Meko | With Meko |
|---|---|---|
| Tokens per task | 2,394 | 1,128 (-53%) |
| Model cost per 1,000 tasks | $0.281 | $0.151 (-46%) |
| Median latency | 1.84 s | 2.94 s (+60%) |
| Correct answers | 100% | 100% |

Meko saves tokens and adds latency (the memory search takes about 1 s). Limits: "correct" only checks that the expected
figure or action is there, the questions are simple, and the cost does not include Meko.

## Tests

    python -m unittest discover -s tests

## Credits

The dashboard's look follows [MemTrace](https://github.com/martia-es/memtrace), open-source observability for AI agents.
MemTrace is not needed to run this project. MIT licence.
