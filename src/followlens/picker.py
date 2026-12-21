"""Seletores gráficos de ZIP e de pasta, sempre em um processo separado.

Cada sistema tenta primeiro o diálogo nativo. O processo separado evita que uma
janela escondida atrás do terminal prenda o programa: Ctrl+C fecha o seletor e
devolve o controle ao menu, que passa a aceitar o caminho digitado.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import threading
import time
from collections.abc import Mapping
from pathlib import Path
from typing import NamedTuple

PICK_TITLE_FILE = "FollowLens · Escolha o ZIP do Instagram em JSON"
PICK_TITLE_FOLDER = "FollowLens · Escolha a pasta da exportação"
# Um cancelamento real leva mais tempo. Uma saída imediata indica falha ao abrir a janela.
PICK_MIN_CANCEL = 0.5
# Um Enter repetido ao escolher a opção do menu não deve fechar o seletor recém-aberto.
PICK_GRACE = 1.5
# Intervalo entre as verificações do seletor e do teclado.
PICK_POLL = 0.1
# Tempo máximo para terminar de ler a saída depois que o seletor fechou.
PICK_DRAIN = 5.0

# O Tk roda em outro interpretador. Na versão portátil, o código precisa estar em texto.
PICK_TK_SCRIPT = r'''
import os, sys
try:
    import tkinter as tk
    from tkinter import filedialog
except Exception:
    sys.exit(3)
folder, title, start = sys.argv[1] == "folder", sys.argv[2], sys.argv[3] or None
if os.name == "nt":
    try:
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass
try:
    root = tk.Tk()
except Exception:
    sys.exit(3)
try:
    root.title(title)
    if os.name == "nt":
        # Uma janela transparente, mas mapeada, dá ao diálogo um dono no topo e um
        # botão na barra de tarefas. O diálogo não fica escondido atrás do console.
        root.attributes("-alpha", 0.0)
        # Perto do ponteiro, o diálogo abre no monitor em uso.
        x, y = root.winfo_pointerxy()
        if x < 0 or y < 0:
            x, y = root.winfo_screenwidth() // 2, root.winfo_screenheight() // 3
        root.geometry(f"1x1+{x}+{y}")
    else:
        root.withdraw()
    root.attributes("-topmost", True)
    root.lift()
    root.update()
    try:
        root.focus_force()
    except tk.TclError:
        pass
    if folder:
        chosen = filedialog.askdirectory(parent=root, title=title, initialdir=start, mustexist=True)
    else:
        chosen = filedialog.askopenfilename(
            parent=root, title=title, initialdir=start,
            filetypes=[("Exportação do Instagram", "*.zip *.ZIP"), ("Todos os arquivos", "*")])
except Exception:
    sys.exit(4)
finally:
    try:
        root.destroy()
    except Exception:
        pass
if not isinstance(chosen, str) or not chosen:
    sys.exit(1)
sys.stdout.buffer.write(os.fsencode(chosen) + b"\0")
sys.stdout.flush()
'''

# Executado pelo osascript, sem enviar eventos a outros aplicativos. Isso dispensa
# a permissão de Automação do macOS. "activate" traz o próprio diálogo para a frente.
PICK_APPLESCRIPT = (
    "on run argv",
    "set promptText to item 1 of argv",
    "set startPath to item 2 of argv",
    "set wantFolder to (item 3 of argv) is \"folder\"",
    "try",
    "activate",
    "end try",
    "set startLocation to path to home folder",
    "if startPath is not \"\" then",
    "try",
    "set startLocation to (POSIX file startPath) as alias",
    "end try",
    "end if",
    "if wantFolder then",
    "set chosen to choose folder with prompt promptText default location startLocation",
    "else",
    "set chosen to choose file with prompt promptText default location startLocation",
    "end if",
    "return POSIX path of chosen",
    "end run",
)


class Pick(NamedTuple):
    """status: ok, cancel, unavailable ou interrupted.

    Em ok, path é o item escolhido. Em interrupted, path guarda o texto digitado no
    terminal enquanto o seletor estava aberto, se houver.
    """

    status: str
    path: str = ""


class PickerCommand(NamedTuple):
    name: str
    argv: list[str]
    env: dict[str, str] | None = None


def has_display(platform: str = sys.platform, env: Mapping[str, str] | None = None) -> bool:
    """Windows e macOS sempre têm sessão gráfica no uso comum. SSH no Linux não tem."""
    env = os.environ if env is None else env
    if platform.startswith(("win", "darwin")):
        return True
    return bool(env.get("DISPLAY") or env.get("WAYLAND_DISPLAY"))


def windows_downloads() -> Path | None:
    """Downloads do Windows, mesmo quando a pasta foi movida para o OneDrive ou outro disco."""
    try:
        import ctypes
        import uuid
        from ctypes import wintypes
        shell32, ole32 = ctypes.windll.shell32, ctypes.windll.ole32
        known = ctypes.create_string_buffer(uuid.UUID("374DE290-123F-4565-9164-39C4925E467B").bytes_le, 16)
        found = ctypes.c_wchar_p()
        shell32.SHGetKnownFolderPath.argtypes = [ctypes.c_char_p, wintypes.DWORD, wintypes.HANDLE,
                                                 ctypes.POINTER(ctypes.c_wchar_p)]
        shell32.SHGetKnownFolderPath.restype = ctypes.c_long
        if shell32.SHGetKnownFolderPath(known, 0, None, ctypes.byref(found)) != 0:
            return None
        try:
            return Path(found.value) if found.value else None
        finally:
            ole32.CoTaskMemFree(found)
    except (AttributeError, ImportError, OSError, ValueError):
        return None


def downloads_dir(home: Path | None = None, platform: str = sys.platform) -> Path | None:
    """Pasta de downloads do usuário, inclusive com o nome traduzido do XDG."""
    try:
        home = home or Path.home()
    except (KeyError, RuntimeError, OSError):
        return None
    candidates = []
    if platform.startswith("win") and os.name == "nt":
        moved = windows_downloads()
        if moved:
            candidates.append(moved)
    elif not platform.startswith(("win", "darwin")):
        config = Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config") / "user-dirs.dirs"
        try:
            text = config.read_text(encoding="utf-8", errors="replace")[:65536]
        except OSError:
            text = ""
        match = re.search(r'^XDG_DOWNLOAD_DIR="([^"\n]*)"', text, re.M)
        if match:
            value = match[1].replace("$HOME", str(home))
            if Path(value).is_absolute() and Path(value) != home:
                candidates.append(Path(value))
    candidates.append(home / "Downloads")
    for folder in candidates:
        try:
            if folder.is_dir():
                return folder
        except OSError:
            continue
    try:
        return home if home.is_dir() else None
    except OSError:
        return None


def picker_commands(folder: bool, start: Path | None = None, platform: str = sys.platform,
                    env: Mapping[str, str] | None = None, which=shutil.which,
                    python: str | None = None) -> list[PickerCommand]:
    """Ordem de tentativa por sistema. Uma lista vazia leva direto ao caminho digitado."""
    env = os.environ if env is None else env
    if not has_display(platform, env):
        return []
    title = PICK_TITLE_FOLDER if folder else PICK_TITLE_FILE
    start_text = str(start) if start else ""
    mode = "folder" if folder else "file"
    commands: list[PickerCommand] = []

    if platform == "darwin":
        osascript = which("osascript")
        if osascript:
            argv = [osascript]
            for line in PICK_APPLESCRIPT:
                argv += ["-e", line]
            commands.append(PickerCommand("osascript", argv + [title, start_text, mode]))
    elif not platform.startswith("win"):
        child_env = None
        if not env.get("DBUS_SESSION_BUS_ADDRESS"):
            # Sem barramento de sessão, a ponte de acessibilidade do GTK pode esperar
            # vários segundos antes de abrir a janela.
            child_env = {**env, "NO_AT_BRIDGE": "1"}
        desktop = (env.get("XDG_CURRENT_DESKTOP", "") + ":" + env.get("DESKTOP_SESSION", "")).upper()
        kdialog, zenity = which("kdialog"), which("zenity")
        kde = None
        if kdialog:
            if folder:
                argv = [kdialog, "--title", title, "--getexistingdirectory", start_text or "."]
            else:
                argv = [kdialog, "--title", title, "--getopenfilename", start_text or ".",
                        "*.zip *.ZIP|Exportação do Instagram (*.zip)"]
            kde = PickerCommand("kdialog", argv, child_env)
        if kde and ("KDE" in desktop or "PLASMA" in desktop or not zenity):
            commands.append(kde)
            kde = None
        if zenity:
            argv = [zenity, "--file-selection", "--title=" + title]
            if start_text:
                # Um nome inexistente dentro da pasta abre a própria pasta no zenity 3 e no 4.
                # Só a barra final selecionaria a pasta dentro da pasta-mãe no zenity 4.
                argv.append("--filename=" + start_text.rstrip("/") + "/ ")
            if folder:
                argv.append("--directory")
            else:
                argv += ["--file-filter=Exportação do Instagram (ZIP) | *.zip *.ZIP",
                         "--file-filter=Todos os arquivos | *"]
            commands.append(PickerCommand("zenity", argv, child_env))
        if kde:
            commands.append(kde)

    python = sys.executable if python is None else python
    if python:
        argv = [python, "-I", "-B", "-X", "utf8", "-c", PICK_TK_SCRIPT, mode, title, start_text]
        commands.append(PickerCommand("tk", argv))
    return commands


def _stop(process: subprocess.Popen) -> None:
    try:
        process.kill()
    except OSError:
        pass
    try:
        process.wait(timeout=3)
    except (OSError, ValueError, subprocess.SubprocessError):
        pass


def _drain(stream, sink: list[bytes]) -> None:
    """Lê um pipe do seletor até o fim, em uma thread, para a janela nunca travar ao escrever."""
    try:
        sink.append(stream.read())
    except (OSError, ValueError):
        pass
    finally:
        try:
            stream.close()
        except OSError:
            pass


def _allow_foreground(pid: int) -> None:
    """No Windows, autoriza o processo do seletor a vir para a frente, se possível."""
    if os.name != "nt":
        return
    try:
        import ctypes
        ctypes.windll.user32.AllowSetForegroundWindow(pid)
    except (AttributeError, ImportError, OSError, ValueError):
        pass


def console_keys(keys, buffer: list[str], echo=None) -> str | None:
    """Monta a linha digitada no console do Windows tecla a tecla, como o terminal faria.

    Devolve a linha no Enter. Até lá, guarda o texto em buffer e o mostra com echo.
    """
    keys = iter(keys)
    for key in keys:
        if key in ("\x00", "\xe0"):
            next(keys, None)  # Setas e teclas de função chegam em dois códigos.
        elif key in ("\r", "\n"):
            line = "".join(buffer)
            buffer.clear()
            if echo:
                echo("\r\n")
            return line
        elif key == "\b":
            if buffer:
                buffer.pop()
                if echo:
                    echo("\b \b")
        elif key.isprintable():
            buffer.append(key)
            if echo:
                echo(key)
    return None


def keyboard_line(buffer: list[str] | None = None, echo: bool = True) -> str | None:
    """Linha digitada no terminal enquanto o seletor está aberto, sem bloquear a espera."""
    buffer = [] if buffer is None else buffer
    try:
        if os.name == "nt":
            import msvcrt
            keys = []
            while msvcrt.kbhit():
                keys.append(msvcrt.getwch())

            def show(text):
                for char in text:
                    msvcrt.putwch(char)

            return console_keys(keys, buffer, show if echo else None)
        import select
        ready, _, _ = select.select([sys.stdin], [], [], 0)
        if ready:
            return sys.stdin.readline().strip()
    except (ImportError, OSError, ValueError):
        pass
    return None


def discard_typeahead(buffer: list[str]) -> None:
    """Descarta o que foi digitado sem Enter, para não cair na próxima pergunta."""
    try:
        if os.name == "nt":
            import msvcrt
            while msvcrt.kbhit():
                msvcrt.getwch()
            if buffer:
                msvcrt.putwch("\r")
                msvcrt.putwch("\n")
        else:
            import termios
            termios.tcflush(sys.stdin, termios.TCIFLUSH)
    except (ImportError, OSError, ValueError):
        pass


def run_picker(command: PickerCommand, keyboard: bool = False) -> Pick:
    """Aguarda o seletor em intervalos curtos.

    Assim Ctrl+C funciona também no Windows e, com keyboard, um Enter no terminal
    fecha uma janela que ficou escondida. A espera usa poll e sleep, e não
    communicate ou wait com prazo: no Windows, o Python 3.10 transforma o prazo
    vencido de um Ctrl+C em espera sem fim, até a janela fechar.
    """
    started = time.monotonic()
    typed: list[str] = []
    out_parts: list[bytes] = []
    err_parts: list[bytes] = []
    try:
        process = subprocess.Popen(
            command.argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, env=command.env,
        )
    except (OSError, ValueError):
        return Pick("unavailable")
    try:
        readers = [threading.Thread(target=_drain, args=(process.stdout, out_parts), daemon=True),
                   threading.Thread(target=_drain, args=(process.stderr, err_parts), daemon=True)]
        for reader in readers:
            reader.start()
        _allow_foreground(process.pid)
        while process.poll() is None:
            time.sleep(PICK_POLL)
            if not keyboard:
                continue
            grace = time.monotonic() - started < PICK_GRACE
            # Na carência, um Enter repetido no menu é descartado sem eco.
            line = keyboard_line(typed, echo=not grace)
            if grace:
                typed.clear()
            elif line is not None:
                _stop(process)
                return Pick("interrupted", line)
        for reader in readers:
            reader.join(PICK_DRAIN)
        if keyboard:
            discard_typeahead(typed)
    except KeyboardInterrupt:
        _stop(process)
        return Pick("interrupted")
    except BaseException:
        _stop(process)
        raise
    out = b"".join(out_parts)
    err = b"".join(err_parts)
    elapsed = time.monotonic() - started
    code = process.returncode
    if code == 0:
        if command.name == "tk":
            text = out.split(b"\0", 1)[0] if b"\0" in out else b""
        else:
            text = out[:-1] if out.endswith(b"\n") else out
            text = text[:-1] if text.endswith(b"\r") else text
        path = os.fsdecode(text)
        return Pick("ok", path) if path.strip() else Pick("unavailable")
    if command.name == "osascript":
        return Pick("cancel") if code == 1 and b"-128" in err else Pick("unavailable")
    # zenity e kdialog também devolvem 1 quando não conseguem abrir a janela.
    # Nesses casos a saída é imediata ou informa a falha de conexão com a tela.
    failed = any(text in err.lower() for text in (b"open display", b"connect to display"))
    if code == 1 and elapsed >= PICK_MIN_CANCEL and not failed:
        return Pick("cancel")
    return Pick("unavailable")


def pick_path(folder: bool = False, start: Path | None = None, commands: list[PickerCommand] | None = None,
              keyboard: bool = False) -> Pick:
    """Tenta cada seletor até um deles abrir. Cancelar ou interromper encerra a busca."""
    if commands is None:
        commands = picker_commands(folder, start or downloads_dir())
    for command in commands:
        result = run_picker(command, keyboard)
        if result.status != "unavailable":
            return result
    return Pick("unavailable")


def picker_hint(platform: str = sys.platform) -> str:
    place = "no Dock" if platform == "darwin" else "na barra de tarefas"
    return (f"Abrindo o seletor. Se a janela não aparecer, procure-a {place} "
            "ou pressione Enter aqui para digitar o caminho.")
