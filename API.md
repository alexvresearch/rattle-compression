# API reference

Import from `compression`. The [guide](docs/README.md) helps to choose a format.

Whole-buffer readers return `Option<Vec<u8>>`. `None` means that the input is damaged, incomplete,
too large for the limit, or uses something that isn't supported. The [`checked`](#errors-that-say-what-is-wrong)
readers say which. Writers return `Vec<u8>`
except where noted below.

## Formats

| Module | Write | Read |
| --- | --- | --- |
| `brotli` | `encode(input)`, `Writer`, [`text::encode_within`](compression_brotli/TEXT.md) | [`stream::decode_within`, `stream::decode_with_dictionary`](compression_brotli/STREAM.md), `decode_within` for stored streams |
| `gzip` | `encode(input)`, `encode_at(input, level)` | `decode(input, size)`, `decode_within(input, limit)` |
| `zlib`, `raw` | The same, and `encode_with(dictionary, input, level)` | The same, and `decode_with(dictionary, input, limit)` |
| `zstd` | `encode(input)`, `encode_at(input, level)` | `decode(input, size)`, `decode_within(input, limit)` |
| `lz4` | `encode_frame(input)`, `encode_frame_at(input, level)` | `decode_frame(input, size)`, `decode_frame_within(input, limit)` |
| `lz4` | `encode_block(input)`, `encode_block_at(input, level)` | `decode_block(input, size)` |
| `snappy_frames` | `encode(input)` | `decode(input, size)`, `decode_within(input, limit)` |
| `snappy` | `encode(input)` | `decode(input, size)` |

`decode` wants the exact size of the result. `decode_within` takes any size up to `limit`.
`raw` is DEFLATE without a header or checksum.

| Format | Levels | Without a level |
| --- | --- | --- |
| `gzip`, `zlib`, `raw` | 0, which only stores, to 9 | 6 |
| `zstd` | 1 to 9 | 3 |
| `lz4` | 1 to 9 | 1 |

- A Snappy block holds less than 4 GiB. `snappy::encode` returns no bytes for more. `snappy_frames` has no such limit.
- Readers of `gzip` and `zstd` accept several members or frames in a row and join them.
- `lz4::decode_frame` and `lz4::decode_frame_within` read exactly one frame.
  Both return `None` for concatenated frames or any other trailing bytes.
- The plain Zstandard and LZ4 frame readers don't accept frames that name a dictionary. Use a
  [`zstd::Dictionary`](#zstandard-dictionaries) or [`lz4::decode_frame_with`](#lz4-frames-with-a-dictionary).
- `zstd` caps explicit window descriptors at 512 MiB. For single-segment frames the window is the content size, bounded by the output limit in the aggregate readers.
- DEFLATE copies reach the last 32 KiB of a preset dictionary. Supply the whole dictionary to zlib so its Adler-32 identifier can be checked.

## Choosing a Brotli reader or writer

For a complete `.br` file, choose a maximum output size in bytes.
`brotli::stream::decode_within(input, limit)` reads stored and compressed
blocks across windows 10 through 24. If the encoder can reference the
static dictionary, call `brotli::stream::decode_with_dictionary(input, limit, words)`
with the exact RFC dictionary. A different dictionary of the same length
can silently change the result. See the [file reader](compression_brotli/STREAM.md)
for supported transforms and memory use.

For CSS or another small text asset, use
`brotli::text::encode_within(input, wire_limit)`. This limit counts
**encoded** bytes. It compresses ASCII assets of 130 through 65,536
bytes and stores shorter or non-ASCII inputs. Before it returns, it decodes
the stream and compares every byte, and stores the asset if a compressed
block fails that check. So every stream it returns is proved to decode to the
input. Larger inputs, or limits that are too small, return `None`. See the
[text writer](compression_brotli/TEXT.md).

## Stored Brotli streams

Use `compression::brotli` to send an asset in Brotli format when the
recipient expects a `.br` stream and the sender can store the bytes
unchanged. This adds framing overhead. For an asset of n bytes,
`encode(input)` returns n + 3 × ceil(n / 65536) + 1 bytes.

For a stream produced in pieces, start with `Writer::new()`. Append each
`writer.push(input)` result to the wire in call order. Each nonempty push
starts a new meta-block, splitting at 65,536 bytes. Empty pushes emit
nothing. Append `writer.finish()` once, including for an empty asset.
It consumes the writer and returns a single byte, 0x3b for an empty
stream and 0x03 otherwise. The writer retains no payload between calls.
The [stylesheet example](examples/brotli.rt) shows the whole sequence.

`decode_within(input, limit)` takes one complete stream and returns
`Some(bytes)` only if the output fits. It checks the budget before each
literal is appended. The supported [RFC 7932 §§9.1–9.2](https://www.rfc-editor.org/rfc/rfc7932.html#section-9.1)
subset uses WBITS 22, four length nibbles, nonfinal uncompressed
meta-blocks, zero fill bits and a final empty meta-block. Other windows,
wider lengths, metadata and compressed blocks return `None`, as do
truncation, nonzero padding, trailing bytes and an exceeded limit. Even
at quality zero, a general Brotli encoder can emit unsupported streams.
There is no checksum to detect a changed literal.

### Reading a Brotli prefix code

Use `compression::brotli::prefix::read(input, start, end, alphabet)`
when a container parser has located a simple or complex prefix code.
`start` and `end` are absolute bit positions in the byte slice. The end
is exclusive. The alphabet size can range from 2 to 704.

The [literal example](tests/brotli_prefix.rt) reads a 256-symbol tree
at bit 37. Its header ends at bit 65. After the command and distance
trees, `lit.symbol(&stream, 89, 95)` returns `Some((67, 90))`, the byte
for C and the position of the next symbol.

Both calls return `None` on invalid bounds or insufficient bits.
The reader rejects duplicate leaves, invalid repeats and incomplete or
overfull trees. A single-symbol tree consumes zero bits per symbol.
Use the declared number of output symbols to bound the loop.
The caller still handles block framing, tree selection and output limits.

### Selecting a Brotli context

After reading the number of trees for a block category, call
`brotli::context_map::read(input, start, end, blocks, contexts, trees)`.
Use 64 contexts per literal block type and 4 per distance block type.
It accepts 1 through 256 block types and trees and returns the tree
numbers in block order with the next bit position. With a single tree
the map is all zero and consumes no bits.

For literals, `context_map::literal(mode, newest, older)` uses the last
two output bytes, including any bytes copied from a prior match.
Substitute zero for missing history. Modes 0 to 3 select LSB6, MSB6,
UTF8 and Signed. For explicit distances, `context_map::distance(length)`
takes the copy length before dictionary transformation. Index the map
at `block_type * contexts + context`. The [context tests](tests/brotli_context_map.rt)
show a complete small packet. The caller parses the header and chooses
the active block type.

### Reading multiple Brotli commands

Call `brotli::compressed::decode(input, expected)` when the enclosing
record supplies the exact output size. It returns `Some(Vec<u8>)` only
after checking the declared size, the decoded size and the end of the
stream. A malformed or unsupported packet returns `None`.

This [RFC 7932](https://www.rfc-editor.org/rfc/rfc7932.html#section-9.2)
subset accepts up to 1 MiB of input and one compressed data block of
1 to 65,536 bytes. Use WBITS 22, four length nibbles, one block type
per category and zero NPOSTFIX and NDIRECT. The data block can be final
or followed immediately by an empty last block, as in Brotli 1.2.1
quality 0 and 1 streams. Only zero padding to the byte boundary may follow.

The reader handles simple and complex prefix trees, all four literal
context modes, multiple literal and distance trees, and overlapping
copies from output history. It rejects static dictionary references.
The [packet tests](tests/brotli_compressed.rt) include a three-command
stream that selects two literal trees and two distance trees.

For packets that also use static dictionary words, call
`brotli::compressed::decode_with_dictionary(input, expected, words)`.
Supply the 122,784 raw [Appendix A](https://www.rfc-editor.org/rfc/rfc7932.html#appendix-A)
bytes. The reader checks their length and **trusts their contents**.
It applies the same input, output and block limits as `compressed::decode`.
It accepts multiple dictionary commands mixed with inserts and history
copies. The transformed bytes count towards the declared size and
become available for subsequent copies. Dictionary references leave
the four recent history distances unchanged.

A transform may leave out the whole word and emit no bytes. Such a
command still reads bits, so the bytes to write plus the bits to read
limit the command count.
The [dictionary packet tests](tests/brotli_lexicon.rt) cover CSS, text
and a history copy immediately after a transformed word.

### Reading a small compressed block

If an enclosing record supplies the exact byte count, use
`brotli::simple::decode(input, expected)` for a single final compressed
block with window 22 and simple prefix codes. It returns
`Option<Vec<u8>>`. It accepts a final insertion of one to five bytes
from a one- or two-symbol alphabet, or one seed byte followed by a
distance-one copy for a total of 3 to 65,536 bytes. See the
[reference streams](tests/brotli_simple.rt) for supported codes.
For a literal-only insertion the command symbol must equal
`8 × expected` and the unused distance tree must contain only symbol
zero. Other valid encodings of the same bytes can return `None`.

A two-symbol tree can also insert two or four seed bytes and copy
from that history for a total of 6 to 65,536 bytes. For example, a
four-byte insertion of `aabb` and an implicit distance of four can
produce `aabbaabbaabb`. This requires one command and one distance
symbol, with no direct or postfix distances. See the
[overlapping copy tests](tests/brotli_distance.rt).

For a decoder that already has the inserted literals in `out`, initialize
`recent` with `brotli::distance::initial()` once per stream.
`distance::resolve(recent, code, extra)` converts a symbol to a byte
distance or zero for an invalid code or extra value.
`distance::copy(&mut out, recent, code, extra, count, window, limit)`
returns the next four distances, most recent first, after appending
`count` bytes (2 to 16,777,216). Pass zero for both code and extra for implicit reuse.
The window is measured in bytes (4,194,288 for WBITS 22) and the limit
includes the prefix. A failed copy returns `None` and leaves the bytes
unchanged. This history helper rejects static dictionary references.

The decoder checks the length before constructing the result. A missing
byte, unsupported encoding, mismatched size or extra data yields `None`.
The exact length is required even when more space is available. Use
`decode_within` for streams from the stored writer above. Neither entry
point accepts arbitrary compressed assets from a web server.

### Reading a static dictionary reference

Use `brotli::dictionary::decode(input, expected, words)` for a single
final compressed WBITS 22 block with one dictionary command. Supply
the exact expected output length in bytes and the 122,784 raw bytes
from [RFC 7932 Appendix A](https://www.rfc-editor.org/rfc/rfc7932.html#appendix-A).
The library checks the dictionary length and **trusts its contents**.
An incorrect dictionary of the right length can produce incorrect output.
The library neither ships nor fetches those bytes.

This reader accepts a singleton literal tree with zero or one inserted
byte, or a binary tree with two or four inserted bytes. The command and
distance trees must each contain one symbol, with one block type and one
tree per category. The supported (NPOSTFIX, NDIRECT) pairs are (0, 0)
and (3, 120). The nominal word length is 4 to 24 bytes. All 121
[Appendix B transforms](https://www.rfc-editor.org/rfc/rfc7932.html#appendix-B)
operate on the selected word. The transformed word must contribute at
least one byte. The total output including literals is at most 41 bytes.

Success returns `Some(Vec<u8>)`. Truncation, invalid references, wrong
lengths, nonzero padding, trailing data and unsupported forms return
`None`. Use `simple::decode` for history copies and literal-only blocks.
The [two-packet example](examples/brotli_dictionary.rt) populates just
the slots used in those packets for testing.

### Write a repeated byte

An opaque 256 × 256 alpha plane contains 65,536 identical bytes. Use
`brotli::runs::encode(255, 256 * 256)` to produce the 13-byte compressed
block directly. The call takes a byte and a count. It returns `None` for
zero or more than 65,536 copies. For an empty input use the stored writer.

Read the result with `brotli::simple::decode(&packet, count)`.
The [alpha plane example](examples/brotli_plane.rt) writes only the
compressed bytes to standard output. Try it with the reference decoder.

```sh
./run examples/brotli_plane.rt > opaque.a8.br
brotli -d -c opaque.a8.br | wc -c
```

Expect 65,536 bytes. For short runs, framing can cost more than storing
the input directly. This writer assumes a known fill value and length.
It does not scan a general buffer for runs.

## Errors that say what is wrong

`checked` has the whole-buffer readers again, with a `Result`. When there is output,
it is exactly what the plain reader gives.

| Call | The same as |
| --- | --- |
| `checked::gzip(input, &limits)` | `gzip::decode_within` |
| `checked::zstd(input, &limits)` | `zstd::decode_within` |
| `checked::lz4(input, &limits)` | `lz4::decode_frames_within` |
| `checked::zlib(input, limit)`, `checked::raw(input, limit)` | `zlib::decode_within`, `raw::decode_within` |
| `checked::snappy(input, size)` | `snappy::decode` |

| `Fault` | What it means |
| --- | --- |
| `Incomplete` | The input stops too early, with no fault found so far |
| `Damaged` | No bytes after this input could make it right |
| `Trailing(n)` | A complete stream, and then `n` bytes that don't belong to it |
| `Dictionary(id)` | It needs a dictionary. For zlib, `id` is the checksum of the dictionary |
| `Output`, `Window`, `Header`, `Frames` | It passes this budget |
| `Size(n)` | A Snappy block that says it holds `n` bytes, which isn't the size you gave |

It is proved that `Damaged` input stays unreadable whatever follows it, so a good file that
was cut off is never called `Damaged`. The other direction isn't: some damaged input is called
`Incomplete`, such as one with a changed length, or a wrong code table that isn't all there yet. In GZIP, LZ4 and Zstandard files another frame can follow, so
stray bytes at the end are `Incomplete` or `Damaged` and not `Trailing`.

### Budgets

`Limits::output(n)` takes what the plain reader takes. Lower the rest as you need.

```rust
let limits = Limits { window: 8 << 20, frames: 100, ..Limits::output(16 << 20) };
```

| Field | What it counts |
| --- | --- |
| `output` | The bytes of all frames together |
| `window` | How far back the copies of a Zstandard frame can ask to reach. The most is 512 MiB, and other formats have at most 64 KiB |
| `header` | Extra fields, names, comments and header checksums of all GZIP members together |
| `frames` | Members or frames, with those to skip. This stops a flood of empty ones |

Tables and scratch space need no budget, because their formats limit them. DEFLATE
codes have at most 320 symbols. The largest Zstandard tables have 2,048 entries,
and its decoded literals fit one block of 128 KiB. A size in a header is compared
with the budget before anything grows, so a header that promises 4 GiB costs nothing.

To find out what is wrong, the input is read a second time in pieces, which keep
no output. So only refused input takes longer.

[Answer an upload](examples/checked.rt)

## Reading in pieces

`raw::Reader`, `zlib::Reader` and `gzip::Reader` take the input in pieces of any
size and give as much output as you have room for. They keep the last 32 KiB of
output and little else, so a stream can be larger than memory. `zstd::Reader`
and `lz4::Reader` work the same way, [with a window of their own](#zstandard-in-pieces).

| Call | What it does |
| --- | --- |
| `Reader::new(limit)` | A reader for one stream or member of at most `limit` bytes |
| `Reader::with(dictionary, limit)` | The same with a dictionary, for `raw` and `zlib` |
| `zstd::Reader::new(limit, window_limit)` | A reader for one Zstandard frame |
| `lz4::Reader::new(limit)` | A reader for one LZ4 frame |
| `read(input, output, room)` | Take a piece, and add at most `room` bytes to `output` |
| `rest()` | The input after the end of the stream |

`read` returns a `Progress`:

| Progress | What to do next |
| --- | --- |
| `Input` | Give the next piece. If there is none, the stream was cut off |
| `Output` | All `room` was used. Call again, with an empty piece if you like |
| `Done` | The stream is complete and all of it is given out |
| `Failed` | The stream is damaged or passes the limit |

The reader takes all of each piece, so don't give it the same bytes twice.
`Done` means that the checksum is right too. Output that you got earlier is not
checked yet, so don't trust it before `Done`.

It is proved that however you cut the input, and whatever room you give, the
output and the rest are what `decode_stream` and `decode_member` give for the
whole. A name, comment or extra field in a GZIP header can have any size without
using memory. `gzip::Reader` reads one member. If `rest()` isn't empty, start
another reader with it.

[A small buffer](examples/raw_reader.rt) · [A file with two GZIP members](examples/gzip_pieces.rt) · [Zstandard frames](examples/zstd_pieces.rt) · [LZ4 frames](examples/lz4_pieces.rt)

### Zstandard in pieces

`zstd::Reader` reads one frame, with the same limits as
[`zstd::decode_frame`](#reading-one-zstandard-frame), and it is
proved to give the same content and rest. A frame says how far back its copies reach. The reader
fails if that is more than `window_limit`; 8 MiB is enough for what the `zstd`
tool writes up to level 19. It keeps about twice the frame's window, and at most one
block of input that isn't complete yet.

A frame to skip gives `Done` without output, and its payload is never stored.
Use `decode_frame` if you need the payload. If `rest()` isn't empty, start
another reader with it.

### LZ4 in pieces

`lz4::Reader` reads one frame of the LZ4 frame format. Together, the readers for
the frames of a file are proved to give what `lz4::decode_frames_within` gives
for the whole. Blocks can be linked or independent, and all checksums are
checked. It keeps the last 64 KiB, up to 256 KiB more, one block of output and one
block of input that isn't complete yet. Blocks have at most 4 MiB, and 64 KiB in
the frames of `FrameWriter`.

A frame to skip gives `Done` without output, and its payload is never stored. Frames that
name a dictionary fail. Read them whole with `lz4::decode_frame_with`.

## Writing in pieces

`raw::Writer`, `zlib::Writer`, `gzip::Writer` and `zstd::Writer` take the input in
pieces and add what is ready to your output. You can clear the output between calls. The first
three keep at most about 650 KiB of input and the last piece.

| Call | What it does |
| --- | --- |
| `Writer::new(level)` | A writer for one stream or member |
| `Writer::with(dictionary, level)` | The same with a dictionary, for `raw` and `zlib` |
| `Writer::named(level, mtime, name, comment, budget)` | A GZIP member with the header of `encode_member`, or `None` |
| `zstd::Writer::with_checksum(level)` | A Zstandard frame with a checksum of its content at the end |
| `write(input, output)` | Take more input. Blocks come out as they fill |
| `flush(output)` | Give out so much that a reader gets all input so far |
| `finish(output)` | Write the rest and the checksum. This uses up the writer |

It is proved that the output of all calls together reads back as the input of all
calls, and that a reader that has everything up to a flush has all input up to
it. The blocks are about as small as those for the whole at once. Each flush can
take up to five more bytes, and small blocks shrink less, so don't flush after
every line without a reason.

[A log that a reader follows](examples/log_writer.rt) · [Zstandard frames for a file of any size](examples/zstd_writer.rt)

### Zstandard frames in pieces

`zstd::Writer` writes one frame. Its header has no content size, so a reader needs
a limit of its own. `zstd::decode` and the `zstd` tool read it. Copies reach 512 KiB
back at levels 1 and 2, 2 MiB at levels 3 to 6, and 4 MiB above. With its search
tables a writer needs about 4 MiB at the lowest levels and 30 MiB at the highest.

It decodes each block before giving it out and compares it with the input. A block
that didn't come back would be stored as it is, like all blocks after it. It is proved
that the frame reads back as all of the input, whatever the pieces, and that a reader has
all input up to a flush. On 16 MB of rows the frames were as small as those of
`encode_at`, which takes the whole input at once, and took up to 8% longer.

## Reading one zlib stream

`zlib::decode_stream(input, limit)` and
`zlib::decode_stream_with(dictionary, input, limit)` return
`Option<(Vec<u8>, &[u8])>`. The first element holds at most `limit`
decoded bytes. The second borrows everything after the first stream's
Adler-32 trailer. A successful read consumes input even for empty output.
It leaves the suffix unchecked.

The plain call supplies an empty dictionary. The second call uses the
supplied dictionary only when the header requests it. The dictionary
does not count against the output budget. The decoder may copy it into
its work buffer, so choose a trusted dictionary size separately.

A missing or incomplete stream, dictionary ID mismatch, corrupt input
or exceeded limit returns `None`. Keep the entire stream for a retry.
These calls need a complete stream in memory. The existing `decode`,
`decode_within` and `decode_with` still reject any trailing bytes.
See [two batches sharing an output limit](examples/zlib_stream.rt).

## GZIP member metadata

`gzip::encode_member(input, level, mtime, name, comment, budget)` returns
`Option<Vec<u8>>` for one complete member. Levels 0 to 9 work as for
`encode_at`. The `mtime` argument is a `u32` Unix timestamp in seconds.
Use zero for an unknown timestamp.

Supply the file name and comment as byte slices. Empty slices omit those
fields. Use a base name without directories and Latin-1 bytes as specified
by [RFC 1952](https://www.rfc-editor.org/rfc/rfc1952#section-2.3.1).
The writer copies the bytes without path handling or character conversion.

The `usize` budget covers both optional text fields, including one terminating
zero for each nonempty field. It excludes the fixed ten-byte header, which
already includes the timestamp. The call returns `None` if either slice
contains a zero or the combined cost exceeds the budget.

Concatenate complete members to store several batches. Each carries its
own CRC32 and uncompressed length. The existing `decode` and `decode_within`
readers join their contents and leave out the metadata. The existing writers
still omit both text fields and use timestamp zero.

`gzip::describe(input)` reads those fields back. It returns
`Option<(Details<'_>, &[u8])>` without unpacking or copying anything.

| Field of `Details` | Meaning |
| --- | --- |
| `name`, `comment`, `extra` | `Option<&[u8]>`. An empty field is `Some`, a missing one `None`. |
| `mtime` | Seconds since 1970, or zero if unknown |
| `text` | The writer believed that the data is text |
| `effort` | 2 for the writer's slowest method, 4 for its fastest |
| `system` | The file system, such as 3 for Unix or 255 for unknown |

The second part of the result starts at the DEFLATE data. The call accepts
exactly the headers that `decode_member` accepts, with their header checksum,
and says nothing about the data. Anyone can write any name into a file, so
don't use it as a path unchecked. To list an archive, call `describe` and
then `decode_member` on the same input, as in
[two named CSV batches](examples/gzip_metadata.rt).

## Reading one GZIP member

`gzip::decode_member(input, limit)` returns `Option<(Vec<u8>, &[u8])>`.
On success you get at most `limit` uncompressed bytes and the borrowed
input immediately after the first trailer. Each call starts with fresh
DEFLATE history and checks that member's CRC32 and size. Even an empty
member consumes input. The suffix can contain another member or unrelated
bytes. The call leaves it unchecked.

A missing, incomplete, damaged or oversized first member returns `None`.
Retain the complete input for a retry. There is no partial output or
separate indication of truncation. The limit covers decoded data only.
The reader skips optional header fields, which `describe` returns.

For an archive, keep passing the suffix until it is empty. Subtract each
batch length from the remaining output budget as in
[two named CSV batches](examples/gzip_metadata.rt). A later member can fail
after you have processed earlier batches. Use `decode_within` if you need
the whole archive checked before using any output.

## Raw LZ4 blocks with history

`lz4::decode_block_with(dictionary, input, limit)` returns
`Option<Vec<u8>>` for one complete raw block. A match can start in the
dictionary, continue in the block and overlap the bytes it produces.
Only the last 65,535 dictionary bytes are reachable through a nonzero
two-byte offset. The decoder copies at most that much history. The output
limit applies to new bytes only, and the returned vector excludes history.

Use an empty dictionary for a standalone block of unknown decoded size.
Use `decode_block(input, expected)` for a standalone block with an exact
size. For a dictionary block with a known size, pass it as the limit and
check the returned length before accepting the result.

Malformed input, an offset beyond available history or output larger than
the limit gives `None`. Raw blocks carry no dictionary identifier or
checksum. Supplying the wrong history can silently produce incorrect
bytes. Check the dictionary and integrity information in the enclosing
format. This call does not parse an LZ4 frame.

See [a record that reuses the previous city name](examples/lz4_dictionary.rt).

## LZ4 frames with a dictionary

`lz4::decode_frame_with(dictionary, id, input, limit)` returns
`Option<Vec<u8>>` for one complete frame, such as a file from
`lz4 -D words.txt`. The limit caps the decoded bytes. A frame that
declares a larger size is refused before any block is read.

- A frame that names its dictionary needs the same number as `Some(id)`.
  With `None` or another number the call returns `None`.
- A frame that names none is read with the dictionary as given. The `lz4`
  tool writes these. Only a content checksum can tell that the dictionary
  was wrong, so keep checksums on, which is the tool's default.
- Linked blocks see the dictionary and all earlier output. Independent
  blocks each see the dictionary alone. Either way only the last 65,535
  dictionary bytes are used.
- Header, block and content checksums are checked when present. Bytes
  after the frame, including a second frame, are refused.

The call holds a copy of the used dictionary bytes together with the
output, so its working memory is up to 65,535 bytes more than the limit.

## Writing LZ4 with a dictionary

| Call | What it makes |
| --- | --- |
| `lz4::encode_frame_with(dictionary, id, input, level)` | A frame, which names the dictionary if `id` is `Some` |
| `lz4::encode_block_with(dictionary, input, level)` | A raw block, with nothing in it that says it needs a dictionary |

Short messages that look alike gain the most, because each can copy from the dictionary
from its first byte on. Put the most common parts last: only the last 65,535 bytes count.

```rust
let packed = lz4::encode_frame_with(typical, None, message, 9);
let back = lz4::decode_frame_with(typical, None, &packed, 4096).unwrap();
```

- It is proved that the reader gives the input back with the same dictionary and `id`, for
  any dictionary, input and level. For frames the proof covers less than 2^64 bytes in all.
- `lz4 -d -D typical.txt` opens the frames. They declare the content's size and carry a
  checksum of it, so a wrong dictionary that changes the content is noticed.
- Every block starts from the dictionary alone, so they can be read in any order.
- The writer goes over the whole used part of the dictionary for each block. A message of 300
  bytes takes about 9 µs without one, 16 µs with 4 KiB and 110 µs with 64 KiB at level 1.
- Frames can't be written in pieces with a dictionary yet.

## Zstandard dictionaries

A `zstd::Dictionary` holds content that a writer and a reader both have before a
frame. Small records with much in common get far smaller with one.

| Call | Result |
| --- | --- |
| `Dictionary::new(bytes)` | A dictionary from `zstd --train`. Bytes without its magic number are content alone. `None` if the tables or offsets in it are wrong |
| `Dictionary::raw(content)` | Any bytes as content alone |
| `id()`, `content()` | The number that frames name it by, zero for none, and its content |
| `encode_at(input, level)` | One frame, which names the dictionary if it has a number |
| `encode_at_with_checksum(input, level)` | The same with a checksum of the content |
| `decode(input, limit)` | The content of one frame, or `None`. Nothing can follow the frame |
| `reader(limit, window)` | A `Reader` for one frame in pieces |
| `dictionary_id(input)` | The number that a frame names, zero for none. `None` if the input is no frame or ends inside the first bytes of one |

With several dictionaries, call `zstd::dictionary_id` on the start of the frame first.
Ten bytes are always enough. Then read it with the one it names. A frame that names
another one is refused.

A frame can also name none. The wrong dictionary then gives wrong bytes, and only a
checksum shows it, so use one with raw content.

A copy can reach as far back as the frame's window and the length of the dictionary
together. The format ends a dictionary's use once the content is longer than the window.
The reader doesn't check that, like the `zstd` tool. Tables have to lie in the first
128 KiB of a dictionary.

The writer uses the dictionary's own tables for the first block where they are shorter.
It decodes each frame and compares it before it returns it, and stores the input if they
differ. It is proved that `decode` with the same dictionary gives the input back, for any
dictionary and level. The writer goes over the whole dictionary for each frame, about 30 µs
for 16 KiB. Frames can't be written in pieces with a dictionary yet.

See [short records with a typical one as the dictionary](examples/zstd_dictionary.rt).

## Dictionaries from samples

`dictionary::train(samples, sizes, &budget)` returns a dictionary for messages like
the samples. The samples lie one after another in `samples`, and `sizes` says how long
each one is.

```rust
let budget = Budget { samples: 64 << 20, dictionary: 8192 };
let made = dictionary::train(&samples, &sizes, &budget)?;
let shared = zstd::Dictionary::new(&made).unwrap();
```

| `Unfit` | Why there is no dictionary |
| --- | --- |
| `Sizes` | The sizes don't add up to the samples |
| `Samples` | There are more bytes of samples than `budget.samples` |
| `Few` | There are fewer than two samples |
| `Small` | `budget.dictionary` is less than eight bytes |
| `Unlike` | No two samples have eight bytes in a row in common |

The first one in this order that holds is the one you get.

The result is plain content, so `zlib`, `raw`, `lz4::decode_block_with` and other tools take it as
well. It is made of parts of the samples, of 8 to 64 bytes each, and those that are worth
most come last, where they are the cheapest to copy. It has no Zstandard tables and
no identifier. That it comes from the samples, fits the budget and is missing only for these
reasons is proved. How much it saves isn't, so [measure it](benches/trained_dictionary.md) on
records that weren't samples.

Besides the samples and the result, training holds 832 KiB of tables.

[Messages from weather stations](examples/trained_dictionary.rt)

## Incremental LZ4 writing

`lz4::FrameWriter::new(&mut out, limit)` starts one frame with a seven-byte
header. The limit caps the length of the caller's output vector, including
any bytes already there. If the header won't fit, the call returns `None`
and leaves the vector unchanged. Use at least 7 bytes for an empty buffer.

- `writer.write(input, &mut out)` returns `Some(n)`. Advance by `n` input
  bytes. For a nonempty input, `Some(0)` means send the buffered output,
  clear it and retry with the same input. Empty input changes nothing.
- To flush, send the contents of `out` in order and clear it. Each write
  emits a complete block and the writer retains no pending input.
- `writer.finish(&mut out)` appends a four-byte end mark. If it returns
  `false`, drain and retry. After success it returns `true` without appending
  again, and further writes return `None`. Send any remaining buffered bytes.

Each write reserves four bytes for a block length and consumes at most
65,536 bytes, limited by the free space left. Level-one compression uses
independent blocks and stores the original bytes when compression would
not save space. The header has a descriptor checksum. Unlike `encode_frame`,
this writer omits the content size and content checksum. The buffer limit
does not cover temporary compression storage.

`lz4::SummedFrameWriter` has the same calls and adds the XXH32 checksum of
the whole content after the end mark, as `encode_frame` does. Readers then
notice damage that still decodes. Its `write` takes `&mut self`, and `finish`
needs eight bytes of space. It holds at most 15 bytes of input between calls,
and they are already in the output.

See [two batches through a reusable 4 KiB buffer](examples/lz4_writer.rt).

## LZ4 frame sequences

`lz4::decode_frames_within(input, limit)` returns `Some(bytes)` for one or
more complete data frames. It joins their decoded bytes in order. Each
frame starts with a fresh match history. The limit applies to their
combined decoded size.

Skippable frames may appear before, between or after data frames. The reader
skips exactly the declared payload, including any frame magic inside it.
Empty input and a sequence of only skippable frames return `None`. An empty
data frame is valid. A bad checksum, incomplete final frame, unsupported
header, arbitrary trailing bytes or excess output rejects the entire input.

See [two log batches separated by metadata](examples/lz4_frames.rt).
Use `decode_frame_within` to require exactly one frame.

## Reading one Zstandard frame

`zstd::decode_frame(input, limit, window_limit)` returns `Option<zstd::Frame>`.
Both limits are in bytes. Each successful read consumes exactly one complete
frame and leaves `rest` pointing to the following input.

- A data frame returns its decoded `data` and `skipped == None`, even for
  empty content. Decoding starts with fresh history, checks any declared
  content size and verifies the optional checksum before returning data.
- A skippable frame returns empty `data` and `skipped == Some((id, payload))`.
  The ID is 0 through 15. The payload borrows the input and consumes no
  output budget. The whole payload must be present.

A data frame must fit `limit`. Its window must fit both `window_limit`
and 512 MiB, including the content size used for a single-segment window.
A small output can still require a larger advertised window. These limits
do not cap input length or all memory used.

Missing, incomplete, unsupported, damaged and over-budget frames return
`None`. Keep the input if you plan to retry. This API needs a complete
frame in memory; [`zstd::Reader`](#zstandard-in-pieces) doesn't. For a stream of frames, pass the suffix on and subtract
each output length as in [the batch reader](examples/zstd_reader.rt).
Earlier batches can succeed even when a later checksum fails. The aggregate
readers still check the entire sequence and require at least one data frame.

## Zstandard above level 9

`zstd::encode_with(input, &profile)` takes more time and memory for a smaller frame.

```rust
let frame = zstd::encode_with(&data, &Profile::at(12).unwrap()).unwrap();
```

`Profile::at(level)` has a profile for each level from 10 to 15, and `None` for others. You can
also set the limits yourself:

| Field | Range | What it limits |
| --- | --- | --- |
| `window` | 10 to 23 | Copies reach back less than two to this power |
| `tries` | 1 to 4,096 | Places to look at for each byte |
| `passes` | 1 to 64 | Plans for each block. The smallest is written |
| `matches` | 0 to 16,777,216 | Matches to keep for each block, eight bytes each |
| `checksum` | | A checksum of the content at the end |

Any other value gives `Unsupported`, before anything is allocated. For all supported
profiles there is a frame, and reading it is proved to give the input back. How small it is isn't
proved. [Sizes, times and memory for each level](benches/profiles.md)

Any reader with a window of 8 MiB can read these frames. They can't use a dictionary or be
written in pieces yet.

[A release that is packed once](examples/zstd_profile.rt)

## Zstandard content checksums

Use `zstd::encode_with_checksum(input)` for level 3 or
`zstd::encode_at_with_checksum(input, level)` for levels 1 to 9. Each frame
ends with the low 32 bits of XXH64 of its uncompressed bytes, in little-endian
order. Both readers check the value when present and return `None` for a
missing or incorrect trailer on a flagged frame. The original `encode` and
`encode_at` still omit the checksum. See the [working example](examples/zstd_checksum.rt).

## Incremental framed Snappy writes

`snappy_frames::Writer::new(&mut out)` appends the ten-byte stream
identifier to a `Vec<u8>`. Send it even if there is no input. The writer
keeps no pending data. You can drain or reuse the output buffer after
sending its contents.

Call `writer.write(input, &mut out)` until the input is exhausted. Each
successful call returns `Some(n)` where `n` is the smaller of `input.len()`
and 65,536. For nonempty input the call appends one chunk with its masked
CRC32C, using at most `n + 8` bytes. Continue at `&input[n..]`. Empty input
returns `Some(0)` and appends nothing. Each call starts a fresh chunk, so
group small records together when compression matters.

`writer.finish()` closes the stream. There is no trailer. Repeated calls
have no effect. Further writes return `None` and leave the output unchanged.
See [a writer and reader sharing one reusable buffer](examples/snappy_writer.rt).

## Incremental framed Snappy reads

Use `snappy_frames::Reader::new(total_limit)` to track the stream identifier
and a cumulative decoded byte limit. Feed `reader.read(input, capacity)` the unread
bytes starting at the next chunk. It returns `Result<(Vec<u8>, &[u8]), ReadError>`.
On success process the decoded bytes and keep the borrowed suffix. A successful
read always consumes one chunk, including when an identifier or skippable chunk
produces no bytes. A repeated identifier leaves the cumulative limit in force.

Every error leaves the reader unchanged. Keep the entire input on a retry.
Checks occur in the order shown.

| `snappy_frames::ReadError` | Meaning and next step |
| --- | --- |
| `NeedInput` | The four-byte header or its declared body is incomplete. Append more bytes and retry. |
| `InvalidChunk` | The complete chunk failed the identifier, kind, payload, format size or checksum check. Reject it. |
| `TotalLimit(size)` | The checked chunk would exceed `reader.remaining()`. Stop. |
| `NeedOutput(size)` | The checked chunk fits the stream budget. Retry with capacity of at least `size` bytes. |

Both size fields give the full decoded chunk length. The reader may decode up to
65,536 bytes to verify a checksum even when capacity is zero. Capacity limits the
output returned by a call. Bound the pending input separately, since a declared
body can use the full 24-bit length field.

At end of input, require an empty pending buffer and
`!reader.needs_identifier()`. To read another independent stream, create a new
reader. See [the example with split input](examples/snappy_reader.rt).

## Reading framed Snappy one chunk at a time

`snappy_frames::decode_chunk(input, first, limit)` returns
`Option<(Vec<u8>, &[u8])>`. Pass `true` for the first chunk of a stream
to require its identifier. Pass `false` for subsequent chunks. On success
the pair holds the decoded bytes and the unread suffix of the input.
Each call consumes one complete chunk. Identifiers and skippable chunks
produce an empty vector, so use the suffix to decide whether to continue.

Data chunks must pass their CRC32C check and produce at most the smaller
of `limit` and 65,536 bytes. For a total limit, subtract each result's
length from the remaining budget as in [the example](examples/snappy_chunks.rt).
Only the current chunk is checked. A later chunk can still fail.

`None` covers incomplete chunks, invalid data, unsupported mandatory kinds
and exceeded limits. The call keeps no state. If more input is expected,
retain the original bytes and retry with the missing suffix. The limit
applies to decoded bytes, so bound the input buffer separately.

## Checksums

| Whole input | Next chunk | Start with | Used by |
| --- | --- | --- | --- |
| `crc::crc32(bytes)` | `crc::crc32_update(previous, bytes)` | `0` | GZIP, Parquet |
| `crc::crc32c(bytes)` | `crc::crc32c_update(previous, bytes)` | `0` | Framed Snappy |
| `adler::adler32(bytes)` | `adler::adler32_update(previous, bytes)` | `1` | zlib |

Pass the previous `u32` result and the next `&[u8]` in order. Each result is
the checksum of all bytes so far. You can start with a whole-input call
and continue with updates. An empty chunk leaves a valid checksum unchanged.
Use CRC values as returned, without flipping bits. Adler-32 reduces each
16-bit half of a supplied seed modulo 65521, even for an empty chunk.

If two pieces were checked apart, for example on two threads, their
checksums combine without the bytes. `length` is the number of bytes in the
second piece. The work grows only with the number of bits in it.

```rust
let whole = crc::crc32_combine(crc::crc32(head), crc::crc32(tail), tail.len() as u64);
assert_eq!(whole, crc::crc32_update(crc::crc32(head), tail));
```

`crc::crc32c_combine` and `adler::adler32_combine` take the same arguments.
The answers are those of `crc32_combine` and `adler32_combine` in zlib.
The result is proved for the checksums of any two pieces and the right
length. Anything else gives some number and no error.

See [checksums across chunks](examples/checksums.rt).

## Pages

[Pages under a limit](docs/pages.md) explains these with examples.

| Call | Result |
| --- | --- |
| `pages::Format` | `Gzip`, `Snappy`, `Lz4Block`, `Lz4Frame` or `Zstd`. |
| `Encoder::new(max_page, max_total)`, `Decoder::new(max_page, max_total)` | Limits on uncompressed bytes. |
| `encoder.encode(format, input)` | A `Page` with `format`, `size` and `bytes`. |
| `encoder.check(format, size)` | Whether a page of this size would fit. |
| `decoder.decode(format, input, size)`, `decode_page(page)` | The bytes. |
| `Reader::new(input, max_page, max_total)` | Reads payloads that lie in one buffer. |
| `reader.read(descriptor)` | The bytes of the next page. |
| `reader.remainder()`, `finish()` | What is left, and an error if that isn't nothing. |
| `position()`, `remaining()` | How many pages so far, and how many bytes may still come. On all three. |

An error leaves everything as it was, so you can try again.

## Segmented pages

Use a `pages::Decoder` with a `pages::PageBuffer` for each payload that
arrives in pieces. See [retrying a short page](docs/pages.md#segmented-input).

| Call | Result |
| --- | --- |
| `decoder.buffer(compressed_size, size, max_input)` | An empty buffer after checking the encoded size and current output budgets, or a `BufferError`. |
| `page.push(segment)` | The borrowed suffix after copying at most the missing bytes. |
| `page.bytes()`, `page.missing()` | Encoded bytes received and number still needed. |
| `decoder.read_buffer(&page, format)` | Decoded bytes or a `ReadError`. |
| `decoder.read_buffer_v2(&page, format, repetition_size, definition_size)` | A `V2Payload` or a `ReadError`. Use `None` for raw values. |

## Parquet

[Parquet pages](docs/parquet.md) explains these with examples.

| Call | Result |
| --- | --- |
| `reader.read_v2(descriptor)` | A `V2Payload` with `repetition`, `definition` and `values()`. |
| `payload.plain_i32(column, limit)`, `plain_i64(column, limit)`, `plain_bytes(column, limit)` | One `Option` for each row of a flat column. |
| `payload.dictionary_indices(column, entries, limit)` | Flat V2 dictionary IDs as `Vec<Option<u32>>`, checked against the dictionary length. |
| `payload.nested_i32(column, limit)`, `nested_i64`, `nested_bytes`, `nested_indices(column, entries, limit)`, `nested_levels(column, limit)` | [A column inside lists](docs/parquet.md#columns-inside-lists): both levels, and one `Option` for each pair. |
| `header.check(codec)` on a `pages::V2Header` | [A checked page header](docs/parquet.md#check-a-page-header) with its descriptor and counts, or a `HeaderError`. |
| `pages::decode_levels(input, max_level, count, limit)` | One stream of levels. |
| `hybrid::decode(input, count, width)` | Numbers in the run-length and bit-packed encoding. |
| `hybrid::flags(input, count)` | The same for numbers of one bit, without going through them if they are a single run. |
