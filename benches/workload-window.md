# A smaller DEFLATE predecessor table

[Latest comparison · Finding the first different byte in a DEFLATE match](workload-prefix.md)

The [DEFLATE match finder](../compression_codecs/src/matches.rt) now keeps
one 16-bit link per byte of the 32,768-byte history. This cuts the table
from 128 to 64 KiB per active search without changing the maximum
distance. The encoder records positions starting at one and stops
when a link would return to the same distance or a nearer one.
The [wraparound tests](../tests/zlib.rt) cover the window boundary
and later turns through the table.

## Gateway round trip

Each row reports the median and range of seven rounds of the
[same workload](workload.md). Time changes are relative to the
[previous revision](https://github.com/alexvresearch/rattle-compression/tree/bffd2c0dc4e2787e0b3e067af690728aed15dd2e).

| Run | Before (ms) | After (ms) | Python zlib (ms) | Time change |
| --- | ---: | ---: | ---: | ---: |
| First | 24.061 (23.740–25.262) | 23.535 (23.059–23.828) | 22.662 (22.602–23.451) | -2.2% |
| Repeat | 23.423 (23.289–23.538) | 22.958 (22.715–23.107) | 22.473 (22.274–23.398) | -2.0% |
| Confirmation | 23.241 (23.012–23.454) | 22.847 (22.779–25.263) | 22.156 (21.891–23.152) | -1.7% |

The new build took less time in 20 of 21 paired rounds.

[Samples, checks and binary hashes](workload-window.json) · [Driver](revisions.py)

We encoded and decoded 16,384 gateway events at level six. Both Rattle
versions produced the same 400,552 bytes. Python zlib finished sooner
and produced 430,167 bytes. All three recovered the 2,489,994 input
bytes exactly.

## Encoding alone

| Encoder | Median (ms) | Range (ms) |
| --- | ---: | ---: |
| Previous revision | 19.931 | 19.802–20.118 |
| Current revision | 19.443 | 18.982–19.754 |
| Python zlib | 18.937 | 18.680–19.085 |

The new encoder was faster than its predecessor in 15 of 15 pairs.
We warmed up each encoder on the entire batch and rotated the order.
Timers covered `zlib::encode_at` or `zlib.compress(data, 6)`. Decoding
and file checks followed the timed call.

A separate build with timers inside each block measured matching and
tokenization at 16.636 ms before and
16.045 ms after. Instrumentation can change
the generated code. Use the first table for complete round trips.
[Encoding and stage samples](workload-window-controls.json)

## Output checks

The [zlib tests](../tests/zlib.rt) cover distance and link boundaries
and a long copy that only a higher search budget can reach.
We also checked 136 archives, 90 dictionary streams and 80 cases at
window and wraparound boundaries against the previous revision.
All 306 were byte-identical. Python zlib decoded the latter 170 too.

## Reproduction

Build `./run build-workload` in each checkout using the
[workload instructions](workload.md). From this checkout run
`python3 benches/revisions.py /path/to/before /path/to/after` with
the two executables and the same Python dependencies.

On 28 December 2026 we used translated x86-64 Linux containers on an
Apple M4 Pro with eight virtual CPUs. The driver discards a warmup
round, rotates program order and starts each round in a fresh process.
It checks that the two builds print identical results and compares
them against the reference. We ran the proofs separately from the
`-O3 --unproved` timing builds. Results apply to this workload and host.
