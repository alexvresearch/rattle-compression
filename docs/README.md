# Guide

[Installation](install.md) · [What each version can do](capabilities.md) · [Coming from another library](migrate.md) · [API reference](../API.md) · [Pages under a limit](pages.md) · [Parquet pages](parquet.md) · [Roadmap](../ROADMAP.md)

## Choose a format

| You want | Use |
| --- | --- |
| A file that every system opens | `gzip` |
| Small files that are read often | `zstd` |
| To lose as little time as possible | `lz4` or `snappy_frames` |
| What a web server or a PNG file holds | `zlib` |
| Store a `.br` asset unchanged in pieces | [`brotli::Writer`](../API.md#stored-brotli-streams-unreleased-on-main) (unreleased on main) |
| A block inside your own format, which knows its size | `snappy`, `lz4::encode_block` or `raw` |

A higher level takes longer and usually gives a smaller file. Reading takes about as long at
every level. Zstandard at level 3 is a good first choice when both ends are yours.
For something that is written once and read often, there are
[levels above 9](../API.md#zstandard-above-level-9-unreleased-on-main).

## Set a limit

A few kilobytes can unpack to gigabytes. If the file comes from someone else, decide how much
you accept before you open it.

```rust
let limit = 16 * 1024 * 1024;
let Some(bytes) = gzip::decode_within(&upload, limit) else { return refuse(); };
```

The size that a file states about itself doesn't matter to the limit.

If you stored the size yourself, use `decode` and pass it. Then any other size is an error too.

## When the result is None

All readers want complete input and nothing after it. `None` means one of these.

- Some bytes are damaged or missing, or a checksum is wrong.
- There are more bytes after the end.
- The result doesn't have the size you gave, or passes the limit.
- The file needs a dictionary, and the format's reader here has none.

Nothing that was read before the fault is returned. On main, the
[`checked` readers](../API.md#errors-that-say-what-is-wrong-unreleased-on-main) say which it is.

## Use a dictionary

Small messages that look alike compress badly one by one. Give both sides some typical text.

```rust
let common = b"{\"sensor\":\"\",\"celsius\":,\"time\":\"2026-";
let packed = zlib::encode_with(common, message, 9);
let back = zlib::decode_with(common, &packed, 4096).unwrap();
```

Put the most common parts last. `zlib` and `raw` write and read with a dictionary.
On main, [`lz4::decode_frame_with`](../API.md#lz4-frames-with-a-dictionary-unreleased-on-main)
reads files from `lz4 -D`, and a [`zstd::Dictionary`](../API.md#zstandard-dictionaries-unreleased-on-main)
writes and reads frames like `zstd -D`. To make one from old messages, use
[`dictionary::train`](../API.md#dictionaries-from-samples-unreleased-on-main).

## Open files from other tools

Read the file into memory and pass all of its bytes.

```rust
let packed = std::fs::read("readings.csv.zst").unwrap();
let bytes = zstd::decode_within(&packed, 1 << 30).unwrap();
```

This works for files from `gzip`, `zstd`, `lz4` and framed Snappy, and those tools open what
this library writes. Two kinds aren't read yet: LZ4 files with several frames, as you get from
`cat a.lz4 b.lz4`, and Zstandard files made with `--ultra --long=30` or more.

## Mix formats in one file

[Pages](pages.md) keep a budget over many small payloads, each in its own format. That is how
Parquet stores columns, and [Parquet pages](parquet.md) shows how to read those.
