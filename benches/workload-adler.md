# Computing the zlib checksum with byte weights

[Latest comparison · Finding the first different byte in a DEFLATE match](workload-prefix.md)

[Previous comparison · Following DEFLATE matches across the 32 KiB window](workload-links.md)

Adler-32 adds each byte to a running sum and accumulates that sum
in a second total. For a chunk of length *n*, byte *i* contributes
*n − i* times to the second total, counting from zero. The incoming
first sum contributes *n* times. Using those weights lets the two
accumulators run independently. Both still take the remainder modulo
65,521 at the end of each chunk of at most 3,800 bytes.

Each row reports the median and range of seven rounds of the
[same workload](workload.md). The reduction is relative to the
[previous revision](https://github.com/alexvresearch/rattle-compression/tree/8b7c7792068aae70d9615e1dd61aca38e1c92140).

| Run | Before (ms) | After (ms) | Python zlib (ms) | Reduction |
| --- | ---: | ---: | ---: | ---: |
| First | 29.070 (28.907–30.098) | 27.732 (27.012–28.931) | 22.307 (21.823–22.721) | 4.6% |
| Repeat | 28.896 (28.658–28.956) | 27.582 (27.568–27.689) | 22.152 (21.854–22.454) | 4.5% |

The new build took less time in 14 of 14 paired rounds.

[Samples, checks and binary hashes](workload-adler.json) · [Driver](revisions.py)

The earlier build already includes [the DEFLATE lookup change](workload-symbols.md).
The times include both encoding and decoding. Python zlib 1.3.1 remained
faster. Both Rattle versions compressed 2,489,994 bytes to 400,552 bytes
at level six. Python zlib used 430,167 bytes. All recovered the full input.

The proof relates the weighted total to the serial recurrence at each
position and bounds both accumulators. The [checksum tests](../tests/checksums.rt)
compare with a byte-at-a-time implementation, including all-255 inputs,
partial chunks and multiple chunk boundaries. The 136 archive and 90
dictionary comparisons remained byte-identical to the earlier build.

## Both changes together

We also compared this checkout directly with the
[version before both changes](https://github.com/alexvresearch/rattle-compression/tree/eecc16c0a9d6a2262489f9e2bca95684d45630ff).
The input, compression level, checks and reference remained fixed.

| Run | Before (ms) | After (ms) | Python zlib (ms) | Reduction |
| --- | ---: | ---: | ---: | ---: |
| First | 30.945 (30.846–30.980) | 27.846 (27.820–28.015) | 22.224 (22.153–22.807) | 10.0% |
| Repeat | 30.868 (30.544–31.003) | 27.741 (27.465–28.682) | 22.219 (22.045–22.683) | 10.1% |

The combined changes reduced elapsed time in 14 of 14 paired
rounds. The [timing record](workload-adler.json) includes these samples
under `combined`.

## Reproduction

Follow the [build and replay instructions](workload-optimization.md#how-to-repeat-the-run).
Use `git archive 8b7c7792068aae70d9615e1dd61aca38e1c92140` for the earlier version and
build the second binary from this checkout.

We ran translated x86-64 Linux containers on an Apple M4 Pro with eight
virtual CPUs on 27 December 2026. The driver rotates the three programs
in fresh processes, warms up each one and discards a preliminary round.
Each round checks the Rattle outputs for equality and validates them
against the same reference. Proof checks ran separately from the
`-O3 --unproved` builds used for timing. These measurements apply to
this workload and machine.
For the combined comparison, use `git archive eecc16c0a9d6a2262489f9e2bca95684d45630ff`
in the first build instead.
