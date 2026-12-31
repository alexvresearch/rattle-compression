# Changelog

## Unreleased

- [`lz4::encode_frame_with` and `lz4::encode_block_with`](API.md#writing-lz4-with-a-dictionary) write with a dictionary, for `lz4 -D` and this library's readers.
- [`lz4::SummedFrameWriter`](API.md#incremental-lz4-writing) writes a frame in pieces and ends it with a checksum of the content.
- [`gzip::describe`](API.md#gzip-member-metadata) reads the name, comment, time and extra field of a GZIP member.
- [`crc32_combine`, `crc32c_combine` and `adler32_combine`](API.md#checksums) give the checksum of two pieces
  in a row from the checksum of each and the length of the second.
- Brotli reads streams where a transform trims a dictionary word to nothing. They are valid and were refused.

## 0.2.0

Programs for 0.1.0 still build. New in this release: reading and writing in pieces, errors that say why,
Zstandard dictionaries and levels up to 15, dictionaries from samples, a first Brotli, and more of Parquet.

- [Readers that say what is wrong](API.md#errors-that-say-what-is-wrong) for GZIP, zlib, DEFLATE,
  Snappy, LZ4 and Zstandard: cut off, damaged, over a budget or in need of a dictionary. The meaning of each
  error is proved. Output, window, GZIP header fields and the number of frames have budgets of their own.
- [Zstandard levels 10 to 15](API.md#zstandard-above-level-9), and profiles with your own limits for the search.
  At level 10, [three kinds of files](benches/profiles.md) are up to 14% smaller than at level 9.
- LZ4 writes [up to 21% faster](benches/writing.md), and Zstandard and zlib a little faster at level 9.
  The bytes are the same.
- [What each version can do](docs/capabilities.md), a [guide for coming from another library](docs/migrate.md)
  and `./run consumer`, which proves a small project that depends on this one.
- [Make a dictionary from samples](API.md#dictionaries-from-samples) for Zstandard, zlib, DEFLATE and LZ4.
  On [held-out records](benches/trained_dictionary.md) it saves about as much as one from `zstd --train`.
- The top module has a `proofs/Lib.antt`, which some package tools ask for. No proof changed.
- `lz4::decode_next` reads one LZ4 frame and gives the rest of the input.
- [Decode multiple Brotli commands](API.md#reading-multiple-brotli-commands)
  in one compressed data block with context maps and overlapping copies.
- [Decode Brotli context maps](API.md#selecting-a-brotli-context) and
  choose a literal or distance context from prior output and copy length.
- [Read simple and complex Brotli prefix codes](API.md#reading-a-brotli-prefix-code)
  and decode individual symbols with a bit limit.
- [Read one Brotli static dictionary reference](API.md#reading-a-static-dictionary-reference)
  with a caller-supplied dictionary and all 121 word transforms.
- [Read simple compressed blocks](API.md#reading-a-small-compressed-block) and
  encode a repeated byte without allocating the uncompressed input.
  The reader supports overlapping copies from two- and four-byte seeds.
- [Write stored Brotli streams](API.md#stored-brotli-streams)
  in one call or in pieces. Read that subset under a total output limit.
- [Read DEFLATE, zlib and GZIP in pieces](API.md#reading-in-pieces) of any size,
  with the output in pieces too. The result is proved to be the same as for the whole.
- [Read Zstandard frames in pieces](API.md#zstandard-in-pieces), with a limit on the window. It is as fast as
  reading the whole frame, and proved to give the same.
- [Read LZ4 frames in pieces](API.md#lz4-in-pieces), with linked blocks and content checksums. It is as
  fast as reading the whole frame, and proved to give the same.
- CRC32 and CRC32C take [about 40% less time, and half with `-O3`](benches/workload-crc.md). GZIP and framed Snappy
  read faster for it.
- Read [Parquet columns inside lists](docs/parquet.md#columns-inside-lists) of any depth, with
  rows, nulls and lists checked, and [check the numbers of a page header](docs/parquet.md#check-a-page-header).
- Accept compressed Parquet V2 pages that leave out the empty frame when there are no values.
- [Zstandard dictionaries](API.md#zstandard-dictionaries), trained or plain content,
  for reading and writing whole frames and for reading in pieces. Every frame is proved to read back.
- [Write Zstandard frames in pieces](API.md#zstandard-frames-in-pieces), with a flush and an optional
  checksum. The frame is proved to read back as all of the input.
- [Write DEFLATE, zlib and GZIP in pieces](API.md#writing-in-pieces), with a flush that
  shows a reader all input so far.

- [Read raw LZ4 blocks with external history](API.md#raw-lz4-blocks-with-history)
  and a separate limit on newly decoded bytes.

- [Read LZ4 frames that need a dictionary](API.md#lz4-frames-with-a-dictionary),
  with linked or independent blocks, dictionary IDs and checksums.

- [Read a single zlib stream](API.md#reading-one-zlib-stream)
  with an output limit and optional preset dictionary. Keep the unread suffix.

- Read [flat Parquet V2 dictionary IDs](docs/parquet.md#flat-dictionary-indices)
  with a row limit, null placement and dictionary bounds checks.

- [Read segmented pages](docs/pages.md#segmented-input) under separate input and output limits.
  Retry incomplete pages and keep the next page's bytes, including for Parquet V2.

- Read [flat Parquet V2 PLAIN INT64 columns](docs/parquet.md#flat-plain-int32-and-int64-columns)
  with a row limit and one signed value or null per row.

- [Read one Zstandard frame](API.md#reading-one-zstandard-frame)
  with output and window limits. Keep the unread suffix and borrow skippable payloads.

- [Read one GZIP member](API.md#reading-one-gzip-member) under an output limit and keep the unread suffix.
- Write [GZIP members with names, timestamps and comments](API.md#gzip-member-metadata).
  Set a byte limit for the optional text fields. Existing writers retain
  their default header.

- Write [LZ4 frames incrementally](API.md#incremental-lz4-writing)
  with independent blocks and a reusable output buffer.

- Read [LZ4 frame sequences](API.md#lz4-frame-sequences)
  under a combined decoded byte limit. The existing single-frame readers
  continue to reject trailing bytes.

- Write [framed Snappy incrementally](API.md#incremental-framed-snappy-writes)
  with one identifier per stream and up to 64 KiB of input per call.

- Retry [framed Snappy reads](API.md#incremental-framed-snappy-reads) after
  supplying more input or output capacity. The reader checks each chunk and
  tracks the total decoded byte limit across calls.

- Read [one framed Snappy chunk](API.md#reading-framed-snappy-one-chunk-at-a-time)
  with a decoded size limit and keep the unread suffix for the next call.

- Continue CRC32, CRC32C and Adler-32 across chunks with
  [three update functions](API.md#checksums). Each call returns the checksum
  of all bytes seen so far.

- DEFLATE, zlib and GZIP write faster and use less memory, with the same bytes. The steps are measured
  one by one: [matches](benches/workload-matches.md), [search](benches/workload-search.md),
  [links](benches/workload-links.md), [prefixes](benches/workload-prefix.md), [window](benches/workload-window.md),
  [cutoff](benches/workload-cutoff.md), [tokens](benches/workload-tokens.md), [token buffer](benches/workload-token-buffer.md),
  [emission](benches/workload-emission.md) and [writer](benches/workload-writer.md).
- DEFLATE [reads its symbols faster](benches/workload-symbols.md), and [Adler-32](benches/workload-adler.md) is faster.

- `zstd::encode_with_checksum` and `zstd::encode_at_with_checksum` write a
  content checksum for each frame. Existing writers keep their original output.
- The GZIP, zlib and plain DEFLATE writers skip candidates that cannot
  give a longer copy, keeping the same output at each level. Storing
  distances between candidates in two bytes saves 192 KiB per writer
  on x86-64.

## 0.1.0

The first release.

- GZIP, zlib, plain DEFLATE, Snappy, framed Snappy, LZ4 and Zstandard, in both directions.
- Levels for all of them except Snappy, and dictionaries for zlib and DEFLATE.
- `decode_within` for data of unknown size, under a limit that you set.
- CRC32, CRC32C and Adler-32.
- Pages that mix formats under limits, and the page data of Parquet columns.
- It is proved that every writer's output decodes to its input. Every function has a
  proved contract, and is proved to end.

If you used `main` before, there is now one crate to import, `compression`, with a module
for each format. The Bazel target is `//:compression`. What was `codecs::gzip` is
`compression::gzip`, and `pages` is `compression::pages`. The inner crates are called
`compression_codecs`, `compression_lz4`, `compression_zstd` and `compression_pages`.
