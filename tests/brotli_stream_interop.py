"""Reference Brotli streams for the bounded file reader. Requires brotli 1.2.1."""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def field(n, width):
    return f"{n:0{width}b}"[::-1]


def aligned(bits):
    return bits + "0"*((-len(bits)) % 8)


def pack(bits):
    return int(bits[::-1], 2).to_bytes((len(bits)+7)//8, "little")


def mixed(wbits, size):
    if wbits == 16:
        bits = "0"
    elif wbits >= 18:
        bits = "1" + field(wbits-17, 3)
    else:
        bits = "1000" + field(0 if wbits == 17 else wbits-8, 3)
    bits = aligned(bits + "000" + field(3, 16) + "1")
    bits += "".join(field(b, 8) for b in b"abcd")
    # A non-final metadata block separates stored and compressed bytes.
    bits = aligned(bits + "011010" + field(1, 8)) + field(0xF00D, 16)
    # Two consecutive compressed blocks. Command 2 reuses distance 4
    # with four bytes of output and consumes no body bits.
    for last, n in ((False, 8), (True, size)):
        digits = max(4, ((n-1).bit_length()+3)//4)
        bits += ("10" if last else "0") + field(digits-4, 2) + field(n-1, 4*digits)
        if not last:
            bits += "0"
        bits += "0"*13 + "1000" + "0"*8 + "1000" + field(2, 10) + "1000" + "0"*6
    return pack(bits), b"abcd"*(3 + size//4)


def switched():
    def lone(symbol, width):
        return "1000" + field(symbol, width)

    def mapping(size):
        return "1000" + "0" + "101001" + "0"*size + "1"*size + "0"

    # Each category has two types. A singleton switch code increments
    # the type, and each block count is 1 with two zero extra bits.
    header = field(27, 8) + field(6, 16)
    category = "1000" + lone(1, 2) + lone(0, 5) + "00"
    maps = "0"*10 + mapping(64) + mapping(4)
    trees = (lone(65, 8) + lone(66, 8) + lone(136, 10) + lone(137, 10)
             + lone(8, 6) + lone(17, 6))
    return pack(header + category*3 + maps + trees + "0"*7), b"AAABAAB"


def fixtures():
    yield switched()
    for wbits in range(10, 25):
        yield mixed(wbits, 65540 if wbits == 22 else 16)
    # Real multi-block output and a six-nibble MLEN.
    for quality, window, n in ((11, 10, 200000), (1, 22, 200000), (4, 22, 1048577)):
        data = b"Z"*n
        wire = subprocess.check_output(
            ["brotli", "-q", str(quality), "-w", str(window), "-c"], input=data)
        yield wire, data
    for quality in (0, 1, 4, 11):
        for n in (256, 100000):
            data = b"Z"*n
            wire = subprocess.check_output(["brotli", "-q", str(quality), "-w", "22", "-c"], input=data)
            yield wire, data


def main():
    lines = ["use compression::brotli::stream::decode_within;", "fn main() {"]
    for i, (wire, data) in enumerate(fixtures(), 1):
        if subprocess.check_output(["brotli", "-d", "-c"], input=wire) != data:
            raise ValueError(wire)
        pattern = {65: 'b"AAABAAB"', 97: 'b"abcd"', 90: 'b"Z"'}[data[0]]
        lines.append(f"""
    {{
        let wire = {list(wire)};
        let actual = decode_within(&wire, {len(data)}).unwrap();
        assert_eq!(actual.len(), {len(data)});
        let expected = {pattern};
        for i in 0..actual.len() {{ assert_eq!(actual[i], expected[i % expected.len()]); }}
        assert!(decode_within(&wire, {len(data)-1}).is_none());
        assert!(decode_within(&wire[..{len(wire)-1}], {len(data)}).is_none());
    }}""")
    lines.append("}")
    with tempfile.TemporaryDirectory() as tmp:
        app = Path(tmp)/"stream.rt"
        app.write_text("\n".join(lines))
        subprocess.run([ROOT/"run", app], check=True)
    print(f"ok {i} complete Brotli streams")


if __name__ == "__main__":
    main()
