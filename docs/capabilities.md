# What each version can do

| | 0.1.0 | 0.2.0 |
| --- | --- | --- |
| **GZIP** | Read and write, levels 0 to 9, several members | Also in pieces, one member at a time, names, times and comments |
| **zlib, plain DEFLATE** | Read and write, levels 0 to 9, preset dictionaries | Also in pieces |
| **Snappy** | Blocks and framed files | Also framed files in pieces |
| **LZ4** | Blocks and frames, levels 1 to 9 | Also in pieces, several frames, reading with a dictionary |
| **Zstandard** | Read and write, levels 1 to 9, several frames | Also in pieces, dictionaries, checksums when writing, levels 10 to 15 |
| **Brotli** | | Read files up to window 24, write stored blocks and small ASCII assets |
| **Dictionaries from samples** | | For Zstandard, zlib and DEFLATE, and for reading LZ4 |
| **Errors that say why** | | Every format except Brotli and framed Snappy |
| **Parquet pages** | Version 2 pages, levels, INT32 and byte arrays | Also INT64, dictionary indices, lists and checks of header numbers |
| **CRC32, CRC32C, Adler-32** | One buffer | Also in pieces |

The surface of 0.1.0 is in [a test](../tests/first_release.rt) that runs on both, so a
program for 0.1.0 also builds with 0.2.0.

## Where it runs

| | Status |
| --- | --- |
| Linux x86-64 with AVX2, in the [container](../toolchain.sh) | The code is made for this. We have only run it under translation |
| The same container on Apple silicon, under translation | Every test, example, benchmark and proof runs here |
| Linux x86-64 with [a compiler that you built](install.md#use-a-compiler-that-you-built) | Untested |
| Any other system, such as a community port to macOS | Untested |

## In your own project

[tests/consumer](../tests/consumer) is a small project with this library as a dependency. Its
functions have contracts that follow from ours, such as that a copy through each format loses nothing.
`./run consumer` builds it apart from this repository and proves it.
