# Parquet V2 data pages

[Guide](README.md) · [API reference](../API.md) · [Pages under a limit](pages.md)

Run `./run examples/parquet_v2.rt` to [rebuild eight nullable INT32 rows](../examples/parquet_v2.rt)
from definition levels and Snappy-compressed PLAIN values.

```rust
use compression::pages::{FlatColumn, Format, Reader, V2Descriptor};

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

Start the input just after the page header. On main, [`V2Header::check`](#check-a-page-header)
makes the descriptor and refuses wrong numbers. Without it, supply the following
fields after checking the header for negative lengths.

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

On main, a compressed page without value bytes may also leave out the codec's empty
frame, as some writers do.

## Check a page header

On main, put the numbers of `PageHeader` and `DataPageHeaderV2` into a `V2Header`
as they stand in the file. The caller reads them from Thrift's compact form.
`header.check(codec)` takes the codec of the column chunk, `None` if it has none.

| `HeaderError` in check order | Cause |
| --- | --- |
| `Negative` | One of the seven numbers is less than zero. |
| `Counts` | There are more rows or nulls than values. |
| `LevelSizes` | Both level streams together are larger than the page, compressed or not. |
| `PageSizes` | The page isn't compressed, but its two sizes differ. |

The `V2Page` that it returns has the `descriptor` for `read_v2`. Its `flat(optional)` and
`nested(lists, max_definition)` give the counts for the columns below.

## Flat PLAIN INT32 and INT64 columns

Check that the leaf is flat and the page uses PLAIN encoding. Select the
method by the physical type.

| Type | Call | Result on success | Bytes per present value |
| --- | --- | --- | --- |
| INT32 | `body.plain_i32(column, limit)` | `Vec<Option<i32>>` | 4 |
| INT64 (unreleased on main) | `body.plain_i64(column, limit)` | `Vec<Option<i64>>` | 8 |

Set `FlatColumn.optional` from the schema and copy `num_rows`, `num_values`
and `num_nulls` from `DataPageHeaderV2` after checking for negative counts.
Both methods read signed little-endian values in row order. Nulls consume
no value bytes. For timestamps, interpret the returned integers using the
schema's time unit and UTC adjustment flag.

Run `./run examples/parquet_i64.rt` to
[read a nullable 64-bit counter](../examples/parquet_i64.rt).

Set a trusted row limit independently of the reader's byte budget.
The method borrows the value bytes and allocates the output rows.
Optional columns also use a temporary `Vec<u32>` of definition levels.
An error leaves the payload available for another call. The successful
`read_v2` has already advanced the reader and charged the page.

| Error in check order | Cause |
| --- | --- |
| `PlainError::Limit` | `num_rows` exceeds `limit`. |
| `PlainError::InvalidCount` | The row count exceeds `i32::MAX`, the value count differs from the row count, nulls exceed rows or a required column declares nulls. |
| `PlainError::InvalidValues` | The value length differs from `width * (num_rows - num_nulls)`, with width 4 for INT32 or 8 for INT64. |
| `PlainError::InvalidLevels` | Repetition bytes are present, a required column has definition bytes, or optional definitions fail to encode exactly the declared rows and nulls. |

## Flat PLAIN BYTE_ARRAY columns

Call `body.plain_bytes(column, limit)` for a flat BYTE_ARRAY leaf
with PLAIN encoding. Use the same `FlatColumn` counts and trusted row
limit as for INT32. Run `./run examples/parquet_binary.rt` to
[count attachments and sum their sizes](../examples/parquet_binary.rt).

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

## Flat dictionary indices

On main, run `./run examples/parquet_dictionary.rt` to
[look up city names while retaining nulls](../examples/parquet_dictionary.rt).

For a flat V2 data page marked `RLE_DICTIONARY`, call
`body.dictionary_indices(column, entries, limit)`. Supply the same
`FlatColumn` counts and row limit as for PLAIN. Set `entries` to the
length of the dictionary for this column chunk. Check the encoding on
each page since a writer may switch to PLAIN. The caller reads the
dictionary page and handles the file schema and any nested rows.

The result is a `Vec<Option<u32>>`. Each present row has a zero-based ID
strictly below `entries`. Nulls consume no ID. The decoder uses temporary
storage for present IDs and any definition flags, bounded in count by the
row limit.

The value stream starts with a one-byte bit width from 0 through 32, then
[Parquet hybrid runs](https://parquet.apache.org/docs/file-format/data-pages/encodings/)
without a length prefix. This reader requires the width even when all
rows are null. In that case the width must be the only byte. Zero-width
IDs still need a run header for nonempty output. The final packed group
must be complete. Its unused slots are ignored.

The method shares the flat reader errors. It checks the row limit first,
then rejects invalid counts including `entries` above `i32::MAX`. It checks
the levels as for BYTE_ARRAY. A missing or excessive width, malformed run,
missing or extra data or out-of-range ID gives `PlainError::InvalidValues`.
An empty dictionary can serve a page with no present rows.

## Columns inside lists

On main, run `./run examples/parquet_nested.rt` to [rebuild four rows of lists](../examples/parquet_nested.rt)
from a page that PyArrow wrote.

| Encoding and type | Call | `values` |
| --- | --- | --- |
| PLAIN INT32, INT64 | `body.nested_i32(column, limit)`, `body.nested_i64(column, limit)` | `Vec<Option<i32>>`, `Vec<Option<i64>>` |
| PLAIN BYTE_ARRAY | `body.nested_bytes(column, limit)` | `Vec<Option<&[u8]>>` |
| RLE_DICTIONARY | `body.nested_indices(column, entries, limit)` | `Vec<Option<u32>>`, each less than `entries` |
| Any other | `body.nested_levels(column, limit)` | Only the levels |

The first four return a `Nested` with `levels.repetition`, `levels.definition` and `values`,
all `num_values` long. An entry of `values` is `None` for a null, an empty list or a null list.

`NestedColumn.lists` has one number for each REPEATED field on the path to the leaf, from the
outside in: the definition level of an entry that is there. Count the OPTIONAL and REPEATED
fields down to and including it. Its length is the maximum repetition level. For
`optional group a (LIST) { repeated group list { optional int32 element } }` it is `[2]` and
`max_definition` is 3. Two such lists have `[2, 4]` and 5.

| `NestedError` in check order | Cause |
| --- | --- |
| `Limit` | `num_values` exceeds `limit`, which bounds everything that is allocated. |
| `InvalidSchema` | The numbers in `lists` don't rise from at least 1 to at most `max_definition`. |
| `InvalidCount` | There are more rows or nulls than values, or more than `i32::MAX` values. |
| `InvalidLevels` | A stream is damaged, the rows or nulls in it differ from the header's, or a pair goes on with a list that has no entry before it. |
| `InvalidValues` | The bytes don't hold exactly one valid value for each pair at `max_definition`. |

A page has to start with a new row, as version 2 pages do. The caller builds the rows
and handles nulls of groups on the path. Structs without lists around them work too, with
an empty `lists`.

## Repetition and definition levels

Run `./run examples/parquet_lists.rt` to [rebuild five list rows](../examples/parquet_lists.rt)
from nine level pairs and six PLAIN values. The example distinguishes a
null list, an empty list and a null element.

Call `pages::decode_levels(input, max_level, count, limit)` separately for
`body.repetition` and `body.definition`. Pass the maximum level from the
schema as a `u32`. For both calls use the page's nonnegative
`DataPageHeaderV2.num_values` as `count`, including nulls. A list can
contribute several levels to a single row. The caller checks that the
two streams describe valid rows and match the stored values, or uses
[the calls above](#columns-inside-lists).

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
