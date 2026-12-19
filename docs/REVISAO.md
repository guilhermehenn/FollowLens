# FollowLens 1.1.0 · Revisão técnica

19 de dezembro de 2026 · Base de comparação 1.0

O principal ganho veio de duas mudanças. O leitor passou a decodificar um registro por vez nas listas usuais. O navegador agora monta as linhas da página visível. Com 200 mil perfis fictícios, a mediana de geração do HTML passou de **2,50 s para 1,59 s** e o pico de memória do processo caiu de **191,25 MiB para 91,07 MiB**.

A revisão partiu de uma cópia local cujos 38 arquivos coincidiam byte a byte com o ZIP de código-fonte da versão 1.0. A versão 1.1.0 preserva o uso offline e os quatro relatórios. Os testes e as capturas usam dados fictícios.

## Inventário

| Grupo | Arquivos | Conteúdo e responsabilidade |
| --- | ---: | --- |
| Início e versão | 6 | `followlens.py`, três iniciadores, `__init__.py` e `__main__.py` |
| Aplicação em `src/followlens/` | 8 | `cli.py` e `terminal.py` conduzem o uso. `reader.py` abre as listas. `profiles.py` normaliza registros. `model.py` compara e conta. `report.py`, `assets.py` e `demo.py` geram o relatório e a demonstração. |
| Interface em `web/` | 6 | Modelo HTML, CSS, JavaScript, duas fontes Inter e a licença da fonte |
| Testes | 3 | `test_cli.py`, `test_relatorio.py` e `browser.cjs` |
| Ferramentas | 2 | `build.py` monta a distribuição. `benchmark.py` mede a execução usando um ZIP fictício. |
| Documentação e imagens | 10 | Quatro documentos na raiz, três guias, símbolo e duas capturas em `docs/` |
| Configuração e automação | 8 | `pyproject.toml`, configurações de editor e Git, três modelos de colaboração e fluxo de testes do GitHub |
| **Total no pacote de código-fonte** | **43** | Cinco arquivos novos em relação à versão 1.0 |

O ZIP portátil contém seis arquivos. São o script autônomo, os três iniciadores, o guia de uso e a licença da fonte. O programa exige Python 3.10 ou superior e utiliza apenas a biblioteca padrão. O seletor gráfico tem alternativa por caminho no terminal. O empacotamento de uma wheel usa setuptools. Node.js e Playwright Core são opcionais para os testes de interface.

## Problemas corrigidos

| Prioridade | Comportamento observado na revisão | Alteração e evidência |
| --- | --- | --- |
| Alta | Um item válido podia ocultar entradas inválidas no mesmo `string_list_data`. O aviso de resultado parcial e o limite de registros ficavam inconsistentes. | O leitor contabiliza cada entrada processada, inclusive inválidas e repetidas. Os testes cobrem registros mistos e a fronteira de 200.000 e 200.001 registros. |
| Alta | A versão anterior construía todas as linhas no navegador e as movia ao ordenar, mesmo com 25 perfis visíveis. | A página usa lotes de dados e cria as linhas visíveis. A opção **Todos** trabalha em grupos de 250 e cancela a operação anterior se a busca mudar. |
| Alta | A leitura materializava toda a árvore de objetos JSON de cada parte. A comparação também criava três conjuntos temporários. | As listas simples e os objetos que começam pela lista reconhecida usam o decodificador padrão por registro. A comparação filtra por pertinência e deduz o total de mútuos do total de seguidores. |
| Média | Quando o registro já tinha `username`, um horário armazenado no único item interno podia ser perdido. O modo local gravava a data do pedido sem o deslocamento de fuso. | O horário interno serve de alternativa e o HTML preserva o deslocamento local. O teste reconverte o horário para o instante de origem. |
| Média | Diretórios ocultos eram tratados de forma diferente no ZIP e na pasta. Alguns números fora da sintaxe JSON eram aceitos. | A descoberta ignora diretórios ocultos nos dois formatos. JSON truncado, valores não finitos fora do padrão e estruturas duplicadas cobertas pelos testes geram erro antes da gravação. |
| Manutenção | Regras de totais estavam duplicadas. A leitura, a interpretação dos perfis e a apresentação compartilhavam responsabilidades. | As regras comuns ficaram em `model.py`. A normalização foi isolada em `profiles.py`. O menu preserva apenas o caminho ao iniciar outra análise. |
| Manutenção | Os dois iniciadores Unix repetiam a mesma lógica. Havia trechos redundantes no CSS e na montagem do portátil. | O iniciador do Finder usa o script comum. O CSS foi reorganizado e o empacotador verifica colisões de nomes e reaproveita os bytes gerados. |

A limpeza local retirou cópias de build identificadas como idênticas à base, cache do Python, metadados gerados e uma duplicata do ZIP antigo em `dist/`. Os dois ZIPs originais foram preservados. Nenhum dado de conta foi incorporado aos pacotes.

## Desempenho

### Geração local

Medianas de cinco execuções por versão e tamanho, alternando a ordem das versões na mesma máquina Linux com Python 3.12.16. Cada processo leu o mesmo ZIP e gravou um HTML novo em diretório temporário em memória. O tempo inclui a inicialização do Python e exclui a criação do ZIP. O pico de memória corresponde ao RSS máximo de cada processo, coletado com `os.wait4`. MiB representa 1.048.576 bytes.

| Perfis | Métrica | 1.0 | 1.1.0 | Redução |
| ---: | --- | ---: | ---: | ---: |
| 50.000 | Tempo de geração | 0,5520 s | 0,4285 s | 22,4% |
| 50.000 | Pico de memória | 60,15 MiB | 40,28 MiB | 33,0% |
| 50.000 | Tamanho do HTML | 26,67 MiB | 12,84 MiB | 51,8% |
| 200.000 | Tempo de geração | 2,4972 s | 1,5892 s | 36,4% |
| 200.000 | Pico de memória | 191,25 MiB | 91,07 MiB | 52,4% |
| 200.000 | Tamanho do HTML | 106,02 MiB | 50,69 MiB | 52,2% |

Cada amostra continha uma parte de seguidores com identificadores únicos, URLs e horários. As outras três listas estavam vazias. Todos os seguidores entraram no HTML. Nomes longos, sobreposição entre listas, formato do JSON, disco e equipamento podem mudar os resultados.

Para repetir a medição de tempo e tamanho na raiz do projeto, execute os comandos abaixo. Para comparar versões, acrescente os dois caminhos para os respectivos scripts ao fim do comando.

```sh
python3 -I -B tools/benchmark.py --perfis 50000 --repeticoes 5
python3 -I -B tools/benchmark.py --perfis 200000 --repeticoes 5
```

### Relatório no Firefox

Medianas de cinco aberturas por versão no Firefox 162.0.1 em modo sem janela, com 10 mil perfis e área de 1280 × 800 px. A medição inicial vai da navegação até a leitura do layout após o carregamento. Para ordenar, foi selecionada a ordem Z–A. A busca usou um identificador com um resultado. Os tempos incluem o cálculo do layout e não medem a pintura física da tela.

| Operação | 1.0 | 1.1.0 |
| --- | ---: | ---: |
| Abertura e primeiro layout medido | 1.292 ms | 172 ms |
| Ordenação Z–A | 633 ms | 25 ms |
| Busca por identificador | 8 ms | 3 ms |
| Elementos no documento inicial | 100.296 | 539 |

O relatório de 200 mil perfis da versão revisada também foi aberto, ordenado e filtrado no Firefox. O teste de carga usou a paginação padrão.

## Verificações e limites

- Os 38 testes originais passaram na base. A nova suíte tem 52 testes. Todos passaram em Linux com Python 3.12.16 e 3.13.5, nas distribuições modular e portátil.
- Firefox 162.0.1 e WebKit 27.2 passaram nas verificações de abas, teclado, busca com acentos, ordenação, tamanhos de página, tema, mídia de impressão, leitura sem JavaScript e navegação em seis larguras de 320 a 1440 px. A automação não registrou tentativas de acesso HTTP ou HTTPS.
- Uma verificação adicional comparou mil documentos sintéticos com a leitura padrão de JSON e mil pares de listas com operações de conjuntos. Os resultados coincidiram. Uma falha de escrita simulada removeu a saída incompleta.
- Duas montagens locais produziram o mesmo ZIP. A demonstração do portátil coincidiu byte a byte com a do código-fonte. A instalação da wheel também gerou a mesma demonstração. A partir dos arquivos extraídos, o build reproduziu o ZIP portátil e os 52 testes passaram novamente nas duas distribuições.
- Os iniciadores Unix passaram no Linux com sh, Bash e Zsh. O menu foi testado em quatro larguras de terminal, com e sem cores, em modo simples e com recuperação de entrada inválida quando o seletor gráfico estava indisponível.
- Windows, macOS, Chromium, Python 3.10 e 3.14 e a execução remota do GitHub Actions ficaram fora da validação local. WebKit em Linux não equivale a um teste em dispositivo Apple. A verificação da impressão usou emulação de mídia.
- O leitor ainda carrega o texto de uma parte por vez. Estruturas alternativas com metadados antes da lista podem exigir a decodificação do objeto inteiro. **Todos**, a impressão e a abertura sem JavaScript podem consumir mais memória em listas extensas.
- O HTML contém todos os perfis exibíveis, inclusive os que a busca oculta. A impressão inclui todos. Uma exportação limitada por período ou sem a última parte pode parecer completa. A licença Inter cobre as fontes. A escolha da licença do código continua com o autor.

## Integridade da distribuição

O SHA-256 do arquivo portátil `FollowLens-1.1.0.zip` entregue nesta revisão é o seguinte.

```text
e2d8d64d6915b987dd2d8e2b57aef0d438b06a4069ece5745bb8eff561dffe3c
```

Cada montagem grava sua própria soma de verificação em `dist/SHA256SUMS`.
