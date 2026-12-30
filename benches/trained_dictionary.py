"""Held-out sizes with a dictionary from `compression::dictionary` and one from `zstd --train`.

Run from the repository root with the `zstd` tool on PATH. Both train on the
same 1,500 records and pack 500 others one by one. The tool reads back every
frame, so it checks the dictionary independently.
"""
import json
import pathlib
import random
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
BUDGET = 8192
rng = random.Random(5)
WORDS = ["".join(rng.choice("abcdefghijklmnoprstuvw") for _ in range(rng.randrange(3, 12))) for _ in range(300)]


def event(i):
    day = f"2026-12-{rng.randrange(1, 29):02}T{rng.randrange(24):02}:{rng.randrange(60):02}:00Z"
    return json.dumps({"id": i, "user": {"login": f"u{rng.randrange(9999)}", "type": rng.choice(["User", "Bot"])},
                       "action": rng.choice(["opened", "closed", "merged"]), "created_at": day,
                       "payload": {"size": rng.randrange(50), "ref": "refs/heads/" + rng.choice(["main", "dev", "fix"])}})


def line(i):
    return (f"2026-12-30 {rng.randrange(24):02}:{rng.randrange(60):02} host-{rng.randrange(40)} nginx: "
            f"10.0.{rng.randrange(255)}.{rng.randrange(255)} GET /api/v2/{rng.choice(['orders', 'users', 'items'])}/"
            f"{rng.randrange(99999)} {rng.choice([200, 200, 404, 500])} {rng.randrange(9000)}ms\n")


def prose(i):
    return " ".join(rng.choice(WORDS) for _ in range(40))


def literal(data):
    return 'b"' + "".join(chr(c) if 32 <= c < 127 and c not in (34, 92) else f"\\x{c:02x}" for c in data) + '"'


PROGRAM = """
use compression::{dictionary, zstd};
use dictionary::Budget;

fn one(train: &[u8], sizes: &[usize], test: &[u8], tests: &[usize]) {
    let made = dictionary::train(train, sizes, &Budget { samples: 1 << 30, dictionary: BUDGET }).unwrap();
    let shared = zstd::Dictionary::new(&made).unwrap();
    let mut at = 0;
    let (mut alone, mut packed) = (0, 0);
    for n in tests {
        let record = &test[at..at + n];
        at += n;
        alone += zstd::encode(record).len();
        packed += shared.encode_at(record, 3).len();
    }
    let mut hex = String::new();
    for byte in &made { hex.push_str(&format!("{:02x}", byte)); }
    println!("RESULT {alone} {packed} {hex}");
}

fn main() {
CASES}
"""


def packed(folder, files, dictionary):
    """What the tool makes of each file at level 3, after reading it back."""
    total = 0
    extra = ["-D", str(dictionary)] if dictionary else []
    for file in files:
        frame = subprocess.run(["zstd", "-q", "-3", "--no-check", "-c", *extra, str(file)], check=True, capture_output=True).stdout
        back = subprocess.run(["zstd", "-q", "-d", "-c", *extra], input=frame, check=True, capture_output=True).stdout
        assert back == file.read_bytes()
        total += len(frame)
    return total


def main():
    kinds = {"JSON events": event, "log lines": line, "word lists": prose}
    cases, records = "", {}
    for name, make in kinds.items():
        all_of = [make(i).encode() for i in range(2000)]
        train, test = all_of[:1500], all_of[1500:]
        records[name] = train, test
        cases += f"    one({literal(b''.join(train))}, &{[len(r) for r in train]}, {literal(b''.join(test))}, &{[len(r) for r in test]});\n"
    with tempfile.TemporaryDirectory() as folder:
        folder = pathlib.Path(folder)
        program = folder / "main.rt"
        program.write_text(PROGRAM.replace("BUDGET", str(BUDGET)).replace("CASES", cases))
        out = subprocess.run([str(ROOT / "run"), str(program)], check=True, capture_output=True, text=True, stdin=subprocess.DEVNULL).stdout
        results = [row.split()[1:] for row in out.splitlines() if row.startswith("RESULT")]
        print("| Records | Bytes | Alone | Our dictionary | Tool alone | Tool, our dictionary | Tool, its dictionary |")
        print("| --- | ---: | ---: | ---: | ---: | ---: | ---: |")
        for (name, (train, test)), (alone, ours, made) in zip(records.items(), results):
            samples, files = [], []
            for kind, rows, into in (("train", train, samples), ("test", test, files)):
                for i, row in enumerate(rows):
                    path = folder / f"{kind}{i:04}"
                    path.write_bytes(row)
                    into.append(path)
            own, their = folder / "ours", folder / "theirs"
            own.write_bytes(bytes.fromhex(made))
            subprocess.run(["zstd", "-q", "-f", "--train", *map(str, samples), f"--maxdict={BUDGET}", "-o", str(their)], check=True, stderr=subprocess.DEVNULL)
            a, b, c = packed(folder, files, None), packed(folder, files, own), packed(folder, files, their)
            size, theirs = own.stat().st_size, their.stat().st_size
            print(f"| {name} | {sum(map(len, test)):,} | {int(alone):,} | {int(ours) + size:,} | {a:,} | {b + size:,} | {c + theirs:,} |")


if __name__ == "__main__":
    main()
