# Pages under a limit

[Guide](README.md) · [API reference](../API.md) · [Parquet pages](parquet.md)

## Bounded pages

Run `./run examples/pipeline.rt` to [split a CSV buffer into pages](../examples/pipeline.rt),
encode each with a different codec, then recover the original 131,400
bytes under an independent read budget. The example uses four full 32 KiB
pages and a 328-byte tail.

```rust
use compression::pages::{Decoder, Encoder, Format};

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
calling the codec. Snappy requires a length below 4 GiB.

`Decoder::new(max_page, max_total)` counts output bytes. Choose both limits
independently of the incoming metadata. Use `decode_page(&page)` or pass the
three parts to `decode(format, bytes, size)`. Both paths validate the
declared length and require exactly that many decoded bytes.

Run `./run examples/pages.rt` to [decode two pages and retry a bad length](../examples/pages.rt).

```rust
use compression::{snappy, zstd};
use compression::pages::{Decoder, Error, Format};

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

## Segmented input

On main, run `./run examples/segmented.rt` to [retry a short Snappy page
and start a second one from the same packet](../examples/segmented.rt).

1. Call `decoder.buffer(compressed_size, size, max_input)` once per page.
   Use the encoded and decoded sizes from the descriptor. Choose a trusted
   cap on encoded bytes independently of the decoded page and total limits.
   An oversized encoded page gives `BufferError::InputLimit(index)`. The
   decoder then checks its output limits and page count, reporting failures
   as `BufferError::Decode(error)`. These checks precede any copying.
2. Pass each incoming slice to `page.push(segment)`. The buffer grows as
   bytes arrive. Empty slices are fine. Save the returned suffix for the
   next page. A full buffer returns the entire segment.
3. Use `decoder.read_buffer(&page, format)` to decode. On
   `ReadError::Truncated(index)`, keep the buffer and supply the missing
   bytes. You can also wait until `page.missing() == 0` before trying.
   A failed read leaves the decoder position, balance and buffered bytes
   unchanged. A complete corrupt page needs replacement or corrected
   metadata. Its buffer cannot absorb extra bytes.
4. A successful read advances the decoder by one page and charges the
   decoded size. Buffer creation reserves no output, so the read checks
   the current balance again. Discard the buffer after use. Reading it
   successfully a second time charges a second page.

For [Parquet V2](parquet.md), include both level streams in the two sizes
and call `decoder.read_buffer_v2(&page, format, repetition_size, definition_size)`.
Use the same effective codec and level lengths as for `Reader::read_v2`.
Keep the buffer alive while the payload borrows levels or raw values.

## Reading a column chunk

Run `./run examples/chunk.rt` to [count warm hours](../examples/chunk.rt)
in a column of byte-sized temperatures. The example reads a Snappy block
and a raw LZ4 block from one contiguous buffer, one page at a time.

```rust
use compression::pages::{Descriptor, Format, Reader};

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
headers and supply the payloads. Use [`read_v2`](parquet.md)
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
