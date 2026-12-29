# Sixteen bytes at a time in CRC32

[All benchmarks](README.md) · [Previous comparison · Level-six DEFLATE encoding](workload-emission.md)

`crc32` and `crc32c` now take sixteen bytes in each round, then eight, then one. The
tables have an entry for each byte at each of the sixteen places, 16 KiB for each checksum
instead of 8. Only four of the sixteen lookups wait for the round before. The input is read
as 64-bit numbers, which matters most in a build without `-O3`.

About 3.4 million bytes of made-up station readings, best of 25 runs in Linux x86-64 Docker under
Rosetta on an Apple M4 Pro. The build before is
[ee1677c](https://github.com/alexvresearch/rattle-compression/tree/ee1677c).

| Work | Before | After | Before, `-O3` | After, `-O3` |
| --- | ---: | ---: | ---: | ---: |
| CRC32 | 1.56 ms | 0.92 ms | 1.28 ms | 0.64 ms |
| CRC32C | 1.49 ms | 0.92 ms | 1.31 ms | 0.64 ms |
| CRC32 of each 100 bytes | 1.61 ms | 0.85 ms | 1.03 ms | 0.63 ms |
| Read GZIP | 7.60 ms | 6.98 ms | 5.46 ms | 4.91 ms |
| Write GZIP, level 1 | 22.95 ms | 22.17 ms | 12.35 ms | 11.72 ms |
| Read framed Snappy | 5.14 ms | 4.53 ms | 4.42 ms | 3.75 ms |
| Write framed Snappy | 8.24 ms | 7.61 ms | 6.03 ms | 5.22 ms |

Reading plain DEFLATE, which has no checksum, took 6.0 to 6.1 ms and 4.2 to 4.3 ms in both.

We also tried six, eight and ten 32-bit words side by side, as zlib does. Six were up to a
fifth faster on long inputs with `-O3`, but slower below about 100 bytes.

The proof covers both loops and every entry of both tables against the definition by single
bits, for any input and any checksum to go on from. The [tests](../tests/checksums.rt) compare
every length up to 120 bytes at 17 offsets with that definition.
