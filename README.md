# AgentLab

[![checks](https://github.com/Vishwatej384/AgentLab/actions/workflows/ci.yml/badge.svg)](https://github.com/Vishwatej384/AgentLab/actions/workflows/ci.yml)

A Python agent runtime built from scratch. Give it a failing test and a small Python repository. It returns a reviewable patch, the test verdict and a step-by-step trace. The core runs on the standard library and Docker.

[Architecture](docs/architecture.md) · [Benchmark results](benchmarks/README.md) · [Execution boundary](docs/safety.md) · [Example patch](examples/discount.patch)

**A real run** · Qwen2.5-Coder 0.5B read `shop.py`, replaced addition with subtraction and reran the failing discount test. The local run took 3 model calls, 989 tokens and 29.9 seconds. The task prompt specified the intended arithmetic. This is a smoke test.

![A local model edits the discount function in AgentLab's trace viewer](docs/replay.png)

## Replay the example

Python 3.11+ is enough to open a saved run. The replay is a standalone HTML file. Select a trial and use the arrow keys to step through observations.

```bash
git clone https://github.com/Vishwatej384/AgentLab.git
cd AgentLab
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .
agentlab view examples/discount-trace.jsonl --out replay.html
```

## Repair a repository

Use Docker with cgroup v2 and a local Ollama server. Start Ollama and pull the model on the host. The worker image is pulled once before running offline containers.

```bash
docker pull "$(agentlab image)"
ollama pull qwen2.5-coder:7b
agentlab run examples/discount \
  'Discount should subtract the amount from the price.' \
  --test 'python test_shop.py' --model qwen2.5-coder:7b --strategy react
```

The command prints a status and a run directory. Review `changes.patch` and `trace.jsonl` there. Source files stay untouched. Only `pass` exits with code zero. Use a test command that works with standard-library Python on Alpine. There is no dependency installation step inside a worker.

| Option | Purpose |
| --- | --- |
| `--strategy react\|plan\|reflect` | Choose the next action directly, plan first, or reflect after a failed test |
| `--steps 18 --seconds 240` | Bound model decisions and run duration |
| `--tokens 60000 --context 16384 --output 768` | Limit total tokens, per-call window and generation |
| `--memory` | Recall prior successful tasks and paths for this repository |
| `--endpoint https://…/v1` | Use an OpenAI-compatible chat service with JSON output and usage reporting |
| `--input-rate 1 --output-rate 2 --cost 0.50` | Example USD per million token rates and per-run budget. Replace rates with actual prices. Defaults assume free inference. |

If required, set `AGENTLAB_API_KEY` in your environment. A remote provider receives repository observations. See [safety and limitations](docs/safety.md) before choosing a provider or running unfamiliar code.

### Direct GGUF inference

The optional local extra builds llama.cpp and may need CMake and a C++ compiler. Use the ChatML weights in the [benchmark report](benchmarks/README.md). To reproduce the trace from the screenshot, place the coder weights outside the checkout.

```bash
python -m pip install -e '.[local]'
agentlab run examples/discount \
  'Fix discount by subtracting amount from price. Read shop.py then edit only the return line then run tests.' \
  --test 'python test_shop.py' --model ../Qwen2.5-Coder.gguf \
  --steps 6 --context 4096 --output 128
```

## Evaluate

Across **180 guided trials**, repeated expressions accounted for 68 of 104 failures. Reflection cut repeat stops from 25 to 18 across both checkpoints. In the [multi-file pilot](benchmarks/pagination.md), including imported source improved correct-file edits from 0/6 to 6/6. All six revised attempts still failed the pagination test.

The full agent loop supports 30 small mutations and 5 separate multi-module projects. Start with one task. Each model runs all three strategies. Output files must be new.

```bash
agentlab eval --model qwen2.5-coder:7b --count 1 --out smoke.jsonl
agentlab eval --model qwen2.5-coder:7b --suite projects --out projects.jsonl
agentlab report projects.jsonl
agentlab view projects.jsonl --out projects.html
```

Omit `--count` for a whole suite. Repeat `--model` to compare models and set `--repeats` for repeated trials. The separate `guided` command fixes the target file and expression location for small models. Its scores measure a narrower task. [Read the protocol and results](benchmarks/README.md).

## Development

```bash
python -m unittest -v
LAB_DOCKER=1 python -m unittest tests.test_docker -v
```

CI checks Python 3.11–3.13, package installation, formatting, worker isolation, timeout cleanup, a scripted evaluation and all 35 broken and reference snapshots.

[MiniVec](https://github.com/Vishwatej384/MiniVec) is my companion project on vector search. AgentLab uses SQLite for its small memory store and has no MiniVec dependency.

