#!/usr/bin/env python3
"""Teste manual do seletor de ZIP e de pasta, para rodar em cada sistema antes de publicar.

Abre o seletor algumas vezes seguidas, como na opção R do menu, e mostra quanto tempo a
janela levou para responder. Nada é lido nem gravado: só o caminho escolhido aparece na tela.

    python3 tools/testar_seletor.py          (macOS e Linux)
    py -3 tools/testar_seletor.py            (Windows)

Em cada rodada, confira se a janela aparece na frente do terminal. Cancele uma vez e, em
outra rodada, pressione Enter no terminal com a janela aberta para conferir a saída.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from followlens.picker import downloads_dir, pick_path, picker_commands, picker_hint  # noqa: E402


def main() -> int:
    rounds = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    start = downloads_dir()
    names = [command.name for command in picker_commands(False, start)]
    print(f"Sistema: {sys.platform} · Python {sys.version.split()[0]}")
    print("Ordem dos seletores: " + (", ".join(names) or "nenhum (sem ambiente gráfico)"))
    print("Pasta inicial: " + str(start))
    for index in range(rounds):
        folder = index % 2 == 1
        print(f"\nRodada {index + 1}/{rounds} · {'pasta' if folder else 'ZIP'}")
        print(picker_hint())
        began = time.monotonic()
        try:
            result = pick_path(folder, start, keyboard=sys.stdin.isatty())
        except KeyboardInterrupt:
            print("Interrompido com Ctrl+C.")
            continue
        detail = f" · {result.path!r}" if result.path else ""
        print(f"Resultado: {result.status}{detail} · {time.monotonic() - began:.1f} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
