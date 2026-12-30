"""Check the public writer at every insertion boundary against the Brotli CLI."""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
# RFC 7932 section 5, insert classes 16 through 23.
CLASSES = [(130, 6), (194, 7), (322, 8), (578, 9), (1090, 10),
           (2114, 12), (6210, 14), (22594, 24)]
SIZES = sorted({0, 1, 128, 65535, 65536} |
               {n + delta for n, _ in CLASSES for delta in range(-1, 8)})


def writer():
    return """use compression::brotli::text::encode_within;
use std::io::{self, Write};

fn main() {
    let mut sink = io::stdout();
    let mut data = Vec::new();
    for i in 0..65536usize { data.push(((i * 73 + 17) % 128) as u8); }
    for n in SIZES {
        let wire = encode_within(&data[..n], 65540).unwrap();
        assert_eq!(encode_within(&data[..n], wire.len() - 1), None);
        sink.write_all(&(wire.len() as u32).to_le_bytes()).unwrap();
        sink.write_all(&wire).unwrap();
    }
    data.push(255);
    let wire = encode_within(&data[1..], 65540).unwrap();
    sink.write_all(&(wire.len() as u32).to_le_bytes()).unwrap();
    sink.write_all(&wire).unwrap();
}
""".replace("SIZES", str(SIZES).replace("[0,", "[0usize,"))


def verify(output):
    data = bytes((i * 73 + 17) % 128 for i in range(65536))
    cases = [data[:n] for n in SIZES] + [data[1:] + b"\xff"]
    at = 0
    for original in cases:
        n = len(original)
        size = int.from_bytes(output[at:at+4], "little")
        at += 4
        packet = output[at:at+size]
        at += size
        if n >= 130 and original.isascii():
            width = max(bits for base, bits in CLASSES if base <= n)
            expected = 12 + (width + 7*n + 7) // 8
            if packet[:1] != b"\x1b" or size >= n:
                raise ValueError(f"missing compressed block for {n} bytes")
        else:
            expected = n + 4 if n else 1
        if size != expected or len(packet) != size:
            raise ValueError(f"incorrect size for {n} bytes")
        if subprocess.check_output(["brotli", "-d", "-c"], input=packet) != original:
            raise ValueError(f"wrong bytes after reference decoding at {n}")
    if at != len(output):
        raise ValueError("unexpected trailing bytes")
    return len(cases)


def main():
    with tempfile.TemporaryDirectory() as directory:
        source = Path(directory) / "text.rt"
        source.write_text(writer())
        output = subprocess.check_output([ROOT / "run", source])
    print(f"BROTLI_TEXT_OK {verify(output)} packets decoded by the Brotli CLI")


if __name__ == "__main__":
    main()
