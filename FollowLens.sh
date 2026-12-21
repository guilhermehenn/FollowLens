#!/bin/sh
# Inicia a partir de qualquer pasta, preservando os caminhos relativos recebidos.
set -eu
app_dir=$(CDPATH= cd -P "$(dirname "$0")" && pwd)
if [ ! -f "$app_dir/followlens.py" ]; then
    printf '%s\n' 'O arquivo followlens.py não foi encontrado ao lado deste iniciador.' \
        'Extraia todo o ZIP do FollowLens e abra o iniciador da pasta extraída.' >&2
    if [ -t 0 ]; then printf '%s' 'Pressione Enter para sair. '; read -r answer || :; fi
    exit 2
fi
if ! command -v python3 >/dev/null 2>&1 || ! python3 -I -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
    printf '%s\n' 'FollowLens requer Python 3.10 ou mais recente.' 'https://www.python.org/downloads/' >&2
    if [ -t 0 ]; then printf '%s' 'Pressione Enter para sair. '; read -r answer || :; fi
    exit 2
fi
exec python3 -I -B -X utf8 "$app_dir/followlens.py" "$@"
