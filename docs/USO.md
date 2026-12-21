# FollowLens 1.1.6

Transforme sua exportação do Instagram em um relatório HTML com quatro listas de conexões. Os dados ficam no computador. O programa dispensa senha, login e instalação de bibliotecas pelo pip.

## Comece aqui

1. Tenha [Python 3.10 ou mais recente](https://www.python.org/downloads/) instalado.
2. Extraia o pacote do FollowLens. Deixe o ZIP do Instagram compactado.
3. Inicie pelo arquivo do seu sistema, na pasta extraída.
4. Selecione **1** ou pressione **Enter** e escolha o ZIP do Instagram com as listas em JSON.
5. Confira as contagens e o caminho do HTML. Pressione **Enter** para abrir, **R** para fazer outra análise ou **0** para sair.

| Sistema | Como iniciar |
| --- | --- |
| Windows 10 ou 11 | Dê dois cliques em `FollowLens.bat`. Para analisar direto, arraste um único ZIP sobre o arquivo. |
| macOS | Abra `FollowLens.command`. Se for preciso, abra o Terminal na pasta extraída e execute `sh FollowLens.command`. |
| Linux | Abra um terminal na pasta extraída e execute `sh FollowLens.sh`. |

Para consultar as instruções de exportação, digite **?** no menu. Se já extraiu a exportação, escolha **2** para selecionar a pasta. A opção **3** permite colar o caminho ou arrastar o ZIP ou a pasta para a janela do terminal. Para experimentar sem fornecer arquivos, escolha **4**. Os perfis da demonstração são fictícios e seus links ficam desativados.

O seletor usa a janela de arquivos do sistema e começa na pasta Downloads. No Windows, ele abre na frente do console. No macOS, usa o diálogo do Finder. No Linux, usa o zenity ou o kdialog e, na falta deles, o Tkinter do Python. **Se a janela não aparecer**, procure-a na barra de tarefas ou no Dock, ou pressione **Enter** no terminal para fechar o seletor e digitar o caminho. O texto digitado ou arrastado para o terminal com o seletor aberto também vale como caminho. No macOS e no Linux, **Ctrl+C** tem o mesmo efeito. Sem ambiente gráfico, como em uma sessão SSH, o programa pede o caminho direto no terminal.

## Dados de entrada e saída

Use a exportação da sua conta em **JSON**. Inclua seguidores, seguindo, Melhores Amigos e pedidos de seguimento pendentes. Escolha todo o período para reduzir o risco de comparar listas incompletas. O programa lê as listas dentro do ZIP ou da pasta, inclusive partes numeradas. Ele não importa exportações no formato HTML.

| Aba | O que aparece |
| --- | --- |
| Me seguem, mas não sigo | Pessoas que aparecem apenas nos seguidores. |
| Sigo, mas não me seguem | Pessoas que aparecem apenas na lista de quem você segue. |
| Melhores Amigos | Perfis da lista de Melhores Amigos fornecida pelo Instagram. |
| Pendentes de seguir | Pedidos enviados que aguardavam resposta na exportação, com data e horário quando disponíveis. |

O cabeçalho diferencia **Exportação de**, quando há uma data no nome da exportação ou em `--data`, e **Gerado em**, quando a data da exportação é desconhecida. Nos pedidos enviados, o cabeçalho da lista indica o fuso usado na geração.

Um traço significa lista indisponível. Zero significa lista vazia. Um asterisco indica resultado parcial. A falta de uma parte intermediária interrompe a comparação que depende dela. Uma última parte ausente ou um intervalo de datas restrito podem passar despercebidos. O Instagram pode ter mudado desde a exportação.

O HTML fica **ao lado do ZIP** ou **dentro da pasta selecionada**. Se essa pasta não aceitar gravação, o relatório vai para Downloads ou para a pasta pessoal, e o terminal avisa. Ao escolher um arquivo de lista dentro da pasta `followers_and_following`, como `followers_1.json`, o programa lê as listas dessa pasta. O nome padrão segue `FollowLens-usuario-AAAA-MM-DD.html`. Cópias recebem um número para preservar o relatório anterior. A demonstração grava `FollowLens-Demo.html` na pasta de trabalho. O relatório é privado e contém todas as listas disponíveis, mesmo com um filtro ativo. Não publique esse arquivo nem a exportação. O acesso a um perfil abre o Instagram em uma nova aba.

## Como navegar

O relatório abre a primeira aba com perfis, se houver. Um link para uma aba específica tem prioridade, inclusive quando ela está vazia. O endereço acompanha a aba selecionada. Use os botões de voltar e avançar do navegador para alternar entre as abas visitadas. A busca pertence a cada aba e vale enquanto o relatório está aberto.

Use **/** para buscar e **Esc** para limpar a busca. Comece com **@** para pesquisar somente identificadores. Nas listas com nomes, a busca aceita nomes com ou sem acento. As setas mudam de aba quando um cartão está em foco.

Cada lista começa com até 25 perfis por página. Nas listas maiores, escolha a quantidade junto à busca. O relatório guarda a página e a quantidade de cada aba enquanto você navega. Ao final da lista, **Voltar aos filtros** leva à busca. Em listas grandes, mantenha a paginação para reduzir o consumo de memória. A opção **Todos** carrega a lista em lotes. Mudar a pesquisa interrompe o carregamento anterior. Sem JavaScript, o navegador mostra todas as listas em formato simplificado.

**A impressão inclui todos os perfis disponíveis, mesmo com filtros ativos.** Para visualizar apenas um perfil, use a busca na tela. Ao fechar a prévia de impressão, a busca e a página anterior são recuperadas.

## Linha de comando

No Windows, execute no PowerShell ou no Prompt de Comando, dentro da pasta do FollowLens.

```powershell
py -3 followlens.py "C:\Downloads\exportacao.zip" --abrir
```

No macOS ou Linux, execute no terminal.

```sh
python3 followlens.py "$HOME/Downloads/exportacao.zip" --abrir
```

| Opção | Uso |
| --- | --- |
| `--demo` | Gera o relatório de demonstração. |
| `--pasta` | Abre o seletor de pasta. Também é possível passar o caminho como argumento. |
| `-o "meu relatorio.html"` | Grava um arquivo novo no caminho escolhido. O diretório precisa existir. |
| `--abrir` | Abre o HTML após a geração. |
| `--usuario perfil` | Define o identificador no cabeçalho, útil se o ZIP foi renomeado. |
| `--data 2026-05-16` | Define a data da exportação. Se desconhecida, o programa identifica a data de geração. |
| `--fuso=local` | Usa o fuso do computador. Também aceita `UTC` e deslocamentos como `--fuso=+01:00`. O padrão é UTC−03:00 fixo. |
| `--sem-cor` | Desliga as cores. A variável `NO_COLOR` também é aceita. |
| `--simples` | Usa texto simples, indicado para leitores de tela e terminais sem suporte a caracteres gráficos. |
| `--versao` e `--ajuda` | Mostram a versão e a lista de opções. |

Para o fuso negativo, tanto `--fuso=-03:00` quanto `--fuso -03:00` são aceitos. Para escolher a pasta atual, use `.` explicitamente. O programa recusa caminhos vazios e saídas que terminam em separador de pasta.

Em terminais que informam o fundo claro pela variável `COLORFGBG` com o índice 7, 15, 231 ou 255, o programa usa uma paleta mais escura. Se a leitura continuar difícil, use `--sem-cor` ou `--simples`.

O menu precisa de entrada e saída interativas. Com redirecionamento, informe o caminho do ZIP ou da pasta, ou use `--demo`. Sem origem explícita, o programa encerra com código 2 antes de abrir qualquer seletor ou gerar arquivos. A opção `--pasta` solicita o seletor de pastas de forma explícita.

O programa encerra com código 0 no sucesso ou cancelamento do menu, 2 em erros de entrada, de gravação ou de saída interrompida por outro programa e 130 se interrompido pelo teclado.

## Se algo não funcionar

- **O seletor não aparece ou o programa parece parado** — a janela pode ter aberto atrás do terminal. Procure-a na barra de tarefas (Windows e Linux) ou no Dock (macOS). Para seguir sem ela, pressione **Enter** no terminal, depois cole o caminho ou arraste o ZIP ou a pasta para a janela do terminal.
- **O iniciador diz que não encontrou o followlens.py** — o pacote foi aberto sem extrair. No Windows, clique com o botão direito no ZIP do FollowLens, escolha **Extrair tudo** e abra o iniciador da pasta extraída.
- **O macOS bloqueia o FollowLens.command** — abra **Ajustes do Sistema › Privacidade e Segurança** e escolha **Abrir Mesmo Assim**, ou execute `sh FollowLens.command` no Terminal, dentro da pasta extraída. Se o Safari descompactou a exportação sozinho, use a opção **2** e escolha a pasta.
- **Navegador não abriu** — o relatório está salvo. No menu, pressione **Enter** para tentar abrir de novo, **R** para iniciar outra análise ou **0** para sair. Se você arrastou o ZIP sobre o iniciador do Windows, a janela aguarda **Enter** para que você possa ler o caminho e abrir o HTML manualmente. A chamada direta a `followlens.py` com o caminho por argumento termina sem solicitar teclas.
- **Python não encontrado** — confira `py -3 --version` ou `python --version` no Windows e `python3 --version` no macOS ou Linux. Após instalar, reabra o terminal.
- **Exportação grande ou dividida em ZIPs** — extraia as partes de uma mesma exportação para uma pasta e selecione apenas `connections/followers_and_following`. O FollowLens lê um ZIP por execução e não aceita ZIPs protegidos por senha.
- **Acesso negado** — sem `-o`, o relatório vai para Downloads quando a pasta do ZIP não aceita gravação. Com `-o`, escolha um arquivo novo em uma pasta gravável. No macOS, permita o acesso do Terminal à pasta em **Ajustes do Sistema › Privacidade e Segurança › Arquivos e Pastas**.
- **JSON inválido** — uma chave repetida dentro do mesmo objeto pode ocultar dados. Use a exportação original. Perfis repetidos em registros separados continuam sendo contados uma única vez.
- **Listas em mais de uma pasta** — o programa usa a pasta `followers_and_following` e informa qual pasta usou e quantos arquivos de outras pastas ficaram de fora. Com duas exportações na mesma seleção, escolha somente a pasta da conta desejada.
- **Limites de leitura** — 64 MiB por parte, 128 MiB nas listas selecionadas, 200 mil registros antes da remoção de duplicatas, 2 mil partes e 250 mil entradas no ZIP ou diretório. A leitura de pastas alcança até oito níveis e ignora subpastas sem permissão de leitura. Itens inválidos em listas de perfis também entram na contagem.

O FollowLens é distribuído sob a licença MIT, no arquivo `LICENSE`. A fonte Inter está sob a SIL Open Font License 1.1. As duas licenças acompanham o pacote, e a da fonte também acompanha o HTML.
