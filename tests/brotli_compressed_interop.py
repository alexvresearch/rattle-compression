"""Compare the bounded single-data-block decoder against the Brotli CLI."""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def field(n, width):
    return f"{n:0{width}b}"[::-1]


def mapped():
    # LSB6 context 1 follows A, and distance context 1 selects code 16.
    # Both two-entry trees use raw context IDs, no RLE or MTF.
    def context(ids):
        return "1000" + "0" + "101001" + ids + "0"

    def lone(symbol, width):
        return "1000" + field(symbol, width)

    head = field(27, 8) + field(12, 16) + "0"*11
    maps = context("01" + "0"*62) + context("0100")
    literals = lone(65, 8) + lone(66, 8)
    commands = "1001" + field(34, 10) + field(137, 10) + field(8, 10)
    distances = lone(0, 6) + lone(16, 6)
    # 4 literals + 4 implicit, 1 literal + 3 at distance 1, terminal literal.
    bits = head + maps + literals + commands + distances + "0" + "11" + "0" + "10"
    return int(bits[::-1], 2).to_bytes((len(bits)+7)//8, "little"), b"ABABABABAAAAB"


def chained():
    head = field(27, 8) + field(6, 16) + "0"*13
    literal = "1000" + field(120, 8)
    commands = "1001" + field(136, 10) + field(1, 10) + field(8, 10)
    distance = "1000" + field(16, 6)
    # Distance 1 enters the cache, then command 1 reuses it implicitly.
    bits = head + literal + commands + distance + "00" + "10" + "11"
    return int(bits[::-1], 2).to_bytes((len(bits)+7)//8, "little"), b"x"*7


def fixtures():
    yield mapped()
    yield chained()
    for quality in (0, 1, 2, 4):
        for data in (b"x"*256, b"abcd"*64, (b"abcde"*20 + b"123456"*10)*3,
                     bytes((i*73)%256 for i in range(128))*5):
            wire = subprocess.check_output(
                ["brotli", "-q", str(quality), "-w", "22", "-c"], input=data)
            yield wire, data


def main():
    lines = ["use compression::brotli::compressed::decode;", "fn main() {"]
    for n, (wire, data) in enumerate(fixtures(), 1):
        actual = subprocess.check_output(["brotli", "-d", "-c"], input=wire)
        if actual != data:
            raise ValueError((wire, data, actual))
        lines.append(f"""
    {{
        let wire = {list(wire)};
        assert_eq!(decode(&wire, {len(data)}).unwrap().as_slice(), &{list(data)}[..]);
        assert!(decode(&wire, {len(data)-1}).is_none());
        assert!(decode(&wire[..{len(wire)-1}], {len(data)}).is_none());
    }}""")
    # Static dictionary reference after four literals.
    wire = bytes([27, 11, 0, 0, 164, 194, 196, 194, 148, 8, 24])
    if subprocess.check_output(["brotli", "-d", "-c"], input=wire) != b"aabbcampaign":
        raise ValueError("reference dictionary stream")
    lines.append(f"    assert!(decode(&{list(wire)}, 12).is_none());")
    lines.append("}")
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp)/"compressed.rt"
        source.write_text("\n".join(lines))
        subprocess.run([ROOT/"run", source], check=True)
    print(f"ok {n} compressed streams matched reference Brotli")


if __name__ == "__main__":
    main()
