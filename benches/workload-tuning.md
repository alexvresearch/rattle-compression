# Following DEFLATE match distances

[Latest comparison · Finding the first different byte in a DEFLATE match](workload-prefix.md)

[Previous comparison · Following DEFLATE matches across the 32 KiB window](workload-links.md)

[Previous comparison · Computing the zlib checksum with byte weights](workload-adler.md)

[Previous comparison · Finding DEFLATE length and distance codes](workload-symbols.md)

The writer now adds the distance stored in each link to the distance
already travelled. It can stop as soon as that sum goes beyond the window
or the start of the input. This saves a saturating subtraction per link.

Both runs use the [same workload](workload.md). Each row gives the median
and range of seven rounds. The last column shows the change in the Rattle
median from the [previous revision](https://github.com/alexvresearch/rattle-compression/tree/4e00f4e0ae025b0f2e647cd5e5a80060ff06fc85).

| Run | Before (ms) | After (ms) | Python zlib (ms) | Reduction |
| --- | ---: | ---: | ---: | ---: |
| First | 32.711 (32.438–33.155) | 31.592 (30.827–32.173) | 22.671 (22.066–23.275) | 3.4% |
| Repeat | 31.998 (31.507–32.525) | 30.514 (30.286–31.052) | 22.153 (21.840–22.955) | 4.6% |

The revised build was faster than the previous one in 14 of 14 paired rounds.

[Samples, checks and binary hashes](workload-tuning.json) · [Driver](revisions.py)

Python zlib 1.3.1 was faster in both runs. At level six the Rattle archive
still took 400,552 bytes for 2,489,994 bytes of input. Python zlib used
430,167 bytes. Each program recovered the full gateway log.

The proof covers match validity and bounds. We also compared 136 archives
across compression levels with the previous encoder. All matched byte for
byte and decoded successfully. The byte comparison covers these
inputs only.

## Reproduction

Follow the [build and replay instructions](workload-optimization.md#how-to-repeat-the-run)
in this checkout. Substitute `git archive 4e00f4e0ae025b0f2e647cd5e5a80060ff06fc85`
for the original archive command and build the second binary from this checkout.

On 27 December 2026 we ran translated x86-64 Linux containers on an Apple
M4 Pro with eight virtual CPUs. The driver rotates all three programs in
fresh processes, warms them up and excludes one preliminary round per run.
Each round checks both Rattle outputs for equality and checks the reference
result. The proofs ran separately from the `-O3 --unproved` timing builds.
These measurements describe this machine and workload.
