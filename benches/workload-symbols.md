# Finding DEFLATE length and distance codes

[Latest comparison · Finding the first different byte in a DEFLATE match](workload-prefix.md)

[Previous comparison · Following DEFLATE matches across the 32 KiB window](workload-links.md)

[Previous comparison · Computing the zlib checksum with byte weights](workload-adler.md)

For each match, the encoder looks up a length and a backward distance.
Two 256-byte tables suggest starting positions for those searches. The
encoder checks that the suggested entry exists and its base is low enough.
Otherwise it searches from the beginning. The remaining scan still selects
the last base at or below the requested value.

Each row reports the median and range of seven rounds of the
[same workload](workload.md). The reduction is relative to the
[previous revision](https://github.com/alexvresearch/rattle-compression/tree/eecc16c0a9d6a2262489f9e2bca95684d45630ff).

| Run | Before (ms) | After (ms) | Python zlib (ms) | Reduction |
| --- | ---: | ---: | ---: | ---: |
| First | 31.481 (31.385–32.151) | 29.777 (29.646–30.141) | 22.745 (22.609–23.634) | 5.4% |
| Repeat | 30.597 (30.560–31.693) | 29.372 (28.971–29.598) | 22.452 (22.089–22.641) | 4.0% |

The new build took less time in 14 of 14 paired rounds.

[Samples, checks and binary hashes](workload-symbols.json) · [Driver](revisions.py)

Python zlib 1.3.1 remained faster. At level six the 2,489,994-byte
gateway log compressed to 400,552 bytes in both Rattle builds and
430,167 bytes with Python zlib. All three recovered the original input.

The lookup proof checks the result against the original scan over the
ordered steps. A separate enumeration checked all 256 lengths and 32,768
distances. We also compared 136 archives and 90 dictionary streams across
the two builds. They matched byte for byte on those inputs. Python zlib
independently decoded the dictionary streams.

## Reproduction

Follow the [build and replay instructions](workload-optimization.md#how-to-repeat-the-run).
Use `git archive eecc16c0a9d6a2262489f9e2bca95684d45630ff` for the earlier version and
build the second binary from this checkout.

We ran translated x86-64 Linux containers on an Apple M4 Pro with eight
virtual CPUs on 27 December 2026. The driver rotates the three programs
in fresh processes, warms up each one and discards a preliminary round.
Each round checks the Rattle outputs for equality and validates them
against the same reference. Proof checks ran separately from the
`-O3 --unproved` builds used for timing. These measurements apply to
this workload and machine.
