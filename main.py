"""Sandbox entrypoint: hand the bind receipt to the grader.

The live forex bot runs outside the sandbox (see bot.py). Inside the
network-isolated grader this program only copies PREDICTED.json from the
repository root to the output directory, byte for byte, so the house can
verify the predicted.gg bind and read the signed window snapshot.
"""

import os
import shutil
import sys
from pathlib import Path


def main() -> int:
    source_dir = Path(os.environ.get("MAKEFUN_BOT_DIR", "/bot"))
    output_dir = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))
    receipt = source_dir / "PREDICTED.json"
    if not receipt.is_file():
        print(f"missing bind receipt: {receipt}", file=sys.stderr)
        return 1
    output_dir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(receipt, output_dir / "PREDICTED.json")
    print("PREDICTED.json copied to output")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
