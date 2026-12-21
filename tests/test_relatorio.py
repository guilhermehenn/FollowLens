"""Testes de ponta a ponta com exportações fictícias e Python puro.

Execute este arquivo com o mesmo Python usado para rodar o gerador.
Para testar outra cópia, defina FOLLOWLENS_SCRIPT com o caminho do script.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit


def localizar_script():
    if os.environ.get("FOLLOWLENS_SCRIPT"):
        return Path(os.environ["FOLLOWLENS_SCRIPT"]).resolve()
    aqui = Path(__file__).resolve().parent
    for pasta in (aqui, aqui.parent):
        caminho = pasta / "followlens.py"
        if caminho.is_file():
            return caminho
    raise FileNotFoundError("Coloque o gerador junto aos testes ou defina FOLLOWLENS_SCRIPT.")


def seguidor(usuario, data=1735689600):
    item = {"href": f"https://www.instagram.com/{usuario}", "value": usuario}
    if data is not None:
        item["timestamp"] = data
    return {"title": "", "media_list_data": [], "string_list_data": [item]}


def seguido(usuario):
    return {"title": usuario, "string_list_data": [
        {"href": f"https://www.instagram.com/_u/{usuario}", "timestamp": 1735689600}
    ]}


def amigo(usuario, nome=None):
    campos = [
        {"label": "URL", "value": "https://nao-incluir.invalid/perfil-externo"},
        {"label": "Username", "value": usuario},
    ]
    if nome is not None:
        campos.append({"label": "Name", "value": nome})
    return {"media": [], "timestamp": 1735689600, "label_values": campos}


def exportacao():
    return {
        "followers_1.json": [seguidor("amostra_1"), seguidor("em.comum")],
        "following.json": {"relationships_following": [seguido("amostra_2"), seguido("em.comum")]},
        "close_friends.json": [amigo("em.comum", "Ações & Cia"), amigo("outro_perfil")],
    }


class Relatorio(HTMLParser):
    """Inspeciona a marcação do arquivo entregue, sem executar seu JavaScript."""

    def __init__(self, html):
        super().__init__()
        self.listas = {}
        self.perfis = {}
        self.lote = None
        self.texto = []
        self.tags = set()
        self.secao = self.linha = None
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        dados = dict(attrs)
        self.tags.add(tag)
        if tag == "section" and dados.get("id") in ("seguem", "sigo", "amigos", "pendentes"):
            self.secao = dados["id"]
            self.listas.setdefault(self.secao, [])
            self.perfis.setdefault(self.secao, [])
        elif self.secao and tag == "template" and dados.get("class") == "profiles":
            self.lote = []
        elif self.secao and tag == "li" and "data-u" in dados:
            self.linha = (dados["data-u"], [])
            self.listas[self.secao].append(self.linha)
        elif self.linha and tag == "a" and "profile" in dados.get("class", "").split():
            self.linha[1].append(dados)

    def handle_endtag(self, tag):
        if tag == "template" and self.lote is not None:
            self.perfis[self.secao].extend(json.loads("".join(self.lote)))
            self.lote = None
        elif tag == "li":
            self.linha = None
        elif tag == "section":
            self.secao = None

    def handle_data(self, texto):
        if self.lote is not None:
            self.lote.append(texto)
        else:
            self.texto.append(texto)


class TesteGerador(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.script = localizar_script()

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.raiz = Path(temp.name) / "Conexões de teste"
        self.raiz.mkdir()
        self.saida = self.raiz / "meu relatório.html"

    def preparar(self, arquivos, *, pasta=False):
        base = "connections/followers_and_following/"
        dados = {
            base + nome: valor if isinstance(valor, bytes) else
            json.dumps(valor, ensure_ascii=False).encode("utf-8")
            for nome, valor in arquivos.items()
        }
        if pasta:
            entrada = self.raiz / "Pasta extraída"
            (entrada / base).mkdir(parents=True)
            for nome, valor in dados.items():
                (entrada / nome).write_bytes(valor)
        else:
            entrada = self.raiz / "instagram-conta.teste-2025-02-03-ab123.zip"
            with zipfile.ZipFile(entrada, "w", zipfile.ZIP_DEFLATED) as z:
                for nome, valor in dados.items():
                    z.writestr(nome, valor)
        return entrada

    def executar(self, entrada, *opcoes):
        return subprocess.run(
            [sys.executable, "-I", "-B", "-X", "utf8", str(self.script), str(entrada), *opcoes, "-o", str(self.saida)],
            cwd=self.raiz, stdin=subprocess.DEVNULL, capture_output=True,
            encoding="utf-8", errors="replace", timeout=30,
        )

    def conferir(self, entrada, seguem, sigo, amigos, pendentes=()):
        resultado = self.executar(entrada)
        self.assertEqual(resultado.returncode, 0, resultado.stdout + resultado.stderr)
        html = self.saida.read_text(encoding="utf-8")
        self.assertNotIn("nao-incluir.invalid", html)
        pagina = Relatorio(html)
        esperadas = {"seguem": seguem, "sigo": sigo, "amigos": amigos, "pendentes": pendentes}
        self.assertEqual(set(pagina.listas), set(esperadas))
        for secao, usuarios in esperadas.items():
            linhas = pagina.listas[secao]
            self.assertCountEqual([u for u, _ in linhas], usuarios, secao)
            self.assertEqual([item[0] for item in pagina.perfis[secao]], [u for u, _ in linhas], secao)
            for usuario, links in linhas:
                self.assertEqual(len(links), 1, usuario)
                link = links[0]
                url = urlsplit(link["href"])
                self.assertEqual(url.scheme, "https")
                self.assertIn(url.netloc, ("www.instagram.com", "instagram.com"))
                self.assertEqual(url.path.rstrip("/"), "/" + usuario)
                self.assertFalse(url.query or url.fragment)
                self.assertEqual(link["target"], "_blank")
                self.assertTrue({"noopener", "noreferrer"} <= set(link["rel"].split()))
        return pagina

    def test_arquivo_oficial_e_amigos_independentes(self):
        dados = exportacao()
        dados["blocked_profiles.json"] = {"relationships_blocked_users": [seguidor("so_bloqueado")]}
        dados["removed_suggestions.json"] = b"arquivo irrelevante, sequer e JSON"
        pagina = self.conferir(self.preparar(dados), ["amostra_1"], ["amostra_2"],
                               ["em.comum", "outro_perfil"])
        self.assertIn("Ações & Cia", "".join(pagina.texto))
        self.assertNotIn("so_bloqueado", self.saida.read_text(encoding="utf-8"))

    def test_pasta_variantes_de_estrutura_e_datas_ausentes(self):
        dados = {
            "followers.json": {"relationships_followers": [seguidor("beta", None)]},
            "following.json": [{"string_list_data": [
                {"href": "https://www.instagram.com/_u/gama/"}
            ]}],
            "close_friends.json": {"relationships_close_friends": [seguidor("delta", None)]},
        }
        self.conferir(self.preparar(dados, pasta=True), ["beta"], ["gama"], ["delta"])

    def test_partes_duplicatas_e_maiusculas(self):
        dados = exportacao()
        dados["followers_2.json"] = [seguidor("AMOSTRA_1"), seguidor("AMOSTRA_2"), seguidor("beta")]
        dados["following.json"]["relationships_following"].extend([seguido("teste"), seguido("teste")])
        dados["close_friends.json"].append(amigo("em.comum"))
        self.conferir(self.preparar(dados), ["amostra_1", "beta"], ["teste"],
                      ["em.comum", "outro_perfil"])

    def test_somente_mutuos_e_amigos_vazios(self):
        dados = {"followers_1.json": [seguidor("igual")],
                 "following.json": {"relationships_following": [seguido("igual")]},
                 "close_friends.json": []}
        self.conferir(self.preparar(dados), [], [], [])

    def test_amigos_ausentes(self):
        dados = exportacao()
        del dados["close_friends.json"]
        self.conferir(self.preparar(dados), ["amostra_1"], ["amostra_2"], [])

    def test_ausencia_de_seguidores_preserva_so_amigos(self):
        dados = exportacao()
        del dados["followers_1.json"]
        self.conferir(self.preparar(dados), [], [], ["em.comum", "outro_perfil"])

    def test_lacuna_na_numeracao_impede_comparacao_incompleta(self):
        dados = exportacao()
        dados["followers_3.json"] = [seguidor("terceira_parte")]
        self.conferir(self.preparar(dados), [], [], ["em.comum", "outro_perfil"])

    def test_sem_dados_suficientes_para_qualquer_lista(self):
        origem = self.preparar({"followers_1.json": [seguidor("amostra")]})
        self.assertNotEqual(self.executar(origem).returncode, 0)
        self.assertFalse(self.saida.exists())

    def test_nome_com_marcacao_e_exibido_como_texto(self):
        nome = "<teste-qa>Café & chá</teste-qa>"
        dados = exportacao()
        dados["close_friends.json"] = [amigo("perfil_qa", nome)]
        pagina = self.conferir(self.preparar(dados), ["amostra_1"], ["amostra_2"], ["perfil_qa"])
        self.assertNotIn("teste-qa", pagina.tags)
        self.assertIn(nome, "".join(pagina.texto))

    def test_zip_invalido(self):
        zip_ruim = self.raiz / "incompleto.zip"
        zip_ruim.write_bytes(b"zip incompleto")
        self.assertNotEqual(self.executar(zip_ruim).returncode, 0)
        self.assertFalse(self.saida.exists())

    def test_json_invalido(self):
        origem = self.preparar({"followers_1.json": b"[{", "following.json": b'{"incompleto":'})
        self.assertNotEqual(self.executar(origem).returncode, 0)
        self.assertFalse(self.saida.exists())

    def test_nao_sobrescreve_arquivo_existente(self):
        original = b"arquivo local que precisa ser preservado"
        self.saida.write_bytes(original)
        self.executar(self.preparar(exportacao()))
        self.assertEqual(self.saida.read_bytes(), original)

    def test_saida_automatica_com_copias_numeradas(self):
        origem = self.preparar(exportacao())
        for i in (1, 2):
            proc = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", str(self.script), str(origem)],
                                  cwd=self.raiz, capture_output=True, timeout=30)
            self.assertEqual(proc.returncode, 0)
            sufixo = "" if i == 1 else "-2"
            arquivo = self.raiz / f"FollowLens-conta.teste-2025-02-03{sufixo}.html"
            self.assertTrue(arquivo.is_file())
            texto = arquivo.read_text(encoding="utf-8")
            self.assertIn("@conta.teste", texto)
            self.assertIn("03/02/2025", texto)
            if os.name == "posix":
                self.assertEqual(arquivo.stat().st_mode & 0o077, 0)

    def test_duas_contas_nao_se_misturam(self):
        origem = self.preparar(exportacao())
        with zipfile.ZipFile(origem, "a") as z:
            z.writestr("outra/connections/followers_and_following/followers_1.json", "[]")
        resultado = self.executar(origem)
        self.assertNotEqual(resultado.returncode, 0)
        self.assertIn("mais de uma pasta", resultado.stderr)
        self.assertFalse(self.saida.exists())

    def test_pasta_oficial_tem_prioridade_sobre_listas_soltas(self):
        origem = self.preparar(exportacao())
        with zipfile.ZipFile(origem, "a") as z:
            z.writestr("outro/followers_1.json", json.dumps([seguidor("nao-incluir.invalid")]))
            z.writestr("outro/following.json", "[]")
        self.conferir(origem, ["amostra_1"], ["amostra_2"], ["em.comum", "outro_perfil"])
        html = self.saida.read_text(encoding="utf-8")
        self.assertIn("connections/followers_and_following. 2 arquivos de lista em outras pastas foram ignorados", html)

    def test_lista_html_selecionada_orienta_json(self):
        arquivo = self.raiz / "followers_1.html"
        arquivo.write_text("<html></html>", encoding="utf-8")
        resultado = self.executar(arquivo)
        self.assertEqual(resultado.returncode, 2)
        self.assertIn("HTML", resultado.stderr)
        self.assertIn("JSON", resultado.stderr)

    def test_html_de_entrada_orienta_json(self):
        origem = self.preparar({"followers_1.html": b"<html></html>"})
        resultado = self.executar(origem)
        self.assertNotEqual(resultado.returncode, 0)
        self.assertIn("JSON", resultado.stderr)
        self.assertFalse(self.saida.exists())

    def test_rotulos_ptbr_e_codificacao(self):
        dados = exportacao()
        dados["close_friends.json"] = [{"label_values": [
            {"label": "Nome de usuário", "value": "@Alfa"},
            {"label": "Nome", "value": "Ações e café".encode().decode("latin1")},
        ]}]
        dados["followers_1.json"] = b"\xef\xbb\xbf" + json.dumps(dados["followers_1.json"]).encode()
        pagina = self.conferir(self.preparar(dados), ["amostra_1"], ["amostra_2"], ["alfa"])
        self.assertIn("Ações e café", "".join(pagina.texto))

    def test_contas_invalidas_e_campo_url_externo(self):
        dados = exportacao()
        dados["close_friends.json"] += [
            amigo("../outro"), amigo(".."), amigo("fora/da/lista"),
            {"string_list_data": [{"href": "https://instagram.com.outro.invalid/alguem"}]},
        ]
        pagina = self.conferir(self.preparar(dados), ["amostra_1"], ["amostra_2"],
                               ["em.comum", "outro_perfil"])
        self.assertIn("parcial", "".join(pagina.texto).lower())

    def test_dados_parecidos_com_marcadores(self):
        dados = exportacao()
        nome = "{{JS}} {{FONT_NORMAL}} {{SECTIONS}}"
        dados["close_friends.json"] = [amigo("teste", nome)]
        pagina = self.conferir(self.preparar(dados), ["amostra_1"], ["amostra_2"], ["teste"])
        self.assertIn(nome, "".join(pagina.texto))

    def test_caminho_invalido_no_zip(self):
        origem = self.preparar(exportacao())
        with zipfile.ZipFile(origem, "a") as z:
            z.writestr("../followers_2.json", "[]")
        self.assertNotEqual(self.executar(origem).returncode, 0)
        self.assertFalse(self.saida.exists())
        self.assertFalse((self.raiz.parent / "followers_2.json").exists())

    def test_conta_data_e_fuso_configuraveis(self):
        dados = self.preparar(exportacao(), pasta=True)
        proc = subprocess.run(
            [sys.executable, "-I", "-B", "-X", "utf8", str(self.script), str(dados), "--usuario", "@outra.conta",
             "--data", "2025-04-17", "--fuso=-03:00", "-o", str(self.saida)],
            cwd=self.raiz, capture_output=True, timeout=30)
        self.assertEqual(proc.returncode, 0)
        pagina = self.saida.read_text(encoding="utf-8")
        self.assertIn("@outra.conta", pagina)
        self.assertIn("17/04/2025", pagina)
        self.assertIn('datetime="2024-12-31"', pagina)
        self.assertNotIn("{{ACCOUNT}}", pagina)

    def test_pendentes_enviados_separados_dos_recebidos_e_recentes(self):
        dados = exportacao()
        pedido = amigo("na_espera", "João da Silva")
        pedido["timestamp"] = 1735689600
        dados["pending_follow_requests.json"] = [pedido]
        dados["recent_follow_requests.json"] = [pedido, amigo("ja_resolvido")]
        dados["follow_requests_you've_received.json"] = amigo("recebido_so")
        pagina = self.conferir(self.preparar(dados), ["amostra_1"], ["amostra_2"],
                               ["em.comum", "outro_perfil"], ["na_espera"])
        texto = self.saida.read_text(encoding="utf-8")
        self.assertIn("João da Silva", "".join(pagina.texto))
        self.assertIn('datetime="2024-12-31T21:00:00-03:00"', texto)
        self.assertNotIn("recebido_so", texto)
        self.assertNotIn("ja_resolvido", texto)

    def test_pedido_unico_com_objeto_sem_nome(self):
        dados = {"pending_follow_requests.json": amigo("aguarda")}
        pagina = self.conferir(self.preparar(dados), [], [], [], ["aguarda"])
        self.assertIn("Pendentes de seguir", "".join(pagina.texto))

    def test_pendentes_antigos_em_pasta(self):
        dados = {"pending_follow_requests.json": {
            "relationships_follow_requests_sent": [seguidor("antes", None), seguido("outra_conta")]
        }}
        self.conferir(self.preparar(dados, pasta=True), [], [], [], ["antes", "outra_conta"])

    def test_pendentes_ausentes_nao_sao_estimados_pelos_recentes(self):
        dados = exportacao()
        dados["recent_follow_requests.json"] = [amigo("historico_so")]
        self.conferir(self.preparar(dados), ["amostra_1"], ["amostra_2"], ["em.comum", "outro_perfil"])
        relatorio = self.saida.read_text(encoding="utf-8")
        self.assertIn('id="pendentes" aria-labelledby="show-pendentes" data-unavailable="true"', relatorio)
        self.assertNotIn("historico_so", relatorio)

    def test_pendentes_vazios(self):
        dados = {"pending_follow_requests.json": []}
        self.conferir(self.preparar(dados), [], [], [])
        relatorio = self.saida.read_text(encoding="utf-8")
        self.assertIn('id="pendentes" aria-labelledby="show-pendentes" data-empty=', relatorio)
        self.assertIn("Você não tinha pedidos enviados pendentes", relatorio)

    def test_pendentes_divididos_ordenados_e_sem_repeticao(self):
        dados = {"pending_follow_requests_1.json": [seguidor("uma", 1735689600), seguidor("duas", 1735690100)],
                 "pending_follow_requests_2.json": [seguidor("UMA", 1735690500), seguidor("sem_data", None)]}
        pagina = self.conferir(self.preparar(dados), [], [], [], ["uma", "duas", "sem_data"])
        self.assertEqual([x[0] for x in pagina.listas["pendentes"]], ["uma", "duas", "sem_data"])

    def test_lacuna_em_pendentes_preserva_outras_listas(self):
        dados = exportacao()
        dados["pending_follow_requests_2.json"] = [amigo("arquivo_incompleto")]
        self.conferir(self.preparar(dados), ["amostra_1"], ["amostra_2"], ["em.comum", "outro_perfil"])
        self.assertIn("incompleta", self.saida.read_text(encoding="utf-8"))

    def test_nome_de_pedido_e_texto_seguro(self):
        dados = {"pending_follow_requests.json": [amigo("pendente", "Ana <tag-falsa> & Cia")]}
        pagina = self.conferir(self.preparar(dados), [], [], [], ["pendente"])
        self.assertNotIn("tag-falsa", pagina.tags)
        self.assertIn("Ana <tag-falsa> & Cia", "".join(pagina.texto))

    def test_registro_misto_marca_parcial_inclusive_nos_mutuos(self):
        entrada = self.preparar({
            "followers.json": [{"string_list_data": [{"value": "um"}, {"value": "??"}, None]}],
            "following.json": ["um", "dois"],
        })
        result = self.executar(entrada)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("2 registros sem @ válido", result.stdout)
        self.assertIn("Seguidores  1*", result.stdout)
        self.assertIn("Conexões mútuas  1*", result.stdout)
        html = self.saida.read_text(encoding="utf-8")
        self.assertIn('<span data-count="1*"><strong>1*</strong>', html)
        self.assertIn('<span class="amount">0*</span>', html)
        self.assertIn('<span class="amount">1*</span>', html)

    def test_limite_de_registros_inclui_subitens_invalidos(self):
        dados = [{"string_list_data": [{"value": "valido"}] + [None] * 200_000}]
        resultado = self.executar(self.preparar({"close_friends.json": dados}))
        self.assertEqual(resultado.returncode, 2)
        self.assertIn("200.000", resultado.stderr)
        self.assertFalse(self.saida.exists())

    def test_limite_de_registros_antes_de_remover_duplicados(self):
        dados = {"followers.json": ["a"] * 100_000, "following.json": ["b"] * 100_000}
        self.conferir(self.preparar(dados), ["a"], ["b"], [])
        self.saida.unlink()
        dados["close_friends.json"] = ["c"]
        resultado = self.executar(self.preparar(dados))
        self.assertEqual(resultado.returncode, 2)
        self.assertIn("200.000", resultado.stderr)
        self.assertFalse(self.saida.exists())

    def test_json_com_metadados_e_delimitadores_no_texto(self):
        nome = 'Vírgula, ]}, "aspas" e [texto]'
        dados = {
            "close_friends.json": {"meta": {"tags": []}, "close_friends": [amigo("nome", nome)]},
            "pending_follow_requests.json": {"pending_follow_requests": ["azul"], "meta": [42]},
            "followers.json": b'\t[\r\n "beta", "gama"\n]\t ',
            "following.json": b'{ "relationships_following" : [ ] }\n',
        }
        pagina = self.conferir(self.preparar(dados), ["beta", "gama"], [], ["nome"], ["azul"])
        self.assertIn(nome, "".join(pagina.texto))

    def test_json_invalido_apos_itens_validos_nao_deixa_html(self):
        for conteudo in (
            b'["primeiro",]', b'["primeiro" "outro"]', b'["primeiro"]{}',
            b'["primeiro", NaN]', b'["primeiro", Infinity]', b'["primeiro", -Infinity]',
            b'{"close_friends":["primeiro"]', b'{"close_friends":[], }',
            b'{"close_friends":[],"relationships_close_friends":[]}',
            b'{"close_friends":["primeiro"]} trailing', b'["primeiro", "\xff"]',
        ):
            with self.subTest(conteudo=conteudo):
                self.saida.unlink(missing_ok=True)
                resultado = self.executar(self.preparar({"close_friends.json": conteudo}))
                self.assertEqual(resultado.returncode, 2)
                self.assertIn("JSON inválido", resultado.stderr)
                self.assertNotIn("primeiro", resultado.stderr)
                self.assertNotIn("Traceback", resultado.stderr)
                self.assertFalse(self.saida.exists())

    def test_perfis_semelhantes_a_html_ou_entidades(self):
        nome = '</template></noscript><tag-falsa> &amp; &#123; "A"'
        entrada = self.preparar({"close_friends.json": [amigo("exemplo", nome)]})
        pagina = self.conferir(entrada, [], [], ["exemplo"])
        self.assertNotIn("tag-falsa", pagina.tags)
        self.assertIn(nome, "".join(pagina.texto))
        self.assertEqual(pagina.perfis["amigos"][0][1], nome)

    def test_mesmos_usuarios_em_varios_lotes(self):
        usuarios = [f"usuario_{i:05d}" for i in range(2051)]
        pagina = self.conferir(self.preparar({"followers.json": usuarios, "following.json": []}),
                               usuarios, [], [])
        self.assertEqual([item[0] for item in pagina.perfis["seguem"]], usuarios)

    def test_horario_aninhado_em_milissegundos_e_fuso_local(self):
        pedido = {"username": "teste", "string_list_data": [{"timestamp": "1735689600000"}]}
        entrada = self.preparar({"pending_follow_requests.json": [pedido]})
        resultado = self.executar(entrada, "--fuso=local")
        self.assertEqual(resultado.returncode, 0, resultado.stderr)
        pagina = Relatorio(self.saida.read_text(encoding="utf-8"))
        usuario, _, segundos, iso, _ = pagina.perfis["pendentes"][0]
        self.assertEqual(usuario, "teste")
        self.assertEqual(segundos, 1735689600)
        momento = datetime.fromisoformat(iso)
        self.assertIsNotNone(momento.utcoffset())
        self.assertEqual(momento.timestamp(), segundos)

    def test_partes_repetidas_sem_sufixo_e_1(self):
        origem = self.preparar({"followers.json": [], "followers_1.json": [], "following.json": []})
        resultado = self.executar(origem)
        self.assertEqual(resultado.returncode, 2)
        self.assertIn("repetidas", resultado.stderr)
        self.assertFalse(self.saida.exists())

    def test_ocultos_nao_misturam_outros_perfis(self):
        origem = self.preparar(exportacao())
        with zipfile.ZipFile(origem, "a") as arquivo:
            arquivo.writestr(".backup/followers.json", '["outro"]')
            arquivo.writestr("__MACOSX/close_friends.json", '["outro"]')
        self.conferir(origem, ["amostra_1"], ["amostra_2"], ["em.comum", "outro_perfil"])

    def test_pasta_ignora_links_simbolicos(self):
        origem = self.preparar({"pending_follow_requests.json": ["ok"]}, pasta=True)
        lista = origem / "connections" / "followers_and_following" / "close_friends.json"
        externo = self.raiz / "externo.json"
        externo.write_text('["excluido"]', encoding="utf-8")
        try:
            lista.symlink_to(externo)
        except (OSError, NotImplementedError):
            self.skipTest("O sistema não permite criar links aqui")
        self.conferir(origem, [], [], [], ["ok"])
        self.assertNotIn("excluido", self.saida.read_text(encoding="utf-8"))

    def test_zip_com_link_simbolico(self):
        origem = self.preparar(exportacao())
        with zipfile.ZipFile(origem, "a") as arquivo:
            link = zipfile.ZipInfo("connections/followers_and_following/followers_2.json")
            link.create_system = 3
            link.external_attr = 0o120777 << 16
            arquivo.writestr(link, "[]")
        resultado = self.executar(origem)
        self.assertEqual(resultado.returncode, 2)
        self.assertIn("inválido", resultado.stderr)
        self.assertFalse(self.saida.exists())

    def test_mais_de_duas_mil_partes(self):
        origem = self.preparar({f"followers_{i}.json": [] for i in range(1, 2002)})
        resultado = self.executar(origem)
        self.assertEqual(resultado.returncode, 2)
        self.assertIn("excesso", resultado.stderr)
        self.assertFalse(self.saida.exists())

    def test_parte_acima_do_limite_em_pasta(self):
        origem = self.preparar({"close_friends.json": []}, pasta=True)
        lista = origem / "connections" / "followers_and_following" / "close_friends.json"
        with lista.open("r+b") as arquivo:
            arquivo.truncate(64 * 1024 * 1024 + 1)
        resultado = self.executar(origem)
        self.assertEqual(resultado.returncode, 2)
        self.assertIn("64 MiB", resultado.stderr)
        self.assertFalse(self.saida.exists())

    def test_chaves_repetidas_independem_da_ordem_e_dos_escapes(self):
        for data in (
            b'{"meta":0,"followers":["um"],"followers":["dois"]}',
            br'{"follow\u0065rs":["um"],"followers":["dois"]}',
            b'[{"username":"um","username":"dois"}]',
            b'{"followers":["um"],"meta":{"a":1,"a":2}}',
        ):
            with self.subTest(data=data):
                result = self.executar(self.preparar({"followers.json": data, "following.json": []}))
                self.assertEqual(result.returncode, 2)
                self.assertIn("JSON inválido", result.stderr)
                self.assertFalse(self.saida.exists())

    def test_username_explicito_preserva_outros_registros_sem_copiar_dados(self):
        dados = [{"username": "alfa", "name": "Nome A", "timestamp": 1735689600,
                  "string_list_data": [{"value": "ALFA"}, {"value": "beta"}, None]}]
        pagina = self.conferir(self.preparar({"pending_follow_requests.json": dados}),
                               [], [], [], ["alfa", "beta"])
        self.assertEqual(pagina.perfis["pendentes"][0][:3], ["alfa", "Nome A", 1735689600])
        self.assertEqual(pagina.perfis["pendentes"][1][:3], ["beta", "", 0])
        texto = "".join(pagina.texto)
        self.assertIn("1 registro sem @ válido", texto)
        self.assertNotIn("registro repetido", texto)

    def test_rotulo_com_mais_de_um_perfil_respeita_limite(self):
        registro = amigo("alfa", "Nome A")
        registro["string_list_data"] = [{"value": "alfa"}] + [None] * 200_000
        result = self.executar(self.preparar({"close_friends.json": [registro]}))
        self.assertEqual(result.returncode, 2)
        self.assertIn("200.000", result.stderr)
        self.assertFalse(self.saida.exists())

    def test_urls_incompletas_e_controles_nao_fabricam_perfis(self):
        dados = ["https://www.instagram.com/_u/", "https://www.instagram.com/jo\nao/",
                 "https://instagram.com/\tperfil/", ".inicio", "fim.",
                 "https://instagram.com/_u/conta.ok/?origem=teste"]
        pagina = self.conferir(self.preparar({"close_friends.json": dados}), [], [], ["conta.ok"])
        self.assertIn("5 registros sem @ válido", "".join(pagina.texto))


if __name__ == "__main__":
    unittest.main(verbosity=2)
