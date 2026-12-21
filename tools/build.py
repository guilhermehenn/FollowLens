#!/usr/bin/env python3
"""Reúne os módulos e recursos locais em um script Python e num ZIP portátil."""
from __future__ import annotations

import argparse
import ast
import base64
import hashlib
import os
import re
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, BadZipFile, ZipFile, ZipInfo
from zlib import error as CompressionError

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "followlens"
DIST = ROOT / "dist"
MODULES = ("model", "profiles", "reader", "report", "demo", "terminal", "picker", "cli")
ASSETS = {
    "TEMPLATE": "report.html",
    "STYLES": "style.css",
    "JAVASCRIPT": "report.js",
    "FONT_LICENSE": "Inter-OFL.txt",
    "FONT_NORMAL": "Inter-Regular.woff",
    "FONT_BOLD": "Inter-Bold.woff",
}
# Uma data fixa evita que o relógio local altere os bytes do ZIP.
ZIP_DATE = (2026, 12, 21, 0, 0, 0)


def version() -> str:
    tree = ast.parse((SRC / "__init__.py").read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "__version__":
            return ast.literal_eval(node.value)
    raise RuntimeError("Versão ausente em __init__.py")


def module_body(path: Path, imports: list[str], names: set[str]) -> str:
    """No portátil todos os módulos compartilham os mesmos nomes globais."""
    code = path.read_text(encoding="utf-8")
    lines = code.splitlines()
    for node in ast.parse(code, filename=str(path)).body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            local = isinstance(node, ast.ImportFrom) and (node.level or node.module == "__future__")
            if not local:
                statement = ast.get_source_segment(code, node)
                if statement not in imports:
                    imports.append(statement)
        elif isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and node.lineno == 1:
            pass  # A descrição do módulo dá lugar ao cabeçalho do script.
        else:
            if isinstance(node, (ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)):
                defined = [node.name]
            elif isinstance(node, ast.Assign):
                defined = [target.id for target in node.targets if isinstance(target, ast.Name)]
            else:
                continue
            for name in defined:
                if name in names:
                    raise RuntimeError(f"Definição repetida em {path.name}: {name}")
                names.add(name)
            continue
        for index in range(node.lineno - 1, node.end_lineno):
            lines[index] = ""
    return "# " + path.name + "\n" + "\n".join(lines).strip()


def asset_source(key: str, filename: str) -> str:
    path = SRC / "web" / filename
    if path.suffix == ".woff":
        encoded = base64.b64encode(path.read_bytes()).decode("ascii")
        chunks = (f'    "{encoded[i:i + 100]}"' for i in range(0, len(encoded), 100))
        return key + " = (\n" + "\n".join(chunks) + "\n)"
    # O repr preserva inclusive barras, aspas e quebras de linha dos recursos.
    return f"{key} = {path.read_text(encoding='utf-8')!r}"


def standalone(release: str) -> bytes:
    imports: list[str] = []
    names = {"__version__", *ASSETS}
    modules = [module_body(SRC / (name + ".py"), imports, names) for name in MODULES]
    header = [
        "#!/usr/bin/env python3",
        f'"""FollowLens {release} • arquivo portátil gerado por tools/build.py. Python 3.10+."""',
        "from __future__ import annotations", "", *imports, "",
        "if sys.version_info < (3, 10):",
        '    raise SystemExit("FollowLens requer Python 3.10 ou mais recente.")',
        "", f"__version__ = {release!r}",
    ]
    blocks = ["\n".join(header), *modules]
    blocks.extend(asset_source(key, filename) for key, filename in ASSETS.items())
    blocks.append('if __name__ == "__main__":\n    raise SystemExit(main())\n')
    result = "\n\n\n".join(blocks)
    compile(result, "followlens.py", "exec")
    return result.encode("utf-8")


def package_files(release: str) -> dict[str, bytes]:
    batch = (ROOT / "FollowLens.bat").read_text(encoding="ascii")
    return {
        "followlens.py": standalone(release),
        "FollowLens.bat": batch.replace("\n", "\r\n").encode("ascii"),
        "FollowLens.command": (ROOT / "FollowLens.command").read_bytes(),
        "FollowLens.sh": (ROOT / "FollowLens.sh").read_bytes(),
        "README.md": (ROOT / "docs" / "USO.md").read_bytes(),
        "Inter-OFL.txt": (SRC / "web" / "Inter-OFL.txt").read_bytes(),
        "LICENSE": (ROOT / "LICENSE").read_bytes(),
    }


def mode(filename: str) -> int:
    return 0o100755 if filename.endswith((".py", ".command", ".sh")) else 0o100644


def verify(archive: Path, members: dict[str, bytes]) -> None:
    """Compara o ZIP com os fontes atuais sem extrair nem executar o conteúdo."""
    with ZipFile(archive) as package:
        expected = {"FollowLens/" + name: blob for name, blob in members.items()}
        if sorted(package.namelist()) != sorted(expected):
            raise ValueError("Lista de arquivos do ZIP diferente da distribuição esperada.")
        for name, blob in expected.items():
            entry = package.getinfo(name)
            if entry.external_attr >> 16 != mode(name):
                raise ValueError(f"Permissões incorretas em {name}.")
            if entry.file_size != len(blob) or package.read(entry) != blob:
                raise ValueError(f"Conteúdo diferente em {name}.")


def build(release: str, members: dict[str, bytes]) -> None:
    DIST.mkdir(exist_ok=True)
    portable = DIST / "followlens.py"
    portable.write_bytes(members["followlens.py"])
    portable.chmod(0o755)
    dest = DIST / f"FollowLens-{release}.zip"
    with ZipFile(dest, "w") as archive:
        for filename, blob in members.items():
            entry = ZipInfo("FollowLens/" + filename, date_time=ZIP_DATE)
            entry.create_system = 3
            entry.external_attr = mode(filename) << 16
            archive.writestr(entry, blob, compress_type=ZIP_DEFLATED, compresslevel=9)
    verify(dest, members)
    checksum = hashlib.sha256(dest.read_bytes()).hexdigest()
    (DIST / "SHA256SUMS").write_bytes(f"{checksum}  {dest.name}\n".encode("ascii"))
    print(f"FollowLens {release} · {dest.name} · {dest.stat().st_size:,} bytes")


def release_notes(release: str) -> str:
    """Notas da versão a partir do CHANGELOG, com instruções de download e conferência."""
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    section = re.search(rf"^## {re.escape(release)}\b[^\n]*\n(.*?)(?=^## |\Z)", changelog, re.M | re.S)
    if not section:
        raise RuntimeError(f"CHANGELOG.md não tem a seção ## {release}.")
    package = f"FollowLens-{release}.zip"
    lines = [section.group(1).strip(), "", "## Como usar", "",
             f"Baixe `{package}` em **Assets**, extraia a pasta e abra o iniciador do seu sistema. "
             "Os arquivos **Source code** servem para desenvolvimento.", "", "## Como conferir o download", ""]
    sums = DIST / "SHA256SUMS"
    if sums.is_file():
        digest = sums.read_text(encoding="ascii").split()[0]
        lines += [f"SHA-256 de `{package}`: `{digest}`", ""]
    repo = os.environ.get("GITHUB_REPOSITORY", "guilhermehenn/FollowLens")
    lines += ["O pacote é montado pelo GitHub Actions e tem atestado de procedência. Com o GitHub CLI:", "",
              "```sh", f"gh attestation verify {package} -R {repo}", "```"]
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--verificar", type=Path, metavar="PACOTE.zip",
                        help="confere a distribuição com este código sem gravar em dist/")
    action.add_argument("--versao", action="store_true", help="mostra a versão do código-fonte")
    action.add_argument("--notas", action="store_true", help="mostra as notas da versão do CHANGELOG")
    args = parser.parse_args()
    release = version()
    if args.versao:
        print(release)
        return
    if args.notas:
        sys.stdout.reconfigure(encoding="utf-8")
        print(release_notes(release), end="")
        return
    members = package_files(release)
    if args.verificar is None:
        build(release, members)
        return
    try:
        verify(args.verificar, members)
    except (BadZipFile, CompressionError, OSError, RuntimeError, ValueError) as exc:
        parser.error(f"Falha na verificação do ZIP. {exc}")
    print(f"FollowLens {release} · {len(members)} arquivos conferidos · OK")


if __name__ == "__main__":
    main()
