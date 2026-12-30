"""Feed real Brotli 1.2.1 two- and four-byte repeats to the compressed reader."""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def cases():
    for seed in (b"ab", b"aabb"):
        for shift in range(4, 17):
            size = 1 << shift
            plain = seed * (size // len(seed))
            packet = subprocess.check_output(
                ["brotli", "-c", "-q", "4", "-w", "22"], input=plain)
            yield packet, plain


def consumer(frames):
    calls = []
    for packet, plain in frames:
        calls.append(f"    emit(&{list(packet)}, {len(plain)});")
    return """use compression::brotli::simple::decode;
use std::io::{self, Write};

fn emit(input: &[u8], n: usize) {
    let plain = decode(input, n).unwrap();
    assert_eq!(plain.len(), n);
    io::stdout().write_all(&plain).unwrap();
}

fn main() {
""" + "\n".join(calls) + "\n}\n"


def main():
    frames = list(cases())
    with tempfile.TemporaryDirectory() as directory:
        source = Path(directory) / "distance.rt"
        source.write_text(consumer(frames))
        output = subprocess.check_output([ROOT / "run", source])
    if output != b"".join(plain for _, plain in frames):
        raise ValueError("decoded history differs from the reference input")
    print(f"ok {len(frames)} Brotli CLI packets decoded by Rattle")


if __name__ == "__main__":
    main()
