# Benchmarks

[Writing with LZ4, zlib and Zstandard before and after eight bytes at a time](writing.md)

[Zstandard levels above 9: size, time and memory](profiles.md)

[Dictionaries from samples, on held-out records](trained_dictionary.md)

[Latest comparison · Sixteen bytes at a time in CRC32](workload-crc.md)

[Previous comparison · Level-six DEFLATE encoding](workload-emission.md)

[Previous comparison · Allocating the DEFLATE token buffer](workload-token-buffer.md)

[Previous comparison · Keeping the DEFLATE token loop separate](workload-tokens.md)

[Previous comparison · Checking the last usable four-byte DEFLATE key](workload-cutoff.md)

[Previous comparison · Finding the first different byte in a DEFLATE match](workload-prefix.md)

[Previous comparison · A smaller DEFLATE predecessor table](workload-window.md)

[Previous comparison · Reusing the DEFLATE search key](workload-matches.md)

[Previous comparison · Searching for DEFLATE matches](workload-search.md)

[Previous comparison · Writing DEFLATE tokens](workload-writer.md)

[Previous comparison · Following DEFLATE matches across the 32 KiB window](workload-links.md)

[Previous comparison · Computing the zlib checksum with byte weights](workload-adler.md)

[Previous comparison · Finding DEFLATE length and distance codes](workload-symbols.md)

[Previous comparison · Following DEFLATE match distances](workload-tuning.md)

[Previous comparison · Smaller DEFLATE match chains](workload-followup.md)

[First change to DEFLATE match selection](workload-optimization.md)

[Archive and recover a gateway log batch with Rattle and Python zlib](workload.md)

Four million bytes of lines like `17,Oslo,804`, on one core. Lower is better.

| Format | Size | Write | Read |
| --- | ---: | ---: | ---: |
| GZIP 1 | 1,358,876 | 37 ms | 13 ms |
| GZIP 6 | 1,145,390 | 90 ms | 11 ms |
| GZIP 9 | 1,146,465 | 175 ms | 11 ms |
| zlib 6 | 1,145,378 | 91 ms | 11 ms |
| Plain DEFLATE 6 | 1,145,372 | 90 ms | 9.8 ms |
| Zstandard 1 | 1,231,335 | 83 ms | 22 ms |
| Zstandard 3 | 1,146,807 | 108 ms | 20 ms |
| Zstandard 6 | 1,131,455 | 225 ms | 20 ms |
| Zstandard 9 | 1,120,708 | 1,145 ms | 19 ms |
| LZ4 1 | 1,999,520 | 16 ms | 7.9 ms |
| LZ4 3 | 1,571,685 | 57 ms | 6.3 ms |
| LZ4 9 | 1,529,030 | 613 ms | 6.1 ms |
| Snappy | 2,004,495 | 14 ms | 6.7 ms |
| Framed Snappy | 1,995,119 | 16 ms | 8.2 ms |

| Checksum | Rattle | zlib 1.3.1 |
| --- | ---: | ---: |
| CRC32 | 1.1 ms | 0.56 ms |
| CRC32C | 1.1 ms | |
| Adler-32 | 1.2 ms | 0.99 ms |

## Against the original tools

| zlib level | Rattle | Write | Read | zlib 1.3.1 | Write | Read |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 1,358,876 | 37 ms | 13 ms | 1,389,552 | 23 ms | 8.2 ms |
| 6 | 1,145,378 | 91 ms | 11 ms | 1,144,902 | 87 ms | 7.7 ms |
| 9 | 1,146,465 | 175 ms | 11 ms | 1,146,762 | 224 ms | 8.0 ms |

Levels 1 and 9 of Rattle are from GZIP, which is 12 bytes longer.

| Size at level | Rattle | Original |
| --- | ---: | ---: |
| Zstandard 1 | 1,231,335 | 1,220,246 |
| Zstandard 3 | 1,146,807 | 1,273,550 |
| Zstandard 6 | 1,131,455 | 1,138,497 |
| Zstandard 9 | 1,120,708 | 1,114,206 |
| LZ4 1 | 1,999,520 | 1,830,691 |
| LZ4 3 | 1,571,685 | 1,601,049 |
| LZ4 9 | 1,529,030 | 1,533,159 |

The levels of two tools don't mean the same amount of work, and the original `zstd` goes on to
level 22: at 19 it gets 1,056,195 bytes. Its speed and that of `lz4` weren't compared, because
the tools at hand ran without the translation that slows this library down.

Each time is the best of 3 to 9 runs in Linux x86-64 Docker under Rosetta on an Apple M4 Pro.
Made-up readings are easy to compress in some ways and hard in others, so try your own data.

## Reproduce

```sh
./run benches/speed.rt
python3 benches/original_tools.py
```
