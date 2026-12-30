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


def crc32c(data):
    crc = 0xffffffff
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = crc >> 1 ^ (0x82f63b78 if crc & 1 else 0)
    return crc ^ 0xffffffff


def snappy_block(block):
    size = shift = at = 0
    while True:
        size |= (block[at] & 127) << shift
        shift, at = shift + 7, at + 1
        if block[at - 1] < 128:
            break
    out = bytearray()
    while at < len(block):
        tag, at = block[at], at + 1
        if tag & 3 == 0:
            count = tag >> 2
            if count > 59:
                wide = count - 59
                count, at = int.from_bytes(block[at:at + wide], "little"), at + wide
            out += block[at:at + count + 1]
            at += count + 1
            continue
        if tag & 3 == 1:
            count, back, at = (tag >> 2 & 7) + 4, tag >> 5 << 8 | block[at], at + 1
        else:
            wide = 2 if tag & 3 == 2 else 4
            count, back, at = (tag >> 2) + 1, int.from_bytes(block[at:at + wide], "little"), at + wide
        for _ in range(count):
            out.append(out[-back])
    if len(out) != size:
        raise ValueError("Snappy block has another size")
    return bytes(out)


def snappy_frames(stream):
    if stream[:10] != b"\xff\x06\0\0sNaPpY":
        raise ValueError("No Snappy stream")
    out, at = b"", 10
    while at < len(stream):
        kind, size = stream[at], int.from_bytes(stream[at + 1:at + 4], "little")
        body, at = stream[at + 4:at + 4 + size], at + 4 + size
        if kind not in (0, 1) or len(body) != size or size < 4:
            raise ValueError("Expected a complete Snappy data chunk")
        data = snappy_block(body[4:]) if kind == 0 else body[4:]
        if not 0 < len(data) <= 65536:
            raise ValueError("Unexpected Snappy data chunk size")
        crc = crc32c(data)
        if (crc >> 15 | crc << 17 & 0xffffffff) + 0xa282ead8 & 0xffffffff != int.from_bytes(body[:4], "little"):
            raise ValueError("Wrong Snappy checksum")
        out += data
    return out


def reference_frames():
    return {
        "gzip": gzip.compress(DATA, mtime=0),
        "lz4": subprocess.check_output(["lz4", "-q", "-c", "-BX"], input=DATA),
        "zstd": subprocess.check_output(["zstd", "-q", "-c"], input=DATA),
    }


# Frames that don't give their size, at settings that change the format.
TOOLS = {
    "lz4::decode_frame_within": [["lz4", "-q", "-c", *flags] for flags in (["-1"], ["-9"], ["-12", "-B4"], ["-1", "-B4", "-BD", "-BX"], ["--no-frame-crc"], ["--content-size"])],
    "zstd::decode_within": [["zstd", "-q", "-c", *flags] for flags in (["-1"], ["-5"], ["-12"], ["-19"], ["--ultra", "-22"], ["--no-check"])],
}


def mixed():
    """Repeated words, numbers and noise, so that every kind of block occurs."""
    out, state = bytearray(), 1
    for i in range(9000):
        state = (state * 1103515245 + 12345) % 2**31
        out += b"%d,%s,%d\n" % (i, (b"Oslo", b"Lima", b"Quito")[state >> 16 & 1], state >> 12)
        if i % 3000 == 0:
            for _ in range(3000):
                state = (state * 1103515245 + 12345) % 2**31
                out.append(state >> 16 & 255)
    return bytes(out)


def dictionaries(tmp, data):
    """One that zstd trains on pieces of the data, and some of the data alone."""
    names = []
    for i in range(0, len(data) - 300, 150):
        names.append(Path(tmp) / f"piece{i}")
        names[-1].write_bytes(data[i:i + 300])
    trained, plain = Path(tmp) / "trained", Path(tmp) / "plain"
    subprocess.check_output(["zstd", "-q", "--train", *names, "--maxdict=8000", "-o", trained], stderr=subprocess.DEVNULL)
    plain.write_bytes(data[-5000:])
    return trained, plain


def dictionary_program(data, paths):
    source = "use compression::zstd::{self, Dictionary};\nuse std::io::{self, Write};\nfn main() {\n    let mut sink = io::stdout();\n"
    source += "    let original = " + str(list(data)) + ";\n"
    for path in paths:
        source += "    let dictionary = Dictionary::new(&" + str(list(path.read_bytes())) + ").unwrap();\n"
        for level in ("-1", "-3", "-9", "-19"):
            for size in (0, 200, len(data)):
                frame = subprocess.check_output(["zstd", "-q", "-c", level, "-D", path], input=data[:size])
                source += f"""    let frame = {list(frame)};
    assert!(zstd::dictionary_id(&frame) == Some(dictionary.id()));
    assert!(dictionary.decode(&frame, {size}) == Some(original[..{size}].to_vec()));
"""
        source += """    for level in 1..10 { for size in [0, 200, original.len()] {
        let frame = dictionary.encode_at_with_checksum(&original[..size], level);
        sink.write_all(&(frame.len() as u32).to_le_bytes()).unwrap();
        sink.write_all(&frame).unwrap();
    } }
"""
    return source + "}\n"


def tool_program(data):
    source = "fn main() {\n    let original = " + str(list(data)) + ";\n"
    for call, commands in TOOLS.items():
        for command in commands:
            frame = subprocess.check_output(command, input=data)
            source += f"""    let frame = {list(frame)};
    assert_eq!({call}(&frame, original.len()), Some(original.to_vec()));
    assert_eq!({call}(&frame, original.len() + 1000), Some(original.to_vec()));
    assert_eq!({call}(&frame, original.len() - 1), None);
    assert_eq!({call}(&frame[..frame.len() - 1], original.len()), None);
"""
    source += """    let mut sink = io::stdout();
    for level in 1..10 {
        for encoded in [zstd::encode_at(&original, level), lz4::encode_frame_at(&original, level),
                        zstd::encode_at_with_checksum(&original, level)] {
            sink.write_all(&(encoded.len() as u32).to_le_bytes()).unwrap();
            sink.write_all(&encoded).unwrap();
        }
        // The same in pieces, with a flush after each tenth one.
        let mut writer = zstd::Writer::with_checksum(level);
        let mut encoded = Vec::new();
        for (i, piece) in original.chunks(7919).enumerate() {
            writer.write(piece, &mut encoded);
            if i % 10 == 9 { writer.flush(&mut encoded); }
        }
        writer.finish(&mut encoded);
        sink.write_all(&(encoded.len() as u32).to_le_bytes()).unwrap();
        sink.write_all(&encoded).unwrap();
    }
    // Levels 10 to 15, and then each window with a checksum.
    for i in 10..30u32 {
        let profile = if i < 16 { zstd::Profile::at(i).unwrap() } else { zstd::Profile { window: i - 6, tries: 8, passes: 1, matches: 90_000, checksum: true } };
        let encoded = zstd::encode_with(&original, &profile).unwrap();
        sink.write_all(&(encoded.len() as u32).to_le_bytes()).unwrap();
        sink.write_all(&encoded).unwrap();
    }
"""
    return "use compression::{lz4, zstd};\nuse std::io::{self, Write};\n" + source + "}\n"


def program(frames):
    # The single-file runner reads its source from a tar stream. Embed the
    # reference bytes so this check also works with a remote Docker daemon.
    source = r'''use compression::{adler, crc, gzip, lz4, raw, snappy_frames, zlib, zstd};
use compression::Progress;
use compression::pages::{Decoder, Descriptor, Encoder, FlatColumn, Format, Reader, V2Descriptor};
use std::io::{self, Write};

fn main() {
    let mut original = Vec::new();
    for _ in 0..7300 { original.extend_from_slice(b"north,12\nsouth,97\n"); }
    let mut sink = io::stdout();
    let mut chunk = Vec::new();
    let mut directory = Vec::new();
'''
    source += f"""
    let mut a = 1u32;
    let mut c = 0u32;
    let mut s = 0u32;
    let mut at = 0usize;
    let mut seed = 19usize;
    while at < original.len() {{
        seed = (seed * 109 + 89) % 8192;
        let end = (at + 1 + seed).min(original.len());
        let part = &original[at..end];
        a = adler::adler32_update(a, part);
        c = crc::crc32_update(c, part);
        s = crc::crc32c_update(s, part);
        at = end;
    }}
    assert_eq!(a, {zlib.adler32(DATA)}u32);
    assert_eq!(c, {zlib.crc32(DATA)}u32);
    assert_eq!(s, {crc32c(DATA)}u32);
"""
    # Independent RLE_DICTIONARY fixture. Keep nulls out of the ID stream,
    # then pack five three-bit IDs into the last group after an RLE run.
    rows = [4, None, 4, 4, 4, None, 4, 4, 4, 4, 1, 0, None, 3, 4, 2]
    mask = sum((row is not None) << i for i, row in enumerate(rows))
    flags = bytes([5]) + mask.to_bytes(2, "little")
    present = [row for row in rows if row is not None]
    packed = sum(value << (3 * i) for i, value in enumerate(present[8:]))
    ids = bytes([3, 16, 4, 3]) + packed.to_bytes(3, "little")
    encoded = flags + gzip.compress(ids, mtime=0)
    expected = ", ".join("None" if row is None else f"Some({row})" for row in rows)
    source += f"""
    let encoded = {list(encoded)};
    let mut pages = Reader::new(&encoded, 10, 10);
    let desc = V2Descriptor {{
        format: Some(Format::Gzip), compressed_size: encoded.len(), size: 10,
        repetition_size: 0, definition_size: 3,
    }};
    let Ok(body) = pages.read_v2(desc) else {{ panic!(); }};
    let column = FlatColumn {{ optional: true, num_rows: 16, num_values: 16, num_nulls: 3 }};
    let Ok(ids) = body.dictionary_indices(column, 5, 16) else {{ panic!(); }};
    assert_eq!(ids, vec![{expected}]);
    assert!(body.dictionary_indices(column, 4, 16).is_err());
    assert_eq!(pages.remaining(), 0);
"""
    # PLAIN INT64 values use signed little-endian words. Only the values
    # after the definition stream are compressed on a V2 page.
    words = [-2**63, -2**32 - 1, 0, 1700000000123456, 2**63 - 1]
    plain = struct.pack("<5q", *words)
    page = bytes([3, 0xad]) + gzip.compress(plain, mtime=0)
    source += f"""
    let counters = {list(page)};
    let mut reader = Reader::new(&counters, 42, 42);
    let desc = V2Descriptor {{
        format: Some(Format::Gzip), compressed_size: counters.len(), size: 42,
        repetition_size: 0, definition_size: 2,
    }};
    let Ok(payload) = reader.read_v2(desc) else {{ panic!(); }};
    let column = FlatColumn {{ optional: true, num_rows: 8, num_values: 8, num_nulls: 3 }};
    let Ok(rows) = payload.plain_i64(column, 8) else {{ panic!(); }};
    assert_eq!(rows, vec![Some(i64::MIN), None, Some({words[1]}), Some(0),
                          None, Some({words[3]}), None, Some(i64::MAX)]);
    assert_eq!(reader.remaining(), 0);
    let Ok(()) = reader.finish() else {{ panic!(); }};
"""
    # Compare the returned suffix with Python's unused_data. The first
    # stream includes a sync flush and requires the preset history.
    history = b"south,97\nnorth,12\n"
    writer = zlib.compressobj(level=6, zdict=history)
    first = (writer.compress(DATA[:50000]) + writer.flush(zlib.Z_SYNC_FLUSH)
             + writer.compress(DATA[50000:90001]) + writer.flush())
    fixed = zlib.compressobj(strategy=zlib.Z_FIXED)
    second = fixed.compress(DATA[90001:]) + fixed.flush()
    archive = first + second + b"end"
    reader = zlib.decompressobj(zdict=history)
    if reader.decompress(archive) != DATA[:90001] or not reader.eof or reader.unused_data != second + b"end":
        raise ValueError("Wrong zlib dictionary fixture or stream boundary")
    source += f"""
    let packed = {list(archive)};
    let history = {list(history)};
    assert!(zlib::decode_stream(&packed, original.len()).is_none());
    assert!(zlib::decode_stream_with(&history, &packed, 90000).is_none());
    let (first, rest) = zlib::decode_stream_with(&history, &packed, 90001).unwrap();
    assert_eq!(first.as_slice(), &original[..90001]);
    assert_eq!(rest, &packed[{len(first)}..]);
    let (second, rest) = zlib::decode_stream(rest, original.len() - first.len()).unwrap();
    assert_eq!(second.as_slice(), &original[90001..]);
    assert_eq!(rest, b"end");
"""
    first = gzip.compress(DATA[:90001], mtime=123)
    second = gzip.compress(DATA[90001:], mtime=456)
    source += f"""
    let mut archive = {list(first + second)};
    let (one, rest) = gzip::decode_member(&archive, 90001).unwrap();
    assert_eq!(one.as_slice(), &original[..90001]);
    assert_eq!(rest, &archive[{len(first)}..]);
    let (two, tail) = gzip::decode_member(rest, original.len() - one.len()).unwrap();
    assert_eq!(two.as_slice(), &original[90001..]);
    assert!(tail.is_empty());
    assert_eq!(gzip::decode(&archive, original.len()).unwrap(), original);
    archive[{len(first + second) - 8}] ^= 1;
    let (_, damaged) = gzip::decode_member(&archive, 90001).unwrap();
    assert!(gzip::decode_member(damaged, original.len()).is_none());
    assert!(gzip::decode_within(&archive, original.len()).is_none());
"""
    # An unknown-size multi-block frame, a skippable record and a second checksum.
    first = subprocess.check_output(["zstd", "-q", "-c", "--check"], input=DATA[:131073])
    second = subprocess.check_output(["zstd", "-q", "-c", "--check"], input=DATA[131073:])
    stream = first + struct.pack("<II", 0x184D2A59, 3) + b"log" + second
    if subprocess.check_output(["zstd", "-q", "-d", "-c"], input=stream) != DATA:
        raise ValueError("Zstandard reference rejected the sequence")
    source += f"""
    let mut records = {list(stream)};
    let cap = 512 * 1024 * 1024;
    assert!(zstd::decode_frame(&records, 131072, cap).is_none());
    let batch = zstd::decode_frame(&records, 131073, cap).unwrap();
    assert_eq!(batch.data.as_slice(), &original[..131073]);
    assert_eq!(batch.rest, &records[{len(first)}..]);
    let note = zstd::decode_frame(batch.rest, 0, 0).unwrap();
    assert_eq!(note.skipped, Some((9, &b"log"[..])));
    assert_eq!(note.rest, &records[{len(first) + 11}..]);
    let end = zstd::decode_frame(note.rest, original.len() - batch.data.len(), cap).unwrap();
    assert_eq!(end.data.as_slice(), &original[131073..]);
    assert!(end.rest.is_empty());
    records[{len(stream) - 1}] ^= 1;
    assert!(zstd::decode_frame(&records[{len(first) + 11}..], original.len(), cap).is_none());
    assert!(zstd::decode_within(&records, original.len()).is_none());
"""
    # The same tool's frames at several settings, read in pieces.
    for command in TOOLS["zstd::decode_within"]:
        frame = subprocess.check_output(command, input=DATA)
        source += f"""
    let packed: Vec<u8> = vec!{list(frame)};
    let mut reader = zstd::Reader::new(original.len(), cap);
    let mut whole = Vec::new();
    let mut at = 0;
    loop {{
        let end = (at + 997).min(packed.len());
        match reader.read(&packed[at..end], &mut whole, 5000) {{
            Progress::Done => break,
            Progress::Failed => panic!("failed"),
            _ => at = end,
        }}
    }}
    assert!(whole == original);
"""
    # LZ4 frames with linked and independent blocks, and with each checksum.
    for flags in (["-1", "-B4", "-BD", "-BX"], ["-9", "-B4", "-BD"], ["-9", "-B5"], ["-12", "-B7", "--no-frame-crc"]):
        frame = subprocess.check_output(["lz4", "-q", "-c", *flags], input=DATA)
        source += f"""
    let packed: Vec<u8> = vec!{list(frame)};
    let mut reader = lz4::Reader::new(original.len());
    let mut whole = Vec::new();
    let mut at = 0;
    loop {{
        let end = (at + 997).min(packed.len());
        match reader.read(&packed[at..end], &mut whole, 5000) {{
            Progress::Done => break,
            Progress::Failed => panic!("failed"),
            _ => at = end,
        }}
    }}
    assert!(whole == original);
"""
    # Extract the one compressed raw block produced by the LZ4 CLI.
    # Cross-check the frame using the same external dictionary.
    history = bytes(range(251)) * 12
    sample = history[-600:] + b"end of dictionary fixture"
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "history"
        path.write_bytes(history)
        command = ["lz4", "-q", "-D", str(path), "-c"]
        frame = subprocess.check_output(command, input=sample)
        if subprocess.check_output(command + ["-d"], input=frame) != sample:
            raise ValueError("LZ4 dictionary reference round trip failed")
    flags = frame[4]
    pos = 7 + (8 if flags & 8 else 0) + (4 if flags & 1 else 0)
    size, = struct.unpack_from("<I", frame, pos)
    if not 0 < size < 2**31:
        raise ValueError("LZ4 did not produce a compressed dictionary block")
    block = frame[pos + 4:pos + 4 + size]
    end = pos + 4 + size + (4 if flags & 16 else 0)
    if frame[end:end + 4] != bytes(4):
        raise ValueError("Expected a single LZ4 block")
    source += f"""
    let history = {list(history)};
    let block = {list(block)};
    let sample = {list(sample)};
    assert!(lz4::decode_block(&block, sample.len()).is_none());
    assert!(lz4::decode_block_with(&[], &block, sample.len()).is_none());
    assert!(lz4::decode_block_with(&history, &block, sample.len() - 1).is_none());
    assert_eq!(lz4::decode_block_with(&history, &block, sample.len()).unwrap(), sample.as_slice());
    let frame = {list(frame)};
    assert_eq!(lz4::decode_frame_with(&history, None, &frame, sample.len()).unwrap(), sample.as_slice());
    assert!(lz4::decode_frame_with(&history, None, &frame, sample.len() - 1).is_none());
    assert!(lz4::decode_frame_with(&[], None, &frame, sample.len()).is_none());
"""
    # Several blocks after a dictionary, linked and independent, with
    # block checksums and a declared size.
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "history"
        path.write_bytes(DATA[:4000])
        file = Path(tmp) / "rows"
        file.write_bytes(DATA)
        for options in (["-BD"], ["-BI"], ["-BD", "-BX", "--content-size"], ["-9", "-BD", "--content-size"]):
            command = ["lz4", "-q", "-c", "-B4", *options, "-D", str(path)]
            frame = subprocess.check_output(command + [str(file)])
            if subprocess.check_output(["lz4", "-q", "-d", "-c", "-D", str(path)], input=frame) != DATA:
                raise ValueError("LZ4 reference rejected its dictionary frame")
            source += f"""
    let frame = {list(frame)};
    assert_eq!(lz4::decode_frame_with(&original[..4000], None, &frame, original.len()).unwrap(), original);
    assert!(lz4::decode_frame_with(&original[..4000], None, &frame, original.len() - 1).is_none());
    assert!(lz4::decode_frame_with(&[], None, &frame, original.len()).is_none());
"""
    # Separate linked blocks, checksums and a metadata record. Split in
    # the middle of a row so swapping frames cannot preserve the output.
    left = subprocess.check_output(["lz4", "-q", "-c", "-B4", "-BD", "-BX"], input=DATA[:90001])
    right = subprocess.check_output(["lz4", "-q", "-c"], input=DATA[90001:])
    sequence = left + struct.pack("<II", 0x184D2A5F, 3) + b"log" + right
    if subprocess.check_output(["lz4", "-q", "-d", "-c"], input=sequence) != DATA:
        raise ValueError("LZ4 reference rejected the sequence")
    source += f"""
    let mut sequence = {list(sequence)};
    assert_eq!(lz4::decode_frames_within(&sequence, original.len()).unwrap(), original);
    assert!(lz4::decode_frame_within(&sequence, original.len()).is_none());
    assert!(lz4::decode_frames_within(&sequence, original.len() - 1).is_none());
    sequence[{len(sequence) - 1}] ^= 1;
    assert!(lz4::decode_frames_within(&sequence, original.len()).is_none());
"""
    # A literal A followed by a nine-byte copy at distance one.
    plain = b"A" * 10
    crc = crc32c(plain)
    masked = ((crc >> 15 | crc << 17) + 0xa282ead8) & 0xffffffff
    body = struct.pack("<I", masked) + bytes([10, 0, 65, 34, 1, 0])
    chunk = bytes([0, len(body), 0, 0]) + body
    source += f"""
    let fixture = {list(chunk + b'next')};
    let mut reader = snappy_frames::Reader::new(10);
    let Ok(_) = reader.read(&[255, 6, 0, 0, 115, 78, 97, 80, 112, 89], 0) else {{ panic!(); }};
    for cut in 0..{len(chunk)} {{
        let Err(snappy_frames::ReadError::NeedInput) = reader.read(&fixture[..cut], 10) else {{ panic!(); }};
    }}
    let Err(snappy_frames::ReadError::NeedOutput(n)) = reader.read(&fixture, 9) else {{ panic!(); }};
    assert_eq!(n, 10);
    let Ok((block, tail)) = reader.read(&fixture, 10) else {{ panic!(); }};
    assert_eq!(reader.remaining(), 0);
    let (part, suffix) = snappy_frames::decode_chunk(&fixture, false, 10).unwrap();
    assert_eq!(block, part);
    assert_eq!(tail, suffix);
    assert_eq!(part, b"AAAAAAAAAA".to_vec());
    assert_eq!(suffix, &fixture[{len(chunk)}..]);
"""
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
    let mut frames = Vec::new();
    for data in [&original[..90001], &original[..0], &original[90001..]] {
        let mut buffer = Vec::new();
        let mut writer = lz4::FrameWriter::new(&mut buffer, 4096).unwrap();
        let mut at = 0usize;
        while at < data.len() {
            let used = writer.write(&data[at..], &mut buffer).unwrap();
            at += used;
            frames.extend_from_slice(&buffer);
            buffer.truncate(0);
        }
        assert!(writer.finish(&mut buffer));
        frames.extend_from_slice(&buffer);
    }
    sink.write_all(&(frames.len() as u32).to_le_bytes()).unwrap();
    sink.write_all(&frames).unwrap();
    let first = gzip::encode_member(&original[..90001], 6, 1700000000, b"one.csv", b"first", 14).unwrap();
    let second = gzip::encode_member(&original[90001..], 0, 42, b"", b"last", 5).unwrap();
    for member in [first, second] {
        sink.write_all(&(member.len() as u32).to_le_bytes()).unwrap();
        sink.write_all(&member).unwrap();
    }
    let framed = snappy_frames::encode(&original);
    sink.write_all(&(framed.len() as u32).to_le_bytes()).unwrap();
    sink.write_all(&framed).unwrap();
    let mut stream = Vec::new();
    let mut writer = snappy_frames::Writer::new(&mut stream);
    let mut at = 0usize;
    for end in [1usize, 1, 132, 70135, original.len()] {
        while at < end {
            at += writer.write(&original[at..end], &mut stream).unwrap();
        }
        assert_eq!(writer.write(b"", &mut stream), Some(0));
    }
    writer.finish();
    sink.write_all(&(stream.len() as u32).to_le_bytes()).unwrap();
    sink.write_all(&stream).unwrap();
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
    size, = struct.unpack("<I", result[:4])
    sequence, result = result[4:4 + size], result[4 + size:]
    if len(sequence) != size or subprocess.check_output(["lz4", "-q", "-d", "-c"], input=sequence) != DATA:
        raise ValueError("Incremental LZ4 changed the original bytes")
    print("ok incremental LZ4 with an empty middle frame, read by the lz4 tool")
    archive = bytearray()
    for flags, stamp, fields, data in [
        (24, 1700000000, b"one.csv\0first\0", DATA[:90001]),
        (16, 42, b"last\0", DATA[90001:]),
    ]:
        size, = struct.unpack("<I", result[:4])
        member, result = result[4:4 + size], result[4 + size:]
        head = struct.pack("<BBBBIBB", 31, 139, 8, flags, stamp, 0, 255) + fields
        tail = struct.pack("<II", zlib.crc32(data), len(data))
        if len(member) != size or not member.startswith(head) or member[-8:] != tail:
            raise ValueError("Wrong GZIP metadata or member trailer")
        if zlib.decompress(member[len(head):-8], -15) != data:
            raise ValueError("Wrong DEFLATE payload after GZIP metadata")
        archive.extend(member)
    if gzip.decompress(bytes(archive)) != DATA:
        raise ValueError("GZIP metadata changed the multi-member payload")
    print("ok named and commented GZIP members, read by Python gzip and zlib")
    size, = struct.unpack("<I", result[:4])
    framed, result = result[4:4 + size], result[4 + size:]
    if snappy_frames(framed) != DATA:
        raise ValueError("Framed Snappy changed the original bytes")
    size, = struct.unpack("<I", result[:4])
    stream, result = result[4:4 + size], result[4 + size:]
    if len(stream) != size or snappy_frames(stream) != DATA:
        raise ValueError("Incremental Snappy changed the original bytes")
    print("ok whole and incremental framed Snappy, read by the reader in this file")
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
    with tempfile.TemporaryDirectory() as tmp:
        app = Path(tmp) / "tools.rt"
        data = mixed()
        app.write_text(tool_program(data))
        result = subprocess.check_output([ROOT / "run", app])
    print("ok lz4 and zstd files at", sum(map(len, TOOLS.values())), "settings, without a known size")
    with tempfile.TemporaryDirectory() as tmp:
        paths = dictionaries(tmp, data)
        app = Path(tmp) / "dictionaries.rt"
        app.write_text(dictionary_program(data, paths))
        frames = subprocess.check_output([ROOT / "run", app])
        for path in paths:
            for level in range(1, 10):
                for size in (0, 200, len(data)):
                    long, = struct.unpack("<I", frames[:4])
                    frame, frames = frames[4:4 + long], frames[4 + long:]
                    if subprocess.check_output(["zstd", "-q", "-d", "-c", "-D", path], input=frame) != data[:size]:
                        raise ValueError(f"zstd reads level {level} with a dictionary differently")
        if frames:
            raise ValueError("Unexpected trailing output")
    print("ok zstd frames with a trained dictionary and with plain content, both ways")
    reference = subprocess.check_output(["zstd", "-q", "--check", "-c"], input=data)
    sizes = {"zstd": [], "lz4": []}
    for level in range(1, 10):
        for tool in sizes:
            size, = struct.unpack("<I", result[:4])
            frame, result = result[4:4 + size], result[4 + size:]
            if subprocess.check_output([tool, "-q", "-d", "-c"], input=frame) != data:
                raise ValueError(f"{tool} level {level} changed the original bytes")
            sizes[tool].append(size)
        size, = struct.unpack("<I", result[:4])
        frame, result = result[4:4 + size], result[4 + size:]
        if len(frame) != size or not frame[4] & 4 or frame[-4:] != reference[-4:]:
            raise ValueError(f"Wrong Zstandard content checksum at level {level}")
        if subprocess.check_output(["zstd", "-q", "-d", "-c"], input=frame) != data:
            raise ValueError(f"Checksummed Zstandard level {level} changed the original bytes")
        size, = struct.unpack("<I", result[:4])
        frame, result = result[4:4 + size], result[4 + size:]
        if subprocess.check_output(["zstd", "-q", "-d", "-c"], input=frame) != data or frame[-4:] != reference[-4:]:
            raise ValueError(f"Zstandard level {level} in pieces changed the original bytes")
    planned = []
    for i in range(10, 30):
        size, = struct.unpack("<I", result[:4])
        frame, result = result[4:4 + size], result[4 + size:]
        if subprocess.check_output(["zstd", "-q", "-d", "-c"], input=frame) != data:
            raise ValueError(f"Zstandard profile {i} changed the original bytes")
        if i > 15 and (not frame[4] & 4 or frame[-4:] != reference[-4:]):
            raise ValueError(f"Wrong Zstandard content checksum in profile {i}")
        planned.append(size)
    if max(planned) > len(data) * 7 // 8:
        raise ValueError(f"Unexpected zstd sizes {planned}")
    print("ok zstd levels 10 to 15 and windows 10 to 23, read by zstd. Sizes:", *planned)
    print("ok checksummed levels 1 to 9, read by zstd and compared to zstd --check")
    print("ok frames written in pieces at levels 1 to 9, read by zstd")
    if result:
        raise ValueError("Unexpected trailing output")
    for tool, found in sizes.items():
        if max(found) > len(data) * 7 // 8:
            raise ValueError(f"Unexpected {tool} sizes {found}")
        print(f"ok levels 1 to 9, read by the {tool} tool. Sizes:", *found)


if __name__ == "__main__":
    main()
