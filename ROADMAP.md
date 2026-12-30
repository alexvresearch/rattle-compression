# Roadmap

The original tools and their format documents are the reference: zlib, `snappy`,
`lz4`, `zstd` and `brotli`.

## Available today

| Format | Supported | Limits |
| --- | --- | --- |
| GZIP | Read members together, separately or in pieces, write names, timestamps and comments at levels 0 to 9 (unreleased on main) | Readers discard metadata |
| zlib, plain DEFLATE | Reading and writing, levels 0 to 9, dictionaries, one zlib stream with unread suffix, reading and writing in pieces (unreleased on main) | |
| Snappy | Blocks, frames with checksums and incremental writing and reading with a total read limit (unreleased on main) | Blocks below 4 GiB |
| LZ4 | Blocks and frames, levels 1 to 9, checksums, incremental writing and reading frame sequences including skippable frames, reading in pieces, raw block and frame reads with a dictionary (unreleased on main) | No writing with a dictionary |
| Zstandard | Reading and writing, levels 1 to 9, individual or concatenated frames including skippable records, reading and writing in pieces, dictionaries (unreleased on main), checksums when reading and optional checksums when writing (unreleased on main) | Writing in pieces has no dictionary, explicit windows up to 512 MiB |
| Checksums | CRC32, CRC32C, Adler-32, with incremental updates (unreleased on main) | |
| Pages | Every format above except zlib and framed Snappy, per-page and total output limits, segmented input with a wire limit (unreleased on main) | |
| Brotli (unreleased on main) | Stored streams with incremental writes and bounded reads, [simple compressed blocks](API.md#reading-a-small-compressed-block) and [byte runs](API.md#write-a-repeated-byte) | WBITS 22, four length nibbles, no metadata. Compressed input requires one supported final block and an exact decoded length |
| Parquet | Version 2 pages, levels, PLAIN INT32, BYTE_ARRAY, INT64, dictionary indices, columns inside lists and checks of header numbers (the last four unreleased on main) | No Thrift, other types or version 1 pages |

Snappy and LZ4 support incremental writing. The Snappy reader accepts split input
when the caller retains incomplete chunks. DEFLATE, zlib and GZIP read and write in pieces of
any size, and so does Zstandard. LZ4 frames can be read that way. Other codecs
still read and write whole buffers.
Checksums can continue across chunks with one 32-bit value each.

## Next

1. Broader Brotli support, including general prefix trees, contexts, distance reuse, dictionary transforms, additional window codes and wider lengths.
2. Dictionaries for writing LZ4, for writing Zstandard in pieces, and making one from samples.
3. Content checksums from the incremental LZ4 writer.
4. Faster writing at the high levels.
5. Zstandard levels above 9.
6. Read GZIP metadata under a separate header budget.
