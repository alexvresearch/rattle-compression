"""Decode actual run-writer output with the Brotli CLI at every copy class."""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
STARTS = (2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 19, 23, 31, 39, 55,
          71, 103, 135, 199, 327, 583, 1095, 2119, 65536)
COUNTS = sorted({n for start in STARTS for n in (start - 1, start)})
VALUES = (0, 127, 128, 255)


def writer():
    return """use compression::brotli::runs::encode;
use std::io::{self, Write};

fn main() {
    let mut sink = io::stdout();
    for n in COUNTS {
        for byte in VALUES {
            let stream = encode(byte, n).unwrap();
            sink.write_all(&stream).unwrap();
        }
    }
}
""".replace("COUNTS", str(COUNTS).replace("[1,", "[1usize,")).replace(
        "VALUES", str(list(VALUES)).replace("[0,", "[0u8,"))


def verify(output):
    at = 0
    for n in COUNTS:
        size = 10 if n <= 326 else 11 if n <= 2118 else 13
        for value in VALUES:
            packet = output[at:at + size]
            if len(packet) != size:
                raise ValueError(f"short packet for {value} x {n}")
            actual = subprocess.check_output(["brotli", "-d", "-c"], input=packet)
            if actual != bytes([value]) * n:
                raise ValueError(f"incorrect bytes for {value} x {n}")
            at += size
    if at != len(output):
        raise ValueError("unexpected trailing bytes")


def main():
    with tempfile.TemporaryDirectory() as directory:
        source = Path(directory) / "runs.rt"
        source.write_text(writer())
        output = subprocess.check_output([ROOT / "run", source])
    verify(output)
    print(f"ok {len(COUNTS) * len(VALUES)} Rattle run packets decoded by Brotli")


if __name__ == "__main__":
    main()
