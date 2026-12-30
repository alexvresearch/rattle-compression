"""Times the writers here and at an older Git revision on the files of `profiles.py`.

    python3 benches/writing.py REVISION

Both builds must give the same bytes. They take turns, nine times each, in a
process of their own, and the table has the median of the best times.
"""
import io
import os
import pathlib
import statistics
import subprocess
import sys
import tarfile
import tempfile

from profiles import IMAGE, ROOT, events, source, table

ROUNDS = 9


def build(root):
    return subprocess.run([pathlib.Path(root) / "run", "build-workload"], cwd=root, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          env={**os.environ, "PROGRAM": "benches/writing.rt"}, check=True).stdout


def build_older(revision):
    """Its `run` may only know the name `workload.rt`, so the program goes there too."""
    saved = subprocess.check_output(["git", "archive", revision], cwd=ROOT)
    with tempfile.TemporaryDirectory() as folder:
        with tarfile.open(fileobj=io.BytesIO(saved)) as tar:
            tar.extractall(folder, filter="data")
        for name in ("writing.rt", "workload.rt"):
            (pathlib.Path(folder) / "benches" / name).write_bytes((ROOT / "benches/writing.rt").read_bytes())
        return build(folder)


def main():
    files = {"events": events(), "table": table(), "source": source()}
    sent = io.BytesIO()
    with tarfile.open(fileobj=sent, mode="w") as tar:
        for name, data in {"before": build_older(sys.argv[1]), "after": build(ROOT), **files}.items():
            info = tarfile.TarInfo(name)
            info.size, info.mode = len(data), 0o755
            tar.addfile(info, io.BytesIO(data))
    turns = [("before", "after") if i % 2 == 0 else ("after", "before") for i in range(ROUNDS)]
    runs = " && ".join(f"echo SIDE {side} && ./{side} {form} {level} {name}" for form in ("zlib", "lz4", "zstd")
                       for level in (1, 3, 6, 9) for name in files for turn in turns for side in turn)
    done = subprocess.run(["docker", "run", "--rm", "-i", "--network", "none", "--platform", "linux/amd64", IMAGE, "sh", "-c",
                           f"cd $(mktemp -d) && tar --no-same-owner -xf - && {runs}"], input=sent.getvalue(), stdout=subprocess.PIPE, check=True)
    times, outputs, side = {}, {}, None
    for row in done.stdout.decode().splitlines():
        if row.startswith("SIDE "):
            side = row[5:]
        elif row.startswith("RESULT "):
            _, name, form, level, micros, size, mark = row.split()
            case = name, form, int(level)
            assert outputs.setdefault(case, (size, mark)) == (size, mark), f"Different bytes for {case}"
            times.setdefault(case, {"before": [], "after": []})[side].append(int(micros))
    print("| File | Format | Level | Bytes | Before | After | Change | Rounds won |")
    print("| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |")
    for (name, form, level), both in times.items():
        old, new = (statistics.median(both[side]) for side in ("before", "after"))
        won = sum(a < b for a, b in zip(both["after"], both["before"]))
        print(f"| {name} | {form} | {level} | {int(outputs[name, form, level][0]):,} | {old / 1000:.1f} ms | {new / 1000:.1f} ms "
              f"| {100 * (new / old - 1):+.0f}% | {won} of {ROUNDS} |")


if __name__ == "__main__":
    main()
