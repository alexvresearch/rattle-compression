"""Cross-check distance payloads against complete streams decoded by Brotli."""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def encode(distance, postfix, direct):
    if distance <= direct:
        return distance + 15, 0, 0
    high, low = divmod(distance - direct - 1, 1 << postfix)
    width = (high + 4).bit_length() - 2
    group, extra = divmod(high + 4, 1 << width)
    code = 16 + direct + ((2 * (width - 1) + group - 2) << postfix) + low
    return code, width, extra


def window(bits):
    if bits == 16:
        return 1, 0
    if bits == 17:
        return 7, 1
    if bits < 16:
        return 7, 1 + (bits - 8) * 16
    return 4, 3 + (bits - 18) * 2


def stream(bits, postfix, direct, distance, produced, short=None):
    code, width, extra = encode(distance, postfix, direct) if short is None else (short, 0, 0)
    history = bytes(i % 251 for i in range(produced))
    # A stored prefix, then a final block with no literals and one copy
    # of length eight. Each of the three prefix codes has one symbol.
    fields = [window(bits), (1, 0), (2, 0), (16, produced - 1), (1, 1)]
    fields.append((-sum(w for w, _ in fields) % 8, 0))
    fields += [(8 * produced, int.from_bytes(history, "little")),
               (1, 1), (1, 0), (2, 0), (16, 7), (3, 0), (2, postfix),
               (4, direct >> postfix), (4, 0), (4, 1), (8, 0), (4, 1),
               (10, 134), (4, 1), ((15 + direct + (48 << postfix)).bit_length(), code)]
    start = sum(w for w, _ in fields)
    value = end = 0
    for count, part in fields + [(width, extra)]:
        assert 0 <= part < 1 << count
        value |= part << end
        end += count
    wire = value.to_bytes((end + 7) // 8, "little")
    decoded = subprocess.check_output(["brotli", "-d", "-c"], input=wire)
    available = min(produced, (1 << bits) - 16)
    if distance <= available:
        expected = (history[-distance:] * 8)[:8]
        word = "None"
    else:
        index = distance - available - 1
        expected = {0: b"position", 6: b"campaign"}[index]
        word = f"Some({index})"
    assert decoded == history + expected
    # Give the component just the bytes spanning the extra bits.
    first = start // 8
    return (f"    check(&{list(wire[first:])}, {start % 8}, {end - 8 * first}, {code}, "
            f"{postfix}, {direct}, {produced}, {bits}, {distance}, {word}, &{list(expected)});")


def cases():
    for args in [(22, 3, 120, 117, 128), (16, 1, 4, 19, 32), (18, 2, 8, 28, 32),
                 (10, 3, 8, 1008, 1024), (10, 3, 8, 1009, 1024), (10, 3, 8, 1015, 1024)]:
        yield stream(*args)
    for bits in range(10, 25):
        yield stream(bits, bits % 4, 0, 29, 32)
    for code, distance in enumerate((4, 11, 15, 16, 3, 5, 2, 6, 1, 7, 10, 12, 9, 13, 8, 14)):
        yield stream(22, 0, 0, distance, 32, code)


def consumer(lines):
    return """use compression::brotli::{distance, postfix};

fn check(input: &[u8], start: usize, end: usize, code: usize, p: usize, d: usize,
         n: usize, bits: usize, wanted: usize, word: Option<usize>, expected: &[u8]) {
    let old = distance::initial();
    let (next, offset, id, pos) = postfix::read_update(input, start, end, code, p, d, old, n, bits).unwrap();
    assert_eq!((offset, id, pos), (wanted, word, end));
    if id.is_none() {
        let mut out = Vec::new();
        for i in 0..n { out.push((i % 251) as u8); }
        postfix::copy(&mut out, offset, 8, n + 8).unwrap();
        assert_eq!(&out[n..], expected);
    }
    if code == 0 || id.is_some() { assert_eq!(next, old); }
    else { assert_eq!(next, (offset, 4, 11, 15)); }
}

fn main() {
""" + "\n".join(lines) + "\n}\n"


def main():
    lines = list(cases())
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "postfix.rt"
        path.write_text(consumer(lines))
        subprocess.run([ROOT / "run", path], check=True)
    print(f"ok {len(lines)} Brotli streams matched distance decoding")


if __name__ == "__main__":
    main()
