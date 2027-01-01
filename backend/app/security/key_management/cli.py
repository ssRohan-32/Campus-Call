"""CLI helper for key initialization, inspection (metadata only), and rotation.

Usage (from backend/):
  python -m app.security.key_management.cli init
  python -m app.security.key_management.cli status
  python -m app.security.key_management.cli rotate rsa_encryption
"""
from __future__ import annotations

import json
import sys

from ...config import Config
from ...db import init_pool
from .key_manager import ensure_initial_keys, list_key_metadata
from .key_rotation import rotate_key


def main():
    init_pool(Config.DATABASE_URL)
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "init":
        created = ensure_initial_keys()
        print(f"Initialized {len(created)} new key pair(s).")
        print(json.dumps(list_key_metadata(), indent=2))
    elif cmd == "status":
        print(json.dumps(list_key_metadata(), indent=2))
    elif cmd == "rotate":
        if len(sys.argv) < 3:
            print("Usage: rotate <rsa_encryption|ecc_encryption|ecc_signing>")
            sys.exit(1)
        result = rotate_key(sys.argv[2], notes="CLI-initiated rotation")
        print(json.dumps(result, indent=2))
    else:
        print(f"Unknown command: {cmd}")
        sys.exit(1)


if __name__ == "__main__":
    main()
