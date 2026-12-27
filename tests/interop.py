"""Check both directions of three frame formats against independent implementations."""

import gzip
from pathlib import Path
import struct
import subprocess
import tempfile
import zlib


ROOT = Path(__file__).resolve().parents[1]
# Cross the 64 KiB LZ4 and 128 KiB Zstandard block boundaries.
DATA = b"north,12\nsouth,97\n" * 7300


def reference_frames():
    return {
        "gzip": gzip.compress(DATA, mtime=0),
        "lz4": subprocess.check_output(["lz4", "-q", "-c", "-BX"], input=DATA),
        "zstd": subprocess.check_output(["zstd", "-q", "-c"], input=DATA),
    }


def program(frames):
    # The single-file runner reads its source from a tar stream. Embed the
    # reference bytes so this check also works with a remote Docker daemon.
    source = r'''use compression::{gzip, raw, zlib};
use pages::{Decoder, Descriptor, Encoder, Format, Reader};
use std::io::{self, Write};

fn main() {
    let mut original = Vec::new();
    for _ in 0..7300 { original.extend_from_slice(b"north,12\nsouth,97\n"); }
    let mut sink = io::stdout();
    let mut chunk = Vec::new();
    let mut directory = Vec::new();
'''
    for name, frame in frames.items():
        suffix = "_frame" if name == "lz4" else ""
        variant = {"gzip": "Gzip", "lz4": "Lz4Frame", "zstd": "Zstd"}[name]
        source += f'''    let reference = {list(frame)};
    chunk.extend_from_slice(&reference);
    directory.push(Descriptor {{ format: Format::{variant}, compressed_size: reference.len(), size: original.len() }});
    assert_eq!({name}::decode{suffix}(&reference, original.len()).unwrap(), original);
    let encoded = {name}::encode{suffix}(&original);
    let mut reader = Decoder::new(original.len(), original.len());
    let mut writer = Encoder::new(original.len(), original.len());
    let Ok(plain) = reader.decode(Format::{variant}, &reference, original.len()) else {{ panic!(); }};
    assert_eq!(plain, original);
    let Ok(page) = writer.encode(Format::{variant}, &original) else {{ panic!(); }};
    assert_eq!(page.bytes, encoded);
    assert_eq!(page.size, original.len());
    sink.write_all(&(encoded.len() as u32).to_le_bytes()).unwrap();
    sink.write_all(&encoded).unwrap();
'''
    return source + '''    let mut reader = Reader::new(&chunk, original.len(), directory.len() * original.len());
    for page in directory {
        let Ok(bytes) = reader.read(page) else { panic!(); };
        assert_eq!(bytes, original);
    }
    let Ok(()) = reader.finish() else { panic!(); };
    assert_eq!(reader.remaining(), 0);
    for level in 0..10u32 {
        let encoded = gzip::encode_at(&original, level);
        sink.write_all(&(encoded.len() as u32).to_le_bytes()).unwrap();
        sink.write_all(&encoded).unwrap();
        for encoded in [zlib::encode_with(b"south,97\nnorth,12\n", &original, level), raw::encode_at(&original, level)] {
            sink.write_all(&(encoded.len() as u32).to_le_bytes()).unwrap();
            sink.write_all(&encoded).unwrap();
        }
    }
}
'''


def main():
    frames = reference_frames()
    with tempfile.TemporaryDirectory() as tmp:
        app = Path(tmp) / "reference.rt"
        app.write_text(program(frames))
        result = subprocess.check_output([ROOT / "run", app])

    for name in frames:
        size, = struct.unpack("<I", result[:4])
        frame, result = result[4:4 + size], result[4 + size:]
        if len(frame) != size:
            raise ValueError(f"Truncated {name} frame")
        if name == "gzip":
            decoded = gzip.decompress(frame)
        else:
            decoded = subprocess.check_output([name, "-q", "-d", "-c"], input=frame)
        if decoded != DATA:
            raise ValueError(f"{name} changed the original bytes")
        print(f"ok {name} in both directions, {len(DATA)} bytes")
    readers = {
        "gzip": lambda: zlib.decompressobj(31),
        "zlib with a dictionary": lambda: zlib.decompressobj(15, b"south,97\nnorth,12\n"),
        "plain DEFLATE": lambda: zlib.decompressobj(-15),
    }
    for level in range(10):
        for name, reader in readers.items():
            size, = struct.unpack("<I", result[:4])
            frame, result = result[4:4 + size], result[4 + size:]
            reader = reader()
            if reader.decompress(frame) != DATA or not reader.eof or reader.unused_data:
                raise ValueError(f"{name} level {level} changed the original bytes")
    print("ok gzip, zlib and plain DEFLATE, levels 0 to 9")
    if result:
        raise ValueError("Unexpected trailing output")


if __name__ == "__main__":
    main()
