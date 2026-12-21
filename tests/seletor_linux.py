"""Teste ponta a ponta do seletor no Linux, com terminal real e janelas reais.

Opcional e fora do unittest: precisa de uma sessão X (Xvfb serve) e de ferramentas que o
FollowLens não usa. Cada cenário abre zenity, kdialog ou o Tk, escolhe um ZIP ou uma pasta,
cancela, usa Enter e Ctrl+C no terminal e repete a seleção na mesma sessão.

    sudo apt install xvfb openbox xdotool xclip zenity kdialog python3-tk
    python3 -m pip install pexpect
    Xvfb :99 & DISPLAY=:99 openbox &
    DISPLAY=:99 python3 tests/seletor_linux.py            # todos os seletores
    DISPLAY=:99 python3 tests/seletor_linux.py zenity tk  # só alguns

FL_SCRIPT escolhe o script (padrão: followlens.py da raiz) e FL_PYTHON o interpretador.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

import pexpect

SCRIPT = os.environ.get("FL_SCRIPT", str(Path(__file__).resolve().parents[1] / "followlens.py"))
PYTHON = os.environ.get("FL_PYTHON", sys.executable)
DISPLAY = os.environ.get("DISPLAY", ":99")
RESULTS = []


def x(*args, check=False):
    return subprocess.run(["xdotool", *args], capture_output=True, text=True,
                          env={**os.environ, "DISPLAY": DISPLAY}, check=check).stdout.strip()


def wait_window(pattern="FollowLens", timeout=15.0):
    end = time.time() + timeout
    while time.time() < end:
        out = x("search", "--onlyvisible", "--name", pattern)
        if out:
            wid = out.splitlines()[-1]
            return wid, time.time() - (end - timeout)
        time.sleep(0.1)
    return None, timeout


def active_name():
    return x("getactivewindow", "getwindowname")


def fixture(base: Path) -> tuple[Path, Path]:
    lists = {
        "followers_1.json": [{"string_list_data": [{"value": f"seguidor_{i}", "href": f"https://www.instagram.com/seguidor_{i}", "timestamp": 1735689600 + i}]} for i in range(30)],
        "following.json": {"relationships_following": [{"title": f"seguidor_{i}", "string_list_data": [{"href": f"https://www.instagram.com/_u/seguidor_{i}", "timestamp": 1735689600}]} for i in range(0, 40, 2)]},
        "close_friends.json": [{"string_list_data": [{"value": "amiga.teste"}]}],
        "pending_follow_requests.json": [],
    }
    folder = base / "Exportação extraída (1)" / "connections" / "followers_and_following"
    folder.mkdir(parents=True)
    zpath = base / "Minhas exportações ç" / "instagram-conta.teste-2026-12-01-xyz.zip"
    zpath.parent.mkdir(parents=True)
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for name, value in lists.items():
            data = json.dumps(value).encode()
            z.writestr("connections/followers_and_following/" + name, data)
            (folder / name).write_bytes(data)
    return zpath, folder


def spawn(cwd, env_extra=None, args=("--simples",), python=PYTHON):
    env = {k: v for k, v in os.environ.items()}
    env.update({"DISPLAY": DISPLAY, "COLUMNS": "100", "LINES": "40", "TERM": "xterm-256color"})
    env.pop("NO_COLOR", None)
    if env_extra:
        for k, v in env_extra.items():
            if v is None:
                env.pop(k, None)
            else:
                env[k] = v
    child = pexpect.spawn(python, ["-I", "-B", "-X", "utf8", SCRIPT, *args], cwd=str(cwd), env=env,
                          encoding="utf-8", timeout=20, dimensions=(40, 100))
    return child


def choose_in_dialog(wid, path: Path, kind: str):
    x("windowactivate", "--sync", wid)
    time.sleep(0.4)
    if kind == "zenity":
        # O GTK completa o caminho enquanto o xdotool digita. Colar evita a mistura.
        subprocess.run(["xclip", "-selection", "clipboard"], input=str(path).encode(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       env={**os.environ, "DISPLAY": DISPLAY}, timeout=5)
        x("key", "--clearmodifiers", "ctrl+l")
        time.sleep(0.3)
        x("key", "--clearmodifiers", "ctrl+a")
        x("key", "--clearmodifiers", "ctrl+v")
    elif kind == "tk":
        # O Tk 9 não recebe acentos digitados pelo xdotool. Colar preserva o caminho.
        subprocess.run(["xclip", "-selection", "clipboard"], input=str(path).encode(), stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, env={**os.environ, "DISPLAY": DISPLAY}, timeout=5)
        x("key", "--clearmodifiers", "ctrl+slash")
        x("key", "BackSpace")
        x("key", "--clearmodifiers", "ctrl+v")
    else:
        x("type", "--delay", "8", str(path))
    time.sleep(0.3)
    x("key", "Return")


def record(name, ok, detail=""):
    RESULTS.append((name, ok, detail))
    print(("PASS " if ok else "FAIL ") + name + (" · " + detail if detail else ""), flush=True)


def scenario_select(base, kind, env_extra, folder_mode=False, python=PYTHON, label=None, use_zip=True):
    zpath, folder = fixture(base)
    target = folder if folder_mode else zpath
    child = spawn(base, env_extra, python=python)
    name = label or f"{kind}:{'pasta' if folder_mode else 'zip'}"
    try:
        child.expect("Escolha uma opção")
        child.sendline("2" if folder_mode else "1")
        child.expect("Enter aqui")
        wid, took = wait_window()
        if not wid:
            record(name, False, "janela não apareceu")
            return
        act = active_name()
        choose_in_dialog(wid, target, kind)
        if kind == "tk" and folder_mode:
            # tk_chooseDirectory entra na pasta com Enter. Um segundo Enter confirma.
            time.sleep(0.6)
            if x("search", "--onlyvisible", "--name", "FollowLens"):
                x("key", "Return")
        idx = child.expect(["Relatório pronto", "Falha", pexpect.TIMEOUT], timeout=20)
        reports = list((folder if folder_mode else zpath.parent).glob("FollowLens-*.html"))
        ok = idx == 0 and len(reports) == 1
        record(name, ok, f"janela em {took:.1f}s, ativa={act[:40]!r}, relatórios={len(reports)}")
        child.expect("Escolha uma opção")
        child.sendline("0")
        child.expect(pexpect.EOF)
    except pexpect.ExceptionPexpect as exc:
        record(name, False, f"{type(exc).__name__}: {child.before[-300:]!r}")
    finally:
        child.close(force=True)


def scenario_cancel(base, kind, env_extra):
    fixture(base)
    child = spawn(base, env_extra)
    name = f"{kind}:cancelar volta ao menu"
    try:
        child.expect("Escolha uma opção")
        child.sendline("1")
        wid, took = wait_window()
        if not wid:
            record(name, False, "janela não apareceu")
            return
        time.sleep(0.8)
        x("windowactivate", "--sync", wid)
        x("key", "Escape")
        child.expect("Escolha uma opção", timeout=10)
        left = x("search", "--onlyvisible", "--name", "FollowLens")
        record(name, not left, f"janela em {took:.1f}s")
        child.sendline("0")
        child.expect(pexpect.EOF)
    except pexpect.ExceptionPexpect as exc:
        record(name, False, f"{type(exc).__name__}: {child.before[-300:]!r}")
    finally:
        child.close(force=True)


def scenario_ctrl_c(base, kind, env_extra):
    zpath, _ = fixture(base)
    child = spawn(base, env_extra)
    name = f"{kind}:Ctrl+C fecha seletor e aceita caminho"
    try:
        child.expect("Escolha uma opção")
        child.sendline("1")
        wid, took = wait_window()
        if not wid:
            record(name, False, "janela não apareceu")
            return
        time.sleep(0.5)
        child.sendintr()
        child.expect("Seletor fechado", timeout=10)
        child.expect("Caminho do ZIP")
        time.sleep(0.5)
        left = x("search", "--onlyvisible", "--name", "FollowLens")
        child.sendline(f'"{zpath}"')
        idx = child.expect(["Relatório pronto", "Falha", pexpect.TIMEOUT], timeout=20)
        record(name, idx == 0 and not left, f"janela fechada={not left}")
        child.expect("Escolha uma opção")
        child.sendline("0")
        child.expect(pexpect.EOF)
    except pexpect.ExceptionPexpect as exc:
        record(name, False, f"{type(exc).__name__}: {child.before[-300:]!r}")
    finally:
        child.close(force=True)


def scenario_enter(base, kind, env_extra):
    zpath, _ = fixture(base)
    child = spawn(base, env_extra)
    name = f"{kind}:Enter duplo não fecha; Enter depois fecha; caminho digitado"
    try:
        child.expect("Escolha uma opção")
        child.send("1\r\r")  # o segundo Enter simula a tecla pressionada duas vezes
        wid, took = wait_window()
        time.sleep(2.2)
        still = bool(x("search", "--onlyvisible", "--name", "FollowLens"))
        child.sendline("")
        child.expect("Seletor fechado", timeout=5)
        child.expect("Caminho do ZIP")
        closed = not x("search", "--onlyvisible", "--name", "FollowLens")
        child.sendline("")  # Enter vazio volta ao menu
        child.expect("Escolha uma opção")
        child.sendline("1")
        wid2, _ = wait_window()
        time.sleep(1.8)
        child.sendline(str(zpath))
        idx = child.expect(["Relatório pronto", "Falha", pexpect.TIMEOUT], timeout=15)
        closed2 = not x("search", "--onlyvisible", "--name", "FollowLens")
        ok = bool(wid) and still and closed and bool(wid2) and idx == 0 and closed2
        record(name, ok, f"resistiu ao Enter duplo={still}, fechou={closed}, digitado={idx == 0 and closed2}")
        child.expect("Escolha uma opção")
        child.sendline("0")
        child.expect(pexpect.EOF)
    except pexpect.ExceptionPexpect as exc:
        record(name, False, f"{type(exc).__name__}: {child.before[-300:]!r}")
    finally:
        child.close(force=True)


def scenario_repeat(base, kind, env_extra, rounds=5):
    zpath, _ = fixture(base)
    child = spawn(base, env_extra)
    name = f"{kind}:{rounds} seleções seguidas na mesma sessão"
    times = []
    try:
        child.expect("Escolha uma opção")
        child.sendline("1")
        for i in range(rounds):
            wid, took = wait_window()
            if not wid:
                record(name, False, f"rodada {i + 1}: janela não apareceu")
                return
            times.append(round(took, 2))
            choose_in_dialog(wid, zpath, kind)
            child.expect("Relatório pronto", timeout=20)
            child.expect("Escolha uma opção")
            child.sendline("r" if i < rounds - 1 else "0")
            if i < rounds - 1:
                child.expect("Escolha uma opção")
                child.sendline("1")
        child.expect(pexpect.EOF)
        n = len(list(zpath.parent.glob("FollowLens-*.html")))
        record(name, n == rounds, f"tempos até a janela={times}, relatórios={n}")
    except pexpect.ExceptionPexpect as exc:
        record(name, False, f"{type(exc).__name__}: {child.before[-300:]!r}")
    finally:
        child.close(force=True)


def scenario_no_display(base):
    zpath, _ = fixture(base)
    child = spawn(base, {"DISPLAY": None, "WAYLAND_DISPLAY": None})
    name = "sem tela:vai direto ao caminho digitado"
    try:
        child.expect("Escolha uma opção")
        t = time.time()
        child.sendline("1")
        child.expect("Seletor indisponível", timeout=5)
        took = time.time() - t
        child.expect("Caminho do ZIP")
        child.sendline(str(zpath))
        child.expect("Relatório pronto")
        child.expect("Escolha uma opção")
        child.sendline("")  # Enter tentaria abrir o navegador
        idx = child.expect(["Sem ambiente gráfico", pexpect.EOF, "Escolha uma opção"], timeout=5)
        record(name, took < 2 and idx == 0, f"fallback em {took:.2f}s, navegador evitado={idx == 0}")
        child.sendline("0")
        child.expect(pexpect.EOF)
    except pexpect.ExceptionPexpect as exc:
        record(name, False, f"{type(exc).__name__}: {child.before[-300:]!r}")
    finally:
        child.close(force=True)


def tool_path(*hide):
    """PATH sem zenity/kdialog: cria uma pasta com links para os demais executáveis usados."""
    d = Path(tempfile.mkdtemp(prefix="path-"))
    for tool in ("zenity", "kdialog", "xdg-open", "python3", "sh"):
        if tool in hide:
            continue
        found = shutil.which(tool)
        if found:
            (d / tool).symlink_to(found)
    return str(d)


def main():
    only = sys.argv[1:]
    suites = {
        "zenity": {"PATH": tool_path("kdialog"), "XDG_CURRENT_DESKTOP": "GNOME"},
        "kdialog": {"PATH": tool_path(), "XDG_CURRENT_DESKTOP": "KDE"},
        "tk": {"PATH": tool_path("zenity", "kdialog")},
    }
    for kind, env in suites.items():
        if only and kind not in only and "all" not in only:
            continue
        for fn in (lambda b, k=kind, e=env: scenario_select(b, k, e),
                   lambda b, k=kind, e=env: scenario_select(b, k, e, folder_mode=True),
                   lambda b, k=kind, e=env: scenario_cancel(b, k, e),
                   lambda b, k=kind, e=env: scenario_ctrl_c(b, k, e),
                   lambda b, k=kind, e=env: scenario_enter(b, k, e),
                   lambda b, k=kind, e=env: scenario_repeat(b, k, e)):
            with tempfile.TemporaryDirectory() as tmp:
                fn(Path(tmp))
            time.sleep(0.3)
    if not only or "nodisplay" in only or "all" in only:
        with tempfile.TemporaryDirectory() as tmp:
            scenario_no_display(Path(tmp))
    failed = [r for r in RESULTS if not r[1]]
    print(f"\n{len(RESULTS) - len(failed)}/{len(RESULTS)} cenários OK")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
