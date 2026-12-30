# Dictionaries from samples

Each row packs 500 records one by one at Zstandard level 3. The dictionaries
come from 1,500 other records and have at most 8,192 bytes. All columns with a
dictionary include its own size. Lower is better.

| Records | Bytes | Alone | Our dictionary | Tool alone | Tool, our dictionary | Tool, its dictionary |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| JSON events | 81,765 | 72,278 | 28,604 | 72,946 | 32,619 | 29,942 |
| log lines | 39,492 | 42,101 | 28,625 | 43,370 | 30,926 | 28,995 |
| word lists | 159,548 | 107,617 | 62,676 | 107,546 | 74,302 | 61,820 |

The first two columns with sizes are this library's writer, and the rest are the `zstd` 1.6.0
tool. Every frame of the tool was read back with the same dictionary.

A dictionary from `zstd --train` also holds tables for the first block, and ours
doesn't. That is most of what the tool loses with ours. This library's writer
makes up for it on these records.

The records are made up, from a fixed seed. Try it on your own before you decide:

```sh
python3 benches/trained_dictionary.py
```
