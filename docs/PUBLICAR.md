# Publicar o FollowLens no GitHub

Este roteiro usa `guilhermehenn/FollowLens` e a versão `1.1.4`. Para um fork, ajuste o endereço do repositório e o link de download no README.

## 1. Preparar a versão

Extraia o ZIP do repositório em uma pasta nova. Abra o terminal na pasta interna `FollowLens`, onde ficam `README.md`, `.github`, `src` e `tools`. Mantenha o ZIP portátil em outra pasta. Use apenas dados fictícios nos testes e nas imagens públicas.

Execute os [testes](../CONTRIBUTING.md). A montagem gera `dist/FollowLens-1.1.4.zip` e `dist/SHA256SUMS`. No Windows, use `py -3` no lugar de `python3`.

```sh
python3 -I -B -X utf8 -m unittest discover -s tests -v
python3 -I -B -X utf8 tools/build.py
python3 -I -B -X utf8 tools/build.py --verificar dist/FollowLens-1.1.4.zip
python3 -I -B -X utf8 dist/followlens.py --demo
```

Confira as quatro listas da demonstração. Se for publicar um pacote já preparado, repita o comando com `--verificar` apontando para essa cópia. O verificador confere nomes, permissões e conteúdo. Use o SHA-256 do arquivo efetivamente anexado à release.

## 2. Criar o repositório uma única vez

Em [New repository](https://github.com/new), escolha o proprietário, o nome `FollowLens` e a visibilidade. Crie um repositório vazio, com as opções de README, licença e .gitignore desmarcadas. A licença da fonte Inter se aplica aos arquivos da fonte. A escolha da licença do código cabe ao autor.

Na pasta recém-extraída, confira o nome e o e-mail que aparecerão no primeiro commit. Para preservar o e-mail pessoal, use o endereço noreply informado nas [configurações de e-mail](https://github.com/settings/emails).

```sh
git init -b main
git config user.name
git config user.email
git add -- .editorconfig .gitattributes .github .gitignore README.md CHANGELOG.md CONTRIBUTING.md SECURITY.md pyproject.toml
git add -- FollowLens.bat FollowLens.command FollowLens.sh followlens.py docs src tests tools
git update-index --chmod=+x FollowLens.command FollowLens.sh followlens.py
git diff --cached --check
git diff --cached --stat
git status --short
```

Confira os 45 arquivos desta entrega. O único HTML é `src/followlens/web/report.html`. Exclua da seleção quaisquer exportações, relatórios, arquivos de ambiente e artefatos em `dist/`. Confirme que a URL HTTPS pertence ao destino escolhido.

```sh
git commit -m "FollowLens 1.1.4"
git remote add origin https://github.com/guilhermehenn/FollowLens.git
git remote -v
git push -u origin main
git rev-parse HEAD
```

Para atualizar um repositório existente, parta de um clone atualizado. Trabalhe em uma branch, confira as diferenças e abra um pull request. Preserve o histórico e as tags anteriores.

## 3. Validar e publicar

1. Em **Actions**, abra **Testes do FollowLens** no commit enviado. Confira as seis combinações de sistemas e versões de Python. O fluxo de testes tem acesso de leitura ao código e não publica releases.
2. Com os testes aprovados, confira se a `main` ainda aponta para o commit validado. Em **Releases**, crie um rascunho, selecione a tag `v1.1.4` ou crie essa tag na revisão validada. Use o título **FollowLens 1.1.4**.
3. Resuma as mudanças do [histórico](../CHANGELOG.md), informe o requisito Python 3.10+ e inclua o SHA-256 nas notas. Anexe apenas o ZIP portátil `FollowLens-1.1.4.zip`. O GitHub oferece os arquivos de código-fonte automaticamente.
4. Revise o rascunho. Para a versão estável, desmarque **Pre-release**, marque **Set as the latest release** e publique.
5. Baixe o anexo publicado, compare o SHA-256 com as notas, execute o verificador a partir do código da tag e confira a opção **4** do menu em uma pasta vazia.

Para a próxima versão, atualize a versão em `src/followlens/__init__.py`, os testes, o histórico, os nomes dos pacotes e as capturas. Repita a validação com uma tag nova.

## Referências

- [Importar um projeto local](https://docs.github.com/pt/migrations/importing-source-code/using-the-command-line-to-import-source-code/adding-locally-hosted-code-to-github)
- [Gerenciar releases](https://docs.github.com/pt/repositories/releasing-projects-on-github/managing-releases-in-a-repository)
- [Configurar regras para a branch principal](https://docs.github.com/pt/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/creating-rulesets-for-a-repository)
