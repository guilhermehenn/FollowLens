# Como contribuir com o FollowLens

Para relatar um erro, anote o sistema operacional, a versão do Python, a versão do FollowLens e os passos para reproduzi-lo com dados fictícios. Se houver risco de exposição de dados, consulte [SECURITY.md](SECURITY.md).

## Ambiente de desenvolvimento

Use Python 3.10 ou mais recente. O gerador, os testes em Python e o empacotamento portátil usam apenas a biblioteca padrão. No Windows, substitua `python3` por `py -3`.

```sh
python3 followlens.py --demo --abrir
python3 -I -B -m unittest discover -s tests -v
python3 -I -B tools/build.py
```

Para repetir os testes com o script portátil no Linux ou macOS, execute na raiz do projeto.

```sh
FOLLOWLENS_SCRIPT=dist/followlens.py python3 -I -B -m unittest discover -s tests -v
```

No PowerShell, use os comandos abaixo.

```powershell
$env:FOLLOWLENS_SCRIPT = "dist/followlens.py"
py -3 -I -B -m unittest discover -s tests -v
Remove-Item Env:FOLLOWLENS_SCRIPT
```

O comando de montagem verifica os seis arquivos e as permissões do ZIP antes de gravar a soma SHA-256. Para conferir uma cópia baixada em relação ao código da mesma versão, execute `python3 -I -B tools/build.py --verificar "caminho/FollowLens-1.1.4.zip"`. O verificador compara o conteúdo dos arquivos, sem descompactá-los no disco nem executá-los. Use também o SHA-256 publicado para conferir os bytes do ZIP inteiro.

O GitHub Actions executa as duas baterias em Linux, macOS e Windows com Python 3.10 e 3.14. As rotinas próprias de um sistema ficam marcadas como ignoradas nos demais. A automação roda em alterações na `main`, tags com prefixo `v`, pull requests e acionamento manual. As ações estão fixadas por revisão. Revise as propostas semanais do Dependabot antes de mesclá-las.

Os testes usam dados fictícios. Nenhum teste requer que você escolha uma exportação pessoal. Para verificar o modo sem entrada separadamente, execute `python3 -I -B -X utf8 -m unittest discover -s tests -p test_cli.py -k entrada -v`. As chamadas sem origem devem sair com código 2 quando a entrada ou a saída estiver redirecionada. No Windows, NUL pode responder positivamente a `isatty()`. A detecção confirma o console com [GetConsoleMode](https://learn.microsoft.com/en-us/windows/console/getconsolemode). Veja a [documentação de stdin do Python](https://docs.python.org/3/library/sys.html#sys.stdin).

## Desempenho e interface

A medição usa uma exportação fictícia temporária. O tempo inclui uma execução completa do Python até a gravação do HTML. O gerador do ZIP fica fora da medição. Para comparar duas versões no mesmo ambiente, passe os caminhos dos dois scripts ao final do comando.

```sh
python3 -I -B tools/benchmark.py --perfis 50000 --repeticoes 5
```

O teste opcional da interface usa Node.js e Playwright Core. Na revisão foi usado Playwright Core 1.66.1. O programa distribuído dispensa ambos. Instale as ferramentas apenas no ambiente de desenvolvimento.

```sh
npm install --no-save --package-lock=false --ignore-scripts playwright-core@1.66.1
npx playwright-core install firefox webkit
node tests/browser.cjs firefox webkit
```

O teste cria dados descartáveis, intercepta tentativas de conexão HTTP e confere impressão, modo sem JavaScript, teclado, filtros e larguras de 320 a 1440 px. Use a variável `FOLLOWLENS_LARGE=1` para incluir o relatório com 200 mil perfis e verificar a contagem nos pontos de quebra da interface. As variáveis `PYTHON`, `FOLLOWLENS_SCRIPT` e `BROWSER_PATH` permitem escolher o Python, o gerador e o executável de um único navegador.

## Onde alterar

| Caminho | Responsabilidade |
| --- | --- |
| `followlens.py` | Início pelo código-fonte, sem instalação. |
| `src/followlens/cli.py` e `terminal.py` | Argumentos, menu, mensagens e apresentação no terminal. |
| `src/followlens/reader.py` | Descoberta e leitura seletiva de ZIP ou pasta, JSON e limites. |
| `src/followlens/profiles.py` | Normalização de identificadores, rótulos, nomes e datas. |
| `src/followlens/model.py` | Tipos, comparação entre listas, contagens e marcação de resultado parcial. |
| `src/followlens/report.py` e `web/` | Gravação do relatório, marcação, CSS, JavaScript e fontes. |
| `src/followlens/demo.py` | Dados fictícios usados na demonstração. |
| `tests/` | Testes de ponta a ponta com arquivos temporários. |
| `tools/benchmark.py` | Geração de dados fictícios e medição da CLI. |
| `tools/build.py` | Montagem da distribuição portátil a partir de arquivos explícitos. |

Edite os arquivos em `src/`. A montagem grava os artefatos da versão atual em `dist/`. Ao modificar `ReportRow`, confira também a leitura das tuplas em `web/report.js` e a lista sem JavaScript. Ao criar módulos ou recursos novos, revise a lista de entradas em `tools/build.py`. Atualize a versão em `src/followlens/__init__.py`, o teste de versão, as prévias e o histórico quando preparar uma nova versão.

## Antes de abrir uma solicitação de alteração

- Use perfis inventados nos exemplos, nos testes e nas capturas de tela.
- Execute os testes nas duas distribuições. Se mudar a interface, confira uma tela estreita, uma larga, a navegação por teclado e os temas claro e escuro.
- Verifique no modo de demonstração as quatro abas, a busca, a ordenação e a paginação. Para mudanças no terminal, confira também `--simples` e `--sem-cor`.
- Revise o conteúdo que entrará no Git. Use `git diff --cached --check` e `git diff --cached --stat` antes de criar o commit.
