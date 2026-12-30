"""Size, time and memory of each Zstandard level, on files that this makes.

Run from the repository root with Docker and the `zstd` tool on PATH. The tool
reads back every frame, and its own sizes are in the last columns.
"""
import io
import json
import os
import pathlib
import random
import struct
import subprocess
import tarfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
IMAGE = "ghcr.io/rattle-tools/rattle@sha256:63a26ab8cb51849f2247d9e47f4b2af3a6fcb786e558e908f761bcdba9cdddc8"
LEVELS = 3, 6, 9, 10, 11, 12, 13, 14, 15
rng = random.Random(11)


def events():
    time, lines = 1_750_000_000_000, []
    for _ in range(9000):
        time += rng.randrange(8)
        lines.append(json.dumps({
            "time_ms": time, "request_id": f"{rng.getrandbits(64):016x}", "host": f"edge-{rng.randrange(12):02}",
            "route": rng.choice(["GET /products", "GET /search", "POST /cart"]), "user": rng.randrange(3000),
            "status": rng.choice([200] * 20 + [401, 503]), "bytes": rng.randrange(200, 24000)}, separators=(",", ":")))
    return "\n".join(lines).encode()


def table():
    first, second, rows = 0, 0, []
    for _ in range(100_000):
        first += rng.randrange(1, 5)
        second += rng.randrange(-20, 21)
        rows.append(struct.pack("<iif", first, second, rng.randrange(100) / 4))
    return b"".join(rows)


def source():
    """The Rattle files and proofs of this repository, as they are in Git."""
    names = subprocess.check_output(["git", "ls-files", "compression_codecs", "compression_lz4"], cwd=ROOT, text=True).split("\n")
    return b"".join((ROOT / name).read_bytes() for name in sorted(names) if name.endswith((".rt", ".antt")))[:1_000_000]


def main():
    files = {"events": events(), "table": table(), "source": source()}
    app = subprocess.run([ROOT / "run", "build-workload"], cwd=ROOT, env={**os.environ, "PROGRAM": "benches/profiles.rt"},
                         stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, check=True).stdout
    sent = io.BytesIO()
    with tarfile.open(fileobj=sent, mode="w") as tar:
        for name, data in {"app": app, **files}.items():
            info = tarfile.TarInfo(name)
            info.size, info.mode = len(data), 0o755
            tar.addfile(info, io.BytesIO(data))
    runs = " && ".join(f"./app {name} {level} >&2" for name in files for level in LEVELS)
    script = f"cd $(mktemp -d) && tar --no-same-owner -xf - && {runs} && tar -cf - *.zst"
    done = subprocess.run(["docker", "run", "--rm", "-i", "--network", "none", "--platform", "linux/amd64", IMAGE, "sh", "-c", script],
                          input=sent.getvalue(), capture_output=True, check=True)
    frames = {item.name: tar.extractfile(item).read() for tar in [tarfile.open(fileobj=io.BytesIO(done.stdout))] for item in tar}
    print("| File | Level | Bytes | Write | Memory | `zstd` 1.6.0 at the same level | at 19 |")
    print("| --- | ---: | ---: | ---: | ---: | ---: | ---: |")
    for row in done.stderr.decode().splitlines():
        if not row.startswith("RESULT"):
            continue
        _, name, level, size, micros, memory = row.split()
        frame = frames[f"{name}.{level}.zst"]
        assert len(frame) == int(size)
        assert subprocess.run(["zstd", "-q", "-d", "-c"], input=frame, capture_output=True, check=True).stdout == files[name]
        theirs = [len(subprocess.run(["zstd", "-q", f"-{n}", "--no-check", "-c"], input=files[name], capture_output=True, check=True).stdout) for n in (level, 19)]
        print(f"| {name} | {level} | {int(size):,} | {int(micros) / 1000:.0f} ms | {int(memory) / 1024:.0f} MiB | {theirs[0]:,} | {theirs[1]:,} |")
    print(", ".join(f"{name} has {len(data):,} bytes" for name, data in files.items()))


if __name__ == "__main__":
    main()
