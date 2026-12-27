#!/usr/bin/env python3
"""Copy the committed entry image to the grader output path.

The artwork itself (entry.png, beside this file) was produced with an
image model from the prompt documented in README.md, as the bounty
explicitly allows. This program validates that the shipped file really
is a 1024x1024 PNG within the 1 MiB gate, then places it at
/output/entry.png atomically and deterministically (stdlib only).
"""

import os
import struct
import sys
import tempfile

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
EXPECTED_WIDTH = 1024
EXPECTED_HEIGHT = 1024
MAX_BYTES = 1_048_576  # 1 MiB gate


def validate_png(path: str) -> int:
    """Return the file size, raising ValueError if it breaks the gate."""
    size = os.path.getsize(path)
    if size == 0 or size > MAX_BYTES:
        raise ValueError(f"entry.png is {size} bytes, gate is 1..{MAX_BYTES}")
    with open(path, "rb") as handle:
        header = handle.read(24)
    if len(header) < 24 or not header.startswith(PNG_SIGNATURE):
        raise ValueError("entry.png does not start with the PNG signature")
    # Bytes 8..11 are the IHDR chunk length, 12..15 its type, then
    # width and height as big-endian uint32 at offsets 16 and 20.
    if header[12:16] != b"IHDR":
        raise ValueError("entry.png first chunk is not IHDR")
    width, height = struct.unpack(">II", header[16:24])
    if (width, height) != (EXPECTED_WIDTH, EXPECTED_HEIGHT):
        raise ValueError(
            f"entry.png is {width}x{height}, expected "
            f"{EXPECTED_WIDTH}x{EXPECTED_HEIGHT}"
        )
    return size


def main() -> int:
    here = os.path.dirname(os.path.abspath(__file__))
    source = os.path.join(here, "entry.png")
    out_dir = os.environ.get("ENTRY_OUTPUT_DIR", "/output")
    try:
        size = validate_png(source)
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    os.makedirs(out_dir, exist_ok=True)
    destination = os.path.join(out_dir, "entry.png")
    # Write beside the destination and rename over it, so a reader
    # never sees a half-copied image. The output directory itself is
    # never removed (it may be a mount point in the grader).
    fd, tmp_path = tempfile.mkstemp(dir=out_dir, prefix=".entry-", suffix=".tmp")
    try:
        with open(source, "rb") as src, os.fdopen(fd, "wb") as dst:
            while True:
                chunk = src.read(65_536)
                if not chunk:
                    break
                dst.write(chunk)
        os.chmod(tmp_path, 0o644)
        os.replace(tmp_path, destination)
    except BaseException:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise
    print(f"wrote {destination} ({size} bytes, 1024x1024 PNG)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
