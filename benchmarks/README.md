# AgentLab benchmark results

**76 of 180 guided repairs passed all three assertions.** Qwen2.5 with planning had the highest observed pass rate at 15/30. In a separate [full-loop pilot](pagination.md), neither checkpoint solved the multi-file pagination task.

[Raw guided traces](guided.jsonl) · [Protocol and weights](protocol.md) · [Paired pagination pilot](pagination.md) · [Audit code](audit.py)

## Guided expression repair

Two local Qwen2.5 0.5B Instruct checkpoints, three strategies, 30 tasks per combination, one greedy trial each. The model receives the failing function and visible check. The host supplies the function signature and return prefix. This measures expression repair with known location. Repository exploration is evaluated separately.

| Model | Strategy | Passed | Rate | Mean steps | Mean tokens | API cost | Loops | Visible failures | Hidden failures |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen2.5 | ReAct | 12/30 | 40.0% | 2.70 | 147.7 | $0 | 8 | 5 | 5 |
| Qwen2.5 | Plan | 15/30 | 50.0% | 3.50 | 251.3 | $0 | 7 | 2 | 6 |
| Qwen2.5 | Reflect | 14/30 | 46.7% | 3.37 | 230.3 | $0 | 4 | 7 | 5 |
| Qwen2.5-Coder | ReAct | 11/30 | 36.7% | 2.47 | 156.4 | $0 | 17 | 0 | 2 |
| Qwen2.5-Coder | Plan | 11/30 | 36.7% | 3.47 | 246.7 | $0 | 18 | 0 | 1 |
| Qwen2.5-Coder | Reflect | 13/30 | 43.3% | 3.23 | 247.0 | $0 | 14 | 1 | 2 |

## What changed?

**Repeated candidates dominated failures.** Of 104 failed trials, 68 ended with the same expression repeated on the second attempt. Across both models, reflection reduced loop stops from 25/60 to 18/60 compared with ReAct, a 28% relative reduction. Passes increased from 23 to 27, so some of the avoided loops still ended in incorrect repairs.

**Planning had different effects across checkpoints.** Qwen2.5 gained three tasks with planning (flatten, keys and tail) and lost none, with about 70% more tokens per task. The coder model gained tail and lost lower, leaving its total unchanged. Reflection gained keys and tail on the coder model at about 58% more tokens than ReAct.

**The public test alone overstated success.** An additional 21 trials passed the visible example but failed held-out checks. The first recorded candidate for absolute value was `0 if x < 0 else x`. It returned 4 for the public input 4 and zero for the held-out input −3. The expected answer was 3.

The experiment used 38,378 tokens in total. Each configuration has only 30 observations. One task changes the rate by 3.3 percentage points. These results describe the measured runs and provide no strong evidence that a strategy will win on other tasks or models.

## Explore the evidence

After installing AgentLab in the repository root, run the following commands. The audit checks that all 180 model, strategy and task combinations appear exactly once, reconciles event counts and token totals, and reports task-level gains and losses.

```bash
python benchmarks/audit.py
agentlab view benchmarks/guided.jsonl --out guided.html
agentlab view benchmarks/imports-pilot.jsonl --out pagination.html
```

