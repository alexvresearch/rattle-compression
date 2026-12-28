# Writing DEFLATE tokens

[Latest comparison · Finding the first different byte in a DEFLATE match](workload-prefix.md)

The [encoder](../compression_codecs/src/deflate.rt) now asks the
compiler to inline three small operations that write a token, a symbol
and a group of bits. This trades a little code size for fewer calls.
The benchmark executable grew from 213,368 to 217,392 bytes.

Each row reports the median and range of seven rounds of the
[same workload](workload.md). The reduction is relative to the
[previous revision](https://github.com/alexvresearch/rattle-compression/tree/cbb4ad8adc07fde652e95f66cb12f8e53402bc39).

| Run | Before (ms) | After (ms) | Python zlib (ms) | Reduction |
| --- | ---: | ---: | ---: | ---: |
| First | 25.879 (25.476–26.014) | 25.379 (24.884–25.921) | 22.295 (21.704–23.498) | 1.9% |
| Repeat | 25.576 (25.415–25.954) | 25.089 (24.663–25.471) | 21.796 (21.659–22.705) | 1.9% |
| Confirmation | 25.333 (25.020–26.323) | 24.991 (24.719–25.150) | 21.433 (21.246–22.175) | 1.4% |

The new build took less time in 17 of 21 paired rounds.

[Samples, checks and binary hashes](workload-writer.json) · [Driver](revisions.py)

The gains are small and the ranges overlap. Python zlib 1.3.1 still
finishes sooner. The timer includes both encoding and decoding
2,489,994 bytes at level six. Both Rattle builds produced 400,552
bytes and Python zlib produced 430,167. All recovered the input.

The [regression](../tests/zlib.rt) checks the exact bytes for a
14-byte match at distance 613. We separately checked archive identity
on 136 cases and 90 dictionary cases, and checked decoding across 80
window and wraparound cases. The byte comparisons are runtime checks.

## Reproduction

Build `./run build-workload` in each checkout using the
[workload instructions](workload.md). From this checkout run
`python3 benches/revisions.py /path/to/before /path/to/after` with
the two executables and the same Python dependencies.

On 27 December 2026 we used translated x86-64 Linux containers on an
Apple M4 Pro with eight virtual CPUs. The driver discards a warmup
round, rotates program order and starts each round in a fresh process.
It checks that the two builds print identical results and compares
them against the reference. We ran the proofs separately from the
`-O3 --unproved` timing builds. Results apply to this workload and host.
