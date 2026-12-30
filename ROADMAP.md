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
| Zstandard | Reading and writing, levels 1 to 9 and 10 to 15 (unreleased on main), individual or concatenated frames including skippable records, reading and writing in pieces, dictionaries (unreleased on main), checksums when reading and optional checksums when writing (unreleased on main) | Writing in pieces has no dictionary, explicit windows up to 512 MiB |
| Errors (unreleased on main) | `checked` readers for every format above except framed Snappy, with budgets for output, window, header fields and frames | No Brotli |
| Dictionaries (unreleased on main) | Made from samples, as plain content for every format that takes one | No Zstandard tables |
| Checksums | CRC32, CRC32C, Adler-32, with incremental updates (unreleased on main) | |
| Pages | Every format above except zlib and framed Snappy, per-page and total output limits, segmented input with a wire limit (unreleased on main) | |
| Brotli (unreleased on main) | [Multi-block reads](compression_brotli/STREAM.md) with an output limit, windows 10–24, stored streams with incremental writes, [ASCII assets](compression_brotli/TEXT.md) and [byte runs](API.md#write-a-repeated-byte) | Whole-file input. Static references require the RFC dictionary. Zero-output dictionary transforms are rejected. The text writer takes at most 65,536 bytes. |
| Parquet | Version 2 pages, levels, PLAIN INT32, BYTE_ARRAY, INT64, dictionary indices, columns inside lists and checks of header numbers (the last four unreleased on main) | No Thrift, other types or version 1 pages |

Snappy and LZ4 support incremental writing. The Snappy reader accepts split input
when the caller retains incomplete chunks. DEFLATE, zlib and GZIP read and write in pieces of
any size, and so does Zstandard. LZ4 frames can be read that way. Other codecs
still read and write whole buffers.
Checksums can continue across chunks with one 32-bit value each.

## Next

1. Compress larger Brotli assets across blocks, with a search for matches, and support incremental reading with bounded history.
2. Dictionaries for writing LZ4 and for writing Zstandard in pieces, and Zstandard tables in a dictionary made from samples.
3. Content checksums from the incremental LZ4 writer.
4. Faster writing at the high levels.
5. Zstandard levels above 9 with a dictionary and in pieces, and blocks that end where the data changes.
6. Read GZIP metadata under a separate header budget. `checked::gzip` already limits its size.
