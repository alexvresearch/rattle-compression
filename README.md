<p align="center"><img src="assets/compression.svg" width="96" alt=""></p>
<h1 align="center">Compression for Rattle</h1>
<p align="center">Encode byte buffers and decode them to an exact size.</p>
<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#bounded-pages">Bounded pages</a> ·
  <a href="#reading-a-column-chunk">Reading a column chunk</a> ·
  <a href="#parquet-v2-data-pages">Parquet V2 data pages</a> ·
  <a href="#formats-and-limits">Formats and limits</a> ·
  <a href="#bazel">Bazel</a> ·
  <a href="#verification">Verification</a> ·
  <a href="LICENSE">Apache 2.0</a>
</p>

**rattle-compression** provides GZIP, Snappy, LZ4 and Zstandard in Rattle.
The three codec crates depend only on the Rattle standard library.
Their byte decoders take a buffer and its expected uncompressed length,
returning `Some(bytes)` on success and `None` on failure. Use
[`pages::Encoder` and `pages::Decoder`](pages/src/lib.rt) to mix formats
under per-page and total limits on uncompressed bytes.

## Quick start

From this checkout, run `./run` with Docker and the pinned x86-64 Linux
Rattle image. The [example](examples/quickstart.rt) writes a GZIP member
and reads the original CSV bytes back.

```rust
use codecs::gzip;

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

## Bounded pages

Run `./run examples/pipeline.rt` to [split a CSV buffer into pages](examples/pipeline.rt),
encode each with a different codec, then recover the original 131,400
bytes under an independent read budget. The example uses four full 32 KiB
pages and a 328-byte tail.

```rust
use pages::{Decoder, Encoder, Format};

fn main() {
    let mut writer = Encoder::new(8, 10);
    let Ok(page) = writer.encode(Format::Snappy, b"Oslo\n") else { panic!(); };
    assert_eq!(page.size, 5);
    assert_eq!(writer.remaining(), 5);

    let mut reader = Decoder::new(8, 10);
    let Ok(bytes) = reader.decode_page(&page) else { panic!(); };
    assert_eq!(bytes, b"Oslo\n");
}
```

Each `Page` holds the requested `format`, the uncompressed `size` and the
encoded `bytes`. The bytes have exactly the selected codec's wire format.
Store the metadata separately if you write the payload to a file.
Both directions support `Format::Gzip`, `Format::Snappy`, `Format::Lz4Block`,
`Format::Lz4Frame` and `Format::Zstd`.

`Encoder::new(max_page, max_total)` counts input bytes. Use
`writer.check(format, size)` to check a proposed input length before
allocating it. This checks only the page, total, position and codec limits.
It leaves the budget unchanged. Encoding repeats the checks before
calling the codec. Snappy requires a length below 4 GiB. Zstandard pages
are capped at 512 MiB to match the reader.

`Decoder::new(max_page, max_total)` counts output bytes. Choose both limits
independently of the incoming metadata. Use `decode_page(&page)` or pass the
three parts to `decode(format, bytes, size)`. Both paths validate the
declared length and require exactly that many decoded bytes.

Run `./run examples/pages.rt` to [decode two pages and retry a bad length](examples/pages.rt).

```rust
use codecs::snappy;
use pages::{Decoder, Error, Format};

fn main() {
    // Page lengths come from the file. Both output limits come from us.
    let mut pages = Decoder::new(8, 10);
    let first = snappy::encode(b"Oslo\n");
    let second = zstd::encode(b"Lima\n");
    let Ok(oslo) = pages.decode(Format::Snappy, &first, 5) else { panic!(); };
    assert_eq!(oslo, b"Oslo\n");

    // A bad length leaves the five remaining bytes available for a retry.
    let Err(Error::TotalLimit(i)) = pages.decode(Format::Zstd, &second, 7) else { panic!(); };
    assert_eq!(i, 1);
    let Ok(lima) = pages.decode(Format::Zstd, &second, 5) else { panic!(); };
    assert_eq!(lima, b"Lima\n");
    println!("{} pages, {} bytes left", pages.position(), pages.remaining());
}
```

In both directions, successful pages subtract their uncompressed size
from `remaining()` and advance `position()` by one. Empty pages
still advance the position. Errors preserve both values, so a retry
uses the same zero-based page index.

| Error in check order | Cause |
| --- | --- |
| `Error::PageLimit(i)` | The uncompressed size exceeds `max_page`. |
| `Error::TotalLimit(i)` | The size exceeds the remaining byte budget. |
| `Error::PageCountLimit(i)` | The number of successful pages has reached `usize::MAX`. |
| `Error::InvalidPage(i)` | The encoder refused a codec-specific size or the decoder rejected the payload or length. |

The first three checks run before either codec operation. The limits cover
successful uncompressed bytes only. Limit encoded payload sizes and decoding
attempts separately. Temporary codec buffers and spare vector capacity can
increase memory use beyond the uncompressed size.

## Reading a column chunk

Run `./run examples/chunk.rt` to [count warm hours](examples/chunk.rt)
in a column of byte-sized temperatures. The example reads a Snappy block
and a raw LZ4 block from one contiguous buffer, one page at a time.

```rust
use pages::{Descriptor, Format, Reader};

fn main() {
    let directory = [
        Descriptor { format: Format::Snappy, compressed_size: 5, size: 8 },
        Descriptor { format: Format::Lz4Block, compressed_size: 5, size: 4 },
    ];
    let chunk = [8, 0, 24, 13, 1, 0x40, 23, 25, 26, 22];
    let mut reader = Reader::new(&chunk, 8, 24);
    let mut warm = 0;
    for page in directory {
        let Ok(values) = reader.read(page) else { panic!(); };
        for value in values {
            if value >= 24 { warm += 1; }
        }
    }
    let Ok(()) = reader.finish() else { panic!(); };
    assert_eq!(warm, 10);
}
```

`Reader::new(input, max_page, max_total)` borrows the payload bytes.
Pass a `Descriptor` from your directory for each page, in order.
`compressed_size` counts bytes on the wire and `size` counts decoded bytes.
If you use `Encoder`, add `page.descriptor()` to your directory and append
only `page.bytes` to the buffer. Your file reader must parse container
headers and supply the payloads. Use [`read_v2`](#parquet-v2-data-pages)
for Parquet data pages with separate level streams.

Each call to `read` checks the compressed length against the unread slice
before splitting it, so even `usize::MAX` cannot wrap an offset. A short
input returns `ReadError::Truncated(i)`. Otherwise `Decoder` checks the
borrowed prefix with its usual limits and codec, returning failures in
`ReadError::Decode(error)`. Both errors preserve the entire unread slice,
page index and output budget. On success, the result owns the decoded
bytes. Splitting the compressed input requires no allocation.

Use `position()` for the number of accepted pages and `remaining()`
for the unspent output budget. To find the next byte offset, subtract
`reader.remainder().len()` from the original input length.

After the last descriptor, `finish()` succeeds exactly when the input
is exhausted, including an empty chunk with no pages. Extra input returns
`ReadError::TrailingBytes(n)`, where `n` counts unread bytes. Use
`remainder()` to borrow those bytes if a footer follows the payloads.
The caller supplies the page count and boundaries. A codec that accepts
concatenated frames can decode several frames in one declared page.

## Parquet V2 data pages

Run `./run examples/parquet_v2.rt` to [rebuild eight nullable INT32 rows](examples/parquet_v2.rt)
from definition levels and Snappy-compressed PLAIN values.

```rust
use pages::{FlatColumn, Format, Reader, V2Descriptor};

fn main() {
    let input = [3, 0xad, 20, 12, 7, 0, 0, 0, 62, 4, 0];
    let page = V2Descriptor {
        format: Some(Format::Snappy), compressed_size: 11, size: 22,
        repetition_size: 0, definition_size: 2,
    };
    let mut reader = Reader::new(&input, 64, 256);
    let Ok(body) = reader.read_v2(page) else { panic!(); };
    let column = FlatColumn { optional: true, num_rows: 8, num_values: 8, num_nulls: 3 };
    let Ok(rows) = body.plain_i32(column, 16) else { panic!(); };
    assert_eq!(rows, vec![Some(7), None, Some(7), Some(7), None, Some(7), None, Some(7)]);
    assert_eq!(reader.remaining(), 234);
}
```

Start the input just after the page header. Supply the following fields
after checking the header for negative lengths.

| `V2Descriptor` field | Source |
| --- | --- |
| `compressed_size` | `PageHeader.compressed_page_size`, including both level streams |
| `size` | `PageHeader.uncompressed_page_size`, also including both streams |
| `repetition_size` | `DataPageHeaderV2.repetition_levels_byte_length` |
| `definition_size` | `DataPageHeaderV2.definition_levels_byte_length` |
| `format` | `None` if the column is uncompressed or `is_compressed` is false. Otherwise use `Some(format)` for the column codec, including when the flag is absent. |

Use `Format::Snappy`, `Gzip`, `Zstd` or `Lz4Block` for SNAPPY, GZIP,
ZSTD or LZ4_RAW respectively. Reject unsupported compressed codecs
when reading the header. Reserve `None` for raw values.

`V2Payload` borrows `repetition` and `definition` in wire order.
`values()` returns a slice of the uncompressed value bytes. Raw values
borrow the input too. The payload owns any decompressed values.
The caller handles the schema, header parsing, page checksums and
selection of the value decoder.

`read_v2` and `read` share one position and output budget. Both check
truncation before limits. A level prefix that exceeds either total,
a raw length mismatch or a codec failure returns
`ReadError::Decode(Error::InvalidPage(i))`. All errors leave the input,
position and budget unchanged. A successful V2 page consumes exactly
`compressed_size` input bytes and charges `size` bytes.

### Flat PLAIN INT32 columns

On main, call `body.plain_i32(column, limit)` after checking for a flat
INT32 leaf and PLAIN encoding. Set `FlatColumn.optional` from the schema
and copy `num_rows`, `num_values` and `num_nulls` from `DataPageHeaderV2`
after checking for negative counts. The result is a `Vec<Option<i32>>` in
row order. Each present row consumes one signed little-endian word.
Nulls consume no value bytes.

Set a trusted row limit independently of the reader's byte budget.
The method borrows the value bytes and allocates the output rows.
Optional columns also use a temporary `Vec<u32>` of definition levels.
An error leaves the payload available for another call. The successful
`read_v2` has already advanced the reader and charged the page.

| Error in check order | Cause |
| --- | --- |
| `PlainError::Limit` | `num_rows` exceeds `limit`. |
| `PlainError::InvalidCount` | The row count exceeds `i32::MAX`, the value count differs from the row count, nulls exceed rows or a required column declares nulls. |
| `PlainError::InvalidValues` | The value length differs from `4 * (num_rows - num_nulls)`. |
| `PlainError::InvalidLevels` | Repetition bytes are present, a required column has definition bytes, or optional definitions fail to encode exactly the declared rows and nulls. |

### Flat PLAIN BYTE_ARRAY columns

On main, call `body.plain_bytes(column, limit)` for a flat BYTE_ARRAY leaf
with PLAIN encoding. Use the same `FlatColumn` counts and trusted row
limit as for INT32. Run `./run examples/parquet_binary.rt` to
[count attachments and sum their sizes](examples/parquet_binary.rt).

The result is a `Vec<Option<&[u8]>>` in row order. Each present value
borrows a slice from `body.values()`, so keep the payload alive while
using the rows. An empty attachment consumes a four-byte zero length
and returns `Some(&[])`. A null consumes no bytes and returns `None`.
The method accepts arbitrary binary data without checking UTF-8.

The checks run in this order.

1. `Limit` and `InvalidCount` have the same conditions as for INT32.
2. `InvalidLevels` rejects unexpected repetition or definition bytes,
   malformed flags and a mismatch between flags and header counts.
3. `InvalidValues` rejects a missing or partial four-byte little-endian
   length, a length above `i32::MAX`, a truncated value or trailing bytes.
   Lengths are checked against the remaining bytes before taking a slice.

Use the level streams directly for nested columns. Dictionary indices
need a separate decoder and dictionary. The payload alone cannot identify
the schema or value encoding.

### Repetition and definition levels

Run `./run examples/parquet_lists.rt` to [rebuild five list rows](examples/parquet_lists.rt)
from nine level pairs and six PLAIN values. The example distinguishes a
null list, an empty list and a null element.

Call `pages::decode_levels(input, max_level, count, limit)` separately for
`body.repetition` and `body.definition`. Pass the maximum level from the
schema as a `u32`. For both calls use the page's nonnegative
`DataPageHeaderV2.num_values` as `count`, including nulls. A list can
contribute several levels to a single row. The caller checks that the
two streams describe valid rows and match the stored values.

Set a trusted `limit` in levels per call. Each successful call returns
a `Vec<u32>` with exactly `count` entries. Budget four bytes per entry
plus spare capacity, separately from the reader's byte limits. A level
error leaves the page consumed and the reader's byte charge unchanged.

A maximum of zero requires an empty stream and yields all zeros. For
positive maxima the decoder derives the bit width and reads
[hybrid RLE and bit-packed runs](https://parquet.apache.org/docs/file-format/data-pages/encodings/)
without a length prefix. Only the final packed group may have padding.
All bytes of that group must be present, including unused bits.

| Error in check order | Cause |
| --- | --- |
| `LevelError::Limit` | `count` exceeds `limit`. |
| `LevelError::InvalidCount` | `count` exceeds `i32::MAX`, the Parquet header limit. |
| `LevelError::InvalidStream` | A run is malformed, the stream has missing or extra bytes, or a decoded level exceeds the schema maximum. |

## Formats and limits

| Crate and functions | Data on the wire |
| --- | --- |
| [`lz4::encode_block`, `decode_block`](lz4/src/lib.rt) | One raw LZ4 block, as used in Parquet LZ4_RAW. Supply the decoded size separately. |
| [`lz4::encode_frame`, `decode_frame`, `decode_frame_within`](lz4/src/decode.rt) | One LZ4 frame, of known size or up to a limit. The writer uses independent 64 KiB blocks and a content checksum. The reader also handles linked blocks and verifies supplied checksums. External dictionaries are unsupported. |
| [`zstd::encode`, `decode`, `decode_within`](zstd/src/lib.rt) | The writer emits one dictionary-free frame. The reader accepts concatenated and skippable frames, requires at least one data frame and limits the window and combined output to 512 MiB. |
| [`codecs::gzip::{encode, encode_at, decode}`](codecs/src/gzip.rt) | The writer emits one GZIP member. `encode_at` takes a level from 0, which only stores, to 9, the slowest and smallest. `encode` uses level 6. The reader handles multiple members and checks the CRC32 and size of each one. |
| [`codecs::zlib::{encode, encode_at, encode_with, decode, decode_within, decode_with}`](codecs/src/zlib.rt) | A zlib stream with its Adler-32 checksum. The `_with` functions take a dictionary, and `decode_within` takes a limit when the size is not known. |
| [`codecs::raw`](codecs/src/raw.rt) | The same functions for DEFLATE without a wrapper, as in ZIP files. |
| [`codecs::snappy::{encode, decode}`](codecs/src/snappy.rt) | Raw Snappy blocks. Input to the encoder must be shorter than 4 GiB. Larger inputs return an empty vector. |
| [`codecs::snappy_frames::{encode, decode, decode_within}`](codecs/src/snappy_frames.rt) | Framed Snappy streams of any length, with a CRC32C checksum for each 64 KiB. |
| [`codecs::crc::crc32`](codecs/src/crc.rt) | CRC32 over a byte slice. |
| [`codecs::hybrid::{decode, flags}`](codecs/src/hybrid.rt) | Parquet run-length and bit-packed values. `decode` accepts a value count up to 2³¹ and a width up to 32 bits. Use `flags` only for one-bit values and counts from 1 through 2³¹. |

The codecs work on complete buffers. File framing for Arrow IPC and
Parquet, column types and I/O belong to the caller.

## Bazel

This module has no release yet. To use a sibling checkout, add the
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
    "@rattle_compression//codecs:codecs",
    "@rattle_compression//lz4:lz4",
    "@rattle_compression//pages:pages",
    "@rattle_compression//zstd:zstd",
],
```

`@rattle_compression//:compression` gives every format from one crate, as in
`use compression::{gzip, lz4, snappy, zstd};`. The parts can also be used alone. Applications that
already build these crates from DataFrame should use a single source for
each crate in their dependency graph.

## Verification

- `./run test` runs the examples and the fixture suites. They cover
  round trips, truncation, corrupted checksums, invalid offsets, frame
  boundaries, mixed definition levels, oversized page metadata and
  [retries across codecs](tests/pages.rt). [Page encoding tests](tests/encode.rt)
  compare all five formats with the raw encoders and exercise size limits
  through `check`. [Reader tests](tests/reader.rt) check page boundaries,
  truncation, retries and trailing input. [V2 tests](tests/v2.rt) cover
  raw and compressed values, a nested PyArrow 27 page with both level
  streams, all-null pages, oversized lengths and retries. [Level tests](tests/levels.rt)
  cover count limits, schema bounds, mixed runs, padding, empty streams,
  malformed headers and trailing bytes. [Flat INT32 tests](tests/plain_i32.rt)
  check signed endpoints, every one-byte packed group and padding length,
  metadata and byte extents. [BYTE_ARRAY tests](tests/plain_bytes.rt)
  check nulls and empty slices, non-UTF-8 bytes, compressed values, all
  truncations of a two-value page, oversized lengths and error precedence.
  Runtime builds use `--unproved`.
- `./run interop` checks GZIP, LZ4 frames and Zstandard in both directions
  with a 131,400-byte CSV payload. It also reads all three external frames
  from one buffer using their separate descriptors. This optional
  check requires Python 3 and the `lz4` and `zstd` command-line
  tools on the host.
- `./run prove` builds all four Rattle library targets with Bazel. The
  contracts describe the encoders' output and decoder results against
  the [LZ4](lz4/specs/Lib.antt), [Zstandard](zstd/specs/Lib.antt) and
  [GZIP, Snappy and hybrid](codecs/specs/Lib.antt) specifications.
  The [page contracts](pages/specs/Lib.antt) prove the returned format,
  uncompressed size, exact refusal conditions, and budget and position
  changes. They also establish which prefix the reader decodes, the
  exact suffix it leaves, the unchanged state on errors and the final
  count of trailing bytes. For V2 the contracts identify both level slices,
  the exact value suffix passed to the codec or borrowed as raw bytes,
  and the total uncompressed size. The level contracts establish the exact
  hybrid decoding or implicit zeros, the count and schema bounds, and each
  refusal condition. The flat INT32 contracts tie each nullable row to
  the definition stream and signed little-endian words. They establish
  row and null counts and specify each metadata, extent and level error.
  The BYTE_ARRAY contracts give the exact borrowed slices, row and null
  counts and each refusal, including incomplete and leftover value bytes.
  For GZIP and Snappy, the proof shows that the decode specification
  recovers the original bytes. For LZ4 blocks, LZ4 frames
  and Zstandard frames, it establishes the corresponding `IsBlock` or
  `IsFrame` relation to the input. Runtime tests check full round trips
  for all five formats. Tests and examples are outside these proofs.

## Source and license

Extracted under the [Apache License 2.0](LICENSE) from
[alexvresearch/rattle-dataframe at `08c6ea221121c787e51f7d114f5fda7e593eccbb`](https://github.com/alexvresearch/rattle-dataframe/tree/08c6ea221121c787e51f7d114f5fda7e593eccbb).
The GZIP writer has been rewritten since, with hash chains, levels and its own
Huffman codes.

## Next steps

Measure throughput and peak memory on Parquet pages. Keep the existing
wire fixtures through any dependency change.
