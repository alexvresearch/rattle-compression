# Zstandard levels above 9

Levels 10 to 15 find the matches of a whole block and then plan which to take. Each
frame here was read back by the `zstd` tool. The last two columns are its own sizes, at
the same level and at 19.

| File | Level | Bytes | Write | Memory | `zstd` 1.6.0 at the same level | at 19 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| events | 3 | 202,051 | 16 ms | 8 MiB | 217,302 | 169,744 |
| events | 6 | 197,005 | 23 ms | 8 MiB | 202,673 | 169,744 |
| events | 9 | 190,542 | 58 ms | 8 MiB | 194,588 | 169,744 |
| events | 10 | 173,873 | 125 ms | 19 MiB | 190,447 | 169,744 |
| events | 11 | 172,848 | 157 ms | 19 MiB | 187,856 | 169,744 |
| events | 12 | 171,722 | 218 ms | 20 MiB | 187,848 | 169,744 |
| events | 13 | 170,208 | 386 ms | 22 MiB | 186,346 | 169,744 |
| events | 14 | 169,514 | 557 ms | 22 MiB | 185,912 | 169,744 |
| events | 15 | 170,433 | 1027 ms | 23 MiB | 185,876 | 169,744 |
| table | 3 | 517,122 | 31 ms | 8 MiB | 528,666 | 455,309 |
| table | 6 | 517,615 | 45 ms | 8 MiB | 527,877 | 455,309 |
| table | 9 | 517,683 | 57 ms | 8 MiB | 526,889 | 455,309 |
| table | 10 | 444,744 | 106 ms | 19 MiB | 527,075 | 455,309 |
| table | 11 | 445,611 | 128 ms | 20 MiB | 527,054 | 455,309 |
| table | 12 | 427,872 | 161 ms | 21 MiB | 527,047 | 455,309 |
| table | 13 | 437,992 | 260 ms | 20 MiB | 526,490 | 455,309 |
| table | 14 | 484,189 | 373 ms | 20 MiB | 526,473 | 455,309 |
| table | 15 | 467,801 | 629 ms | 21 MiB | 526,468 | 455,309 |
| source | 3 | 205,934 | 14 ms | 7 MiB | 217,842 | 164,949 |
| source | 6 | 190,867 | 20 ms | 7 MiB | 191,086 | 164,949 |
| source | 9 | 180,195 | 61 ms | 7 MiB | 183,803 | 164,949 |
| source | 10 | 180,088 | 107 ms | 18 MiB | 181,654 | 164,949 |
| source | 11 | 177,146 | 136 ms | 22 MiB | 180,528 | 164,949 |
| source | 12 | 172,400 | 178 ms | 24 MiB | 180,502 | 164,949 |
| source | 13 | 168,197 | 320 ms | 22 MiB | 178,597 | 164,949 |
| source | 14 | 167,034 | 461 ms | 22 MiB | 176,867 | 164,949 |
| source | 15 | 165,384 | 762 ms | 22 MiB | 176,548 | 164,949 |

`events` is 1,219,713 bytes of JSON lines, `table` is 1,200,000 bytes of packed numbers, and
`source` is 1,000,000 bytes of the code and proofs in this repository.

- A higher level isn't always smaller. For `table`, 12 is the best of ours.
- Memory is what a run adds to the process at its peak, with the frame and the copy that
  the writer reads back to check.
- The levels of two tools don't mean the same amount of work. The tool wasn't timed, because
  this library ran under translation and the tool did not.

Each time is the best of five in Linux x86-64 Docker under Rosetta on an Apple M4 Pro.

```sh
python3 benches/profiles.py
```
