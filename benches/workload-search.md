# Searching for DEFLATE matches

[Latest comparison · Finding the first different byte in a DEFLATE match](workload-prefix.md)

The [match loop](../compression_codecs/src/matches.rt) gets the next
link after checking the current distance and before comparing bytes.
A full match or the far edge of the window still ends the search, so the
extra link is discarded in those cases. The [block coder](../compression_codecs/src/deflate.rt)
stays in a separate function. The chain order, search budget and lazy
match decision are unchanged.

## Gateway round trip

Each row reports the median and range of seven rounds of the
[same workload](workload.md). The reduction is relative to the
[previous revision](https://github.com/alexvresearch/rattle-compression/tree/dd6790afe5e980c49db2ff9832431582e333dc2f).

| Run | Before (ms) | After (ms) | Python zlib (ms) | Reduction |
| --- | ---: | ---: | ---: | ---: |
| First | 25.360 (25.270–25.743) | 25.072 (24.839–26.023) | 22.449 (22.038–23.282) | 1.1% |
| Repeat | 25.930 (25.822–26.523) | 25.503 (25.332–25.715) | 22.627 (22.334–23.052) | 1.6% |
| Confirmation | 25.631 (25.468–25.836) | 25.326 (25.212–25.666) | 22.389 (22.314–22.678) | 1.2% |

The new build took less time in 19 of 21 paired rounds.

[Samples, checks and binary hashes](workload-search.json) · [Driver](revisions.py)

Each run encoded and decoded 2,489,994 bytes at level six. The two
Rattle builds produced identical 400,552-byte archives. Python zlib
produced 430,167 bytes and finished sooner. The improvement between
Rattle revisions is small and some timing ranges overlap.

## Encoding alone

In a separate check we stopped the timer at the return of
`zlib::encode_at`. Each process first warmed up on the full batch.
Decoding and input verification followed the timed call. The table
shows fifteen measurements per build in rotating order. The Python
timer covers `zlib.compress(data, 6)`.

| Build | Median (ms) | Range (ms) |
| --- | ---: | ---: |
| Previous revision | 21.907 | 21.638–22.325 |
| Earlier lookup alone | 21.983 | 21.757–22.390 |
| Separate block coding alone | 21.695 | 21.342–21.952 |
| Both changes | 21.623 | 21.473–22.092 |
| Python zlib | 18.886 | 18.663–19.134 |

The combined change took less time than the previous build in 13 of
15 encoding runs. The earlier lookup alone had no clear benefit.
A separate 21-round comparison on the same input used the original
round-trip binaries. The combined build beat the old binary in all
21 rounds and the separate block coder alone in 17.

Adding timers inside the block loop gave a different result. In that
build the median for matching and tokenization went from 18.456 to
18.687 ms. These results are sensitive to compiler layout. The measured
gain applies to the complete encoder on this host. An isolated speedup
in the match loop has not been established.

[Control samples](workload-search-controls.json) include the separate
encoding runs, round trips and stage measurements. In the round-trip
data, `start` is the old build, `early` changes only the lookup,
`coded` changes only block coding and `coded_early` combines them.

## Output checks

The [regression tests](../tests/zlib.rt) cover exact window and link
boundaries. We compared 136 archives, 90 dictionary streams and 80
window and wraparound cases byte for byte against the prior revision.
Python zlib independently decoded the 90 dictionary and 80 boundary
streams. These comparisons check specific inputs. The [contract](../compression_codecs/src/matches.rt)
covers the validity of a returned match.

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
