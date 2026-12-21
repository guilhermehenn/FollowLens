"""Seletor de arquivo e pasta: ordem por sistema, retorno dos diálogos e Ctrl+C.

Nenhum teste abre uma janela real. Os diálogos são processos fictícios do próprio Python.
"""
import _thread
import errno
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = os.environ.get("FOLLOWLENS_SCRIPT")


def carregar():
    """Devolve os módulos usados, tanto no código-fonte quanto no script portátil."""
    if SCRIPT:
        spec = importlib.util.spec_from_file_location("followlens_portatil", Path(SCRIPT).resolve())
        modulo = importlib.util.module_from_spec(spec)
        # dataclasses consulta o módulo em sys.modules durante a definição das classes.
        sys.modules[spec.name] = modulo
        spec.loader.exec_module(modulo)
        return SimpleNamespace(picker=modulo, cli=modulo, report=modulo, terminal=modulo)
    sys.path.insert(0, str(ROOT / "src"))
    from followlens import cli, picker, report, terminal
    return SimpleNamespace(picker=picker, cli=cli, report=report, terminal=terminal)


M = carregar()
P = M.picker


def falso(codigo: str, nome: str = "falso") -> "P.PickerCommand":
    """Diálogo fictício: um Python curto que imita a saída de zenity, osascript ou Tk."""
    return P.PickerCommand(nome, [sys.executable, "-I", "-B", "-X", "utf8", "-c", codigo])


class OrdemDosSeletores(unittest.TestCase):
    def comandos(self, platform, env=None, existentes=("zenity", "kdialog", "osascript"), pasta=False,
                 python="python-teste"):
        which = lambda nome: f"/usr/bin/{nome}" if nome in existentes else None
        return P.picker_commands(pasta, Path("/inicio"), platform=platform, env=env or {},
                                 which=which, python=python)

    def test_macos_usa_dialogo_nativo_sem_pedir_automacao(self):
        comandos = self.comandos("darwin")
        self.assertEqual([c.name for c in comandos], ["osascript", "tk"])
        argv = comandos[0].argv
        self.assertEqual(argv[-3:], [P.PICK_TITLE_FILE, str(Path("/inicio")), "file"])
        script = "\n".join(argv[2:-3:2])
        self.assertIn("choose file", script)
        self.assertIn("activate", script)
        # Enviar eventos a outro aplicativo exigiria a permissão de Automação do macOS.
        self.assertNotIn("tell application", script)
        pasta = self.comandos("darwin", pasta=True)[0].argv
        self.assertEqual(pasta[-1], "folder")

    def test_macos_sem_osascript_tenta_tk(self):
        self.assertEqual([c.name for c in self.comandos("darwin", existentes=())], ["tk"])

    def test_windows_usa_tk_em_processo_separado(self):
        comandos = self.comandos("win32")
        self.assertEqual([c.name for c in comandos], ["tk"])
        self.assertEqual(comandos[0].argv[:6], ["python-teste", "-I", "-B", "-X", "utf8", "-c"])
        self.assertEqual(comandos[0].argv[-3:], ["file", P.PICK_TITLE_FILE, str(Path("/inicio"))])

    def test_linux_sem_tela_nao_tenta_janela(self):
        self.assertEqual(self.comandos("linux", env={}), [])
        self.assertEqual(self.comandos("linux", env={"WAYLAND_DISPLAY": "wayland-0"})[0].name, "zenity")

    def test_linux_prioriza_o_dialogo_da_area_de_trabalho(self):
        gnome = self.comandos("linux", env={"DISPLAY": ":0", "XDG_CURRENT_DESKTOP": "ubuntu:GNOME"})
        kde = self.comandos("linux", env={"DISPLAY": ":0", "XDG_CURRENT_DESKTOP": "KDE"})
        so_kde = self.comandos("linux", env={"DISPLAY": ":0"}, existentes=("kdialog",))
        self.assertEqual([c.name for c in gnome], ["zenity", "kdialog", "tk"])
        self.assertEqual([c.name for c in kde], ["kdialog", "zenity", "tk"])
        self.assertEqual([c.name for c in so_kde], ["kdialog", "tk"])
        self.assertEqual(self.comandos("linux", env={"DISPLAY": ":0"}, python="")[-1].name, "kdialog")

    def test_zenity_abre_dentro_da_pasta_inicial(self):
        arquivo = self.comandos("linux", env={"DISPLAY": ":0"})[0].argv
        self.assertIn("--filename=" + str(Path("/inicio")).rstrip("/") + "/ ", arquivo)
        self.assertIn("--file-filter=Exportação do Instagram (ZIP) | *.zip *.ZIP", arquivo)
        self.assertNotIn("--directory", arquivo)
        pasta = self.comandos("linux", env={"DISPLAY": ":0"}, pasta=True)[0].argv
        self.assertIn("--directory", pasta)
        self.assertIn("--title=" + P.PICK_TITLE_FOLDER, pasta)

    def test_ponte_de_acessibilidade_so_e_desligada_sem_sessao(self):
        sem = self.comandos("linux", env={"DISPLAY": ":0"})[0]
        com = self.comandos("linux", env={"DISPLAY": ":0", "DBUS_SESSION_BUS_ADDRESS": "unix:x"})[0]
        self.assertEqual(sem.env["NO_AT_BRIDGE"], "1")
        self.assertIsNone(com.env)

    def test_pasta_de_downloads_traduzida_do_xdg(self):
        with tempfile.TemporaryDirectory() as temp:
            casa = Path(temp)
            self.assertEqual(P.downloads_dir(casa, "linux"), casa)
            (casa / "Downloads").mkdir()
            self.assertEqual(P.downloads_dir(casa, "linux"), casa / "Downloads")
            (casa / "Transferências").mkdir()
            (casa / ".config").mkdir()
            (casa / ".config" / "user-dirs.dirs").write_text(
                '# comentário\nXDG_DOWNLOAD_DIR="$HOME/Transferências"\n', encoding="utf-8")
            with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": ""}):
                self.assertEqual(P.downloads_dir(casa, "linux"), casa / "Transferências")
                self.assertEqual(P.downloads_dir(casa, "darwin"), casa / "Downloads")

    def test_aviso_indica_onde_procurar(self):
        self.assertIn("Dock", P.picker_hint("darwin"))
        self.assertIn("barra de tarefas", P.picker_hint("win32"))
        self.assertIn("Enter aqui", P.picker_hint("linux"))


class RetornoDosDialogos(unittest.TestCase):
    def test_caminho_com_acentos_e_espacos(self):
        caminho = os.path.join(tempfile.gettempdir(), "Exportação (1)", "instagram çã.zip")
        codigo = f"import sys; sys.stdout.buffer.write({caminho!r}.encode('utf-8') + b'\\n')"
        self.assertEqual(P.run_picker(falso(codigo)), P.Pick("ok", caminho))

    def test_protocolo_do_tk_termina_em_nulo(self):
        codigo = "import sys; sys.stdout.buffer.write(b'/pasta/com\\nquebra.zip\\0')"
        self.assertEqual(P.run_picker(falso(codigo, "tk")), P.Pick("ok", "/pasta/com\nquebra.zip"))
        self.assertEqual(P.run_picker(falso("print('/sem/terminador')", "tk")).status, "unavailable")

    def test_cancelamento_e_falha_ao_abrir(self):
        lento = "import sys, time; time.sleep(0.7); sys.exit(1)"
        self.assertEqual(P.run_picker(falso(lento)).status, "cancel")
        self.assertEqual(P.run_picker(falso(lento, "tk")).status, "cancel")
        self.assertEqual(P.run_picker(falso("import sys; sys.exit(1)")).status, "unavailable")
        sem_tela = ("import sys, time; time.sleep(0.7); "
                    "sys.stderr.write('Gtk-WARNING: Failed to open display'); sys.exit(1)")
        self.assertEqual(P.run_picker(falso(sem_tela)).status, "unavailable")
        self.assertEqual(P.run_picker(falso("import sys; sys.exit(3)", "tk")).status, "unavailable")
        self.assertEqual(P.run_picker(falso("print('')")).status, "unavailable")
        inexistente = P.PickerCommand("zenity", [os.path.join(tempfile.gettempdir(), "nao-existe-fl")])
        self.assertEqual(P.run_picker(inexistente).status, "unavailable")

    def test_seletor_que_quebra_ou_devolve_lixo(self):
        # No Windows, abort() pode abrir o relatório de erros e travar a automação.
        quebra = "import os; os._exit(-1073741819)" if os.name == "nt" else "import os; os.abort()"
        self.assertEqual(P.run_picker(falso(quebra)).status, "unavailable")
        self.assertEqual(P.run_picker(falso(quebra, "tk")).status, "unavailable")
        enorme = "import sys; sys.stdout.write('x' * 5_000_000)"
        resultado = P.run_picker(falso(enorme))
        self.assertEqual((resultado.status, len(resultado.path)), ("ok", 5_000_000))
        if os.name != "nt":
            # Bytes que não formam UTF-8 voltam ao mesmo nome de arquivo do disco.
            lixo = "import sys; sys.stdout.buffer.write(b'/tmp/nome-\\xff\\xfe.zip\\n')"
            resultado = P.run_picker(falso(lixo))
            self.assertEqual(os.fsencode(resultado.path), b"/tmp/nome-\xff\xfe.zip")

    def test_osascript_distingue_cancelar_de_erro(self):
        cancelou = "import sys; sys.stderr.write('execution error: User canceled. (-128)'); sys.exit(1)"
        erro = "import sys; sys.stderr.write('execution error: (-1743)'); sys.exit(1)"
        self.assertEqual(P.run_picker(falso(cancelou, "osascript")).status, "cancel")
        self.assertEqual(P.run_picker(falso(erro, "osascript")).status, "unavailable")

    def test_ctrl_c_encerra_o_seletor_sem_esperar_a_janela(self):
        with tempfile.TemporaryDirectory() as temp:
            marca = Path(temp) / "ainda-vivo"
            codigo = f"import time, pathlib; time.sleep(2.5); pathlib.Path({str(marca)!r}).touch()"
            timer = threading.Timer(0.6, _thread.interrupt_main)
            inicio = time.monotonic()
            timer.start()
            try:
                resultado = P.run_picker(falso(codigo))
            finally:
                timer.cancel()
            self.assertEqual(resultado.status, "interrupted")
            self.assertLess(time.monotonic() - inicio, 2.0)
            time.sleep(2.8)
            self.assertFalse(marca.exists(), "o processo do seletor continuou vivo")

    def test_ctrl_c_nao_depende_do_prazo_do_subprocess(self):
        # No Windows, o Python 3.10 transforma o prazo vencido de communicate ou wait
        # em espera sem fim quando o Ctrl+C chega. A espera do seletor não usa esse caminho.
        original = subprocess.Popen._wait

        def como_no_python_310(processo, timeout):
            return original(processo, None if timeout is not None and timeout < 0 else timeout)

        with mock.patch.object(subprocess.Popen, "_wait", como_no_python_310), \
                mock.patch.object(subprocess.Popen, "communicate",
                                  side_effect=AssertionError("communicate durante a espera do seletor")):
            self.test_ctrl_c_encerra_o_seletor_sem_esperar_a_janela()

    def test_enter_no_terminal_fecha_o_seletor_depois_da_carencia(self):
        linhas = iter([""] * 1000)
        espera = "import time; time.sleep(20)"
        with mock.patch.object(P, "keyboard_line", lambda buffer, echo: next(linhas)):
            inicio = time.monotonic()
            resultado = P.run_picker(falso(espera), keyboard=True)
            tempo = time.monotonic() - inicio
        self.assertEqual(resultado, P.Pick("interrupted", ""))
        # Um Enter repetido no menu não fecha a janela recém-aberta.
        self.assertGreaterEqual(tempo, P.PICK_GRACE)
        self.assertLess(tempo, P.PICK_GRACE + 3)
        with mock.patch.object(P, "keyboard_line", lambda buffer, echo: "/caminho/digitado.zip"):
            self.assertEqual(P.run_picker(falso(espera), keyboard=True),
                             P.Pick("interrupted", "/caminho/digitado.zip"))
        with mock.patch.object(P, "keyboard_line", lambda buffer, echo: self.fail("teclado lido sem permissão")):
            self.assertEqual(P.run_picker(falso("print('/a.zip')")), P.Pick("ok", "/a.zip"))

    def test_console_do_windows_monta_a_linha_com_eco(self):
        buffer, tela = [], []
        teclas = list("C:\\x.zip") + ["\b", "\b", "\xe0", "K", "i", "p"]
        self.assertIsNone(P.console_keys(teclas, buffer, tela.append))
        self.assertEqual("".join(buffer), "C:\\x.zip")
        self.assertEqual(P.console_keys(["\r"], buffer, tela.append), "C:\\x.zip")
        self.assertEqual(buffer, [])
        self.assertIn("\b \b", tela)
        self.assertEqual(P.console_keys(["\r"], [], None), "")
        self.assertIsNone(P.console_keys(["\x1b", "\x03"], buffer))

    def test_pasta_de_downloads_existe(self):
        pasta = P.downloads_dir()
        self.assertTrue(pasta is None or pasta.is_dir(), pasta)

    def test_tenta_o_proximo_seletor_so_quando_o_anterior_nao_abre(self):
        ok = falso("print('/escolhido.zip')")
        indisponivel = falso("import sys; sys.exit(2)")
        cancelado = falso("import sys, time; time.sleep(0.7); sys.exit(1)")
        self.assertEqual(P.pick_path(commands=[indisponivel, ok]), P.Pick("ok", "/escolhido.zip"))
        self.assertEqual(P.pick_path(commands=[cancelado, ok]).status, "cancel")
        self.assertEqual(P.pick_path(commands=[]).status, "unavailable")


FALSO_TK = r'''
import os, sys, types
chamadas = []
class TclError(Exception):
    pass
class Tk:
    def __init__(self):
        if os.environ.get("FALHA_TK"):
            raise TclError("sem tela")
    def winfo_pointerxy(self):
        chamadas.append("ponteiro")
        return (-1, -1) if os.environ.get("SEM_PONTEIRO") else (400, 300)
    def __getattr__(self, nome):
        def registrar(*args, **kwargs):
            chamadas.append(nome)
            return 800
        return registrar
def escolher(**opcoes):
    chamadas.append("dialogo:" + str(opcoes.get("initialdir")))
    sys.stderr.write(" ".join(chamadas))
    return os.environ.get("ESCOLHA", "")
filedialog = types.SimpleNamespace(askopenfilename=escolher, askdirectory=escolher)
sys.modules["tkinter"] = types.SimpleNamespace(Tk=Tk, TclError=TclError, filedialog=filedialog)
sys.modules["tkinter.filedialog"] = filedialog
'''


class ScriptDoTk(unittest.TestCase):
    """Executa o script real do Tk com uma biblioteca falsa, inclusive no Windows e no macOS."""

    def executar(self, escolha="", pasta=False, **env):
        comando = [sys.executable, "-I", "-B", "-X", "utf8", "-c", FALSO_TK + P.PICK_TK_SCRIPT,
                   "folder" if pasta else "file", P.PICK_TITLE_FILE, "/inicio"]
        return subprocess.run(comando, capture_output=True, timeout=30,
                              env={**os.environ, "ESCOLHA": escolha, **env})

    def test_devolve_o_caminho_e_prepara_a_janela_dona(self):
        resultado = self.executar("/tmp/exportação.zip")
        self.assertEqual(resultado.returncode, 0, resultado.stderr)
        self.assertEqual(resultado.stdout, "/tmp/exportação.zip".encode("utf-8") + b"\0")
        chamadas = resultado.stderr.decode()
        self.assertIn("dialogo:/inicio", chamadas)
        self.assertIn("lift", chamadas)
        if os.name == "nt":
            self.assertIn("ponteiro", chamadas)
            self.assertIn("geometry", chamadas)
            self.assertNotIn("withdraw", chamadas)
            self.assertEqual(self.executar("/x.zip", SEM_PONTEIRO="1").returncode, 0)
        else:
            self.assertIn("withdraw", chamadas)

    def test_cancelar_e_tk_indisponivel(self):
        self.assertEqual(self.executar("").returncode, 1)
        self.assertEqual(self.executar("x", FALHA_TK="1").returncode, 3)
        self.assertEqual(self.executar("/pasta", pasta=True).returncode, 0)


class Terminal(io.StringIO):
    def isatty(self):
        return True


class FluxoDoMenu(unittest.TestCase):
    """Usa o fluxo real do menu, com o seletor trocado por respostas fixas."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.pasta = Path(temp.name) / "followers_and_following"
        self.pasta.mkdir()
        (self.pasta / "followers_1.json").write_text('["seguidor_a", "mutuo"]', encoding="utf-8")
        (self.pasta / "following.json").write_text('["mutuo"]', encoding="utf-8")

    def menu(self, entradas, respostas):
        chamadas = []

        def seletor(folder=False, start=None, commands=None, keyboard=False):
            chamadas.append((folder, start, keyboard))
            resposta = respostas.pop(0)
            if isinstance(resposta, BaseException):
                raise resposta
            return resposta

        tela = Terminal()
        with mock.patch.object(M.cli, "pick_path", seletor), \
                mock.patch.object(M.cli, "show_file", lambda path, ui: False), \
                mock.patch.object(M.cli, "has_display", lambda: True), \
                mock.patch.object(sys, "stdin", Terminal(entradas)), \
                mock.patch.object(M.cli, "is_terminal", lambda stream: True), \
                mock.patch.dict(os.environ, {"COLUMNS": "80", "NO_COLOR": "1"}):
            ui = M.terminal.Terminal(plain=True, output=tela)
            ui.tty = True
            args = M.cli.get_parser().parse_args([])
            with redirect_stdout(tela), redirect_stderr(tela):
                codigo = M.cli.run(args, ui)
        return codigo, tela.getvalue(), chamadas

    def test_selecao_gera_relatorio_e_lembra_a_pasta(self):
        codigo, tela, chamadas = self.menu("1\nr\n1\n0\n", [P.Pick("ok", str(self.pasta)), P.Pick("cancel")])
        self.assertEqual(codigo, 0)
        self.assertIn("Enter aqui", tela)
        self.assertEqual(tela.count("Relatório pronto"), 1)
        self.assertTrue(chamadas[0][2], "o terminal interativo deve poder fechar o seletor")
        self.assertEqual(len(list(self.pasta.glob("FollowLens-*.html"))), 1)
        self.assertEqual(chamadas[1][1].resolve(), self.pasta.resolve())

    def test_ctrl_c_no_seletor_pede_o_caminho(self):
        for resposta in (P.Pick("interrupted"), KeyboardInterrupt()):
            with self.subTest(resposta=type(resposta).__name__):
                codigo, tela, _ = self.menu(f"1\n'{self.pasta}'\n0\n", [resposta])
                self.assertEqual(codigo, 0)
                self.assertIn("Seletor fechado", tela)
                self.assertIn("Relatório pronto", tela)

    def test_caminho_digitado_com_o_seletor_aberto(self):
        codigo, tela, _ = self.menu("1\n0\n", [P.Pick("interrupted", str(self.pasta))])
        self.assertEqual(codigo, 0)
        self.assertNotIn("Seletor fechado", tela)
        self.assertIn("Relatório pronto", tela)

    def test_lista_solta_fora_da_pasta_oficial_continua_recusada(self):
        solta = Path(self.pasta).parent / "Downloads"
        solta.mkdir()
        (solta / "followers_1.json").write_text('["conta_a"]', encoding="utf-8")
        (solta / "following.json").write_text('["conta_b"]', encoding="utf-8")
        codigo, tela, _ = self.menu("1\n0\n", [P.Pick("ok", str(solta / "followers_1.json"))])
        self.assertEqual(codigo, 2)
        self.assertNotIn("uma das listas", tela)
        self.assertEqual(list(solta.glob("FollowLens-*.html")), [])

    def test_seletor_indisponivel_aceita_caminho_arrastado(self):
        codigo, tela, _ = self.menu(f"2\n{self.pasta.as_uri()}\n0\n", [P.Pick("unavailable")])
        self.assertEqual(codigo, 0)
        self.assertIn("arraste", tela)
        self.assertIn("Relatório pronto", tela)

    def test_lista_escolhida_usa_so_a_pasta_dela(self):
        # Outra exportação em uma subpasta não pode substituir a lista que a pessoa escolheu.
        outra = self.pasta / "antiga" / "followers_and_following"
        outra.mkdir(parents=True)
        (outra / "followers_1.json").write_text('["nao_incluir"]', encoding="utf-8")
        lista = self.pasta / "followers_1.json"
        codigo, tela, _ = self.menu("1\n0\n", [P.Pick("ok", str(lista))])
        self.assertEqual(codigo, 0, tela)
        self.assertIn("uma das listas", tela)
        relatorios = list(self.pasta.glob("FollowLens-*.html"))
        self.assertEqual(len(relatorios), 1)
        html = relatorios[0].read_text(encoding="utf-8")
        self.assertIn("seguidor_a", html)
        self.assertNotIn("nao_incluir", html)


class CaminhosColados(unittest.TestCase):
    def test_formas_comuns_de_colar_ou_arrastar(self):
        with tempfile.TemporaryDirectory() as temp:
            pasta = Path(temp) / "Exportação (1)"
            pasta.mkdir()
            limpo = M.cli.clean_path
            self.assertEqual(limpo(f'  "{pasta}"  '), str(pasta))
            self.assertEqual(limpo(f"& '{pasta}'"), str(pasta))
            self.assertEqual(Path(limpo(pasta.as_uri())), pasta)
            self.assertEqual(limpo("file://servidor/compartilhado"), "file://servidor/compartilhado")


class GravacaoAlternativa(unittest.TestCase):
    def test_pasta_sem_permissao_usa_alternativa(self):
        with tempfile.TemporaryDirectory() as temp:
            origem, alternativa = Path(temp) / "origem", Path(temp) / "Downloads"
            origem.mkdir()
            alternativa.mkdir()
            real = M.report.create_file

            def criar(destino, pedido):
                if destino.parent == origem:
                    raise PermissionError(errno.EACCES, "negado")
                return real(destino, pedido)

            with mock.patch.object(M.report, "create_file", criar):
                caminho, stream, mudou = M.report.writable_target(origem, "r.html", None, (origem, alternativa))
                stream.close()
                self.assertTrue(mudou)
                self.assertEqual(caminho.parent, alternativa)
                with self.assertRaises(PermissionError):
                    M.report.writable_target(origem, "r.html", origem / "x.html", (alternativa,))
                with self.assertRaises(PermissionError):
                    M.report.writable_target(origem, "r.html", None, ())

    def test_disco_somente_leitura_tambem_muda_de_pasta(self):
        with tempfile.TemporaryDirectory() as temp:
            origem, alternativa = Path(temp) / "origem", Path(temp) / "casa"
            origem.mkdir()
            alternativa.mkdir()
            real = M.report.create_file

            def criar(destino, pedido):
                if destino.parent == origem:
                    raise OSError(errno.EROFS, "somente leitura")
                return real(destino, pedido)

            with mock.patch.object(M.report, "create_file", criar):
                caminho, stream, mudou = M.report.writable_target(origem, "r.html", None, (alternativa,))
                stream.close()
            self.assertTrue(mudou)
            self.assertEqual(caminho.parent, alternativa)


class AmbienteSemTela(unittest.TestCase):
    @unittest.skipIf(sys.platform in ("win32", "darwin"), "Só o Linux pode rodar sem sessão gráfica")
    def test_navegador_nao_e_aberto_dentro_do_terminal(self):
        tela = Terminal()
        ui = M.terminal.Terminal(plain=True, output=tela)
        with mock.patch.dict(os.environ, {}, clear=False) as ambiente, \
                mock.patch("webbrowser.open_new_tab") as abrir:
            for nome in ("DISPLAY", "WAYLAND_DISPLAY", "BROWSER"):
                ambiente.pop(nome, None)
            self.assertFalse(M.cli.show_file(Path(tempfile.gettempdir()) / "r.html", ui))
            abrir.assert_not_called()
        self.assertIn("Sem ambiente gráfico", tela.getvalue())

    def test_pausa_da_edicao_rapida_nunca_falha(self):
        with M.terminal.quick_edit_paused():
            pass


@unittest.skipIf(os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0),
                 "Permissões POSIX de um usuário comum")
class SubpastaProtegida(unittest.TestCase):
    def test_subpasta_sem_permissao_nao_impede_a_leitura(self):
        with tempfile.TemporaryDirectory() as temp:
            raiz = Path(temp) / "exportacao"
            lista = raiz / "connections" / "followers_and_following"
            lista.mkdir(parents=True)
            (lista / "close_friends.json").write_text(json.dumps(["amiga"]), encoding="utf-8")
            protegida = raiz / "protegida"
            protegida.mkdir()
            protegida.chmod(0)
            try:
                script = SCRIPT or str(ROOT / "followlens.py")
                resultado = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", script, str(raiz)],
                                           capture_output=True, encoding="utf-8", timeout=30,
                                           stdin=subprocess.DEVNULL)
            finally:
                protegida.chmod(0o700)
            self.assertEqual(resultado.returncode, 0, resultado.stderr)
            self.assertEqual(len(list(raiz.glob("FollowLens-*.html"))), 1)


if __name__ == "__main__":
    unittest.main()
