# Archiving a gateway log batch

[Latest comparison · Level-six DEFLATE encoding](workload-emission.md)

[Previous comparison · Allocating the DEFLATE token buffer](workload-token-buffer.md)

[Previous comparison · Keeping the DEFLATE token loop separate](workload-tokens.md)

[Previous comparison · Checking the last usable four-byte DEFLATE key](workload-cutoff.md)

[Previous comparison · Finding the first different byte in a DEFLATE match](workload-prefix.md)

[Previous comparison · A smaller DEFLATE predecessor table](workload-window.md)

[Previous comparison · Reusing the DEFLATE search key](workload-matches.md)

[Previous comparison · Searching for DEFLATE matches](workload-search.md)

[Previous comparison · Writing DEFLATE tokens](workload-writer.md)

[Previous comparison · Following DEFLATE matches across the 32 KiB window](workload-links.md)

[Previous comparison · Computing the zlib checksum with byte weights](workload-adler.md)

[Previous comparison · Finding DEFLATE length and distance codes](workload-symbols.md)

[Previous comparison · Following DEFLATE match distances](workload-tuning.md)

[Previous comparison · Smaller DEFLATE match chains](workload-followup.md)

[First optimization and replay instructions](workload-optimization.md).
The measurements below describe the [earlier implementation](https://github.com/alexvresearch/rattle-compression/tree/e67e0c35fce97f147b10e3d52e14551bff6769a4).

A gateway buffers 16,384 requests as 2,489,994 bytes of newline-delimited JSON.
The seeded generator in [workload.py](workload.py) models twelve hosts serving
five routes with a mix of traffic, HTTP errors and timeouts. Repeated field names
and route names compress well. Timestamps, request IDs, users, response sizes and
latencies vary between requests.

One timed job compresses the entire batch into a single zlib stream, then
decompresses that stream into memory. Both implementations use DEFLATE level 6,
a 32 KiB window and no preset dictionary. Python's standard library calls
native zlib, a reference implementation for this format. The input size is known
for recovery. Rattle requires the exact size and Python uses it as the initial
output buffer size.

Each process warms up once with the full job. Timings in nanoseconds include
both codec calls and allocation of the two results. Generation, file I/O,
validation and reporting are outside the timer. Both recovered buffers must
match the input byte for byte. Python zlib also checks the Rattle archive for
one complete, independently readable stream with no trailing bytes.

Compare elapsed time alongside archive size in bytes. Level 6 can select
different matches and block boundaries across encoders, so compressed bytes
may differ. This synthetic batch measures in-memory archival and recovery.
It does not measure streaming, disk throughput or retention of production logs.

## Local measurements

| Implementation | Median (ms) | Min–max (ms) |
| --- | ---: | ---: |
| Rattle | 58.465 | 57.905–58.714 |
| zlib 1.3.1 | 23.302 | 22.765–24.559 |

Both restored all 2,489,994 bytes. The Rattle archive used 400,552 bytes and zlib used 430,167 bytes.

[All seven pairs and source hashes](workload.json) · [Rattle program](workload.rt) · [Reference and checks](workload.py) · [Timing driver](measure.py)

## Where the time goes

Two [separate controls](workload-controls.json) repeat the same seven-pair
protocol on the same bytes. For encoding, time only the call to encode at
level 6 and check both compressed streams by decoding them with zlib.
For decoding, prepare one level-6 Python zlib stream before either timer,
give both decoders those identical 430,167 bytes and compare the restored
bytes with the original input. Each operation includes allocating its result.

| Operation | Rattle median (range), ms | zlib median (range), ms |
| --- | ---: | ---: |
| Encode | 51.525 (51.163–52.327) | 18.547 (18.246–18.832) |
| Decode the same archive | 3.410 (3.330–3.518) | 2.954 (2.875–3.211) |

Compression accounts for most of the difference on this input. These
independent measurements use different processes and the decoding control
shares one archive, so adding the medians cannot reproduce the round trip.

Measured on 27 December 2026 using [library revision a4af568](https://github.com/alexvresearch/rattle-compression/tree/a4af5685ea13a43b16688e1be16945c555053399).
An Apple M4 Pro ran Linux x86-64 containers under translation in an eight-vCPU
ARM Linux VM. These timings describe this workload and environment. Native
hardware, other inputs and different compiler settings can change the result.

The driver checks a preliminary pair and rejects missing, extra and malformed
output. It then runs seven pairs in fresh processes with one warm-up per side,
alternating which side goes first. Every pair must pass the output checks.
The library proof build ran separately. The timed program uses `-O3` and
`--unproved`. The timing harness and comparison are runtime checks.

## Reproduce the comparison

Use a Linux x86-64 environment with Python 3.12 and the repository’s usual build prerequisites. From the repository root run

```sh
set -e
mkdir -p .work/bench
./run build-workload > .work/bench/workload
chmod +x .work/bench/workload
python3.12 -B benches/measure.py .work/bench/workload
```

Append `--smoke` to the last command for a single correctness check.
