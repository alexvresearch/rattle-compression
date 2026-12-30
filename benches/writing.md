# Writing with the changes since `dcdfb41`

The writers find matches eight bytes at a time, and LZ4 writes short lengths without a call.
The output is the same, byte for byte.

- LZ4 takes less time at every level on all three files, by up to 21%.
- At level 9, zlib and Zstandard take up to 5% and 9% less.
- Below level 9 they stay about the same. The worst cases are 8% slower for zlib at level 1 on
  `events`, and 6% for Zstandard at levels 1 and 3.

| File | Format | Level | Bytes | Before | After | Change | Rounds won |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| events | zlib | 1 | 236,470 | 4.7 ms | 5.1 ms | +8% | 0 of 9 |
| table | zlib | 1 | 560,184 | 9.2 ms | 8.9 ms | -3% | 9 of 9 |
| source | zlib | 1 | 240,132 | 4.9 ms | 5.2 ms | +5% | 0 of 9 |
| events | zlib | 3 | 220,467 | 5.1 ms | 5.5 ms | +7% | 0 of 9 |
| table | zlib | 3 | 557,993 | 10.5 ms | 10.3 ms | -2% | 8 of 9 |
| source | zlib | 3 | 220,896 | 5.5 ms | 5.6 ms | +3% | 0 of 9 |
| events | zlib | 6 | 198,023 | 9.0 ms | 9.2 ms | +3% | 0 of 9 |
| table | zlib | 6 | 557,522 | 13.6 ms | 13.4 ms | -2% | 9 of 9 |
| source | zlib | 6 | 207,486 | 9.8 ms | 9.7 ms | -1% | 6 of 9 |
| events | zlib | 9 | 194,121 | 14.9 ms | 15.0 ms | +0% | 3 of 9 |
| table | zlib | 9 | 553,981 | 47.9 ms | 45.5 ms | -5% | 9 of 9 |
| source | zlib | 9 | 205,901 | 13.7 ms | 13.8 ms | +0% | 4 of 9 |
| events | lz4 | 1 | 391,231 | 1.7 ms | 1.6 ms | -11% | 9 of 9 |
| table | lz4 | 1 | 759,625 | 1.8 ms | 1.7 ms | -4% | 9 of 9 |
| source | lz4 | 1 | 392,594 | 2.2 ms | 1.9 ms | -16% | 9 of 9 |
| events | lz4 | 3 | 310,328 | 8.0 ms | 6.3 ms | -21% | 9 of 9 |
| table | lz4 | 3 | 691,906 | 11.3 ms | 10.1 ms | -11% | 9 of 9 |
| source | lz4 | 3 | 284,959 | 7.8 ms | 6.4 ms | -19% | 9 of 9 |
| events | lz4 | 6 | 294,226 | 22.7 ms | 18.4 ms | -19% | 9 of 9 |
| table | lz4 | 6 | 681,315 | 16.3 ms | 14.8 ms | -9% | 9 of 9 |
| source | lz4 | 6 | 263,922 | 20.7 ms | 18.4 ms | -11% | 9 of 9 |
| events | lz4 | 9 | 289,590 | 77.6 ms | 65.7 ms | -15% | 9 of 9 |
| table | lz4 | 9 | 674,024 | 29.6 ms | 29.0 ms | -2% | 8 of 9 |
| source | lz4 | 9 | 260,706 | 37.1 ms | 33.2 ms | -11% | 9 of 9 |
| events | zstd | 1 | 220,729 | 12.7 ms | 13.3 ms | +5% | 0 of 9 |
| table | zstd | 1 | 510,837 | 24.4 ms | 25.6 ms | +5% | 0 of 9 |
| source | zstd | 1 | 225,484 | 11.8 ms | 12.5 ms | +6% | 0 of 9 |
| events | zstd | 3 | 202,051 | 16.4 ms | 16.3 ms | -0% | 5 of 9 |
| table | zstd | 3 | 517,122 | 29.7 ms | 31.4 ms | +6% | 0 of 9 |
| source | zstd | 3 | 205,934 | 13.7 ms | 14.3 ms | +5% | 1 of 9 |
| events | zstd | 6 | 197,005 | 22.9 ms | 22.0 ms | -4% | 9 of 9 |
| table | zstd | 6 | 517,615 | 40.0 ms | 41.6 ms | +4% | 0 of 9 |
| source | zstd | 6 | 190,867 | 19.1 ms | 19.5 ms | +2% | 0 of 9 |
| events | zstd | 9 | 190,542 | 58.6 ms | 53.1 ms | -9% | 9 of 9 |
| table | zstd | 9 | 517,683 | 53.9 ms | 54.3 ms | +1% | 1 of 9 |
| source | zstd | 9 | 180,195 | 60.7 ms | 57.5 ms | -5% | 9 of 9 |

The files are those of [the Zstandard profiles](profiles.md). Each time is the median of nine
rounds, and each round takes the best of three. The two builds take turns, and each case has a
process of its own. Two copies of the same build differ by up to 2% this way.

This ran in Linux x86-64 Docker under Rosetta on an Apple M4 Pro. A few percent can come from where
the code lands in memory, and may differ on an x86-64 machine.

```sh
python3 benches/writing.py dcdfb41
```
