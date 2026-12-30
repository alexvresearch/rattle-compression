# Serving an ASCII asset

Call `compression::brotli::text::encode_within(&css, wire_limit)` with a complete
asset of at most 65,536 bytes. The [CSS test](../tests/brotli_text.rt) assembles
several fragments before this call. The limit counts bytes in the returned
stream, including the header and final padding. Larger inputs or insufficient
limits return `None`. This one-shot encoder checks the size before writing.
Use `brotli::Writer` for streaming stored blocks across larger inputs.

The writer tries these layouts first. For a single reader across all of
them, use `brotli::stream::decode_within(&wire, original_length)`.

| Input | First choice | Layout-specific reader |
| --- | --- | --- |
| Empty | One byte | `brotli::decode_within` |
| 130–65,536 bytes, all below 128 | One final compressed block | `brotli::compressed::decode` with the original length |
| Other accepted inputs | One stored block and an empty end marker, input length plus four bytes | `brotli::decode_within` |

The compressed block has a 12-byte header, 6–24 extra bits for one terminal
insertion, seven bits per literal and zero padding to the next byte. The
complete canonical tree covers ASCII including controls. The 130-byte cutoff
starts at insertion class 16. Even with 24 extra bits the resulting stream
is strictly smaller than the input across this range. For example, 65,536
ASCII bytes take 57,359 bytes. There is no match search or dictionary.

Before it returns a stream, the writer decodes it with an output cap equal
to the input length. It compares both lengths and every byte. If the
compressed candidate fails that check, the writer tries the stored form
within the same wire budget. If no candidate fits and passes, it returns
`None`. The wire limit excludes the temporary readback buffer and the
reader tables. Each attempted readback adds a decode and a comparison.

[Text.antt](specs/Text.antt) specifies the wire construction, bit count,
choice of candidate and size checks. For every successful return the
writer's `back` contract guarantees that the stream reader with an empty
dictionary and the original length as its cap recovers the exact input.
It makes no promise that the first choice will always pass.

Independent interoperability is checked at runtime.
Run `./run tests/brotli_text.rt` and
`python3 tests/brotli_text_interop.py` with `brotli` on PATH.
