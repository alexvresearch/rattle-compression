<p align="center"><img src="assets/compression.svg" width="96" alt=""></p>
<h1 align="center">Compression for Rattle</h1>
<p align="center">Encode byte buffers and decode them to an exact size.</p>
<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#formats-and-limits">Formats and limits</a> ·
  <a href="#bazel">Bazel</a> ·
  <a href="#verification">Verification</a> ·
  <a href="LICENSE">Apache 2.0</a>
</p>

**rattle-compression** provides GZIP, Snappy, LZ4 and Zstandard in Rattle.
The three crates depend only on the Rattle standard library. Each byte
decoder takes a buffer and its expected uncompressed length. It returns
`Some(bytes)` on success and `None` for a decoding error or size mismatch.
Use a trusted size limit before passing a length from file metadata.

## Quick start

From this checkout, run `./run` with Docker and the pinned x86-64 Linux
Rattle image. The [example](examples/quickstart.rt) writes a GZIP member
and reads the original CSV bytes back.

```rust
use dataframe_codecs::gzip;

fn main() {
    let rows = b"city,count\nOslo,17\nLima,25\n";
    let member = gzip::encode(rows);
    let decoded = gzip::decode(&member, rows.len()).unwrap();
    assert_eq!(decoded, rows);
    println!("{} bytes recovered", decoded.len());
}
```

```text
27 bytes recovered
```

Run `./run examples/column.rt` to [rebuild a nullable column](examples/column.rt)
from eight presence flags and five Zstandard-compressed values. You can
also pass the path to your own single-file Rattle program.

## Formats and limits

| Crate and functions | Data on the wire |
| --- | --- |
| [`lz4::encode_block`, `decode_block`](lz4/src/lib.rt) | One raw LZ4 block, as used in Parquet LZ4_RAW. Supply the decoded size separately. |
| [`lz4::encode_frame`, `decode_frame`](lz4/src/decode.rt) | One LZ4 frame. The writer uses independent 64 KiB blocks and a content checksum. The reader also handles linked blocks and verifies supplied checksums. External dictionaries are unsupported. |
| [`zstd::encode`, `decode`](zstd/src/lib.rt) | The writer emits one dictionary-free frame. The reader accepts concatenated and skippable frames, requires at least one data frame and limits the window and combined output to 512 MiB. |
| [`dataframe_codecs::gzip::{encode, decode}`](dataframe_codecs/src/gzip.rt) | The writer emits one GZIP member. The reader handles multiple members and checks the CRC32 and size of each one. |
| [`dataframe_codecs::snappy::{encode, decode}`](dataframe_codecs/src/snappy.rt) | Raw Snappy blocks. Input to the encoder must be shorter than 4 GiB. Larger inputs return an empty vector. |
| [`dataframe_codecs::crc::crc32`](dataframe_codecs/src/crc.rt) | CRC32 over a byte slice. |
| [`dataframe_codecs::hybrid::{decode, flags}`](dataframe_codecs/src/hybrid.rt) | Parquet run-length and bit-packed values. `decode` accepts a value count up to 2³¹ and a width up to 32 bits. Use `flags` only for one-bit values and counts from 1 through 2³¹. |

The codecs work on complete buffers. File framing for Arrow IPC and
Parquet, column types and I/O belong to the caller.

## Bazel

This is an unreleased local module. To use a sibling checkout, add the
following entries to your application's `MODULE.bazel`.

```python
bazel_dep(name = "rattle_compression")
local_path_override(
    module_name = "rattle_compression",
    path = "../rattle-compression",
)
```

Add the targets you use to your `rattle_library` dependencies.

```python
deps = [
    "@rattle//library/std",
    "@rattle_compression//dataframe_codecs:dataframe_codecs",
    "@rattle_compression//lz4:lz4",
    "@rattle_compression//zstd:zstd",
],
```

The original crate names preserve existing imports. Applications that
already build these crates from DataFrame should use a single source for
each crate in their dependency graph.

## Verification

- `./run test` runs both examples and the fixture suites. They cover
  round trips, truncation, corrupted checksums, invalid offsets, frame
  boundaries and mixed definition levels. Runtime builds use `--unproved`.
- `./run interop` checks GZIP, LZ4 frames and Zstandard in both directions
  with a 131,400-byte CSV payload. This optional check requires Python 3
  and the `lz4` and `zstd` command-line tools on the host.
- `./run prove` builds all three Rattle library targets with Bazel. The
  contracts describe the encoders' output and decoder results against
  the [LZ4](lz4/specs/Lib.antt), [Zstandard](zstd/specs/Lib.antt) and
  [GZIP, Snappy and hybrid](dataframe_codecs/specs/Lib.antt) specifications.
  Tests and examples are outside these proofs.

## Source and license

Extracted under the [Apache License 2.0](LICENSE) from
[alexvresearch/rattle-dataframe at `08c6ea221121c787e51f7d114f5fda7e593eccbb`](https://github.com/alexvresearch/rattle-dataframe/tree/08c6ea221121c787e51f7d114f5fda7e593eccbb).
The `lz4`, `zstd` and `dataframe_codecs` trees retain the original source,
specifications, proofs, Bazel targets, licenses and tests. The package
manifests tied to the DataFrame release are omitted.

Run `tests/origin.sh /path/to/rattle-dataframe` with that revision
available locally. The script compares the three trees with a Git archive,
checks the two Zstandard fixture suites after replacing the DataFrame
import, and compares the `frames` function from `tests/zstd_formats.rt`
with its [standalone test](tests/zstd_frames.rt).

## Next steps

Exercise streamed reads with explicit output limits and measure the codecs on Parquet pages. Keep the existing wire fixtures through any dependency change.
