# Reusing the DEFLATE search key

[Latest comparison · Finding the first different byte in a DEFLATE match](workload-prefix.md)

The [encoder](../compression_codecs/src/matches.rt) used to read the
same four bytes for every candidate in a chain. A longer match must
contain those bytes. Now the search loads them once and reuses them
until a candidate passes that test. It still checks the full match
before accepting a copy.

The predecessor table now has one slot for each 16-bit position.
That doubles it from 64 to 128 KiB, adding **64 KiB per active search
table**. The maximum distance stays at 32,768 bytes. The search budget
and the order of candidates are unchanged.

When writing length and distance codes, the [block coder](../compression_codecs/src/deflate.rt)
checks both ends of the suggested interval. It uses the matching
interval immediately and falls back to scanning from the start if
the suggestion misses.

## Gateway round trip

Each row reports the median and range of seven rounds of the
[same workload](workload.md). Time changes are relative to the
[previous revision](https://github.com/alexvresearch/rattle-compression/tree/d860cd13b1e59d406c5b533bc1c20342d92cb018).

| Run | Before (ms) | After (ms) | Python zlib (ms) | Time change |
| --- | ---: | ---: | ---: | ---: |
| First | 25.380 (25.222–26.162) | 23.556 (23.173–24.725) | 22.583 (21.864–23.412) | -7.2% |
| Repeat | 25.298 (25.003–25.682) | 23.503 (23.023–23.893) | 22.225 (21.541–22.929) | -7.1% |
| Confirmation | 25.710 (24.531–26.983) | 23.710 (23.211–24.309) | 22.192 (21.680–22.799) | -7.8% |

The new build took less time in 21 of 21 paired rounds.

[Samples, checks and binary hashes](workload-matches.json) · [Driver](revisions.py)

We encoded and decoded 16,384 gateway events at level six. Both Rattle
versions produced the same 400,552 bytes. Python zlib finished sooner
and produced 430,167 bytes. All three recovered the 2,489,994 input
bytes exactly.

## Encoding alone

| Encoder | Median (ms) | Range (ms) |
| --- | ---: | ---: |
| Previous revision | 21.960 | 21.425–22.330 |
| Current revision | 20.217 | 19.460–21.002 |
| Python zlib | 19.090 | 18.640–19.804 |

The new encoder was faster than its predecessor in 15 of 15 pairs.
We warmed up each encoder on the entire batch and rotated the order.
Timers covered `zlib::encode_at` or `zlib.compress(data, 6)`. Decoding
and file checks followed the timed call.

We also compared the new match search alone (`base`) with the search
and interval check together (`both`). The interval check reduced
the round-trip median from 23.517 to
23.292 ms and won 21 of 27 paired runs.

A separate build with timers inside each block measured matching and
tokenization at 17.942 ms before and
16.406 ms after. Instrumentation can change
the generated code. Use the first table for complete round trips.
[Encoding and stage samples](workload-matches-controls.json)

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
