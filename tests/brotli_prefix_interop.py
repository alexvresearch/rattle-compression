"""Build RFC 7932 literal-only blocks, check them with brotli, and test the
three prefix trees separately in Rattle. No general block decoder is needed.
"""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
ORDER = [1, 2, 3, 4, 0, 5, 17, 6, 16, 7, 8, 9, 10, 11, 12, 13, 14, 15]
FIXED = ["00", "1110", "110", "01", "10", "1111"]


def field(x, n):
    return f"{x:0{n}b}"[::-1]


def canonical(lengths):
    codes = {}
    base = 0
    for length in range(1, 16):
        base *= 2
        for symbol in sorted(k for k, v in lengths.items() if v == length):
            codes[symbol] = f"{base:0{length}b}"
            base += 1
    assert base == 32768
    return codes


def simple(symbols, select=0):
    n = len(symbols)
    tree = "10" + field(n-1, 2) + "".join(field(s, 8) for s in symbols)
    if n == 4:
        tree += str(select)
    widths = {2: [1, 1], 3: [1, 2, 2], 4: [1, 2, 3, 3] if select else [2]*4}
    return tree, {symbols[0]: ""} if n == 1 else canonical(dict(zip(symbols, widths[n])))


def repeat(n, width):
    # Invert the chained repeat count from the least significant digit.
    digits = []
    while True:
        digits.append(field((n-3) % (1 << width), width))
        if n <= 2 + (1 << width):
            return digits[::-1]
        n = 2 + ((n-3) >> width)


def complex_tree(skip, meta, body):
    last = max(ORDER.index(k) for k in meta) + 1 if len(meta) > 1 else 18
    head = field(skip, 2) + "".join(FIXED[meta.get(k, 0)] for k in ORDER[skip:last])
    codes = canonical(meta) if len(meta) > 1 else {next(iter(meta)): ""}
    return head + "".join(codes[k] + more for k, more in body)


def cases():
    for symbols, select in [([81], 0), ([90, 65], 0), ([67, 66, 65], 0),
                            ([97, 100, 99, 98], 0), ([68, 67, 66, 65], 1)]:
        yield simple(symbols, select)
    for skip, depth in [(0, 2), (2, 3), (3, 4)]:
        n = 1 << depth
        tokens = [(depth, "")] + [(16, x) for x in repeat(n-1, 2)]
        yield complex_tree(skip, {depth: 1, 16: 1}, tokens), canonical(dict.fromkeys(range(n), depth))
    tokens = [(17, x) for x in repeat(65, 3)] + [(1, ""), (1, "")]
    yield complex_tree(0, {1: 1, 17: 1}, tokens), canonical({65: 1, 66: 1})
    tokens = [(16, x) for x in repeat(256, 2)]
    yield complex_tree(3, {16: 1}, tokens), canonical(dict.fromkeys(range(256), 8))

    # A zero run does not erase the last nonzero width. Switching repeat
    # symbols starts a new count, then the second 16 extends it to seven.
    tokens = [(3, ""), (17, "000"), (16, "00"), (16, "00")]
    yield complex_tree(2, {3: 1, 16: 2, 17: 2}, tokens), canonical(dict.fromkeys([0, *range(4, 11)], 3))
    # All six fixed codes, followed by a tree at the maximum depth.
    widths = [1, 2, 3, 4, 5, 5]
    yield complex_tree(0, dict(zip([1, 2, 3, 4, 5, 16], widths)),
                       [(w, "") for w in widths]), canonical(dict(enumerate(widths)))
    widths = [*range(1, 16), 15]
    yield complex_tree(0, dict.fromkeys(range(16), 4),
                       [(w, "") for w in widths]), canonical(dict(enumerate(widths)))


def fixtures():
    for tree, codes in cases():
        chosen = sorted(codes)
        data = bytes([chosen[-1], chosen[0], chosen[len(chosen)//2], chosen[-1]])
        header = field(27, 8) + field(len(data)-1, 16) + "0"*13
        command = field(1, 4) + field(len(data)*8, 10)
        distance = field(1, 4) + field(0, 6)
        bits = header + tree + command + distance + "".join(codes[x] for x in data)
        wire = int(bits[::-1], 2).to_bytes((len(bits)+7)//8, "little")
        result = subprocess.check_output(["brotli", "-d", "-c"], input=wire)
        if result != data:
            raise ValueError((result, data))
        yield wire, len(header+tree), len(bits), data


def main():
    lines = ["use compression::brotli::prefix::read;", "fn main() {"]
    examples = list(fixtures())
    if len(examples) != 13:
        raise ValueError("expected 13 prefix-code fixtures")
    for wire, cut, end, data in examples:
        lines.append(f"""
    {{
        let input = {list(wire)};
        let (lit, c) = read(&input, 37, {end}, 256).unwrap();
        assert_eq!(c, {cut});
        let (cmd, d) = read(&input, c, {end}, 704).unwrap();
        assert_eq!(d, {cut+14});
        let (dist, start) = read(&input, d, {end}, 64).unwrap();
        assert_eq!(start, {cut+24});
        assert_eq!(cmd.symbol(&input, start, {end}), Some((32, start)));
        assert_eq!(dist.symbol(&input, start, {end}), Some((0, start)));
        let mut pos = start;
        for expected in {list(data)} {{
            let (got, next) = lit.symbol(&input, pos, {end}).unwrap();
            assert_eq!(got, expected);
            pos = next;
        }}
        assert_eq!(pos, {end});
    }}""")
    lines.append("}")
    with tempfile.TemporaryDirectory() as tmp:
        app = Path(tmp)/"prefix.rt"
        app.write_text("\n".join(lines))
        subprocess.run([ROOT/"run", app], check=True)
    print("ok 13 reference streams matched Rattle prefix symbols and bit positions")


if __name__ == "__main__":
    main()
