# Following DEFLATE matches across the 32 KiB window

[Latest comparison · Finding the first different byte in a DEFLATE match](workload-prefix.md)

The encoder looks for repeated bytes in the preceding 32 KiB. Each
candidate now gives the low 16 bits of the next position to inspect.
This lets the encoder load the next link while it checks how far back
the match lies. The table still uses two bytes per link.

Each row reports the median and range of seven rounds of the
[same workload](workload.md). The reduction is relative to the
[previous revision](https://github.com/alexvresearch/rattle-compression/tree/299b66b0308aed4f7f5ccb5b9b95c85050d5d195).

| Run | Before (ms) | After (ms) | Python zlib (ms) | Reduction |
| --- | ---: | ---: | ---: | ---: |
| First | 29.128 (28.759–29.751) | 26.868 (26.397–28.041) | 23.667 (23.141–25.161) | 7.8% |
| Repeat | 29.209 (28.892–30.236) | 27.348 (26.848–28.115) | 24.051 (23.782–24.693) | 6.4% |

The new build took less time in 14 of 14 paired rounds.

[Samples, checks and binary hashes](workload-links.json) · [Driver](revisions.py)

The log contains 16,384 requests and 2,489,994 bytes. Both Rattle
builds produced 400,552 bytes at level six. Python zlib 1.3.1 used
430,167 bytes and finished sooner. All three recovered the original log.

## Window boundaries

The first lookup checks the full position. A link with no predecessor
points half a turn away in the 16-bit space, placing it beyond the
window for the next lookup. At exactly 32 KiB the search checks the
candidate and stops because the ring slot already belongs to the new
position.

The match contract checks the validity of the bytes a match names.
We checked byte equality separately against the earlier encoder on
136 archive cases, 90 dictionary cases and 80 window and wraparound
cases. The [regression tests](../tests/zlib.rt) cover stale positions,
dictionary matches and the last usable slot.

## Reproduction

Follow the [build and replay instructions](workload-optimization.md#how-to-repeat-the-run).
Use `git archive 299b66b0308aed4f7f5ccb5b9b95c85050d5d195` for the earlier version and
build the second binary from this checkout.

We ran translated x86-64 Linux containers on an Apple M4 Pro with eight
virtual CPUs on 27 December 2026. The driver rotates the three programs
in fresh processes, warms up each one and discards a preliminary round.
Each round checks the Rattle outputs for equality and validates them
against the same reference. Proof checks ran separately from the
`-O3 --unproved` builds used for timing. These measurements apply to
this workload and machine.
