"""The same bytes as speed.rt with zlib, and with the lz4 and zstd tools if they are here."""
import shutil
import subprocess
import time
import zlib

WORDS = ["Oslo", "Lima", "Quito", "Bergen", "north", "south", "temperature", "pressure"]


def readings():
    lines, size, state, i = [], 0, 1, 0
    while size < 4_000_000:
        state = (state * 1_103_515_245 + 12_345) % 2**32
        line = f"{i},{WORDS[state // 65536 % 8]},{state // 524_288 % 1000}\n".encode()
        lines.append(line)
        size += len(line)
        i += 1
    return b"".join(lines)[:4_000_000]


def best(times, run):
    least = float("inf")
    for _ in range(times):
        start = time.perf_counter()
        result = run()
        least = min(least, time.perf_counter() - start)
    return result, least * 1000


data = readings()
for level in (1, 6, 9):
    packed, writing = best(3, lambda: zlib.compress(data, level))
    back, reading = best(5, lambda: zlib.decompress(packed))
    assert back == data
    print(f"zlib {level}  {len(packed):>9} bytes  write {writing:8.1f} ms  read {reading:6.1f} ms")
print(f"crc32    {best(9, lambda: zlib.crc32(data))[1]:6.2f} ms  {zlib.crc32(data)}")
print(f"adler32  {best(9, lambda: zlib.adler32(data))[1]:6.2f} ms  {zlib.adler32(data)}")
for tool, levels in (("zstd", (1, 3, 6, 9, 19)), ("lz4", (1, 3, 9))):
    if shutil.which(tool):
        for level in levels:
            packed = subprocess.run([tool, f"-{level}", "-c"], input=data, capture_output=True, check=True).stdout
            print(f"{tool} {level}  {len(packed):>9} bytes")
