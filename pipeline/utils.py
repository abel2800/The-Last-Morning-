import struct
import zlib
from pathlib import Path


def write_mock_png(output_path: str, width: int = 720, height: int = 1280) -> str:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    def chunk(chunk_type: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + chunk_type
            + data
            + struct.pack(">I", zlib.crc32(chunk_type + data) & 0xffffffff)
        )

    rows = bytearray()
    for y in range(height):
        rows.append(0)
        ratio = y / max(height - 1, 1)
        for x in range(width):
            warm = int(185 - 55 * ratio)
            gold = int(145 - 30 * ratio)
            dark = int(75 - 25 * ratio)
            rows.extend((warm, gold, dark))

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(rows), 9))
    png += chunk(b"IEND", b"")
    path.write_bytes(png)
    return str(path)
