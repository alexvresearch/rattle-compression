# Keeping the DEFLATE token loop separate

[Latest comparison · Allocating the DEFLATE token buffer](workload-token-buffer.md)

In the [DEFLATE encoder](../compression_codecs/src/deflate.rt),
`tokens` turns the input into literals and backreferences. The compiler
now keeps this loop in its own function instead of including it in the
larger block encoder. The match search, history window, compression
levels and code selection all stay the same. The effect of this hint
depends on the compiler and CPU.

## Gateway round trip

Each row reports the median and range of seven rounds of the
[same workload](workload.md). Time changes are relative to the
[previous revision](https://github.com/alexvresearch/rattle-compression/tree/5811e66129c012411c4493e4c417c58173db0225).

| Run | Before (ms) | After (ms) | Python zlib (ms) | Time change |
| --- | ---: | ---: | ---: | ---: |
| First | 21.618 (21.522–22.385) | 21.624 (21.260–21.838) | 21.843 (21.762–22.305) | +0.03% |
| Repeat | 21.584 (21.078–21.749) | 21.585 (21.118–22.001) | 21.797 (21.433–22.533) | +0.01% |
| Confirmation | 21.905 (21.777–22.810) | 21.825 (21.385–22.352) | 21.989 (21.930–22.810) | -0.36% |

The new build took less time in 10 of 21 paired rounds.

[Samples, checks and binary hashes](workload-tokens.json) · [Driver](revisions.py)

We encoded and decoded 16,384 gateway events at level six. Both Rattle
versions produced the same 400,552 bytes. Python zlib produced
430,167 bytes. Rattle had the lower median in all three runs.
All three recovered the 2,489,994 input bytes exactly.

The small differences warrant a [longer comparison](workload-tokens-balanced.json).
We ran all six program orders seven times each by changing the driver
from 7 rounds to 42. The medians were 21.851 ms before,
21.728 ms after and 21.982 ms for Python zlib.
The new build beat its predecessor in 34 of 42 pairs.

## Encoding alone

| Encoder | Median (ms) | Range (ms) |
| --- | ---: | ---: |
| Previous revision | 18.300 | 17.901–19.908 |
| Current revision | 18.216 | 17.953–18.686 |
| Python zlib | 18.521 | 18.329–19.677 |

The new encoder took less time than its predecessor in 9 of 15
pairs and less time than Python zlib in 14 of 15.

In a second run of 60 rounds, the medians were 18.310 ms before,
18.203 ms after and 18.638 ms for Python zlib.
The new version finished ahead of the previous one in 40 of 60 pairs
and ahead of Python zlib in 51 of 60. These are small differences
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
tokenization at 14.935 ms before and
14.831 ms after. Instrumentation can change
the generated code. Use the [round-trip measurements](#gateway-round-trip) for end-to-end comparisons.
[Encoding and stage samples](workload-tokens-controls.json)

## Output checks

The [zlib tests](../tests/zlib.rt) exercise short matches, external
dictionaries and repeated turns through the history window.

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
