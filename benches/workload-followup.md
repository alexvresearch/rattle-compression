# Smaller DEFLATE match chains

[Latest comparison · Finding the first different byte in a DEFLATE match](workload-prefix.md)

[Previous comparison · Following DEFLATE matches across the 32 KiB window](workload-links.md)

[Previous comparison · Computing the zlib checksum with byte weights](workload-adler.md)

[Previous comparison · Finding DEFLATE length and distance codes](workload-symbols.md)

[Previous comparison · Following DEFLATE match distances](workload-tuning.md)

The median time for the [same workload](workload.md) fell **8.2%**
from the [first change](workload-optimization.md). A second comparison with
the original version measured a **43.9%** reduction in total.
Each row is a separate seven-round run with its own peer measurements.
Values show the median and range. Compare within a row.

| Baseline | Baseline (ms) | Current (ms) | Python zlib (ms) |
| --- | ---: | ---: | ---: |
| [First change](https://github.com/alexvresearch/rattle-compression/tree/d39898bd0c7a2873a06853332538b55afe1d33b4) | 33.792 (33.290–34.292) | 31.017 (30.470–31.465) | 21.613 (20.784–22.450) |
| [Original](https://github.com/alexvresearch/rattle-compression/tree/e67e0c35fce97f147b10e3d52e14551bff6769a4) | 55.938 (55.606–59.229) | 31.396 (30.887–32.255) | 21.832 (21.470–22.725) |

[Samples, executable hashes and checks](workload-followup.json) · [Driver](revisions.py)

## What changed

DEFLATE only needs to look back 32,768 bytes. The writer now stores a
backward distance in each chain entry. A value capped at 65,535 still
points outside the window and ends the search. Hash heads keep their
full-width positions. The 32,768 links occupy **64 KiB** on this build,
down from 256 KiB. This figure measures only the link array.

The [window regression](../tests/zlib.rt) checks a match exactly 32,768
bytes back. All runs reproduced the 400,552-byte archive from the original
writer. Python zlib independently restored every input byte. It took less
time and produced 430,167 bytes. Both the speed and size comparisons
depend on the input.

A separate regression run compared 136 archives byte for byte with the
first optimized version and decoded each one. It included repeated inputs,
random data, dictionary matches, more than one block and distances on
both sides of 32,768 and 65,535 bytes. The library proof checks the
internal link representation and bounds. The archive comparisons are
runtime checks.

## Reproduce

Follow the [first comparison](workload-optimization.md#how-to-repeat-the-run)
from this checkout. For the first row, use `git archive d39898bd0c7a2873a06853332538b55afe1d33b4`
in place of the previous archive command. The second row uses that earlier
command unchanged. In both cases build the current binary here. The driver
rotates each version and the peer in fresh processes, excludes one preliminary
round and warms up every program. Both Rattle versions must produce identical
results, and the original peer checks must pass in every round.

Measured on 27 December 2026 in translated x86-64 Linux containers on an
Apple M4 Pro with eight virtual CPUs. The library proofs ran separately
from the `-O3 --unproved` benchmark builds. These are local results.
