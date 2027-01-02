<p align="center"><img src="assets/compression.svg" width="96" alt=""></p>
<h1 align="center">Compression for Rattle</h1>
<p align="center">GZIP, zlib, Snappy, LZ4 and Zstandard, in both directions.</p>
<p align="center">
  <a href="https://github.com/alexvresearch/rattle-compression/releases/latest"><img src="https://img.shields.io/github/v/release/alexvresearch/rattle-compression" alt="Latest release"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/alexvresearch/rattle-compression" alt="Apache License 2.0"></a>
</p>
<p align="center">
  <strong><a href="#quick-start">Quick start</a></strong> ·
  <a href="docs/README.md">Guide</a> ·
  <a href="API.md">API reference</a> ·
  <a href="#benchmarks">Benchmarks</a> ·
  <a href="#contributing">Get help</a>
</p>

**rattle-compression** makes bytes smaller and gets them back, in
[Rattle](https://github.com/anthropics/rattle).

- **Files that other tools open**, and the reverse: GZIP, zlib, plain DEFLATE, Snappy, LZ4 and Zstandard
- **Levels** from fast to small, and dictionaries for zlib, DEFLATE and Zstandard, also [made from your own samples](examples/trained_dictionary.rt)
- **Whole buffers or pieces** of any size, for reading and writing
- **[Errors that say why](examples/checked.rt)** a file was refused
- **Limits that you set**, so a small file can't fill your memory
- **Pages** that mix formats under one budget, and the page data of Parquet columns
- **Checksums**: CRC32, CRC32C and Adler-32

The [proofs](CONTRIBUTING.md#proof-coverage) cover round trips and decoding
against the supported format rules. Readers return `None` on malformed framing.
A changed payload can still be valid. For example, Brotli stored blocks have
no checksum, so a flipped bit in a literal can pass through undetected.

[Version 0.3.0](CHANGELOG.md) includes the features marked as available on main.

## Quick start

You need Docker with Linux x86-64 and AVX2. On Apple silicon it runs under
translation. You can also [use a compiler that you built](docs/install.md#use-a-compiler-that-you-built).

```sh
git clone --branch v0.3.0 https://github.com/alexvresearch/rattle-compression.git
cd rattle-compression
./run
```

The [example](examples/quickstart.rt) packs a sensor log in four formats.

```rust
use compression::{gzip, lz4, snappy_frames, zstd};

fn main() {
    let mut log = Vec::new();
    for i in 0..2000u32 {
        let line = format!("{:02}:{:02} sensor {} reads {}\n", i / 60 % 24, i % 60, i % 7, 180 + i * i % 53);
        log.extend_from_slice(line.as_bytes());
    }
    println!("log    {:>6} bytes", log.len());
    println!("snappy {:>6} bytes", snappy_frames::encode(&log).len());
    println!("lz4    {:>6} bytes", lz4::encode_frame(&log).len());
    println!("gzip   {:>6} bytes", gzip::encode(&log).len());
    println!("zstd   {:>6} bytes", zstd::encode(&log).len());

    // You decide how much a file may unpack to, whatever it says itself.
    let packed = zstd::encode_at(&log, 9);
    assert!(zstd::decode_within(&packed, 1000).is_none());
    assert_eq!(zstd::decode_within(&packed, 1_000_000).unwrap(), log);
    println!("{} bytes came back", log.len());
}
```

```text
log     50000 bytes
snappy  15297 bytes
lz4     18627 bytes
gzip     8854 bytes
zstd     7202 bytes
50000 bytes came back
```

[Add the library to a project](docs/install.md#import-the-bazel-library) · [What each version can do](docs/capabilities.md) · [Coming from another library](docs/migrate.md)

## Examples

| Program | What it shows |
| --- | --- |
| [brotli_dictionary.rt](examples/brotli_dictionary.rt) | Decode two static dictionary references |
| [brotli_plane.rt](examples/brotli_plane.rt) | Encode a constant alpha plane as 13 bytes |
| [brotli.rt](examples/brotli.rt) | Send a stylesheet as stored Brotli meta-blocks in two pieces |
| [checked.rt](examples/checked.rt) | Say why an upload was refused |
| [zstd_profile.rt](examples/zstd_profile.rt) | Take more time for a smaller Zstandard frame |
| [trained_dictionary.rt](examples/trained_dictionary.rt) | Pack small messages with a dictionary made from old ones |
| [pipeline.rt](examples/pipeline.rt) | Split a table into pages, each in another format, and read it back under a limit |
| [pages.rt](examples/pages.rt) | Try again after a page with a wrong size |
| [chunk.rt](examples/chunk.rt) | Count warm hours in two pages that lie in one buffer |
| [column.rt](examples/column.rt) | A column with missing values |
| [parquet_v2.rt](examples/parquet_v2.rt), [parquet_binary.rt](examples/parquet_binary.rt), [parquet_lists.rt](examples/parquet_lists.rt), [parquet_nested.rt](examples/parquet_nested.rt) | Numbers, attachments and lists from Parquet pages |

Run one with `./run examples/pipeline.rt`.

## Benchmarks

On [16,384 gateway events](benches/workload-emission.md), the level-six
zlib round trip took 22.10–22.20 ms in Rattle and 22.99–23.56 ms in Python zlib.
The archives were 400,552 and 430,167 bytes, respectively. Those ranges
span the medians of three seven-round runs in x86-64 Linux Docker.
Encoding alone took 18.53 ms in Rattle and
19.62 ms in Python zlib across 60 paired rounds (medians).

The earlier figures below use four million bytes of readings on one core.
Lower is better.

| Format | Size | Write | Read |
| --- | ---: | ---: | ---: |
| Snappy | 2,004,495 | 14 ms | 7.2 ms |
| LZ4, level 1 | 1,999,520 | 16 ms | 7.9 ms |
| LZ4, level 9 | 1,529,030 | 619 ms | 6.2 ms |
| Zstandard, level 1 | 1,231,335 | 78 ms | 22 ms |
| Zstandard, level 3 | 1,146,807 | 105 ms | 20 ms |
| Zstandard, level 9 | 1,120,708 | 1,158 ms | 19 ms |
| zlib, level 6 | 1,145,378 | 175 ms | 11 ms |
| zlib 1.3.1 in C, level 6 | 1,144,902 | 95 ms | 8.5 ms |

The files are about as small as those of the original tools, but writing DEFLATE takes
almost twice as long as in C. These are the best of several runs in Linux x86-64 Docker
under Rosetta on an Apple M4 Pro. The original `lz4` and `zstd` were only compared by
size. [All numbers and how to run them](benches/README.md)

## Documentation

[Guide](docs/README.md) · [API reference](API.md) · [Pages under a limit](docs/pages.md) · [Parquet pages](docs/parquet.md) · [Changelog](CHANGELOG.md) · [Roadmap](ROADMAP.md)

## Contributing

[Report a bug](https://github.com/alexvresearch/rattle-compression/issues) or read the
[contribution guide](CONTRIBUTING.md) for local tests and proof checks.

## License

Copyright 2026 [alexvresearch](https://github.com/alexvresearch). Licensed under the
[Apache License 2.0](LICENSE).
