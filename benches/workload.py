"""Archive and recover the same batch of synthetic gateway events with Python zlib."""
import json
from pathlib import Path
import random
import time
import zlib

REQUESTS = 16_384
LEVEL = 6
SOURCE = Path("gateway.ndjson")
ARCHIVE = Path("gateway.zlib")
RESTORED = Path("restored.ndjson")


def describe():
    return {"peer": "Python zlib", "version": zlib.ZLIB_RUNTIME_VERSION,
            "requests": REQUESTS, "level": LEVEL, "format": "zlib", "wbits": 15}


def setup():
    rng = random.Random(2351)
    timestamp = 1_750_000_000_000
    routes = ("GET /products", "GET /search", "GET /cart", "POST /cart", "POST /orders")
    with SOURCE.open("wb") as out:
        for _ in range(REQUESTS):
            timestamp += rng.randrange(8)
            route = rng.choices(routes, weights=(45, 25, 15, 10, 5))[0]
            status = rng.choices((200, 401, 429, 503), weights=(94, 2, 3, 1))[0]
            event = {
                "time_ms": timestamp,
                "request_id": f"{rng.getrandbits(64):016x}",
                "host": f"edge-{rng.randrange(12):02}",
                "route": route,
                "user": rng.randrange(3000),
                "status": status,
                "bytes": rng.randrange(200, 24000) if status == 200 else 128,
                "elapsed_ms": rng.randrange(2, 150) if status != 503 else 3000,
            }
            out.write(json.dumps(event, separators=(",", ":")).encode() + b"\n")


def archive(data):
    packed = zlib.compress(data, LEVEL)
    return packed, zlib.decompress(packed, bufsize=len(data))


def peer():
    data = SOURCE.read_bytes()
    if archive(data)[1] != data:
        raise ValueError("zlib warm-up failed")
    start = time.perf_counter_ns()
    result = archive(data)
    elapsed = time.perf_counter_ns() - start
    return elapsed, result


def check(lines, expected):
    peer_packed, peer_restored = expected
    try:
        data = SOURCE.read_bytes()
        packed = ARCHIVE.read_bytes()
        restored = RESTORED.read_bytes()
    except OSError as error:
        raise ValueError("Missing gateway workload file") from error
    if lines != [f"{len(packed)} {len(restored)}"]:
        raise ValueError("Expected exact archive and restored sizes")
    if peer_restored != data or restored != data:
        raise ValueError("Restored gateway logs differ from input")
    decoder = zlib.decompressobj()
    try:
        decoded = decoder.decompress(packed, len(data) + 1)
    except zlib.error as error:
        raise ValueError("Invalid zlib archive") from error
    if not decoder.eof or decoder.unused_data or decoded != data:
        raise ValueError("Expected one complete zlib stream matching input")
    return {"input_bytes": len(data), "rattle_bytes": len(packed), "peer_bytes": len(peer_packed)}
