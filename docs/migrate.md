# Coming from another library

The files are the same, so you can change one side at a time. Every row is in
[an example that runs](../examples/migrate.rt).

| Python | Rust | Here |
| --- | --- | --- |
| `gzip.compress(data, 9)` | `flate2`'s `GzEncoder` | `gzip::encode_at(&data, 9)` |
| `gzip.decompress(packed)` | `MultiGzDecoder` | `gzip::decode_within(&packed, limit)` |
| `zlib.compress(data, 6)` | `ZlibEncoder` | `zlib::encode_at(&data, 6)` |
| `zlib` with `wbits=-15` | `DeflateEncoder` | `raw::encode_at(&data, 6)` |
| `zstandard`'s `compress` | `zstd::encode_all(file, 3)` | `zstd::encode_at(&data, 3)` |
| `lz4.frame.compress(data)` | `lz4_flex`'s `FrameEncoder` | `lz4::encode_frame(&data)` |

## What is different

- **Reading needs a limit.** The other libraries unpack as much as a file holds. Here you say how
  much you accept.
- **A reader returns `None`** where others raise an error. The
  [`checked`](../API.md#errors-that-say-what-is-wrong-unreleased-on-main) readers say why (unreleased on main).
- **Whole buffers come first.** For files that don't fit in memory there are
  [readers and writers in pieces](../API.md#writing-in-pieces-unreleased-on-main) (unreleased on main).
- **The bytes differ.** A level here finds other matches than the same level elsewhere, so compare what you
  get back and not the packed bytes.
- **Zstandard stops at level 15**, in [profiles](../API.md#zstandard-above-level-9-unreleased-on-main) of its
  own. Their sizes are near those of the `zstd` tool at 19.
