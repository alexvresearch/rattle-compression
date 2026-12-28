# Allocating the DEFLATE token buffer

[Latest comparison · Level-six DEFLATE encoding](workload-emission.md)

The [DEFLATE encoder](../compression_codecs/src/deflate.rt) reserves
space for up to 32,768 tokens when it starts a block. Each token
consumes at least one input byte, so the remaining input length can
lower this bound. The vector can hold every token in the block
without growing. The search, match choices and output format are unchanged.

A block of short matches and literals benefits from avoiding reallocations.
On highly compressible data the encoder may reserve more space up front
than it uses. Each token holds two 16-bit values, so a full reservation
covers 128 KiB of token data. This limit is independent of the history
window and applies to the current block.

In a separate run we counted tokens just after each call to
`tokens`. The first ten blocks each filled 32,768 slots and the last
used 27,315. Across the batch the encoder used 354,995 of the 360,448
slots it requested. We left the counter out of the timed builds.

## Gateway round trip

Each row reports the median and range of seven rounds of the
[same workload](workload.md). Time changes are relative to the
[previous revision](https://github.com/alexvresearch/rattle-compression/tree/f718ebbad808659a33fe66ccf2e69398fca510a7).

| Run | Before (ms) | After (ms) | Python zlib (ms) | Time change |
| --- | ---: | ---: | ---: | ---: |
| First | 22.172 (21.978–22.480) | 22.333 (21.826–22.698) | 22.478 (22.025–22.861) | +0.73% |
| Repeat | 22.635 (21.406–23.757) | 21.913 (21.410–23.025) | 22.711 (21.466–23.492) | -3.19% |
| Confirmation | 21.655 (21.514–21.957) | 21.898 (21.490–22.034) | 21.978 (21.781–22.580) | +1.12% |

The new build took less time in 7 of 21 paired rounds.

[Samples, checks and binary hashes](workload-token-buffer.json) · [Driver](revisions.py)

We encoded and decoded 16,384 gateway events at level six. Both Rattle
versions produced the same 400,552 bytes. Python zlib produced
430,167 bytes. Rattle had the lower median in all three of these runs.
All three recovered the 2,489,994 input bytes exactly.

The small differences warrant a [longer comparison](workload-token-buffer-balanced.json).
We ran all six program orders seven times each by changing the driver
from 7 rounds to 42. The medians were 21.849 ms before,
21.738 ms after and 22.228 ms for Python zlib.
The new build beat its predecessor in 26 of 42 pairs.
The round-trip results varied across runs. The improvement was more
consistent when measuring encoding alone.

## Encoding alone

| Encoder | Median (ms) | Range (ms) |
| --- | ---: | ---: |
| Previous revision | 18.573 | 17.959–18.940 |
| Current revision | 18.432 | 17.802–19.054 |
| Python zlib | 18.815 | 18.508–19.225 |

The new encoder took less time than its predecessor in 9 of 15
pairs and less time than Python zlib in 11 of 15.

In a second run of 60 rounds, the medians were 18.476 ms before,
18.382 ms after and 18.827 ms for Python zlib.
The new version finished ahead of the previous one in 39 of 60 pairs
and ahead of Python zlib in 55 of 60. These are small differences
on this particular batch.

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

A separate build with timers inside each block measured matching and
tokenization at 14.881 ms before and
14.925 ms after. Instrumentation can change
the generated code. Use the [round-trip measurements](#gateway-round-trip) for end-to-end comparisons.
[Encoding and stage samples](workload-token-buffer-controls.json)

## Output checks

The [zlib tests](../tests/zlib.rt) include blocks with 32,767,
32,768 and 32,769 literal bytes. Distinct four-byte sequences ensure
each input byte consumes a token. Dictionary cases also check how the
encoder chooses between a match and a longer one at the next byte.
They cover both sides of the cutoffs for levels four through seven.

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
