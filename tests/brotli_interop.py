"""Cross-check the stored format against the brotli CLI at quality 0, window 22."""
from pathlib import Path
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SIZES = [0, 1, 2, 127, 128, 255, 256, 4097, 65535, 65536, 65537, 131073]


def corpus():
    state = 7
    data = bytearray()
    for _ in range(max(SIZES)):
        state = (1664525 * state + 1013904223) % 4294967296
        data.append(state >> 24)
    return bytes(data)


def consumer():
    return """use compression::brotli::{decode_within, encode, Writer};
use std::io::{self, Write};

fn main() {
    let mut original = Vec::new();
    let mut state = 7usize;
    for _ in 0..131073 {
        state = (1664525 * state + 1013904223) % 4294967296;
        original.push((state >> 24) as u8);
    }
    let mut sink = io::stdout();
    for n in SIZES {
        let input = &original[..n];
        let mut writer = Writer::new();
        let mut pieces = writer.push(&[]);
        pieces.extend_from_slice(&writer.push(&input[..n / 3]));
        pieces.extend_from_slice(&writer.push(&[]));
        pieces.extend_from_slice(&writer.push(&input[n / 3..]));
        pieces.extend_from_slice(&writer.finish());
        for packet in [encode(input), pieces] {
            assert_eq!(decode_within(&packet, n), Some(input.to_vec()));
            if n > 0 { assert_eq!(decode_within(&packet, n - 1), None); }
            sink.write_all(&(packet.len() as u32).to_le_bytes()).unwrap();
            sink.write_all(&packet).unwrap();
        }
    }
}
""".replace("SIZES", str(SIZES).replace("[0,", "[0usize,"))


def reference(data):
    # At 65,537 bytes the CLI switches to a wider length field.
    return {
        n: subprocess.check_output(["brotli", "-c", "-q", "0", "-w", "22"], input=data[:n])
        for n in SIZES if n <= 65536
    }


def verify(stream, data, frames):
    pos = 0
    for n in SIZES:
        for method in ("whole", "streaming"):
            size, = struct.unpack_from("<I", stream, pos)
            pos += 4
            packet = stream[pos:pos + size]
            if len(packet) != size:
                raise ValueError(f"Truncated {method} output for {n} bytes")
            pos += size
            if method == "whole" and n in frames and packet != frames[n]:
                raise ValueError(f"Reference bytes differ at length {n}")
            decoded = subprocess.check_output(["brotli", "-d", "-c"], input=packet)
            if decoded != data[:n]:
                raise ValueError(f"Brotli decoded different data for {method} length {n}")
    if pos != len(stream):
        raise ValueError("Extra output from the writer")


def main():
    data = corpus()
    frames = reference(data)
    with tempfile.TemporaryDirectory() as directory:
        app = Path(directory) / "stored.rt"
        app.write_text(consumer())
        stream = subprocess.check_output([ROOT / "run", app])
    verify(stream, data, frames)
    print(f"ok {len(frames)} reference streams matched and decoded by Rattle")
    print(f"ok {2 * len(SIZES)} Rattle streams decoded by the brotli CLI")


if __name__ == "__main__":
    main()
