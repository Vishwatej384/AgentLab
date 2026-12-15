# How AgentLab runs a repair

```mermaid
flowchart LR
  R[Repository] --> S[Text snapshot]
  S --> B[Baseline tests]
  B --> L[Agent loop]
  M[SQLite memory] --> L
  L --> C[Context and budget check]
  C --> A[Chat model]
  A --> V[JSON validator]
  V -->|invalid observation| L
  V --> T[Tool registry]
  T -->|read/search/edit| S
  T -->|tests or allowed shell| D[Fresh Docker worker]
  D -->|observation| L
  D -->|passing tests| G[Optional held-out grade]
  L --> J[Trace and patch]
```

## One decision

The host loads text into a dictionary. Each call to `solve` starts with a failing command. An initially green repository gets `already_green` and earns no credit. The model proposes one JSON object per turn.

```json
{"tool":"edit","args":{"path":"shop.py","old":"price + amount","new":"price - amount"}}
```

`tools.parse` checks exact object keys, registered names and argument types. Three consecutive malformed replies end a run. A valid action can still be denied by repository policy. Denials are observations. The third identical action since the last successful edit stops the loop. The step limit catches cycles involving different edits.

`tests` and `finish` both execute the user-specified command. A failed finish ends the run. The evaluation harness starts a fresh worker with additional checks after a public pass. There is no parsing of model prose to decide correctness.

## Planners

| Strategy | Decision rule |
| --- | --- |
| react | Choose an action from the current observations. |
| plan | Require a plan action before execution. It consumes one model step. |
| reflect | Require a reflection action after a failed tests action. |

The GGUF adapter uses ChatML and a grammar generated from the same schema as the parser. It narrows the next action to read on initial inspection, edit following a read and tests following an edit. The HTTP adapter lets the model select tools and enforces mandatory phases in the loop. Guided expression completion is a separate experiment detailed in the [report](../benchmarks/README.md).

## Accounting

A step is a model request, including malformed replies. The trace records separate model and tool events. Before a request, the runtime keeps the system instructions and task and adds the newest complete turn pairs that fit. It reserves UTF-8 bytes of serialized messages plus 64 for framing and a maximum output allowance. This is a conservative heuristic for typical byte-level tokenizers. If the fixed prompt cannot fit, the run ends with `context`. Long logs and observations are clipped.

The cost estimate in USD uses `(input_tokens × input_rate + output_tokens × output_rate) / 1,000,000`. Rates default to zero for local models. Use published rates for a remote model and separate evaluation invocations for differently priced models. Provider usage replaces the reservation after each call. A custom tokenizer, hidden provider overhead or interrupted request can make actual billing differ. Set provider-side spending limits too.

The loop checks elapsed time between calls and caps each call at the smaller of 60 seconds and remaining time. Network socket timeouts and local generation stopping criteria are cooperative. Cleanup, model loading and a long prompt evaluation can extend wall time.

## Persistence

`run` writes a JSONL trace and a unified diff under a new directory in `runs/`. The repository stays unchanged. Opt-in memory stores a short task description and changed paths from successful runs in SQLite. Retrieval uses the last three wins for the absolute repository path. Evaluation disables memory and starts from the same snapshot for each strategy.

## Extension points

A model supplies a name, a price function and a callable returning raw JSON text, input count and output count. See `tests/test_runtime.py` for a deterministic adapter. To add a tool, define its argument types in `SCHEMAS`, implement its policy and behavior in `Repo.execute`, and test invalid inputs as well as successful calls. Keep any new process execution inside `sandbox.run`.

