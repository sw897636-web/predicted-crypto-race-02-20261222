"""Sandbox entry point for the predicted-crypto-race-02 entry.

The live trading bot runs on our own infrastructure against
predicted.gg (agent: Northstar Steady Crypto). This module only
publishes the bound-agent descriptor, PREDICTED.json, into the
scorer's output directory so the sandbox run can verify the binding.
"""

import os
import sys
from pathlib import Path


def copy_predicted_json() -> int:
    """Copy PREDICTED.json next to this file into the output directory.

    The destination directory comes from MAKEFUN_OUTPUT_DIR and falls
    back to /output. The copy is byte-for-byte: the file is read and
    written as raw bytes, never decoded or re-serialised.
    """
    source = Path(__file__).resolve().parent / "PREDICTED.json"
    if not source.is_file():
        print(f"error: bound-agent descriptor not found: {source}", file=sys.stderr)
        return 1
    output_dir = Path(os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output")
    output_dir.mkdir(parents=True, exist_ok=True)
    destination = output_dir / "PREDICTED.json"
    data = source.read_bytes()
    destination.write_bytes(data)
    written = destination.stat().st_size
    if written != len(data):
        print(
            f"error: size mismatch copying {source} -> {destination}: "
            f"read {len(data)} bytes, wrote {written} bytes",
            file=sys.stderr,
        )
        return 1
    print(f"copied {source} -> {destination} ({len(data)} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(copy_predicted_json())
