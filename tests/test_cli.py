"""Testes da CLI pública nas distribuições modular e portátil."""
import base64
import hashlib
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = Path(os.environ.get("FOLLOWLENS_SCRIPT", ROOT / "followlens.py")).resolve()

# Um erro na detecção do terminal nunca deve abrir uma janela real nos testes.
# O seletor roda em outro processo. Bloquear Popen também impede zenity, kdialog e osascript.
SEM_SELETOR = """
import subprocess, sys, types
def seletor_inesperado(*args, **kwargs):
    raise AssertionError("Tentativa de abrir o seletor durante o teste")
sys.modules["tkinter"] = types.SimpleNamespace(
    Tk=seletor_inesperado, TclError=RuntimeError, filedialog=types.SimpleNamespace(
        askopenfilename=seletor_inesperado, askdirectory=seletor_inesperado,
    ),
)
subprocess.Popen = seletor_inesperado
"""


class TesteCLI(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.work = Path(pasta.name) / "Conexões & perfis"
        self.work.mkdir()

    def executar(self, *args, status=0):
        result = subprocess.run(
            [sys.executable, "-I", "-B", "-X", "utf8", str(SCRIPT), *args],
            cwd=self.work, stdin=subprocess.DEVNULL, timeout=30, capture_output=True,
            encoding="utf-8", env={**os.environ, "NO_COLOR": "1"},
        )
        self.assertEqual(result.returncode, status, result.stdout + result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertNotIn("\033", result.stdout + result.stderr)
        return result

    def executar_menu(self, entradas, *opcoes, arrastado=False, abriu=False, ci=False):
        # A tela e a geração são as mesmas da aplicação. Só o teclado e o
        # retorno do navegador são controlados para rodar também no Windows.
        driver = SEM_SELETOR + """
import io, os, runpy, sys, webbrowser
from pathlib import Path

class Tela(io.StringIO):
    def isatty(self):
        return True

real = sys.stdout
sys.stdin = Tela(sys.stdin.read())
sys.stdout = Tela()
sys.argv = sys.argv[1:]
sys.path.insert(0, str(Path(sys.argv[0]).parent / 'src'))
def abrir(url):
    print('tentativa de abertura')
    return os.environ.get('TESTE_ABRIU') == '1'
webbrowser.open_new_tab = abrir
try:
    runpy.run_path(sys.argv[0], run_name='__main__')
finally:
    real.write(sys.stdout.getvalue())
"""
        cmd = [sys.executable, "-I", "-B", "-X", "utf8", "-c", driver, str(SCRIPT), "--simples", *opcoes]
        env = {**os.environ, "COLUMNS": "80", "TESTE_ABRIU": str(int(abriu))}
        # O navegador é simulado. No Linux sem tela, o programa nem tentaria abri-lo.
        env.setdefault("DISPLAY", ":0")
        env.pop("CI", None)
        env.pop("_FOLLOWLENS_DROP", None)
        if ci:
            env["CI"] = "true"
        if arrastado:
            env["_FOLLOWLENS_DROP"] = "1"
        result = subprocess.run(cmd, cwd=self.work, input=entradas, timeout=20,
                                capture_output=True, encoding="utf-8", env=env)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stderr, "")
        return result.stdout

    def test_menu_orienta_sobre_formato_e_retorna_da_ajuda(self):
        tela = self.executar_menu("?\n\n0\n")
        self.assertIn("Enter seleciona o ZIP", tela)
        self.assertIn("JSON", tela)
        self.assertIn("todo o período", tela)
        self.assertEqual(tela.count("Origem dos dados"), 2)
        self.assertFalse(list(self.work.iterdir()))

    def test_menu_permite_repetir_abertura_sem_duplicar_relatorio(self):
        for opcao, caminho in (([], "4\n\n\n0\n"), (["--abrir"], "4\n\n0\n")):
            with self.subTest(opcao=opcao):
                tela = self.executar_menu(caminho, *opcao)
                self.assertEqual(tela.count("tentativa de abertura"), 2)
                self.assertIn("O navegador não abriu", tela)
                self.assertEqual(len(list(self.work.glob("*.html"))), 1)
                (self.work / "FollowLens-Demo.html").unlink()

    def test_arrastar_arquivo_so_aguarda_em_falha_interativa_do_navegador(self):
        (self.work / "close_friends.json").write_text('["perfil"]', encoding="utf-8")
        for arrastado, abriu, ci, espera in [
            (True, False, False, True), (True, True, False, False),
            (False, False, False, False), (True, False, True, False),
        ]:
            with self.subTest(arrastado=arrastado, abriu=abriu, ci=ci):
                tela = self.executar_menu("\n", "--abrir", "--", ".", arrastado=arrastado,
                                          abriu=abriu, ci=ci)
                self.assertEqual(tela.count("tentativa de abertura"), 1)
                self.assertEqual("O navegador não abriu" in tela, not abriu)
                self.assertEqual("Pressione Enter para sair" in tela, espera)
                self.assertIn("Relatório pronto", tela)
        self.assertEqual(len(list(self.work.glob("*.html"))), 4)

    @unittest.skipUnless(os.name == "posix", "Caminho arrastado em um terminal POSIX")
    def test_menu_aceita_caminho_escapado_e_preserva_o_literal(self):
        pasta = self.work / "Exemplo (1)"
        pasta.mkdir()
        (pasta / "close_friends.json").write_text('["amiga"]', encoding="utf-8")
        texto = self.executar_menu("3\nExemplo\\ \\(1\\)\n0\n")
        self.assertIn("Relatório pronto", texto)
        self.assertEqual(len(list(pasta.glob("*.html"))), 1)
        literal = self.work / r"Exemplo\ \(1\)"
        literal.mkdir()
        (literal / "close_friends.json").write_text('["amiga"]', encoding="utf-8")
        self.executar_menu("3\n" + literal.name + "\n0\n")
        self.assertEqual(len(list(literal.glob("*.html"))), 1)

    def test_data_de_geracao_e_de_exportacao_no_terminal_e_html(self):
        (self.work / "close_friends.json").write_text("[]", encoding="utf-8")
        for label, args in [("Gerado em", []), ("Exportação de", ["--data", "2026-05-12"])]:
            with self.subTest(label=label):
                caminho = self.work / (label + ".html")
                saida = self.executar(".", "-o", caminho.name, *args)
                self.assertIn(label, saida.stdout)
                html = caminho.read_text(encoding="utf-8")
                self.assertIn(f'<span class="label-date">{label} </span>', html)
                self.assertIn("todas as listas, mesmo com filtros", html)

    def test_versao(self):
        self.assertEqual(self.executar("--versao").stdout.strip(), "FollowLens 1.1.6")

    def test_ajuda(self):
        text = self.executar("--ajuda").stdout
        for option in ("--demo", "--abrir", "--pasta", "--fuso", "--simples", "--sem-cor"):
            self.assertIn(option, text)
        self.assertEqual(list(self.work.iterdir()), [])

    def test_sem_entrada_redirecionada(self):
        self.conferir_sem_entrada()

    def conferir_sem_entrada(self, *args, simular="", stdin=subprocess.DEVNULL):
        driver = SEM_SELETOR + """
import io, runpy
class TerminalVirtual(io.StringIO):
    def isatty(self):
        return True
sys.argv = sys.argv[1:]
""" + simular + "\nrunpy.run_path(sys.argv[0], run_name='__main__')"
        result = subprocess.run(
            [sys.executable, "-I", "-B", "-X", "utf8", "-c", driver, str(SCRIPT), *args],
            cwd=self.work, stdin=stdin, capture_output=True, timeout=15, encoding="utf-8",
        )
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("Informe um ZIP", result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertEqual(list(self.work.iterdir()), [])

    def test_saida_capturada_impede_seletor_mesmo_se_entrada_parece_terminal(self):
        # No Windows, isatty() pode retornar True para o dispositivo NUL.
        for args in ((), ("--abrir",), ("-o", "teste.html")):
            with self.subTest(args=args):
                self.conferir_sem_entrada(*args, simular="sys.stdin = TerminalVirtual()")

    def test_entrada_nula_impede_menu_mesmo_com_saida_interativa(self):
        self.conferir_sem_entrada(simular="sys.stdout = TerminalVirtual()")

    def test_entrada_por_pipe_nao_abre_seletor(self):
        self.conferir_sem_entrada(stdin=subprocess.PIPE)

    def test_demo_sem_conexoes_externas(self):
        dest = "Meu relatório de teste.html"
        result = self.executar("--demo", "--simples", "-o", dest)
        self.assertIn("Demonstração pronta", result.stdout)
        self.assertIn(dest, result.stdout)
        html = (self.work / dest).read_text(encoding="utf-8")
        self.assertIn('name="generator" content="FollowLens 1.1.6"', html)
        self.assertIn("perfis são fictícios", html)
        self.assertNotIn('<a class="profile"', html)
        self.assertNotRegex(html, r'(?:src|href)="https?://')
        self.assertEqual(re.findall(r'<span class="amount">([^<]+)</span>', html),
                         ["166", "42", "36", "5"])
        self.assertEqual(html.count('<li data-u='), 249)

    def test_hash_do_script_corresponde_ao_html(self):
        self.executar("--demo")
        html = (self.work / "FollowLens-Demo.html").read_text(encoding="utf-8")
        scripts = re.findall(r"<script>(.*?)</script>", html, re.S)
        self.assertEqual(len(scripts), 1)
        digest = base64.b64encode(hashlib.sha256(scripts[0].encode("utf-8")).digest())
        self.assertIn("script-src 'sha256-" + digest.decode("ascii") + "'", html)
        self.assertIn("connect-src 'none'", html)

    def test_demo_numera_copias(self):
        path = self.work / "FollowLens-Demo.html"
        path.write_bytes(b"anterior")
        self.executar("--demo", "--sem-cor")
        self.assertEqual(path.read_bytes(), b"anterior")
        self.assertTrue((self.work / "FollowLens-Demo-2.html").exists())

    def test_saida_explicita_existente(self):
        path = self.work / "relatorio.html"
        path.write_bytes(b"anterior")
        self.assertIn("já existe", self.executar("--demo", "-o", str(path), status=2).stderr)
        self.assertEqual(path.read_bytes(), b"anterior")

    def test_parametros_incompativeis(self):
        for options in (("--demo", "teste.zip"), ("--demo", "--pasta"), ("--pasta", "."),
                        ("--demo", "--data", "2026-05-16"), ("--demo", "--usuario", "teste")):
            with self.subTest(options=options):
                self.executar(*options, status=2)
        self.assertEqual(list(self.work.iterdir()), [])

    def test_entradas_invalidas(self):
        for args, trecho in [(("--demo", "--fuso=+14:01"), "Fuso"),
                             (("--data", "2026-02-29", "."), "Data"),
                             (("--data=", "."), "AAAA-MM-DD"),
                             (("--usuario=", "."), "Usuário"),
                             (("--usuario", "../x", "."), "Usuário"),
                             (("--demo", "-o", "outro.txt"), ".html"),
                             (("--demo", "-o", "ausente/x.html"), "pasta")]:
            with self.subTest(args=args):
                self.assertIn(trecho, self.executar(*args, status=2).stderr)
        self.assertEqual(list(self.work.iterdir()), [])

    def test_nome_da_saida_de_exportacao(self):
        pasta = self.work / "instagram-exemplo.teste-2026-05-16-abcd"
        pasta.mkdir()
        for nome in ("followers_1", "following", "close_friends", "pending_follow_requests"):
            (pasta / (nome + ".json")).write_text("[]", encoding="utf-8")
        self.executar(pasta.name, "--fuso=local")
        arquivo = pasta / "FollowLens-exemplo.teste-2026-05-16.html"
        self.assertTrue(arquivo.is_file())
        self.assertIn("@exemplo.teste", arquivo.read_text(encoding="utf-8"))

    def test_caminho_vazio_nao_processa_diretorio_atual(self):
        for name in ("followers", "following"):
            (self.work / f"{name}.json").write_text('["perfil"]', encoding="utf-8")
        for value in ("", "   "):
            with self.subTest(value=value):
                self.assertIn("caminho", self.executar(value, status=2).stderr)
        self.assertEqual(list(self.work.glob("*.html")), [])
        self.executar(".")
        self.assertEqual(len(list(self.work.glob("*.html"))), 1)

    def test_destino_terminado_em_separador_nao_vira_arquivo(self):
        for value in ("pasta.html/", "pasta.html/.", "pasta.html" + os.sep):
            with self.subTest(value=value):
                self.assertIn(".html", self.executar("--demo", "-o", value, status=2).stderr)
        self.assertEqual(list(self.work.iterdir()), [])

    def test_fuso_negativo_com_e_sem_igual(self):
        self.executar("--demo", "--fuso", "-03:00", "-o", "espaco.html")
        self.executar("--demo", "--fuso=-03:00", "-o", "igual.html")
        self.assertEqual((self.work / "espaco.html").read_bytes(), (self.work / "igual.html").read_bytes())
        self.assertIn("Fuso", self.executar("--demo", "--fuso", "-14:01", status=2).stderr)

    def test_controle_na_mensagem_de_argumento_invalido(self):
        result = self.executar("--sem-cor", "--opcao\x1b[0m\ntexto\u202e", status=2)
        self.assertNotIn("\u202e", result.stderr)
        self.assertNotIn("\ntexto", result.stderr)

    def test_ano_com_quatro_digitos_na_tela_e_no_html(self):
        (self.work / "close_friends.json").write_text("[]", encoding="utf-8")
        result = self.executar(".", "--data", "0001-12-01", "-o", "cedo.html")
        self.assertIn("01/12/0001", result.stdout)
        self.assertIn("01/12/0001", (self.work / "cedo.html").read_text(encoding="utf-8"))

    @unittest.skipUnless(os.name == "posix", "Fechamento do pipe de saída em sistemas POSIX")
    def test_pipe_encerrado_nao_gera_traceback_ou_erro_de_arquivo(self):
        # O leitor já está fechado antes de iniciar o processo. Evita corrida no teste.
        read_fd, write_fd = os.pipe()
        os.close(read_fd)
        with os.fdopen(write_fd, "wb") as sink:
            for option in ("--demo", "--ajuda", "--versao"):
                with self.subTest(option=option):
                    result = subprocess.run(
                        [sys.executable, "-I", "-B", "-X", "utf8", str(SCRIPT), option],
                        cwd=self.work, stdout=sink, stderr=subprocess.PIPE,
                        stdin=subprocess.DEVNULL, timeout=30,
                    )
                    self.assertEqual(result.returncode, 2, result.stderr)
                    self.assertEqual(result.stderr, b"")


if __name__ == "__main__":
    unittest.main()
