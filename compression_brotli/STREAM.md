# Decoding a Brotli file

Use `compression::brotli::stream::decode_within(input, limit)` for a
complete `.br` byte slice without static dictionary references. For
ordinary files that can contain references, use
`stream::decode_with_dictionary(input, limit, words)`. Supply exactly
122,784 bytes from [RFC 7932 Appendix A](https://www.rfc-editor.org/rfc/rfc7932.html#appendix-A).
The caller is responsible for the contents. A wrong dictionary of the
correct length can silently change the output.

Both functions return `Option<Vec<u8>>`. The limit bounds the total
uncompressed bytes, including earlier blocks. Choose it from your
application’s memory budget. The decoder reads the file one meta-block
at a time, retaining the entire output for history. It takes all the
input at once. Its temporary tables also use memory, independently of
the output limit.

The reader supports standard windows 10 through 24, stored data,
metadata, and compressed blocks with context maps, all three block
switches, direct and postfix distances, and overlapping copies. It
preserves the history and recent distances across blocks. See
[RFC 7932 sections 9 and 10](https://www.rfc-editor.org/rfc/rfc7932.html#section-9).

A truncated packet, nonzero fill, trailing bytes, a length above the
limit, or an unsupported encoding returns `None`. One valid form outside
the supported subset is a [section 8](https://www.rfc-editor.org/rfc/rfc7932.html#section-8)
dictionary transform that omits the entire word and emits no bytes.
Requiring each completed command to emit a byte or more bounds the
number of commands by the declared output size even for zero-bit codes.

Run `./run tests/brotli_stream.rt` from the repository root. With the
Brotli 1.2.1 CLI on PATH, `python3 tests/brotli_stream_interop.py`
compares the file reader with the reference decoder on mixed block
types, all windows, all three switches, and CLI packets up to 1,048,577
output bytes. The [specification](specs/Stream.antt) gives the exact
bounded parser and [loop proofs](proofs/Stream.antt) track the remaining
parse at the literal, command and meta-block levels.
