"""Sandbox entrypoint for predicted-crypto-race-02 (Northstar Steady Crypto).

Copies PREDICTED.json from the repository root to the output directory.
The live bot (bot.py) runs on the entrant's own infrastructure against
predicted.gg paper crypto markets; this sandbox runs offline with no
secrets and nothing else it writes is scored.
"""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import sys


def main() -> int:
    bot_dir = Path(os.environ.get("MAKEFUN_BOT_DIR", "/bot"))
    if not (bot_dir / "PREDICTED.json").exists():
        bot_dir = Path(__file__).resolve().parent
    output_dir = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))
    # Byte-identical on both sandbox runs: a plain file copy, no
    # timestamps or reformatting of the bind receipt.
    output_dir.mkdir(parents=True, exist_ok=True)
    src = bot_dir / "PREDICTED.json"
    dst = output_dir / "PREDICTED.json"
    try:
        shutil.copyfile(src, dst)
    except OSError as exc:
        print(f"PREDICTED.json could not be copied from {bot_dir}: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
