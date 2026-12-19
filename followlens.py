#!/usr/bin/env python3
"""Inicia o FollowLens direto do repositório, sem instalar o pacote."""

import sys
from pathlib import Path

if __name__ == "__main__":
    if sys.version_info < (3, 10):
        raise SystemExit("FollowLens requer Python 3.10 ou mais recente.")
    sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
    from followlens.cli import main

    raise SystemExit(main())
