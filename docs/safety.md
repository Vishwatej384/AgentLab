# Execution boundary

AgentLab is a local development tool for repositories you are authorized to test. Review the inputs before running. Docker shares the host kernel. For hostile workloads, use an isolated disposable VM with no secrets and stronger supervision.

## What runs where

The Python controller, HTTP client, model inference, JSON parsing, text edits and viewer generation run on the host. Repository imports, test commands and permitted shell commands run inside Docker. Never install a target repository as part of setting up the controller.

Each worker starts from a pinned Python Alpine image. Files arrive over stdin. There are no host directory mounts, Docker socket mounts, forwarded API keys, published ports or network interfaces beyond loopback. The worker runs as UID 65534, drops capabilities and uses a read-only root filesystem with a 16 MiB work tmpfs. Work disappears on exit. The controller keeps the final 8 KiB of combined output and attempts forced container cleanup after a timeout.

| Resource | Default limit |
| --- | --- |
| CPU | One CPU quota, 8 CPU seconds per process |
| Memory | 256 MiB container, 256 MiB virtual address space per process |
| Processes | 32 |
| File size | 1 MiB |
| Snapshot | 2 million characters, 200,000 bytes per source file |

By default the controller requires a cgroup driver and the worker verifies cgroup v2 CPU and memory limits before launching the command. The explicit `--process-limits` fallback skips these checks for trusted examples on rootless machines without controllers. Docker flags and process limits remain set, but aggregate CPU and memory may be unenforced. No host-execution fallback exists.

## Permissions

* Read and search operate on the snapshot. The loader includes Python, Markdown, text, JSON, CSV and TOML. It excludes hidden paths, symlinks, virtual environments named venv, node_modules and bytecode caches.
* Edits are limited to existing Python sources. Paths containing test, conftest.py and explicitly locked fixtures are protected. The old string must identify one match. A flattened signature plus return line may be rejoined when both identify a single location.
* Model shell calls accept only `ls`, `ls -R`, `pwd` and `python --version`. The user controls the separate test command. It is split into arguments without shell interpolation. Model-generated Python is arbitrary code within the worker.
* Held-out assertions stay out of the prompt and editable snapshot. In the guided track the grade file is present in the test container. In full evaluation a separate worker receives it. Code executing alongside tests can interfere with the test process. Treat this as a cooperative benchmark, not adversarial grading.

## Data handling

Files, tests and logs may include sensitive data or misleading instructions. Inspect a clean copy first. A remote endpoint receives the task, file list and model observations. Use a trusted endpoint over HTTPS for remote calls. Set `AGENTLAB_API_KEY` only for the intended service. Local GGUF inference avoids outbound model requests. Confirm model provenance before loading a weights file.

Traces, patches, standalone replay pages and memory can contain source. Keep them private unless reviewed. The viewer escapes embedded JSON and inserts strings as text. Review patches before applying, especially after a non-passing run. Only a passing command can certify the checks it actually ran. Use a command that fails on the original bug and includes regression tests.

