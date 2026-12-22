#!/usr/bin/env python3
"""The Box Was My Alibi.

Entry for the make.fun competition "The Cat Clearly Did Not Knock Over
That Mug". The shipped picture shows a chubby blue-grey British
Shorthair sitting calmly inside a small cardboard box on a kitchen
table, front paws draped over the edge, head turned pointedly away
with a deadpan, wide-eyed, overly innocent stare. Beside the box a
bright teal mug lies freshly knocked over in a glossy puddle of
coffee, and a trail of coffee paw prints leads from the spill
straight back to the box; one of the cat's paws is stained brown.
The cat, clearly, was in the box the whole time.

Running this program validates the picture against the competition
gate (a whole JPEG, exactly 1024x1024 pixels, at most 1 MiB) and
writes it to /output/entry.png, where the judge reads it. The write
is atomic: the bytes land in a temporary sibling first and are then
renamed over the target, so a judge never sees a half-written file.
"""

import hashlib
import os
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PICTURE = HERE / "cat.jpg"
OUTPUT = Path(os.environ.get("ENTRY_OUTPUT", "/output/entry.png"))
MAX_BYTES = 1_048_576  # the gate's 1 MiB cap
EXPECTED_SIZE = (1024, 1024)


def jpeg_dimensions(data: bytes) -> tuple[int, int]:
    """Return (width, height) parsed from a JPEG's start-of-frame.

    Walks the marker segments instead of trusting a library, so the
    check runs anywhere python3 does. Raises ValueError on anything
    that is not a well-formed JPEG header.
    """
    if data[:2] != b"\xff\xd8":
        raise ValueError("picture is not a JPEG (missing SOI marker)")
    if data[-2:] != b"\xff\xd9":
        raise ValueError("picture is truncated (missing EOI marker)")
    pos = 2
    while pos + 4 <= len(data):
        if data[pos] != 0xFF:
            raise ValueError(f"corrupt JPEG marker at offset {pos}")
        marker = data[pos + 1]
        if marker in (0xC0, 0xC1, 0xC2):  # SOF0 / SOF1 / SOF2
            height, width = struct.unpack(">HH", data[pos + 5 : pos + 9])
            return width, height
        if marker in (0xD9, 0xDA):  # EOI or start of scan: no SOF seen
            break
        segment_length = struct.unpack(">H", data[pos + 2 : pos + 4])[0]
        if segment_length < 2:
            raise ValueError(f"bad segment length at offset {pos}")
        pos += 2 + segment_length
    raise ValueError("no start-of-frame segment found in JPEG")


def check_gate(data: bytes) -> tuple[int, int]:
    """Enforce the competition gate; return the picture's size."""
    if not data:
        raise ValueError("picture file is empty")
    if len(data) > MAX_BYTES:
        raise ValueError(f"{len(data)} bytes exceeds the 1 MiB cap")
    size = jpeg_dimensions(data)
    if size != EXPECTED_SIZE:
        raise ValueError(
            f"picture is {size[0]}x{size[1]}, the gate wants 1024x1024"
        )
    return size


def write_atomically(target: Path, data: bytes) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    staging = target.with_suffix(target.suffix + ".tmp")
    staging.write_bytes(data)
    os.replace(staging, target)


def main() -> int:
    try:
        data = PICTURE.read_bytes()
        width, height = check_gate(data)
    except (OSError, ValueError) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1
    write_atomically(OUTPUT, data)
    digest = hashlib.sha256(data).hexdigest()
    print(f"ok: wrote {OUTPUT} ({len(data)} bytes, {width}x{height})")
    print(f"sha256: {digest}")
    print("the cat was in the box the whole time, obviously")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
