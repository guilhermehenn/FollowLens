<p align="center">
  <img src="docs/followlens.svg" width="76" alt="">
</p>
<h1 align="center">FollowLens</h1>
<p align="center">Compare quem segue você com quem você segue. Confira seus Melhores Amigos e os pedidos que você enviou e ainda aguardavam resposta.</p>
<p align="center">
  <a href="https://github.com/guilhermehenn/FollowLens/releases/latest"><img src="https://img.shields.io/github/v/release/guilhermehenn/FollowLens?label=vers%C3%A3o" alt="Versão"></a>
  <a href="https://github.com/guilhermehenn/FollowLens/actions/workflows/tests.yml"><img src="https://github.com/guilhermehenn/FollowLens/actions/workflows/tests.yml/badge.svg" alt="Testes"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/licen%C3%A7a-MIT-blue" alt="Licença MIT"></a>
</p>
<p align="center">Python 3.10+ · Windows 10 e 11 · macOS · Linux</p>
<p align="center"><a href="README.md">English</a> · <b>Português</b></p>

O FollowLens lê a exportação do Instagram no seu computador e gera um único arquivo HTML. Você pode pesquisar, ordenar e abrir cada perfil em uma nova aba. O programa funciona sem login, senha, token ou dependências externas do Python.

**[Baixar a versão mais recente](https://github.com/guilhermehenn/FollowLens/releases/latest)** · Em **Assets**, escolha `FollowLens-X.Y.Z.zip` para usar o programa. Os arquivos **Source code** contêm o projeto para desenvolvimento.

![Relatório de demonstração do FollowLens com as quatro listas e a busca de perfis](docs/relatorio.png)

[Ampliar o relatório](docs/relatorio.png) · [Ampliar o menu do terminal](docs/terminal.png)

## Comece em três passos

1. Instale o [Python 3.10 ou mais recente](https://www.python.org/downloads/). Extraia o pacote do FollowLens e mantenha a exportação do Instagram em ZIP, com as listas no formato **JSON**.
2. Abra o iniciador do seu sistema e pressione **Enter** para selecionar o ZIP. Para conhecer a interface com dados fictícios, digite **4** e pressione **Enter**.
3. Confira o resumo e pressione **Enter** para abrir o HTML. Use **R** para outra análise ou **0** para sair.

| Sistema | Iniciador |
| --- | --- |
| Windows 10 e 11 | Dê dois cliques em `FollowLens.bat` ou arraste o ZIP sobre ele. |
| macOS | Abra `FollowLens.command`. No Terminal, use `sh FollowLens.command`. |
| Linux | Na pasta do FollowLens, execute `sh FollowLens.sh`. |

<p align="center">
  <img src="docs/terminal.png" width="720" alt="Menu do terminal com seleção de ZIP, pasta, caminho e demonstração">
</p>

Digite **?** para ver como preparar os dados. Já extraiu a exportação? Escolha **2** para selecionar uma pasta. O seletor usa a janela de arquivos do sistema e começa em Downloads. **Se a janela não aparecer**, procure-a na barra de tarefas ou no Dock, ou pressione **Enter** no terminal para fechá-la e digitar o caminho. Também é possível arrastar o ZIP ou a pasta para a janela do terminal. O arquivo gerado fica ao lado do ZIP ou dentro da pasta analisada. As novas cópias recebem um número no nome. Se essa pasta não aceitar gravação, o relatório vai para Downloads.

## Como ler o resultado

| Lista | O que o FollowLens mostra |
| --- | --- |
| Me seguem, mas não sigo | Seguidores que você não segue de volta. |
| Sigo, mas não me seguem | Contas que você segue e que não seguem você de volta. |
| Melhores Amigos | A lista definida por você no Instagram. |
| Pendentes de seguir | Solicitações enviadas que aguardavam resposta na data da exportação. |

O relatório retrata o momento da exportação. Se o nome da pasta ou do ZIP não informar a data, o cabeçalho mostra **Gerado em** com a data em que o HTML foi criado. Escolha **todo o período** e inclua as quatro listas. Uma lista ausente aparece com um traço, uma lista vazia mostra zero e um resultado parcial recebe um asterisco. A comparação entre seguidores e contas seguidas exige as duas listas.

Na página, pressione **/** para pesquisar e **Esc** para limpar a busca. As setas alternam entre as listas quando uma delas está em foco. A busca considera somente a lista ativa. Cada aba conserva busca, ordenação, página e quantidade de perfis por página enquanto o relatório estiver aberto. O botão Voltar do navegador recupera a aba anterior. A página começa com 25 perfis. Para listas grandes, prefira a paginação à opção **Todos**. O tema acompanha o sistema e pode ser alterado no cabeçalho.

## Uso pelo terminal

No Windows, use `py -3` no lugar de `python3`. Execute os comandos na pasta deste projeto.

```sh
python3 followlens.py --demo --abrir
python3 followlens.py "instagram.zip" --abrir
python3 followlens.py "pasta extraída" -o "minhas conexoes.html"
python3 followlens.py --ajuda
```

Para executar com entrada ou saída redirecionada, passe o caminho do ZIP ou da pasta como argumento, ou use `--demo`. O programa usa UTC−03:00 por padrão. Para usar o horário do computador, passe `--fuso=local`. Use `--sem-cor` para desligar as cores ou `--simples` para uma interface de texto. O [guia de uso](docs/USO.md) cobre todas as opções, os limites de leitura e a solução de problemas.

## Privacidade

O FollowLens abre apenas as listas necessárias dentro do ZIP. A análise e a geração do HTML funcionam offline. A página inclui os estilos, as fontes e o JavaScript. Com JavaScript desativado, as listas continuam disponíveis em uma versão simplificada. Clicar em **Ver perfil** ou no identificador da lista simplificada abre o Instagram no navegador.

**Mantenha o ZIP e o relatório fora do repositório.** Mesmo quando a busca mostra apenas um perfil, o HTML e a impressão incluem todos os perfis das quatro listas disponíveis. As imagens deste README usam a demonstração, que desativa os links de perfil.

## Desenvolvimento

```sh
python3 -I -B -m unittest discover -s tests -v
python3 -I -B tools/build.py
python3 dist/followlens.py --versao
```

O código está em [src/followlens](src/followlens). O [script de distribuição](tools/build.py) reúne os módulos e os arquivos da interface em `dist/followlens.py` e gera um ZIP portátil acompanhado de um arquivo de verificação SHA-256. O pacote portátil contém os três iniciadores e o guia de uso. Uma tag `vX.Y.Z` monta o pacote no GitHub Actions, gera um atestado de procedência e abre um rascunho da versão.

- [Como contribuir e testar](CONTRIBUTING.md)
- [Privacidade e comunicação de falhas](SECURITY.md)
- [Histórico de versões](CHANGELOG.md)

## Licença

O código do FollowLens está sob a [licença MIT](LICENSE). A fonte Inter é distribuída sob a [SIL Open Font License 1.1](src/followlens/web/Inter-OFL.txt), aplicável aos arquivos da fonte.

Projeto independente, sem vínculo com a Meta ou o Instagram.
