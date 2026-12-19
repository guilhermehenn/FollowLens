# Segurança e privacidade

## Dados pessoais

O ZIP do Instagram pode incluir outras informações da conta além das listas de conexões. Mantenha a exportação e o HTML em uma pasta privada, fora do repositório. O relatório é um arquivo legível, sem criptografia. Quem receber uma cópia poderá consultar todas as listas, inclusive as que estiverem ocultas por filtros. A impressão e a exportação do navegador para PDF também contêm todos os perfis disponíveis.

O programa lê listas JSON de uma única exportação por vez. Os links de perfil são construídos a partir de identificadores validados. O relatório incorpora os recursos locais e restringe o JavaScript ao código do próprio gerador. A demonstração usa dados fictícios e desativa os links externos.

## Comunicação de vulnerabilidades

Use o canal privado de segurança do repositório, caso esteja habilitado. Se ele não estiver disponível, solicite ao mantenedor um meio de contato privado antes de transmitir detalhes sensíveis. Evite publicar detalhes de exploração em uma issue aberta.

Informe a versão do FollowLens, o sistema, o Python, o comportamento observado e o impacto. Para demonstrar o caso, use somente dados inventados. Remova nomes de usuário, caminhos pessoais, códigos, credenciais e capturas da conta real.

## Arquivos de distribuição

A montagem inclui os arquivos definidos em `tools/build.py`. Antes de compartilhar uma distribuição, confira a lista de arquivos dentro do ZIP e verifique o resultado das duas baterias de testes. O arquivo `SHA256SUMS` permite comparar a integridade do ZIP com a cópia gerada.
