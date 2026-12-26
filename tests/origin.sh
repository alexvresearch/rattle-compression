#!/bin/sh
# Compare the extracted code with a local rattle-dataframe checkout.
set -eu
[ "$#" -eq 1 ] || { echo "usage: $0 /path/to/rattle-dataframe" >&2; exit 2; }
origin=$(cd "$1" && pwd -P)
cd "$(dirname "$0")/.."
revision=08c6ea221121c787e51f7d114f5fda7e593eccbb
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
git -C "$origin" archive "$revision" LICENSE lz4 zstd dataframe_codecs \
    tests/zstd.rt tests/zstd_sequences.rt tests/zstd_formats.rt > "$work/files.tar"
tar -xf "$work/files.tar" -C "$work"
cmp "$work/LICENSE" LICENSE
for crate in lz4 zstd dataframe_codecs; do
    [ ! -e "$crate/rat.toml" ] || { echo "Unexpected $crate/rat.toml" >&2; exit 1; }
    diff -r -x rat.toml "$work/$crate" "$crate"
    echo "ok $crate"
done
for test in tests/zstd.rt tests/zstd_sequences.rt; do
    sed 's/^use dataframe::zstd::decode;/use zstd::decode;/' "$work/$test" | diff - "$test"
    echo "ok $test"
done
sed -n '/^fn frames()/,/^}/p' "$work/tests/zstd_formats.rt" > "$work/frames.rt"
sed -n '/^fn frames()/,/^}/p' tests/zstd_frames.rt | diff - "$work/frames.rt"
echo "ok tests/zstd_frames.rt (frames)"
