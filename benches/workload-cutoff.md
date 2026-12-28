# Checking the last usable four-byte DEFLATE key

[Latest comparison · Allocating the DEFLATE token buffer](workload-token-buffer.md)

The [match finder](../compression_codecs/src/matches.rt) records a
position only if four bytes remain. It now compares the position
against one cutoff for the input. For a buffer of length `n`, every
position below `n.saturating_sub(3)` has room for a key. This also
handles buffers shorter than four bytes.

This lets the compiler move the subtraction out of the loop that
records positions inside a match. The [contract](../compression_codecs/specs/Deflate.antt)
still describes the same update to the history tables. It checks
the number of bytes remaining at each position.

## Gateway round trip

Each row reports the median and range of seven rounds of the
[same workload](workload.md). Time changes are relative to the
[previous revision](https://github.com/alexvresearch/rattle-compression/tree/aeffb17e2d6d841980cc5f213668529279994fa2).

| Run | Before (ms) | After (ms) | Python zlib (ms) | Time change |
| --- | ---: | ---: | ---: | ---: |
| First | 23.639 (23.316–26.065) | 23.219 (22.966–23.483) | 23.480 (22.883–24.072) | -1.8% |
| Repeat | 23.444 (23.269–24.399) | 23.565 (23.220–23.918) | 23.681 (23.058–23.846) | +0.5% |
| Confirmation | 23.268 (23.116–24.063) | 23.507 (23.133–23.630) | 23.925 (23.380–23.990) | +1.0% |

The new build took less time in 14 of 21 paired rounds.

[Samples, checks and binary hashes](workload-cutoff.json) · [Driver](revisions.py)

We encoded and decoded 16,384 gateway events at level six. Both Rattle
versions produced the same 400,552 bytes. Python zlib produced
430,167 bytes. Rattle had the lower median in all three runs.
Compared with the previous Rattle version, the first median fell and
the other two rose.
All three recovered the 2,489,994 input bytes exactly.

The small differences warrant a [longer comparison](workload-cutoff-balanced.json).
We ran all six program orders seven times each by changing the driver
from 7 rounds to 42. The medians were 23.472 ms before,
23.274 ms after and 23.500 ms for Python zlib.
The new build beat its predecessor in 27 of 42 pairs.

## Encoding alone

| Encoder | Median (ms) | Range (ms) |
| --- | ---: | ---: |
| Previous revision | 19.929 | 19.586–21.587 |
| Current revision | 19.794 | 19.293–20.452 |
| Python zlib | 20.285 | 19.765–20.987 |

The new encoder took less time than its predecessor in 8 of 15
pairs and less time than Python zlib in 12 of 15.

In a second run of 60 rounds, the medians were 19.972 ms before,
19.810 ms after and 20.196 ms for Python zlib.
The new version finished ahead of the previous one in 38 of 60 pairs
and ahead of Python zlib in 53 of 60. These are small differences
on this particular batch.

We warmed up each encoder on the entire batch and rotated the order.
Timers covered `zlib::encode_at` or `zlib.compress(data, 6)`. Decoding
and file checks followed the timed call.

A separate build with timers inside each block measured matching and
tokenization at 16.518 ms before and
15.914 ms after. Instrumentation can change
the generated code. Use the first table for complete round trips.
[Encoding and stage samples](workload-cutoff-controls.json)

## Output checks

The [zlib tests](../tests/zlib.rt) include a stream whose first match
copies eight dictionary bytes. A second match must find the four bytes
at the end of that copy. The test checks the exact stream and decodes
it with the original dictionary.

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
