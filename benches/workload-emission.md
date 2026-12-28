# Level-six DEFLATE encoding

The [DEFLATE encoder](../compression_codecs/src/deflate.rt) now
packs a match's length code, length extras, distance code and
distance extras together. It writes the result in one call. Literals
still use a single symbol. The match finder also stops inserting
positions once fewer than four bytes remain for a history key.

The [bitstream proof](../compression_codecs/proofs/Sending.antt)
covers the order and size of the packed fields. Each code uses at
most 15 bits and each extra field at most 13. The resulting bound of
56 bits leaves room for up to seven pending bits in a 64-bit word.

## Gateway round trip

Each row reports the median and range of seven rounds of the
[same workload](workload.md). Time changes are relative to the
[previous revision](https://github.com/alexvresearch/rattle-compression/tree/8bb90ba198afcfb4aacda12bbf5de272c814bdff).

| Run | Before (ms) | After (ms) | Python zlib (ms) | Time change |
| --- | ---: | ---: | ---: | ---: |
| First | 22.653 (22.599–22.945) | 22.169 (22.082–22.271) | 23.559 (22.938–24.263) | -2.14% |
| Repeat | 22.579 (22.538–23.917) | 22.105 (22.031–22.536) | 22.993 (22.836–23.614) | -2.10% |
| Confirmation | 22.624 (22.548–23.259) | 22.199 (21.920–22.557) | 23.022 (22.748–23.536) | -1.88% |

The new build took less time in 21 of 21 paired rounds.

[Samples, checks and binary hashes](workload-emission.json) · [Driver](revisions.py)

We encoded and decoded 16,384 gateway events at level six. Both Rattle
versions produced the same 400,552 bytes. Python zlib produced
430,167 bytes. Rattle had the lower median in 3 of 3 runs.
All three recovered the 2,489,994 input bytes exactly.

We checked the same binaries in a [longer comparison](workload-emission-balanced.json).
We ran all six program orders seven times each by changing the driver
from 7 rounds to 42. The medians were 22.755 ms before,
22.202 ms after and 23.153 ms for Python zlib.
The new build beat its predecessor in 38 of 42 pairs.
On this input the round trip took 2.4% less time than the previous
revision and 4.1% less time than Python zlib.

## Encoding alone

| Encoder | Median (ms) | Range (ms) |
| --- | ---: | ---: |
| Previous revision | 19.047 | 18.940–19.691 |
| Current revision | 18.535 | 18.431–20.215 |
| Python zlib | 19.660 | 19.538–21.428 |

The new encoder took less time than its predecessor in 14 of 15
pairs and less time than Python zlib in 14 of 15.

In a second run of 60 rounds, the medians were 19.064 ms before,
18.535 ms after and 19.618 ms for Python zlib.
The new version finished ahead of the previous one in 59 of 60 pairs
and ahead of Python zlib in 60 of 60. The result depends on the
input and the compression level.

We warmed up each encoder on the entire batch and rotated the order.
Timers covered `zlib::encode_at` or `zlib.compress(data, 6)`. Decoding
and file checks followed the timed call. To reproduce this measurement,
replace the timed section in [the workload](workload.rt) with the
following code.

```rust
let start = Instant::now();
let packed = zlib::encode_at(&data, 6);
let elapsed = start.elapsed().as_nanos();
let restored = zlib::decode(&packed, data.len()).unwrap();
```

Keep the initial round trip as the warmup. On the Python side, compress
once to warm up, time only `zlib.compress(data, 6)` and check the
decoded bytes after the timer stops.

We also timed the work inside each block across seven rounds. Matching
and tokenization took 15.549 ms before and
15.400 ms after. Choosing the block format
and writing the data took 3.231 and 2.836 ms.
The extra timers can change the generated code, so use the
[round-trip measurements](#gateway-round-trip) to judge the full workload.
[Encoding and stage samples](workload-emission-controls.json)

## Output checks

The [zlib tests](../tests/zlib.rt) include blocks with 32,767,
32,768 and 32,769 literal bytes. Distinct four-byte sequences ensure
each input byte consumes a token. Dictionary cases also check how the
encoder chooses between a match and a longer one at the next byte.
They cover both sides of the cutoffs for levels four through seven.

A fixed-code test starts with four nine-bit literals. With the block
header, that leaves seven bits pending. A 257-byte match at distance
32,768 adds another 31 bits. The test checks the exact ten bytes of
the stream and decodes them with the same dictionary.

We also checked 136 archives, 90 dictionary streams and 80 cases at
window and wraparound boundaries against the previous revision.
All 306 were byte-identical. Python zlib decoded the latter 170 too.

## Reproduction

Build `./run build-workload` in each checkout using the
[workload instructions](workload.md). From this checkout run
`python3 benches/revisions.py /path/to/before /path/to/after` with
the two executables and the same Python dependencies.

On 28 December 2026 we used translated x86-64 Linux containers on an
Apple M4 Pro with eight virtual CPUs. The driver discards a warmup
round, rotates program order and starts each round in a fresh process.
It checks that the two builds print identical results and compares
them against the reference. We ran the proofs separately from the
`-O3 --unproved` timing builds. Results apply to this workload and host.
