# Finding the first different byte in a DEFLATE match

[Latest comparison · Checking the last usable four-byte DEFLATE key](workload-cutoff.md)

The [match finder](../compression_codecs/src/matches.rt) now compares
eight bytes at a time when both inputs have room. It reads each group as
a little-endian integer. If the integers differ, the number of trailing
zero bits in their XOR, divided by eight and rounded down, counts the
matching bytes. It checks the final one to seven bytes individually.

This keeps the same search depth, 32 KiB history and
[64 KiB predecessor table](workload-window.md). The proofs cover the
bounds and equality of the matched bytes. We checked identical archive
output separately.

## Gateway round trip

Each row reports the median and range of seven rounds of the
[same workload](workload.md). Time changes are relative to the
[previous revision](https://github.com/alexvresearch/rattle-compression/tree/2ac554eaeb4a72f9767840251e64a24295945a2d).

| Run | Before (ms) | After (ms) | Python zlib (ms) | Time change |
| --- | ---: | ---: | ---: | ---: |
| First | 23.559 (22.974–25.380) | 22.951 (22.632–23.452) | 22.429 (22.129–23.402) | -2.6% |
| Repeat | 22.811 (22.593–22.994) | 22.363 (22.304–22.484) | 22.131 (22.024–22.814) | -2.0% |
| Confirmation | 22.757 (22.461–22.984) | 22.236 (21.893–22.429) | 22.082 (21.515–22.489) | -2.3% |

The new build took less time in 21 of 21 paired rounds.

[Samples, checks and binary hashes](workload-prefix.json) · [Driver](revisions.py)

We encoded and decoded 16,384 gateway events at level six. Both Rattle
versions produced the same 400,552 bytes. Python zlib produced
430,167 bytes and had a lower median in each of the three runs.
All three recovered the 2,489,994 input bytes exactly.

## Encoding alone

| Encoder | Median (ms) | Range (ms) |
| --- | ---: | ---: |
| Previous revision | 19.420 | 19.288–20.701 |
| Current revision | 18.851 | 18.378–19.158 |
| Python zlib | 18.926 | 18.784–19.635 |

The new encoder took less time than its predecessor in 15 of 15
pairs and less time than Python zlib in 10 of 15. The two fastest
medians differ by under a tenth of a millisecond and their ranges
overlap.
We warmed up each encoder on the entire batch and rotated the order.
Timers covered `zlib::encode_at` or `zlib.compress(data, 6)`. Decoding
and file checks followed the timed call.

A separate build with timers inside each block measured matching and
tokenization at 15.937 ms before and
15.391 ms after. Instrumentation can change
the generated code. Use the first table for complete round trips.
[Encoding and stage samples](workload-prefix-controls.json)

## Output checks

The [zlib tests](../tests/zlib.rt) move a one-bit mismatch through all 64
positions in the second eight-byte group of a dictionary match. Moving
the bit within the same byte must leave the encoded stream unchanged.
Each stream must also decode to the original bytes.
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
