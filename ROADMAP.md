# Roadmap

The original tools and their format documents are the reference: zlib, `snappy`,
`lz4`, `zstd` and `brotli`.

## Available today

| Format | Supported | Limits |
| --- | --- | --- |
| GZIP | Read members together or separately, write names, timestamps and comments at levels 0 to 9 (unreleased on main) | Readers discard metadata |
| zlib, plain DEFLATE | Reading and writing, levels 0 to 9, dictionaries, one zlib stream with unread suffix, plain DEFLATE in pieces (unreleased on main) | |
| Snappy | Blocks, frames with checksums and incremental writing and reading with a total read limit (unreleased on main) | Blocks below 4 GiB |
| LZ4 | Blocks and frames, levels 1 to 9, checksums, incremental writing and reading frame sequences including skippable frames, raw block and frame reads with a dictionary (unreleased on main) | No writing with a dictionary |
| Zstandard | Reading and writing, levels 1 to 9, individual or concatenated frames including skippable records, checksums when reading and optional checksums when writing (unreleased on main) | No dictionaries, explicit windows up to 512 MiB |
| Checksums | CRC32, CRC32C, Adler-32, with incremental updates (unreleased on main) | |
| Pages | Every format above except zlib and framed Snappy, per-page and total output limits, segmented input with a wire limit (unreleased on main) | |
| Parquet | Version 2 pages, levels, PLAIN INT32, BYTE_ARRAY, INT64 and flat dictionary indices (the last two unreleased on main) | No page headers, no nested columns |

Snappy and LZ4 support incremental writing. The Snappy reader accepts split input
when the caller retains incomplete chunks. GZIP can process one complete member
at a time. Plain DEFLATE reads in pieces of any size. zlib and Zstandard can read one complete stream or frame at a time. Other codecs
still read and write whole buffers.
Checksums can continue across chunks with one 32-bit value each.

## Next

1. Brotli, in both directions.
2. Reading and writing piece by piece, for data that doesn't fit in memory.
3. Dictionaries for Zstandard and for writing LZ4, and making one from samples.
4. Incremental LZ4 content checksums and partial frame reads.
5. Faster writing at the high levels, and faster CRC32.
6. Zstandard levels above 9.
7. Read GZIP metadata under a separate header budget.
