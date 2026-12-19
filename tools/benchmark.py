"""Mede a CLI em processos novos, sem usar uma exportação pessoal."""
from __future__ import annotations

import argparse
import json
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]


def sample_zip(path: Path, count: int) -> None:
    """Uma parte de seguidores com datas, sem interseção e sem duplicatas."""
    with ZipFile(path, "w", ZIP_DEFLATED) as archive:
        with archive.open("followers_1.json", "w") as stream:
            stream.write(b"[")
            for index in range(count):
                user = f"perfil_{index:06d}"
                item = {
                    "value": user,
                    "href": "https://www.instagram.com/" + user,
                    "timestamp": 1767225600 - index * 73,
                }
                if index:
                    stream.write(b",")
                stream.write(json.dumps({"string_list_data": [item]}).encode("utf-8"))
            stream.write(b"]")
        for kind in ("following", "close_friends", "pending_follow_requests"):
            archive.writestr(kind + ".json", "[]")


def measure(script: Path, source: Path, output: Path, repeat: int) -> None:
    command = [sys.executable, "-I", "-B", "-X", "utf8", str(script), str(source), "-o", str(output)]
    times = []
    for _ in range(repeat):
        start = time.perf_counter()
        subprocess.run(command, check=True, stdout=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
        times.append(time.perf_counter() - start)
        size = output.stat().st_size
        output.unlink()
    label = "execução" if repeat == 1 else "execuções"
    print(f"{script} · {repeat} {label} · mediana {statistics.median(times):.3f} s · {size} bytes")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--perfis", default=50_000, type=int)
    parser.add_argument("--repeticoes", default=5, type=int)
    parser.add_argument("scripts", nargs="*", type=Path, default=[ROOT / "followlens.py"])
    args = parser.parse_args()
    if not 1 <= args.perfis <= 200_000 or args.repeticoes < 1:
        parser.error("Use de 1 a 200000 perfis e pelo menos uma repetição.")
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / "instagram-teste-2026-01-01.zip"
        sample_zip(source, args.perfis)
        for script in args.scripts:
            measure(script.resolve(), source, source.with_suffix(".html"), args.repeticoes)


if __name__ == "__main__":
    main()
