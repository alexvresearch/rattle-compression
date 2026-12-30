# Contributing to Rattle Compression

## Run the checks

Use Docker with Linux x86-64 and AVX2. On Apple silicon it runs under
translation. The [runner](run) pins the Rattle image and streams the source
into it. To use your own build of the compiler instead, set
[`RATTLE_SOURCE`](docs/install.md#use-a-compiler-that-you-built).

| Command | What it checks |
| --- | --- |
| `./run test` | Every format in both directions, at every level, with damaged input and limits |
| `./run test-optimized` | The same with `-O3` |
| `./run interop` | Files from and for Python's `gzip` and `zlib` and the `lz4` and `zstd` tools, which must be installed |
| `python3 tests/brotli_dictionary_interop.py` | Optional comparison of all 121 static dictionary transforms with the `brotli` CLI |
| `python3 tests/brotli_distance_interop.py` | Optional history-copy decoding of streams from the `brotli` 1.2.1 CLI |
| `python3 tests/brotli_runs_interop.py` | Optional reference decoding at the copy-length boundaries with the `brotli` 1.2.1 CLI |
| `python3 tests/brotli_compressed_interop.py` | Compare one-block packets from the Brotli 1.2.1 CLI at qualities 0, 1, 2 and 4, plus mapped and cached-distance cases |
| `python3 tests/brotli_prefix_interop.py` | Compare literal, command and distance symbols from 13 streams against the `brotli` CLI and their expected bit positions |
| `python3 tests/brotli_interop.py` | Optional comparison of stored streams with the `brotli` 1.2.1 CLI on PATH and the usual runner |
| `./run prove` | The proofs of the whole library |
| `./run consumer` | A [small project](tests/consumer) that depends on the library, with proofs of its own |
| `./run check` | Tests, examples, proofs and the small project |
| `./run benches/speed.rt` | [Sizes and times](benches/README.md) |

Tests, examples and benchmarks are built without proofs, and the compiler
prints a note about it. Check the exit status of `./run prove` for the library.

The proofs are about the source, and the compiler's optimizer isn't covered. The first
release of Rattle gives wrong code with `-O3` for some loops that cut a number with
`x as u8` and also shift or divide it. Write `(x % 256) as u8` there, and run
`./run test-optimized` after a change to code that writes bytes.

`./run prove` takes a minute or two and needs about 10 GB of free disk space in Docker while
it runs. If it ends with `No space left on device`, that is the reason.

## Where things are

| Crate | What it holds |
| --- | --- |
| [src](src/lib.rt) | `compression`, which passes on the rest |
| [compression_brotli](compression_brotli/src/lib.rt) | Stored streams, a writer that accepts input in pieces, simple compressed blocks and byte runs |
| [compression_codecs](compression_codecs/src/lib.rt) | GZIP, zlib, DEFLATE, Snappy, checksums, and Parquet's run-length encoding |
| [compression_lz4](compression_lz4/src/lib.rt), [compression_zstd](compression_zstd/src/lib.rt) | One format each. Their readers in pieces take `Progress` from compression_codecs |
| [compression_checked](compression_checked/src/lib.rt) | The readers again, with budgets and errors that say what is wrong |
| [compression_dictionary](compression_dictionary/src/lib.rt) | Dictionaries from samples |
| [compression_pages](compression_pages/src/lib.rt) | Pages, limits and Parquet |

## Change or add something

1. Write what it does in the crate's `specs` first. For a reader, write down the format's own rules, not the code's steps.
2. Every function has a contract, without exceptions.
3. Add a [test](tests), and one in [interop.py](tests/interop.py) against another implementation. A proof can't tell that a rule was copied wrongly from the format's document.
4. Update the [API reference](API.md) and the [changelog](CHANGELOG.md).

The code is plain Rattle. No file uses the Rust dialect.

## Proof coverage

Every function has a proved contract, public or not. The proofs also rule out
bad indices, integer overflow, endless loops and panics.

| Part | What is proved |
| --- | --- |
| Readers of [DEFLATE](compression_codecs/specs/Deflate.antt), [GZIP](compression_codecs/specs/Gzip.antt), [zlib](compression_codecs/specs/Zlib.antt), [Snappy](compression_codecs/specs/Snappy.antt), [LZ4](compression_lz4/specs/Lib.antt) and [Zstandard](compression_zstd/specs) | The result is what the format's rules give, and `None` exactly if they give nothing, the size is wrong or a limit is passed |
| Reading [DEFLATE](compression_codecs/specs/Flow.antt), [zlib and GZIP](compression_codecs/specs/Sealed.antt), [Zstandard](compression_zstd/specs/Pieces.antt) and [LZ4](compression_lz4/specs/Lib.antt) in pieces, and writing [DEFLATE](compression_codecs/specs/Pour.antt), [zlib and GZIP](compression_codecs/specs/Wrap.antt) and [Zstandard](compression_zstd/specs/Pour.antt) in pieces | Any way of cutting the input and the output gives what the whole stream gives. The reader asks for input only if it has none to go on with |
| [Errors that say what is wrong](compression_checked/specs/Lib.antt) | A result is the one of the plain reader, and there is an error exactly if that gives nothing or a budget is passed. Each error has its meaning, such as that no more bytes could repair damaged input |
| Writers | Decoding the result by those same rules gives the input back, for every input and level. A Snappy block needs less than 4 GiB |
| [Brotli compressed blocks](compression_brotli/specs/Compressed.antt) | Exact command and context selection, insertions, history copies and terminal bits with a checked output count |
| [Brotli dictionary references](compression_brotli/specs/Dictionary.antt) | One command uses the supplied dictionary bytes, transform and exact output length. Authenticity of those bytes is outside the contract. |
| [Brotli byte runs](compression_brotli/specs/Runs.antt) | Accepted counts produce up to 13 bytes and decode under the [simple block rules](compression_brotli/specs/Simple.antt) to exactly the requested repetitions |
| [Stored Brotli streams](compression_brotli/specs/Lib.antt) | [finish-pushes](compression_brotli/proofs/Lib.antt) composes any finite sequence of pushes from a fresh writer, including no pushes and empty chunks. Append the single finish byte in order. The stored reader recovers the concatenated input whenever the total output budget covers it, including exact fits. |
| [Zstandard dictionaries](compression_zstd/specs/Dictionary.antt) | Opening one gives the content and tables that its bytes describe. Reading a frame with it, whole or in pieces, gives what the format gives from there. A written frame reads back to the input |
| [Matches and tables](compression_zstd/specs/Writing.antt) | A match names bytes that really are the same. Tables fit their format. Writing only adds bytes |
| [Dictionaries from samples](compression_dictionary/specs/Lib.antt) | The result is made of parts of the samples and fits the budget. Each error has its exact reason, such as that no two samples share eight bytes |
| [Checksums](compression_codecs/specs) | The value, by its definition bit by bit or byte by byte |
| [Pages and Parquet](compression_pages/specs) | Each result, each error and its order, and that an error changes nothing |

The Zstandard writer checks its own result with the proved reader, and stores the
bytes as they are if that ever fails. No test has made it fail. Its search for matches
is proved by itself too: played back, the steps spell the input.
Above level 9 a planner suggests the matches. The search looks at the bytes of each one
again before it takes it, so a bad plan can only cost space.

### What is not proved

- How small a result gets. The writers may choose any match, table or block, as long as the
  bytes come back. The [tests](tests) and [benchmarks](benches/README.md) measure the sizes.
- That a higher level is smaller, or how much a dictionary saves.
- That `Incomplete` input can be completed. The proof says that it doesn't read, and the
  [test](tests/checked.rt) that every cut of a good stream is called `Incomplete`.
- That the rules in `specs` are the ones in the format documents. People have to read them,
  and [interop.py](tests/interop.py) compares them with other implementations.
- Speed and memory. The proofs rely on the toolchain and its standard library.
