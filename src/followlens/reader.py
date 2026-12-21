"""Leitura seletiva das listas de conexões do Instagram, de um ZIP ou de uma pasta."""

from __future__ import annotations

import json
import os
import re
import stat
import zipfile
import zlib
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import BinaryIO, NamedTuple

from .model import KINDS, PENDING, Accounts, Profile, ReportError, Results, br
from .profiles import profile_rows

MIB = 1024 * 1024
MAX_FILE = 64 * MIB
MAX_TOTAL = 128 * MIB
MAX_RECORDS = 200_000
MAX_FILES = 250_000
MAX_PARTS = 2_000
MAX_DEPTH = 8
FILE_RX = re.compile(r"(" + "|".join(map(re.escape, KINDS)) + r")(?:_([0-9]+))?\.(json|html?)", re.I | re.ASCII)
HINT = ("Escolha a exportação do Instagram em JSON com Seguidores e seguindo. "
        "Para comparar todas as contas, inclua todo o período.")


class Part(NamedTuple):
    kind: str
    number: int
    obj: Path | zipfile.ZipInfo


def is_link(info: os.stat_result) -> bool:
    # No Windows isso inclui junções de diretório.
    return (stat.S_ISLNK(info.st_mode) or
            bool(getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 1024)))


def disk_entries(root: Path, depth: int = MAX_DEPTH) -> Iterator[tuple[str, Path]]:
    """Limita a profundidade e ignora pastas ocultas, junções e links."""
    root = root.resolve()
    pending = [(root, 0)]
    visited = 0
    while pending:
        folder, level = pending.pop()
        try:
            listing = os.scandir(folder)
        except PermissionError:
            # Uma subpasta protegida não deve impedir a leitura das listas acessíveis.
            if folder == root:
                raise
            continue
        with listing as entries:
            for item in entries:
                visited += 1
                if visited > MAX_FILES:
                    raise ReportError("A pasta é muito grande. Selecione somente a pasta followers_and_following.")
                if item.name.startswith(".") or item.name.casefold() == "__macosx":
                    continue
                if item.is_symlink():
                    continue
                if item.is_dir(follow_symlinks=False):
                    if level < depth and not is_link(item.stat(follow_symlinks=False)):
                        pending.append((Path(item.path), level + 1))
                elif FILE_RX.fullmatch(item.name):
                    info = item.stat(follow_symlinks=False)
                    if not is_link(info) and stat.S_ISREG(info.st_mode):
                        p = Path(item.path)
                        if p.resolve().is_relative_to(root):
                            yield p.relative_to(root).as_posix(), p


def zip_entries(archive: zipfile.ZipFile) -> Iterator[tuple[str, zipfile.ZipInfo]]:
    if len(archive.infolist()) > MAX_FILES:
        raise ReportError("Há muitas entradas no ZIP. Selecione a pasta extraída followers_and_following.")
    for info in archive.infolist():
        name = info.filename
        if info.is_dir() or not FILE_RX.fullmatch(name.rsplit("/", 1)[-1]):
            continue
        parts = PurePosixPath(name).parts
        if any(p.casefold() == "__macosx" for p in parts):
            continue
        if (name.startswith("/") or "\\" in name or ":" in name or ".." in parts
                or info.orig_filename != name or stat.S_ISLNK(info.external_attr >> 16)):
            raise ReportError("O ZIP contém uma lista com caminho ou tipo inválido. Use o ZIP original do Instagram.")
        if not any(p.startswith(".") for p in parts):
            yield name, info


def select_parts(entries: Iterable[tuple[str, Path | zipfile.ZipInfo]]) -> tuple[dict[str, list[Part]], int, str]:
    """Uma execução corresponde a uma única conta e a uma única exportação.

    Devolve as partes de uma única pasta, quantos arquivos de outras pastas ficaram de fora
    e o caminho da pasta usada, relativo à seleção.
    """
    folders: dict[PurePosixPath, list[Part]] = {}
    found_html = False
    count = 0
    for name, obj in entries:
        path = PurePosixPath(name)
        match = FILE_RX.fullmatch(path.name)
        if not match:
            continue
        kind, number, extension = match.groups()
        if extension.lower() != "json":
            found_html = True
            continue
        count += 1
        if count > MAX_PARTS or (number and len(number) > 6):
            raise ReportError("Há partes em excesso ou numeração inválida nas listas de conexões.")
        index = 1 if number is None else int(number)
        folders.setdefault(path.parent, []).append(Part(kind.lower(), index, obj))
    if not folders:
        msg = ("As listas deste arquivo estão em HTML. " if found_html
               else "Nenhuma lista de conexões foi encontrada. ")
        raise ReportError(msg + HINT)
    if len(folders) > 1:
        # Outras áreas da exportação podem repetir nomes de arquivo. A pasta oficial
        # das conexões tem prioridade. Sem ela, a escolha fica com o usuário.
        official = [f for f in folders if f.name.casefold() == "followers_and_following"]
        if len(official) != 1:
            raise ReportError(
                "Há listas em mais de uma pasta. Selecione uma única pasta "
                "followers_and_following para não misturar contas."
            )
    chosen = official[0] if len(folders) > 1 else next(iter(folders))
    ignored = count - len(folders[chosen])
    parts: dict[str, list[Part]] = {kind: [] for kind in KINDS}
    for part in folders[chosen]:
        parts[part.kind].append(part)
    for kind, items in parts.items():
        items.sort(key=lambda p: p.number)
        if len({p.number for p in items}) < len(items):
            raise ReportError(f"Há partes repetidas em {KINDS[kind]}. Use uma única exportação original.")
    return parts, ignored, chosen.as_posix()


@contextmanager
def open_list(part: Part, archive: zipfile.ZipFile | None) -> Iterator[BinaryIO]:
    obj = part.obj
    if isinstance(obj, zipfile.ZipInfo):
        if obj.flag_bits & 1:
            raise ReportError("O ZIP contém uma lista protegida por senha. Selecione a pasta já descompactada.")
        if obj.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
            raise ReportError("O método de compactação não é compatível. Selecione a pasta já descompactada.")
        if obj.file_size > MAX_FILE:
            raise ReportError(f"Uma parte de {KINDS[part.kind]} excede {MAX_FILE // MIB} MiB.")
        if archive is None:
            raise ReportError("Arquivo ZIP indisponível.")
        with archive.open(obj) as stream:
            yield stream
    else:
        flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
        flags |= getattr(os, "O_NONBLOCK", 0)
        with os.fdopen(os.open(obj, flags), "rb") as stream:
            info = os.fstat(stream.fileno())
            if info.st_size > MAX_FILE:
                raise ReportError(f"Uma parte de {KINDS[part.kind]} excede {MAX_FILE // MIB} MiB.")
            if not stat.S_ISREG(info.st_mode) or is_link(info):
                raise ReportError("A pasta contém uma lista que não é um arquivo regular.")
            yield stream


_JSON_SPACE = re.compile(r"[ \n\t\r]*")
_ARRAY_COMMA = re.compile(r"[ \n\t\r]*,[ \n\t\r]*")
_ARRAY_START = re.compile(r'(?:\{[ \n\t\r]*"([a-z_]+)"[ \n\t\r]*:[ \n\t\r]*)?\[')


def reject_constant(_: str) -> None:
    # O decodificador do Python aceita NaN e Infinity por padrão.
    raise ValueError("Número JSON inválido")


def unique_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """Impeça que uma segunda chave substitua uma lista ou um identificador."""
    values = dict(pairs)
    if len(values) != len(pairs):
        raise ValueError("Chave JSON repetida")
    return values


_DECODER = json.JSONDecoder(parse_constant=reject_constant, object_pairs_hook=unique_fields)


def document_rows(text: str, kind: str) -> Iterator[object]:
    """Decodifica cada item das listas usuais, sem manter a árvore JSON inteira."""
    wrappers = ("relationships_" + kind, kind)
    if kind == PENDING:
        wrappers += ("relationships_follow_requests_sent", "relationships_follow_requests_pending")

    start = _JSON_SPACE.match(text).end()
    match = _ARRAY_START.match(text, start)
    if match and (not match[1] or match[1] in wrappers):
        pos = _JSON_SPACE.match(text, match.end()).end()
        if not text.startswith("]", pos):
            while True:
                row, pos = _DECODER.raw_decode(text, pos)
                yield row
                comma = _ARRAY_COMMA.match(text, pos)
                if not comma:
                    pos = _JSON_SPACE.match(text, pos).end()
                    break
                pos = comma.end()
        if not text.startswith("]", pos):
            raise ValueError("Lista sem fechamento")
        end = _JSON_SPACE.match(text, pos + 1).end()
        if match[1]:
            if text.startswith(",", end):
                # Mantém a validação de metadados posteriores sem decodificar a lista de novo.
                extra = _DECODER.decode("{" + text[end + 1:])
                if not extra or any(key in extra for key in wrappers):
                    raise ValueError("Listas repetidas")
                return
            if not text.startswith("}", end):
                raise ValueError("Objeto sem fechamento")
            end = _JSON_SPACE.match(text, end + 1).end()
        if end != len(text):
            raise ValueError("Conteúdo depois da lista")
        return

    # Perfil isolado ou objeto com metadados antes da lista.
    document = _DECODER.decode(text)
    if isinstance(document, dict):
        keys = [key for key in wrappers if key in document]
        if len(keys) > 1:
            raise ValueError("Listas repetidas")
        if keys:
            document = document[keys[0]]
    if isinstance(document, list):
        yield from document
    elif isinstance(document, dict) and any(
        key in document for key in ("label_values", "string_list_data", "username")
    ):
        yield document
    else:
        raise ReportError(f"Estrutura JSON desconhecida em {KINDS[kind]}. {HINT}")


@dataclass(slots=True)
class ReadBudget:
    remaining: int = MAX_TOTAL
    records: int = 0

    def consume_record(self) -> None:
        self.records += 1
        if self.records > MAX_RECORDS:
            raise ReportError(f"A exportação excede o limite de {br(MAX_RECORDS)} registros.")


def load_part(part: Part, archive: zipfile.ZipFile | None, budget: ReadBudget) -> Iterator[object]:
    allowed = min(MAX_FILE, budget.remaining)
    with open_list(part, archive) as stream:
        raw = stream.read(allowed + 1)
    if len(raw) > allowed:
        raise ReportError(
            f"Limite de leitura excedido. Máximo de {MAX_FILE // MIB} MiB por arquivo "
            f"e {MAX_TOTAL // MIB} MiB no total."
        )
    budget.remaining -= len(raw)
    try:
        text = raw.decode("utf-8-sig")
        del raw
        yield from document_rows(text, part.kind)
    except (ValueError, RecursionError):
        raise ReportError(
            f"JSON inválido em {KINDS[part.kind]}, parte {part.number}. Confira se o download terminou."
        ) from None


def read_kind(items: list[Part], archive: zipfile.ZipFile | None, budget: ReadBudget) -> tuple[Accounts, int, int]:
    people: Accounts = {}
    skipped = duplicates = 0
    for part in items:
        for row in load_part(part, archive, budget):
            for entry in profile_rows(row):
                budget.consume_record()
                if entry is None:
                    skipped += 1
                    continue
                user, profile = entry
                previous = people.get(user)
                if previous is not None:
                    duplicates += 1
                    profile = Profile(max(profile.stamp, previous.stamp), previous.name or profile.name)
                people[user] = profile
    return people, skipped, duplicates


def read_lists(selection: tuple[dict[str, list[Part]], int, str], archive: zipfile.ZipFile | None) -> Results:
    parts, ignored, chosen = selection
    result = Results(dict.fromkeys(KINDS))
    missing = result.unavailable
    absent = []
    budget = ReadBudget()
    for kind, label in KINDS.items():
        items = parts[kind]
        if not items:
            absent.append(label)
            missing[kind] = f"A lista de {label} não foi incluída na exportação."
            continue
        if any(item.number != i for i, item in enumerate(items, 1)):
            missing[kind] = f"A lista {label} está incompleta. Confira a numeração dos arquivos."
            continue

        people, skipped, duplicates = read_kind(items, archive, budget)
        if skipped and not people:
            missing[kind] = f"Nenhum identificador de perfil válido foi encontrado em {label}."
            continue
        if skipped:
            result.partial.add(kind)
            detail = "1 registro sem @ válido" if skipped == 1 else f"{br(skipped)} registros sem @ válido"
            result.warnings.append(
                f"* Resultado parcial. A lista de {label} contém {detail}. "
                "Os totais e as listas marcados usam apenas os perfis identificados."
            )
        if duplicates:
            detail = "1 registro repetido" if duplicates == 1 else f"{br(duplicates)} registros repetidos"
            result.warnings.append(f"A lista de {label} tinha {detail}. Cada @ foi contado uma vez.")
        result.lists[kind] = people

    comparison_errors = [missing[k] for k in ("followers", "following") if k in missing]
    if comparison_errors and "close_friends" in missing and PENDING in missing:
        raise ReportError(" ".join(missing.values()) + " " + HINT)
    if absent:
        labels = ", ".join(absent[:-1]) + " e " + absent[-1] if len(absent) > 1 else absent[0]
        result.warnings.append(f"A exportação não inclui {labels}.")
    result.warnings.extend(message for kind, message in missing.items() if parts[kind])
    if comparison_errors:
        result.warnings.append("Para comparar, inclua Seguidores e Seguindo de todo o período.")
    if ignored:
        files = ("1 arquivo de lista em outra pasta foi ignorado" if ignored == 1
                 else f"{br(ignored)} arquivos de lista em outras pastas foram ignorados")
        result.warnings.append(f"A análise usou só a pasta {chosen}. {files}.")
    return result


def analyze(source: Path, depth: int = MAX_DEPTH) -> Results:
    """Abre apenas o conteúdo das listas necessárias, sem extrair os outros dados."""
    if source.is_dir():
        return read_lists(select_parts(disk_entries(source, depth)), None)
    if not source.is_file():
        raise ReportError("O caminho informado não é um arquivo ZIP ou uma pasta de exportação.")
    if source.suffix.lower() in {".html", ".htm"} and FILE_RX.fullmatch(source.name):
        raise ReportError("As listas deste arquivo estão em HTML. " + HINT)
    if source.suffix.lower() in {".html", ".htm", ".json"}:
        raise ReportError("Selecione o ZIP original ou a pasta que contém as listas em JSON.")
    try:
        with zipfile.ZipFile(source) as archive:
            return read_lists(select_parts(zip_entries(archive)), archive)
    except (zipfile.BadZipFile, zipfile.LargeZipFile, EOFError, NotImplementedError, zlib.error,
            UnicodeError, RuntimeError, ValueError):
        raise ReportError("Não foi possível ler o ZIP. Confira se ele está íntegro e se o download terminou.") from None
