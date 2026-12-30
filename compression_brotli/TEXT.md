# Serving an ASCII asset

Call `compression::brotli::text::encode_within(&css, wire_limit)` with a complete
asset of at most 65,536 bytes. The [CSS test](../tests/brotli_text.rt) assembles
several fragments before this call. The limit counts bytes in the returned
stream, including the header and final padding. Larger inputs or insufficient
limits return `None`. This one-shot encoder checks the size before writing.
Use `brotli::Writer` for streaming stored blocks across larger inputs.

| Input | Output | Reader |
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

[Text.antt](specs/Text.antt) specifies the wire construction and size checks.
The writer contracts cover the command row against the reader's insertion
table, the bit count, the output limit and the compressed size reduction.
Round trips with the block decoder and independent Brotli CLI are runtime
checks. Run `./run tests/brotli_text.rt` and
`python3 tests/brotli_text_interop.py` with `brotli` on PATH.
