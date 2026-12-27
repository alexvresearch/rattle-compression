# Roadmap

The original tools and their format documents are the reference: zlib, `snappy`,
`lz4`, `zstd` and `brotli`.

## Available today

| Format | Supported | Limits |
| --- | --- | --- |
| GZIP | Reading and writing, levels 0 to 9, several members in a row | No file names or times in what it writes |
| zlib, plain DEFLATE | Reading and writing, levels 0 to 9, dictionaries | |
| Snappy | Blocks, and frames with checksums | Blocks below 4 GiB |
| LZ4 | Blocks and frames, levels 1 to 9, checksums | One frame at a time, no dictionaries |
| Zstandard | Reading and writing, levels 1 to 9, several frames, skippable frames, checksums when reading | No dictionaries, windows up to 512 MiB, writes no checksum |
| Checksums | CRC32, CRC32C, Adler-32 | |
| Pages | Every format above except zlib and framed Snappy, under a limit for each page and for all | |
| Parquet | Version 2 pages, levels, plain INT32 and BYTE_ARRAY | No page headers, no nested columns |

Everything works on whole buffers in memory.

## Next

1. Brotli, in both directions.
2. Reading and writing piece by piece, for data that doesn't fit in memory.
3. Dictionaries for Zstandard and LZ4, and making one from samples.
4. Several LZ4 frames in a row, and skippable ones.
5. Checksums in the Zstandard frames that it writes.
6. Faster writing at the high levels, and faster CRC32.
7. Zstandard levels above 9.
8. File names, times and comments in GZIP.
