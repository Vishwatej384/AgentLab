"""Run an immutable source snapshot in a disposable container."""

import json
import subprocess
import threading
import uuid

IMAGE = "python:3.12-alpine@sha256:bc21b0346f531d55bcf3759f1f03df668fa0f0ba6bb1f5fa50f395f9dd680ea7"
BOOT = """import sys,json,resource,os,pathlib
resource.setrlimit(resource.RLIMIT_AS,(268435456,)*2)
files,argv,strict=json.load(sys.stdin)
if strict:
 root=pathlib.Path('/sys/fs/cgroup')
 try:
  cpu,period=(root/'cpu.max').read_text().split()
  if int(cpu)>int(period) or int((root/'memory.max').read_text())>268435456: raise ValueError
 except (OSError,ValueError):
  sys.exit(125)
for name,body in files.items():
 p=pathlib.Path(name)
 p.parent.mkdir(parents=True,exist_ok=True)
 p.write_text(body)
os.execvp(argv[0],argv)
"""


def run(files, argv, timeout=12, process_limits=False):
    if not process_limits and subprocess.check_output(
        ["docker", "info", "--format", "{{.CgroupDriver}}"], text=True, timeout=5
    ).strip() in ("", "none"):
        raise RuntimeError(
            "Docker cgroups unavailable. Use --process-limits only with trusted fixtures"
        )
    name = "lab-" + uuid.uuid4().hex
    flags = [
        "docker",
        "run",
        "--rm",
        "-i",
        "--pull=never",
        "--name",
        name,
        "--network=none",
        "--read-only",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--user=65534:65534",
        "--cpus=1",
        "--memory=256m",
        "--memory-swap=256m",
        "--pids-limit=32",
        "--ulimit=cpu=8",
        "--ulimit=nproc=32",
        "--ulimit=fsize=1048576",
        "--tmpfs=/work:rw,noexec,nosuid,size=16m,mode=1777",
        "-w",
        "/work",
        IMAGE,
        "python",
        "-IB",
        "-c",
        BOOT,
    ]
    with subprocess.Popen(
        flags, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT
    ) as p:
        output = bytearray()

        def drain():
            while chunk := p.stdout.read(8192):
                output.extend(chunk)
                del output[:-8192]

        reader = threading.Thread(target=drain, daemon=True)
        reader.start()

        def feed():
            try:
                p.stdin.write(json.dumps([files, argv, not process_limits]).encode())
                p.stdin.close()
            except BrokenPipeError:
                pass

        writer = threading.Thread(target=feed, daemon=True)
        writer.start()
        try:
            code = p.wait(timeout=timeout)
        except subprocess.TimeoutExpired as exc:
            p.kill()
            subprocess.run(["docker", "rm", "-f", name], capture_output=True, timeout=5)
            raise TimeoutError("sandbox stopped") from exc
        writer.join(2)
        reader.join(2)
        log = output.decode(errors="replace")
        if code in (125, 126, 127):
            raise RuntimeError(
                log
                or "Docker worker failed. Verify CPU and memory limits on cgroup v2."
            )
        return code, log
