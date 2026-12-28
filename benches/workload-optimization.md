# Archiving gateway logs

[Latest comparison · Finding the first different byte in a DEFLATE match](workload-prefix.md)

[Previous comparison · Following DEFLATE matches across the 32 KiB window](workload-links.md)

[Previous comparison · Computing the zlib checksum with byte weights](workload-adler.md)

[Previous comparison · Finding DEFLATE length and distance codes](workload-symbols.md)

[Previous comparison · Following DEFLATE match distances](workload-tuning.md)

[Previous comparison · Smaller DEFLATE match chains](workload-followup.md)

Filtering copy candidates cut median round-trip time by **39.3%** in this run.
The [workload](workload.md) and reference use the same inputs, timing boundaries
and accuracy checks as the [previous comparison](https://github.com/alexvresearch/rattle-compression/tree/e67e0c35fce97f147b10e3d52e14551bff6769a4/benches/workload.md).

| Implementation | Median (ms) | Range (ms) |
| --- | ---: | ---: |
| Rattle before | 56.565 | 55.743–59.583 |
| Rattle after | 34.350 | 33.775–35.271 |
| Python zlib | 22.032 | 21.374–26.556 |

[Seven rounds and binary hashes](workload-optimization.json) · [Timing driver](revisions.py)

## What changed

During DEFLATE match selection, a candidate must cover four bytes and
beat the best available length to change the chosen copy. The writer checks
four required bytes first. It also carries the pending copy length into
the search one byte ahead. A mismatch rules out that candidate without
scanning its prefix. The level, search budget and decoder are unchanged.

The two Rattle versions produced byte-identical 400,552-byte archives in
every round. Both restored the 2,489,994 input bytes. The checker also
decoded the Rattle archive with zlib. Python zlib finished sooner and
produced 430,167 bytes. The speed and size tradeoff depends on the input.

All five library proof targets passed. The [regression cases](../tests/zlib.rt)
cover equal lengths, a longer copy one byte ahead and a short tail.
A separate before-and-after test compared 80 archives across levels 0–9,
including dictionary inputs. Byte identity is a runtime observation for
these inputs. The proof contracts cover valid matches and bounds.

## How to repeat the run

Measured on 27 December 2026 on an Apple M4 Pro with eight virtual CPUs
in an ARM Linux VM running translated Linux x86-64 containers. Native
results may differ. The harness checks one preliminary round, then runs
seven rounds in fresh processes with a warm-up per program. It rotates
the order and reverses direction after each cycle. Each round must pass
the original peer checks and produce identical output across revisions,
excluding the timer. Only the application work inside each timer counts.
The Rattle programs use `-O3 --unproved`. Proof checks run separately.

From a checkout of this revision with the [usual prerequisites](workload.md#reproduce-the-comparison),
build [the previous version](https://github.com/alexvresearch/rattle-compression/tree/e67e0c35fce97f147b10e3d52e14551bff6769a4) in a temporary folder. The first
binary must match the previous benchmark's SHA-256 to reproduce this exact
build. Different compilers or build environments can change that hash.

```sh
set -e
mkdir -p .work/bench
before=$(mktemp -d)
git archive e67e0c35fce97f147b10e3d52e14551bff6769a4 | tar -xf - -C "$before"
(cd "$before" && ./run build-workload) > .work/bench/before
./run build-workload > .work/bench/after
chmod +x .work/bench/before .work/bench/after
python3.12 -B benches/revisions.py .work/bench/before .work/bench/after
```
