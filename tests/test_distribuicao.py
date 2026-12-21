"""Confere o pacote público em uma cópia temporária e isolada dos fontes."""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]


class Distribuicao(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pasta = tempfile.TemporaryDirectory()
        cls.addClassCleanup(pasta.cleanup)
        cls.raiz = Path(pasta.name) / "Teste de distribuição"
        for nome in ("tools/build.py", "docs/USO.md", "FollowLens.command", "FollowLens.bat", "FollowLens.sh", "LICENSE",
                     "CHANGELOG.md"):
            (cls.raiz / nome).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / nome, cls.raiz / nome)
        shutil.copytree(ROOT / "src/followlens", cls.raiz / "src/followlens")
        cls.comando = [sys.executable, "-I", "-B", "-X", "utf8", "tools/build.py"]
        subprocess.run(cls.comando, cwd=cls.raiz, check=True, capture_output=True, timeout=30)
        cls.pacote, = (cls.raiz / "dist").glob("*.zip")

    def verificar(self, caminho, status):
        resultado = subprocess.run([*self.comando, "--verificar", caminho], cwd=self.raiz,
                                   timeout=30, capture_output=True, encoding="utf-8")
        self.assertEqual(resultado.returncode, status, resultado.stdout + resultado.stderr)
        self.assertNotIn("Traceback", resultado.stderr)

    def test_arquivos_e_integridade(self):
        self.verificar(self.pacote, 0)
        soma = hashlib.sha256(self.pacote.read_bytes()).hexdigest()
        self.assertEqual((self.raiz / "dist/SHA256SUMS").read_text(encoding="ascii"),
                         f"{soma}  {self.pacote.name}\n")
        nomes = ["followlens.py", "FollowLens.bat", "FollowLens.command",
                 "FollowLens.sh", "README.md", "Inter-OFL.txt", "LICENSE"]
        with ZipFile(self.pacote) as zipfile:
            self.assertCountEqual(zipfile.namelist(), ["FollowLens/" + n for n in nomes])
            self.assertEqual(zipfile.read("FollowLens/followlens.py"),
                             (self.raiz / "dist/followlens.py").read_bytes())

    def test_versao_e_notas_para_a_publicacao(self):
        versao = subprocess.run([*self.comando, "--versao"], cwd=self.raiz, capture_output=True,
                                encoding="utf-8", timeout=30, check=True).stdout.strip()
        self.assertIn(versao, self.pacote.name)
        notas = subprocess.run([*self.comando, "--notas"], cwd=self.raiz, capture_output=True,
                               encoding="utf-8", timeout=30, check=True).stdout
        soma = hashlib.sha256(self.pacote.read_bytes()).hexdigest()
        self.assertIn(soma, notas)
        self.assertIn(f"gh attestation verify FollowLens-{versao}.zip", notas)
        self.assertNotIn(f"## {versao}", notas)
        self.assertTrue(notas.lstrip().startswith("- "), notas[:80])

    def test_recusa_pacote_incorreto_sem_modificar_o_original(self):
        original = self.pacote.read_bytes()
        destino = self.raiz / "outro.zip"
        destino.write_bytes(b"arquivo incompleto")
        self.verificar(destino, 2)
        for caso in ("conteudo", "extra", "permissoes", "ausente"):
            with self.subTest(caso=caso), ZipFile(self.pacote) as origem:
                with ZipFile(destino, "w") as novo:
                    for item in origem.infolist():
                        dados = origem.read(item)
                        if item.filename == "FollowLens/followlens.py":
                            if caso == "ausente":
                                continue
                            if caso == "conteudo":
                                dados = b"!" + dados[1:]
                            if caso == "permissoes":
                                item.external_attr = 0o100644 << 16
                        novo.writestr(item, dados)
                    if caso == "extra":
                        novo.writestr("FollowLens/relatorio.html", "exemplo")
                self.verificar(destino, 2)
        self.assertEqual(self.pacote.read_bytes(), original)

    def test_iniciador_aberto_sem_extrair_o_zip_orienta_o_usuario(self):
        # O Windows permite abrir o .bat de dentro do ZIP. Ele chega sozinho a uma pasta temporária.
        with tempfile.TemporaryDirectory() as pasta:
            if os.name == "nt":
                iniciador = Path(pasta) / "FollowLens.bat"
                shutil.copyfile(self.raiz / "FollowLens.bat", iniciador)
                comando = [os.environ["COMSPEC"], "/d", "/c", str(iniciador)]
            else:
                iniciador = Path(pasta) / "FollowLens.sh"
                shutil.copyfile(self.raiz / "FollowLens.sh", iniciador)
                comando = ["/bin/sh", str(iniciador)]
            resultado = subprocess.run(comando, cwd=pasta, env={**os.environ, "CI": "true"},
                                       stdin=subprocess.DEVNULL, timeout=30, capture_output=True,
                                       encoding="utf-8", errors="replace")
            self.assertEqual(resultado.returncode, 2, resultado.stdout + resultado.stderr)
            self.assertIn("Extra", resultado.stdout + resultado.stderr)
            self.assertIn("followlens.py", resultado.stdout + resultado.stderr)

    @unittest.skipUnless(os.name == "nt", "Requer o cmd.exe do Windows")
    def test_bat_distingue_arquivo_arrastado_de_opcoes(self):
        # O BAT executa um observador no lugar do aplicativo, sem abrir o navegador.
        (self.raiz / "followlens.py").write_text(
            'import os, sys\nprint(os.getenv("_FOLLOWLENS_DROP", "cli"), *sys.argv[1:])\n',
            encoding="ascii",
        )
        caminho = self.raiz / "Exportacao teste.zip"
        caminho.touch()
        for args, esperado in [
            ([str(caminho)], f"1 --abrir -- {caminho}"),
            (["--versao"], "cli --versao"),
            ([str(caminho), "--sem-cor"], f"cli {caminho} --sem-cor"),
            ([], "cli"),
        ]:
            with self.subTest(args=args):
                resultado = subprocess.run(
                    [os.environ["COMSPEC"], "/d", "/c", "FollowLens.bat", *args], cwd=self.raiz,
                    env={**os.environ, "CI": "true"}, stdin=subprocess.DEVNULL,
                    timeout=30, capture_output=True, encoding="utf-8",
                )
                self.assertEqual(resultado.returncode, 0, resultado.stderr)
                self.assertEqual(resultado.stdout.strip(), esperado)


if __name__ == "__main__":
    unittest.main()
