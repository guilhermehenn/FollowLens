"""Fluxo interativo e modo de linha de comando do FollowLens."""

from __future__ import annotations

import argparse
import errno
import os
import re
import shlex
import sys
import webbrowser
from datetime import date, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

from . import __version__
from .demo import DEMO_DAY, sample
from .model import ReportError
from .picker import Pick, downloads_dir, has_display, pick_path, picker_hint
from .profiles import handle
from .reader import FILE_RX, MAX_DEPTH, analyze
from .report import save_report
from .terminal import Terminal, console_colors, is_terminal, quick_edit_paused, safe_text


def parse_timezone(s: str) -> timezone | None:
    if s.lower() == "local":
        return None
    if s.upper() == "UTC":
        return timezone.utc
    m = re.fullmatch(r"([+-])([0-9]{2}):([0-9]{2})", s)
    if not m or int(m[2]) > 14 or int(m[3]) > 59 or (m[2] == "14" and m[3] != "00"):
        raise ReportError("Fuso inválido. Use local, UTC ou um deslocamento como --fuso=-03:00.")
    delta = timedelta(hours=int(m[2]), minutes=int(m[3]))
    return timezone(delta if m[1] == "+" else -delta)


def explain(exc: Exception) -> str:
    if isinstance(exc, ReportError):
        return str(exc)
    if isinstance(exc, MemoryError):
        return "Memória insuficiente. Tente uma exportação menor, com apenas as listas de conexões."
    if isinstance(exc, PermissionError):
        message = "Acesso negado. Confira a leitura do ZIP e a permissão de gravação no destino. Use -o para escolher outra pasta."
        if sys.platform == "darwin":
            message += (" No macOS, permita o acesso do Terminal à pasta em Ajustes do Sistema ›"
                        " Privacidade e Segurança › Arquivos e Pastas.")
        return message
    if isinstance(exc, FileNotFoundError):
        return "Arquivo ou pasta não encontrado. Confira o caminho informado."
    if isinstance(exc, OSError) and exc.errno == errno.ENOSPC:
        return "Não há espaço livre no disco de destino. Libere espaço ou use -o para gravar em outra pasta."
    if isinstance(exc, OSError) and exc.errno == errno.EROFS:
        return "O destino está em um disco somente leitura. Use -o para gravar em outra pasta."
    if isinstance(exc, OSError):
        return "Falha ao ler ou gravar o arquivo. Confira as permissões e o espaço disponível."
    return "Não foi possível usar o caminho ou os dados informados. Confira a exportação e os argumentos."


class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, "FollowLens | " + safe_text(message) + "\nUse --ajuda para consultar as opções.\n")


def input_path(value: str) -> Path:
    # Path("") representaria a pasta de trabalho, que não foi selecionada.
    if not value.strip():
        raise argparse.ArgumentTypeError("Informe o caminho do ZIP ou da pasta.")
    return Path(value)


def output_path(value: str) -> Path:
    if not value.strip() or os.path.basename(value) in ("", ".", ".."):
        raise argparse.ArgumentTypeError("Indique um arquivo .html, sem separador de pasta no final.")
    return Path(value)


def normalize_args(argv: list[str]) -> list[str]:
    """Aceita --fuso -03:00 sem que o argparse interprete o valor como uma opção."""
    normalized = []
    for index, arg in enumerate(argv):
        if arg == "--":
            normalized.extend(argv[index:])
            break
        if normalized and normalized[-1] == "--fuso" and re.fullmatch(r"-[0-9]+:[0-9]+", arg):
            normalized[-1] = "--fuso=" + arg
        else:
            normalized.append(arg)
    return normalized


def get_parser() -> Parser:
    parser = Parser(
        prog="followlens.py", add_help=False, allow_abbrev=False,
        description=f"FollowLens {__version__} · Relatórios locais de conexões do Instagram.",
        epilog="Sem argumentos, abre o menu. Experimente com --demo.",
    )
    if hasattr(parser, "color"):
        parser.color = False
    entry = parser.add_argument_group("Entrada")
    options = parser.add_argument_group("Opções")
    entry.add_argument("entrada", nargs="?", metavar="ZIP_OU_PASTA", type=input_path,
                        help="ZIP do Instagram ou pasta com as listas em JSON")
    options.add_argument("-o", "--saida", metavar="DESTINO.html", type=output_path,
                        help="escolhe o novo HTML, sem substituir arquivos")
    options.add_argument("--usuario", metavar="USUARIO", help="define o @ do cabeçalho")
    options.add_argument("--data", metavar="AAAA-MM-DD", help="define a data da exportação")
    options.add_argument("--fuso", metavar="FUSO", default="-03:00",
                        help="local, UTC ou ±HH:MM. Padrão UTC−03:00")
    options.add_argument("--pasta", action="store_true", help="abre o seletor de pastas")
    options.add_argument("--abrir", action="store_true", help="abre o relatório no navegador após salvar")
    options.add_argument("--demo", action="store_true", help="cria um relatório com dados fictícios")
    options.add_argument("--sem-cor", "--no-color", action="store_true", help="desliga as cores ANSI")
    options.add_argument("--simples", action="store_true", help="usa texto simples, sem cores ou ilustrações")
    options.add_argument("--versao", "--version", action="version", version="FollowLens " + __version__,
                        help="mostra a versão")
    options.add_argument("-h", "--help", "--ajuda", action="help", help="mostra esta ajuda")
    return parser


def clean_path(text: str) -> str:
    text = text.strip()
    # O PowerShell pode colar um caminho arrastado como & 'C:\pasta\arquivo.zip'.
    if text.startswith("& ") and len(text) > 4 and text[2] == text[-1] and text[2] in ("'", '"'):
        text = text[2:]
    if len(text) >= 2 and text[0] == text[-1] and text[0] in ("'", '"'):
        return text[1:-1]
    # Gerenciadores de arquivos do Linux podem colar o endereço file:// do item copiado.
    if text.casefold().startswith("file://") and "\n" not in text:
        url = urlsplit(text)
        if url.netloc in ("", "localhost"):
            from urllib.request import url2pathname  # Só aqui. Evita carregar o módulo na inicialização.
            local = url2pathname(url.path)
            if local:
                return local
    # Ao arrastar um arquivo, o terminal pode escapar espaços, parênteses e aspas.
    # Preserve caminhos literais e aceite somente um caminho, sem executar um shell.
    if os.name != "nt" and "\\" in text and not Path(text).exists():
        try:
            paths = shlex.split(text)
        except ValueError:
            return text
        if len(paths) == 1 and Path(paths[0]).expanduser().exists():
            return paths[0]
    return text


def choose_input(ui: Terminal, option: str, start: Path | None = None) -> Path | None:
    if option in ("1", "2"):
        console = ui.tty and is_terminal(sys.stdin)
        if has_display():
            ui.text(picker_hint(), "gray")
        try:
            with quick_edit_paused():
                result = pick_path(option == "2", start, keyboard=console)
        except KeyboardInterrupt:
            result = Pick("interrupted")
        if result.status == "ok":
            return Path(result.path)
        if result.status == "cancel":
            return None
        if result.status == "interrupted" and result.path:
            # O caminho foi digitado no terminal enquanto a janela estava aberta.
            option = result.path
        else:
            if result.status == "interrupted":
                ui.notice("Seletor fechado. Cole o caminho ou arraste o ZIP ou a pasta para esta janela.")
            else:
                ui.notice("Seletor indisponível neste ambiente. Cole o caminho ou arraste o ZIP ou a pasta para esta janela.")
            option = "3"
    elif option == "3":
        ui.text("Você também pode arrastar o ZIP ou a pasta para esta janela.", "gray")
    if option == "3":
        if not ui.tty or not is_terminal(sys.stdin):
            raise ReportError("Informe o caminho do ZIP ou da pasta na linha de comando. Use --ajuda.")
        option = ui.prompt("Caminho do ZIP ou da pasta", "Enter cancela")
    if not option or option == "0":
        return None
    text = clean_path(option)
    return input_path(text) if text.strip() else None


def show_file(path: Path, ui: Terminal) -> bool:
    if not has_display() and not os.environ.get("BROWSER"):
        # Sem tela, o Python tentaria um navegador de texto dentro deste terminal.
        ui.notice("Sem ambiente gráfico. Abra o arquivo HTML pelo caminho indicado acima.")
        return False
    try:
        if webbrowser.open_new_tab(path.as_uri()):
            return True
    except (webbrowser.Error, OSError):
        pass
    ui.notice("O navegador não abriu. Abra o arquivo HTML pelo caminho indicado acima.")
    return False


def parse_date(value: str | None) -> date | None:
    if value is None:
        return None
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ReportError("Informe a data no formato AAAA-MM-DD.")
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ReportError("Data inválida. Confira o ano, o mês e o dia.") from None


def generate(source: Path | None, ui: Terminal, output: Path | None, account: str,
             day: date | None, tz: timezone | None) -> Path:
    """Devolve só o caminho. O menu não retém os perfis da análise anterior."""
    demo = source is None
    if demo:
        ui.stage("Preparando exemplo…")
        data = sample()
        source = Path.cwd()
        account, day = "perfil.demo", DEMO_DAY
    else:
        source = source.expanduser().resolve()
        match = FILE_RX.fullmatch(source.name)
        depth = MAX_DEPTH
        if (match and match[3].lower() == "json" and source.is_file()
                and source.parent.name.casefold() == "followers_and_following"):
            # Quem escolhe followers_1.json quer as listas dessa pasta. Listas soltas em
            # outra pasta, como Downloads, podem ser de contas diferentes e continuam recusadas.
            ui.notice("Você escolheu uma das listas. O FollowLens vai ler as listas da mesma pasta.")
            source, depth = source.parent, 0
        ui.stage("Lendo a exportação…")
        data = analyze(source, depth)
    ui.stage("Gerando o HTML…")
    # Sem -o, uma pasta sem permissão de gravação não impede o relatório.
    alternatives = () if output else tuple(p for p in (downloads_dir(), safe_home()) if p)
    result = save_report(source, data, output, account, day, tz, demo, alternatives)
    if result.relocated:
        ui.notice("A pasta de origem não aceita gravação. O relatório foi salvo em outra pasta.")
    ui.summary(result, data, demo)
    return result.path


def safe_home() -> Path | None:
    try:
        return Path.home()
    except (KeyError, RuntimeError, OSError):
        return None


def repeat_analysis(ui: Terminal, path: Path, opened: bool) -> bool:
    while True:
        if not opened:
            ui.line(ui.key("Enter") + " Abrir relatório")
        ui.pair(ui.key("R") + " Nova análise", ui.key("0") + " Sair")
        choice = ui.prompt("Escolha uma opção", "Enter sai" if opened else "").casefold()
        if choice == "r":
            return True
        if choice in ("0", "q", "sair"):
            return False
        if choice == "":
            if opened or show_file(path, ui):
                return False
            ui.line(safe_text(path))
            ui.line()
            continue
        ui.notice("Opção inválida. Tente novamente.")


USER_ERRORS = (ReportError, OSError, ValueError, RuntimeError, MemoryError)


def run(args: argparse.Namespace, ui: Terminal) -> int:
    if args.demo and (args.entrada or args.pasta or args.usuario is not None or args.data is not None):
        raise ReportError("Use --demo sem ZIP, pasta, usuário ou data.")
    if args.entrada and args.pasta:
        raise ReportError("Use --pasta sem um caminho ou informe diretamente o diretório.")
    account = handle(args.usuario)
    if args.usuario is not None and not account:
        raise ReportError("Usuário inválido. Use apenas letras, números, pontos e sublinhados.")
    day = parse_date(args.data)
    tz = parse_timezone(args.fuso)
    console = ui.tty and is_terminal(sys.stdin)
    implicit_input = not (args.entrada or args.pasta or args.demo)
    if implicit_input and not console:
        raise ReportError("Informe um ZIP ou uma pasta. Use --ajuda para ver os argumentos.")
    interactive = implicit_input and args.saida is None
    last_folder: Path | None = None

    while True:
        ui.header()
        option = "2" if args.pasta else "1"
        if interactive:
            option = ui.menu()
            if option.casefold() in ("0", "q", "sair"):
                return 0
            if option == "?":
                ui.guide()
                if ui.prompt("Enter para voltar", "0 para sair").casefold() in ("0", "q", "sair"):
                    return 0
                continue
            if option.isdecimal() and option not in ("1", "2", "3", "4"):
                ui.notice("Escolha uma opção de 0 a 4.")
                continue
        try:
            source = args.entrada
            if source is None and not args.demo and option != "4":
                source = choose_input(ui, option, last_folder)
                if source is None:
                    if interactive:
                        continue
                    return 0
            with quick_edit_paused():
                path = generate(source, ui, args.saida, account, day, tz)
            if source is not None:
                # A próxima seleção começa na pasta da análise anterior.
                last_folder = path.parent
        except BrokenPipeError:
            raise
        except USER_ERRORS as exc:
            if not interactive:
                raise
            ui.error(explain(exc))
            if ui.prompt("Enter para voltar", "0 para sair").casefold() in ("0", "q", "sair"):
                return 2
            continue
        opened = args.abrir and show_file(path, ui)
        if not interactive:
            # A janela temporária do .bat fecharia antes de o usuário ler o caminho.
            if (args.entrada and args.abrir and not opened and console
                    and os.getenv("_FOLLOWLENS_DROP") == "1" and not os.getenv("CI")):
                ui.prompt("Pressione Enter para sair")
            return 0
        if not repeat_analysis(ui, path, opened):
            return 0


def run_cli(argv: list[str]) -> int:
    for io in (sys.stdout, sys.stderr):
        if hasattr(io, "reconfigure"):
            io.reconfigure(errors="replace")
    try:
        args = get_parser().parse_args(normalize_args(argv))
    finally:
        # --ajuda e --versao encerram o programa durante a análise dos argumentos.
        if sys.stdout is not None:
            sys.stdout.flush()
    ui = Terminal(plain=args.simples, no_color=args.sem_cor)
    with console_colors(ui.colors) as enabled:
        ui.colors = enabled
        try:
            return run(args, ui)
        except BrokenPipeError:
            raise
        except USER_ERRORS as exc:
            ui.error(explain(exc))
            return 2
        except KeyboardInterrupt:
            ui.line()
            ui.notice("Operação cancelada.")
            return 130


def main(argv: list[str] | None = None) -> int:
    try:
        return run_cli(sys.argv[1:] if argv is None else argv)
    except BrokenPipeError:
        # O consumidor encerrou a leitura. Evita outra falha no flush final do Python.
        with open(os.devnull, "w") as sink:
            os.dup2(sink.fileno(), sys.stdout.fileno())
        return 2
