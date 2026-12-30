"""Compare all RFC 7932 Appendix B transforms with the local brotli CLI."""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
# Output lengths for the first ten-byte word, "categories", in transform order.
SIZES = (
    10, 11, 12, 9, 11, 15, 11, 13, 14, 10, 15, 8, 9, 13, 12, 12, 14, 14, 13, 11,
    11, 12, 11, 7, 11, 15, 7, 8, 13, 16, 11, 12, 11, 13, 6, 16, 11, 16, 14, 5,
    4, 15, 6, 16, 10, 14, 14, 14, 3, 13, 12, 11, 13, 13, 1, 3, 4, 11, 12, 2,
    14, 13, 19, 5, 1, 13, 11, 12, 11, 12, 12, 12, 15, 23, 11, 17, 11, 12, 11, 11,
    15, 13, 13, 12, 13, 11, 12, 11, 12, 12, 14, 13, 14, 15, 11, 14, 12, 12, 13, 11,
    14, 11, 12, 12, 12, 12, 14, 12, 12, 12, 13, 13, 11, 11, 12, 12, 12, 13, 13, 13, 13,
)


def packet(transform, size):
    # Symbol 192 inserts nothing and copies ten bytes with one zero extra bit.
    distance = 1 + 1024 * transform
    width = (distance + 3).bit_length() - 2
    high, extra = divmod(distance + 3, 1 << width)
    code = 16 + 2 * (width - 1) + high - 2
    prefix = bytes([27, size - 1, 0, 0, 36, 0, 2, 152])
    tail = (code << 3) | (extra << 10)
    return prefix + tail.to_bytes((10 + width + 7) // 8, "little")


def consumer(packets):
    # Every record is one length byte and twelve padded packet bytes.
    records = b"".join(bytes([len(p)]) + p.ljust(12, b"\0") for p in packets)
    return """use compression::brotli::{compressed, dictionary};
use std::io::{self, Write};

fn main() {
    let mut words = vec![0u8; 122784];
    words[53248..53258].copy_from_slice(b"categories");
    let packets: &[u8] = &RECORDS;
    let mut sink = io::stdout();
    for row in packets.chunks(13) {
        let size = row[2] as usize + 1;
        let wire = &row[1..1 + row[0] as usize];
        let plain = dictionary::decode(wire, size, &words).unwrap();
        let block = compressed::decode_with_dictionary(wire, size, &words).unwrap();
        assert_eq!(block, plain);
        assert!(compressed::decode(wire, size).is_none());
        assert_eq!(plain.len(), size);
        sink.write_all(&plain).unwrap();
    }
}
""".replace("RECORDS", str(list(records)))


def main():
    packets = [packet(i, n) for i, n in enumerate(SIZES)]
    assert len(packets) == 121 and max(map(len, packets)) <= 12
    expected = b"".join(subprocess.check_output(["brotli", "-d", "-c"], input=p)
                        for p in packets)
    with tempfile.TemporaryDirectory() as directory:
        source = Path(directory) / "dictionary.rt"
        source.write_text(consumer(packets))
        output = subprocess.check_output([ROOT / "run", source])
    if output != expected:
        raise ValueError("dictionary transformations disagree with brotli")
    print("ok 121 dictionary transforms decoded by both readers")


if __name__ == "__main__":
    main()
