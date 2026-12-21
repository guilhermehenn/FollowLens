"""Interface de terminal sem dependências. Saída simples para pipes e arquivos."""

from __future__ import annotations

import io
import os
import re
import shutil
import sys
import textwrap
import unicodedata
from contextlib import contextmanager

from . import __version__
from .model import date_br

# Cores RGB e equivalentes ANSI para terminais com paleta de 16 cores.
_COLORS = {
    "ice": ("110;224;232", 96), "blue": ("135;176;255", 94),
    "purple": ("182;160;255", 95), "rose": ("255;131;170", 95),
    "mint": ("94;220;172", 92), "amber": ("255;191;112", 93),
    "gray": ("154;167;188", 90), "edge": ("71;86;111", 90),
}
_ON_LIGHT = {
    "ice": ("0;91;110", 36), "blue": ("36;76;163", 34),
    "purple": ("87;55;170", 35), "rose": ("166;20;72", 31),
    "mint": ("0;105;75", 32), "amber": ("139;70;0", 33),
    "gray": ("69;77;97", 30), "edge": ("94;107;129", 90),
}
_SYMBOL = (
    " ⣤⡶⠿⢷⣶⡾⠿⢶⣤  ",
    "⣼⡏ ⢠⣿⠉⣿⡄ ⢹⣧ ",
    "⠹⣧⡀⠈⢿⣤⡿⠁⢀⣼⠏ ",
    " ⠉⠛⠿⠟⠛⠻⠿⠛⠙⢷⡄",
)
_SGR = re.compile(r"\x1b\[[0-9;]*m")


def is_terminal(stream) -> bool:
    """No Windows, isatty() também aceita dispositivos como NUL."""
    if stream is None or not stream.isatty():
        return False
    if os.name != "nt":
        return True
    try:
        fd = stream.fileno()
    except (AttributeError, io.UnsupportedOperation):
        # Terminais virtuais sem descritor só oferecem isatty().
        return True
    try:
        import ctypes
        import msvcrt
        from ctypes import wintypes

        handle = wintypes.HANDLE(msvcrt.get_osfhandle(fd))
        mode = wintypes.DWORD()
        return bool(ctypes.windll.kernel32.GetConsoleMode(handle, ctypes.byref(mode)))
    except (AttributeError, ImportError, OSError, ValueError, OverflowError):
        return False


def safe_text(value: object) -> str:
    """Retira sequências de controle de caminhos e outras entradas externas."""
    return "".join(ch if unicodedata.category(ch) not in {"Cc", "Cf", "Cs"} else "?"
                   for ch in str(value))


def _width(value: str) -> int:
    return sum(0 if unicodedata.combining(ch) else
               2 if unicodedata.east_asian_width(ch) in {"W", "F"} else 1
               for ch in _SGR.sub("", value))


@contextmanager
def console_colors(enable: bool):
    """Ativa o terminal virtual somente na sessão atual e restaura o modo anterior."""
    if not enable or os.name != "nt":
        yield enable
        return
    try:
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.GetStdHandle.argtypes = [wintypes.DWORD]
        kernel.GetStdHandle.restype = wintypes.HANDLE
        kernel.GetConsoleMode.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
        kernel.SetConsoleMode.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        handle_out = kernel.GetStdHandle(-11)
        previous = wintypes.DWORD()
        ok = bool(kernel.GetConsoleMode(handle_out, ctypes.byref(previous))
                  and kernel.SetConsoleMode(handle_out, previous.value | 0x0004))
    except (AttributeError, ImportError, OSError, ValueError):
        ok = False
    try:
        yield ok
    finally:
        if ok:
            kernel.SetConsoleMode(handle_out, previous.value)


@contextmanager
def quick_edit_paused():
    """No console clássico do Windows, um clique seleciona texto e pausa a saída do programa.

    Enquanto o seletor está aberto ou a análise roda, esse clique deixaria o FollowLens
    parado sem aviso. O modo anterior volta antes de qualquer pergunta no terminal.
    """
    if os.name != "nt":
        yield
        return
    ok = False
    try:
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.GetStdHandle.argtypes = [wintypes.DWORD]
        kernel.GetStdHandle.restype = wintypes.HANDLE
        kernel.GetConsoleMode.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
        kernel.SetConsoleMode.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        handle_in = kernel.GetStdHandle(-10)
        previous = wintypes.DWORD()
        quick_edit, extended = 0x0040, 0x0080
        if kernel.GetConsoleMode(handle_in, ctypes.byref(previous)) and previous.value & quick_edit:
            ok = bool(kernel.SetConsoleMode(handle_in, (previous.value | extended) & ~quick_edit))
    except (AttributeError, ImportError, OSError, ValueError):
        ok = False
    try:
        yield
    finally:
        if ok:
            kernel.SetConsoleMode(handle_in, previous.value | extended)


class Terminal:
    """Todos os recursos visuais ficam aqui. A leitura de arquivos independe da interface."""

    def __init__(self, plain=False, no_color=False, output=None):
        self.out = output if output is not None else sys.stdout
        self.tty = is_terminal(self.out)
        self.rich = self.tty and not plain and os.getenv("TERM") != "dumb"
        self.colors = self.rich and not no_color and "NO_COLOR" not in os.environ
        background = os.getenv("COLORFGBG", "").split(";")[-1]
        self.palette = _ON_LIGHT if background in {"7", "15", "231", "255"} else _COLORS
        self.rgb = (os.name == "nt" or os.getenv("COLORTERM", "").lower() in ("truecolor", "24bit")
                    or os.getenv("TERM_PROGRAM") in ("iTerm.app", "vscode", "WezTerm"))
        try:
            "─●✓⣤".encode(getattr(self.out, "encoding", None) or "ascii")
        except (UnicodeError, LookupError):
            self.rich = self.colors = False

    @property
    def width(self):
        return min(74, max(16, shutil.get_terminal_size((80, 24)).columns - 3))

    def color(self, value, tone=None, bold=False):
        if not self.colors:
            return str(value)
        # Em alguns terminais de 16 cores, o negrito ativa a versão clara da cor.
        codes = ["1"] if bold and (not tone or self.rgb or self.palette is _COLORS) else []
        if tone:
            rgb, ansi = self.palette[tone]
            codes.append("38;2;" + rgb if self.rgb else str(ansi))
        return f"\033[{';'.join(codes)}m{value}\033[0m" if codes else str(value)

    def line(self, value=""):
        if self.out is not None:
            print(("  " if value and self.rich else "") + str(value), file=self.out, flush=True)

    def text(self, value, tone=None, indent=""):
        if not self.tty:
            self.line(indent + safe_text(value))
            return
        available = max(12, self.width - len(indent))
        for part in textwrap.wrap(safe_text(value), width=available, break_on_hyphens=False):
            self.line(indent + self.color(part, tone))

    def rule(self):
        if self.rich:
            self.line(self.color("─" * self.width, "edge"))

    def pair(self, left, right):
        if not self.tty:
            self.line(left + "  " + right)
            return
        gap = self.width - _width(left) - _width(right)
        if gap < 2:
            self.line(left)
            self.line(right)
        else:
            self.line(left + " " * (gap if self.rich else 2) + right)

    def header(self):
        c = self.color
        if not self.rich:
            self.line("FollowLens " + __version__)
            return
        self.line()
        brand = c("Follow", bold=True) + c("Lens", "ice", True) + c("  v" + __version__, "gray")
        if self.width >= 54:
            mark = [c(row[:5], "ice") + c(row[5:7], "blue") + c(row[7:], "purple")
                    for row in _SYMBOL]
            self.line(mark[0])
            self.pair(mark[1] + "   " + brand, c("●", "mint") + c("  Local", "gray"))
            self.line(mark[2] + "   " + c("Conexões do Instagram", "gray"))
            self.line(mark[3])
        else:
            self.line(brand)
            self.text("Conexões do Instagram", "gray")
        self.line()
        self.rule()

    def key(self, text):
        return self.color("[", "edge") + self.color(text, "ice", True) + self.color("]", "edge")

    def prompt(self, label, default=""):
        if not self.out:
            return ""
        hint = ("  " + self.color(default, "gray")) if default else ""
        self.line()
        if hint and _width(label + hint) > self.width:
            self.text(label)
            self.text(default, "gray")
        else:
            self.line(self.color(label, bold=True) + hint)
        self.out.write(("  " + self.color("› ", "ice", True)) if self.rich else "> ")
        self.out.flush()
        try:
            return input().strip()
        except EOFError:
            return "0"

    def menu(self):
        self.line()
        self.line(self.color("Origem dos dados", bold=True))
        self.text("Use a exportação em JSON de todo o período.", "gray")
        self.line()
        compact = self.width < 36
        choices = [
            ("1", "Escolher ZIP" if compact else "Selecionar ZIP do Instagram"),
            ("2", "Pasta extraída" if compact else "Selecionar pasta extraída"),
            ("3", "Colar caminho"), ("4", "Ver demonstração"), ("?", "Como começar"), ("0", "Sair"),
        ]
        for number, title in choices:
            self.line(self.key(number) + "  " + title)
        return self.prompt("Escolha uma opção", "Enter seleciona o ZIP") or "1"

    def guide(self):
        self.line()
        self.line(self.color("Como começar", bold=True))
        self.text("1. No Instagram, peça a exportação das suas conexões em JSON. Selecione todo o período.")
        self.text("2. Inclua seguidores, seguindo, Melhores Amigos e pedidos enviados pendentes.")
        self.text("3. Escolha o ZIP ou a pasta extraída. O HTML fica ao lado do ZIP ou dentro da pasta.")
        self.text("Para testar sem usar seus dados, escolha 4 no menu.", "gray")

    def stage(self, value):
        if self.rich:
            self.text(value, "gray", "›  ")

    def notice(self, value):
        self.text(value, "amber")

    def error(self, value):
        if self.rich and is_terminal(sys.stderr):
            self.line()
            self.line(self.color("×  Falha na análise", "rose", True))
            self.text(value)
        elif sys.stderr:
            print("FollowLens | " + safe_text(value), file=sys.stderr, flush=True)

    def summary(self, result, report, demo):
        c = self.color
        self.line()
        self.rule()
        self.line()
        state = "Demonstração pronta" if demo else "Relatório pronto"
        state = ("✓  " if self.rich else "") + state
        when = result.date_label + " " + date_br(result.day)
        if result.account:
            self.pair(c(state, "mint", True), c("@" + result.account, "gray"))
            self.text(when, "gray")
        else:
            self.line(c(state, "mint", True))
            self.text(when, "gray")
        self.line()

        followers, following, common = report.totals(result.mutual)
        stats = [(followers, "Seguidores"), (following, "Seguindo"), (common, "Conexões mútuas")]
        if self.rich and self.width >= 50:
            size = self.width // 3
            self.line("".join(c(n.ljust(size), "ice", True) for n, _ in stats))
            self.line("".join(c(k.ljust(size), "gray") for _, k in stats))
        else:
            for number, label in stats:
                self.pair(label, number)
        self.line()
        short_titles = ("Só me seguem", "Só eu sigo", "Melhores Amigos", "Pedidos enviados")
        for group, tone, short in zip(result.groups, ("rose", "purple", "mint", "amber"), short_titles):
            title = group.title
            if self.tty and self.width < _width(title) + len(group.count) + 2:
                title = short
            if self.rich and self.width >= 40:
                label = c("●  ", tone) + title
                amount = c(group.count, tone, True)
                gap = self.width - _width(label) - _width(amount) - 4
                if gap > 0:
                    self.line(label + c("  " + "·" * gap + "  ", "edge") + amount)
                    continue
            self.pair(title, c(group.count, tone, True))
        if report.warnings:
            self.line()
            for warning in report.warnings:
                self.notice(warning)
        self.line()
        self.rule()
        self.line(c("Arquivo HTML", "gray"))
        self.line(safe_text(result.path))
        if not demo:
            self.text("O arquivo e a impressão incluem todas as listas, mesmo com filtros.", "gray")
        self.line()
