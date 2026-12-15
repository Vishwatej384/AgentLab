# Reproduction protocol

## Inputs

These hand-written tasks are part of the repository. No external task dataset is required. See [mutations](../agentlab/tasks.py), [assertions](../agentlab/fixtures.py) and [project sources](../agentlab/projects.py). Each has one visible failure and two additional examples. Reference fixes and hidden examples stay out of the model prompt. Docker integration tests check every broken/fixed pair.

| Model filename | SHA-256 |
| --- | --- |
| Qwen2.5-Coder.gguf | `1d9614638d18024d0fbb36575a15f1302a3adf044df10345688ec4f6e1c4ff32` |
| Qwen2.5.gguf | `74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db` |

From the repository root, after activating a Python 3.12 environment, download the Q4_K_M instruct checkpoints. Check their respective model cards and licenses before use.

```bash
python -m pip install -e '.[local]'
docker pull "$(agentlab image)"
curl -fL https://huggingface.co/Qwen/Qwen2.5-Coder-0.5B-Instruct-GGUF/resolve/main/qwen2.5-coder-0.5b-instruct-q4_k_m.gguf -o ../Qwen2.5-Coder.gguf
curl -fL https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/qwen2.5-0.5b-instruct-q4_k_m.gguf -o ../Qwen2.5.gguf
sha256sum ../Qwen2.5*.gguf
```

The measured runs used CPU inference via llama-cpp-python 0.3.16 with greedy decoding and seed 42. This host used rootless Docker without cgroup controllers, so the measured invocations added `--process-limits` for these fixtures. The commands below assume full cgroup v2 enforcement. [Read the safety notes](../docs/safety.md). Inference and Docker overlapped on a shared host, so times are diagnostic only. Local inference had zero API charges. Energy and hardware costs are excluded.

## Guided track

```bash
agentlab guided ../Qwen2.5-Coder.gguf ../Qwen2.5.gguf --jobs 6 --out study.jsonl
agentlab report study.jsonl
agentlab view study.jsonl --out study.html
python benchmarks/audit.py
```

The audit reads the committed data. Every guided trial receives a task statement, the visible assertion and the defective function. The runtime supplies the signature and `return` prefix. A model generates up to 32 tokens on one line. It has at most two attempts. Planning and reflection can each generate up to 24 tokens. The 1,024-token model context and these call limits bound the experiment.

* **react** directly proposes a repair, then conditions a second attempt on feedback if the first fails publicly.
* **plan** generates one sentence before attempting a repair.
* **reflect** generates an explanation before retrying a public failure.

One step in this track means one generation or one test observation. The cache shares a Docker verdict only for the same task and identical source. Repeated unchanged expressions can be rejected without another execution. A hidden failure ends the trial immediately. The model never receives hidden diagnostic feedback. `loop` includes repeating the original mutation or a failed candidate on the second attempt.

## Full tool loop

```bash
agentlab eval --suite projects --count 1 \
  --model ../Qwen2.5-Coder.gguf --model ../Qwen2.5.gguf \
  --context 4096 --steps 5 --output 128 --out pagination.jsonl
agentlab view pagination.jsonl --out pagination.html
```

This pilot selects the first multi-module task. Omit `--count 1` for all five projects. Use `--suite micro` for the 30 function-level tasks under the JSON action protocol. Each step is one model request. The baseline, read observations, tests and hidden checks are traced separately. Every trial starts fresh and receives a task, file list and failure log. A model must produce JSON actions, provide edit arguments and trigger verification. A step-budget stop is a failure even if an unverified candidate looks promising.

Both tracks report one greedy trial per task, strategy and checkpoint. Reruns may vary with inference build and platform. These synthetic examples have limited coverage and can resemble training data. Do not extrapolate rates to arbitrary GitHub issues.

