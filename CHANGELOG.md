# Histórico de versões

## 1.1.6 · 21 de dezembro de 2026

- **Correção do seletor travado.** O seletor de ZIP e de pasta podia abrir escondido atrás do terminal. O programa parecia parado e nem Ctrl+C respondia. Agora o seletor roda em um processo separado e usa a janela de arquivos do sistema: o Explorador de Arquivos do Windows abre na frente do console, o macOS usa o diálogo do Finder sem pedir permissão de Automação e o Linux usa o zenity ou o kdialog, com o Tkinter como alternativa.
- Enquanto o seletor está aberto, o terminal diz onde procurar a janela. **Enter** no terminal fecha o seletor e libera o caminho digitado, colado ou arrastado. O texto digitado com a janela aberta aparece na tela e vale como caminho. No macOS e no Linux, Ctrl+C também fecha o seletor. Um Enter repetido ao escolher a opção do menu não fecha a janela recém-aberta.
- O seletor começa em Downloads, inclusive quando a pasta foi movida no Windows ou tem nome traduzido no Linux, e depois na pasta da análise anterior. No Windows, ele abre no monitor onde está o ponteiro. Sem ambiente gráfico, o programa pede o caminho na hora e não tenta abrir o navegador dentro do terminal.
- No console clássico do Windows, um clique na janela já não pausa o programa durante o seletor ou a análise.
- Escolher uma lista dentro de `followers_and_following`, como `followers_1.json`, analisa as listas dessa pasta. Listas soltas em outras pastas continuam recusadas, para não misturar contas. Caminhos colados como `file://` ou no formato do PowerShell também funcionam.
- Se a pasta do ZIP não aceita gravação, o relatório vai para Downloads ou para a pasta pessoal, com aviso no terminal. Disco cheio, disco somente leitura e permissões do macOS têm mensagens próprias.
- Listas com o mesmo nome em outras pastas da exportação já não impedem a análise: a pasta `followers_and_following` tem prioridade e o relatório informa qual pasta usou e quantos arquivos ficaram de fora. Duas pastas `followers_and_following` continuam sendo recusadas. Subpastas sem permissão de leitura são ignoradas.
- Os iniciadores explicam o que fazer quando abertos de dentro do ZIP, sem extração. No Windows, uma falha inesperada mantém a janela aberta para leitura.
- Uma tag `v*` testa o código nos três sistemas, monta o pacote no GitHub Actions, gera o atestado de procedência e cria um rascunho da versão com estas notas.
- Novos testes do seletor rodam nos três sistemas sem abrir janelas. As capturas do README mostram a versão atual.

## 1.1.5 · 19 de dezembro de 2026

- O FollowLens passa a ter a licença MIT. O arquivo `LICENSE` está no repositório e no pacote portátil, e o `pyproject.toml` informa a licença, o autor e os endereços do projeto.
- O README principal agora está em inglês, com a versão em português em `README.pt-BR.md`. O link de download sempre leva à versão mais recente.
- Os guias de contribuição e de segurança estão em inglês. O de segurança aponta direto para o relato privado de falhas.
- O programa não muda: a análise e o relatório são os mesmos da 1.1.4.

## 1.1.4 · 19 de dezembro de 2026

- Sem origem explícita, o FollowLens exige entrada e saída de terminal interativas. Ao redirecionar qualquer uma delas, a execução pede um caminho e termina com código 2, sem abrir o seletor nem gerar HTML.
- O Windows confirma se o dispositivo é um console antes de oferecer o menu. Isso evita confundir o dispositivo NUL com o teclado.
- Os testes de entrada ausente e de menu bloqueiam o seletor gráfico real e verificam a recusa com entrada nula, pipe ou saída capturada.

## 1.1.3 · 19 de dezembro de 2026

- No Windows, ao arrastar um único ZIP para o iniciador, os avisos de Python ausente ou de falha ao abrir o navegador permanecem visíveis. A geração bem-sucedida do HTML mantém o código de saída 0 mesmo quando o navegador não abre.
- O README identifica o download portátil e oferece as duas capturas em tamanho integral.
- A automação confere o ZIP gerado nos três sistemas. As ações do GitHub têm revisões fixadas e atualizações propostas pelo Dependabot.

## 1.1.2 · 19 de dezembro de 2026

- O terminal orienta sobre a exportação JSON e mostra a ação de Enter. A tecla **?** abre o guia. Terminais estreitos usam textos menores e fundos claros reconhecidos recebem cores mais escuras.
- Se o navegador falhar ao abrir pelo menu, o caminho continua disponível e uma nova tentativa usa o mesmo HTML. Caminhos com espaços e parênteses escapados são aceitos no terminal POSIX.
- O terminal e o HTML distinguem a data de exportação da de geração. A tela informa o alcance do arquivo e da impressão mesmo com filtros. Avisos de listas ausentes ficam agrupados.
- Cada aba guarda busca, ordenação, página e tamanho da página. O seletor fica perto da busca e mantém o foco. As abas respeitam os atalhos do navegador. Links diretos incluem o título e os filtros na tela.
- O relatório dá prioridade à primeira lista com perfis quando nenhuma aba é indicada. O título de pedidos enviados mostra o fuso. O botão de retorno aos filtros facilita a navegação em listas longas.

## 1.1.1 · 19 de dezembro de 2026

- A importação só processa rótulos presentes e lê os separadores das listas JSON em uma passagem. O HTML reaproveita a formatação de datas iguais e preserva o horário individual de cada pedido.
- O leitor rejeita chaves JSON repetidas e identifica todos os subitens em registros com usuário explícito. Identificadores com pontos nas extremidades, URLs interrompidas por caracteres de controle e o caminho incompleto `/_u/` deixam de gerar perfis indevidos.
- O terminal recusa uma entrada vazia ou um destino com separador final. Caminhos longos podem ser copiados inteiros. As duas grafias de fuso negativo funcionam e as datas mantêm quatro dígitos no ano.
- Os erros de argumentos removem caracteres de controle. Se o leitor de um pipe fechar, a execução termina com código 2 e sem diagnóstico indevido de erro no arquivo.
- As abas acompanham o endereço e o histórico do navegador. Os nomes acessíveis incluem os títulos das abas e a ação Ver perfil. A prévia de impressão devolve o foco ao perfil anterior. A tecla Esc também limpa a busca quando o botão Limpar está em foco.
- O cartão com 200 mil perfis mantém a contagem em uma linha em telas intermediárias. Testes adicionais cobrem essas mudanças no gerador e no navegador.

## 1.1.0 · 19 de dezembro de 2026

- O relatório monta as linhas da página atual e carrega a opção **Todos** em lotes. A busca e a ordenação mantêm o estado de cada lista.
- A leitura das listas JSON usuais decodifica um registro por vez. A comparação dispensa conjuntos intermediários e compartilha as contagens com o terminal.
- Itens inválidos no mesmo registro de um perfil válido agora entram no limite de leitura e no aviso de resultado parcial.
- Pedidos com horário dentro de `string_list_data` preservam a data quando existe um campo `username`. O horário local inclui o deslocamento de fuso no HTML.
- A leitura sem JavaScript usa listas simplificadas, com nomes, datas e links disponíveis. A impressão inclui todos os perfis e preserva a consulta ao voltar.
- O código-fonte inclui testes adicionais, uma verificação opcional no navegador e uma ferramenta para medir o desempenho com dados fictícios.

## 1.0 · 19 de dezembro de 2026

Primeira versão com o nome FollowLens.

- Menu com seleção de ZIP, pasta ou caminho, demonstração local e resumo de contagens.
- Iniciadores para Windows 10 e 11, macOS e Linux. No Windows também é possível arrastar o ZIP sobre o iniciador.
- Comparação entre seguidores e contas seguidas, Melhores Amigos e solicitações enviadas pendentes.
- Relatório HTML com tema do sistema, busca, ordenação, paginação e links para os perfis em nova aba.
- Avisos para listas ausentes ou parciais e preservação dos relatórios existentes.
- Código-fonte modular, distribuição portátil e testes automatizados nas duas versões.
