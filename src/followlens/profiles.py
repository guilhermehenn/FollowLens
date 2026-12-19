"""Normalização dos identificadores, nomes e horários das conexões."""
from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterator
from functools import lru_cache
from urllib.parse import unquote, urlsplit

from .model import Profile

HANDLE_RX = re.compile(r"[a-zA-Z0-9_.]{1,30}")
BIDI_CONTROLS = "\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069\ufeff"
USERNAME_FIELDS = ("username", "nomedeusuario", "nombredeusuario", "usuario")


def handle(value: object) -> str:
    if not isinstance(value, str):
        return ""
    text = value.strip().removeprefix("@")
    if not HANDLE_RX.fullmatch(text) or text[0] == "." or text[-1] == "." or ".." in text:
        return ""
    return text.lower()


def from_url(value: object) -> str:
    """Extrai só um identificador. O endereço original nunca vai para o HTML."""
    if not isinstance(value, str) or len(value) > 4096:
        return ""
    try:
        # urlsplit pode remover tabulações e quebras, unindo partes de dois nomes.
        if re.search(r"[\x00-\x1f\x7f]", value):
            return ""
        url = urlsplit(value.strip())
        if url.scheme not in ("http", "https") or url.netloc.lower() not in {
            "instagram.com", "www.instagram.com", "m.instagram.com"
        }:
            return ""
        path = unquote(url.path).strip("/")
        if path == "_u" or any(char.isspace() for char in path):
            return ""
        return handle(path.removeprefix("_u/"))
    except ValueError:
        return ""


def text_value(value: object) -> str:
    """Repara o texto de alguns JSONs da Meta sem danificar Unicode válido."""
    if not isinstance(value, str):
        return ""
    text = value[:1024]
    if not text.isascii():
        for encoding in ("latin-1", "cp1252"):
            try:
                text = text.encode(encoding).decode("utf-8")
                break
            except UnicodeError:
                continue
    text = unicodedata.normalize("NFC", text)
    text = "".join(
        char for char in text
        if char.isspace() or (unicodedata.category(char) not in {"Cc", "Cs"} and char not in BIDI_CONTROLS)
    )
    text = " ".join(text.split())[:256]
    return text if unicodedata.normalize("NFKC", text).strip(" \u1160\u115f\u200b") else ""


@lru_cache(maxsize=64)
def key_name(s: str) -> str:
    normalized = unicodedata.normalize("NFKD", text_value(s)).casefold()
    return re.sub("[^a-z0-9]", "", normalized)


def timestamp(value: object) -> int:
    if isinstance(value, str) and re.fullmatch("[0-9]{1,13}", value):
        value = int(value)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return 0
    if not 0 < value < 10_000_000_000_000:
        return 0
    if value >= 1_000_000_000_000:
        value /= 1000
    # Datas além do ano 9999 não têm representação em datetime.
    return int(value) if value < 253_402_214_400 else 0


def label_fields(fields: object) -> dict[str, object]:
    if not isinstance(fields, list):
        return {}
    result = {}
    for field in fields:
        if isinstance(field, dict) and isinstance(label := field.get("label"), str):
            result[key_name(label[:1024])] = field.get("value")
    return result


def profile_rows(row: object) -> Iterator[tuple[str, Profile] | None]:
    """Cada posição inválida também consome uma unidade do limite de registros."""
    if isinstance(row, str):
        user = handle(row) or from_url(row)
        yield (user, Profile()) if user else None
        return
    if not isinstance(row, dict):
        yield None
        return

    # Os registros mais comuns só trazem string_list_data. Trate os rótulos
    # apenas quando presentes, sem usar o endereço de um site como perfil.
    key = None
    direct = ""
    name = None
    if "label_values" in row:
        values = label_fields(row["label_values"])
        key = next((key for key in USERNAME_FIELDS if key in values), None)
        if key:
            direct = handle(values[key])
        name = values.get("name") or values.get("nome") or values.get("nombre")
    if not direct and "username" in row:
        direct = handle(row["username"])
    name = name or row.get("name") or row.get("full_name")
    name = text_value(name) if name else ""
    stamp = timestamp(row["timestamp"]) if "timestamp" in row else 0
    strings = row.get("string_list_data")
    if not isinstance(strings, list) or not strings:
        strings = [row]

    if len(strings) == 1 and (direct or key):
        if not stamp and isinstance(strings[0], dict):
            stamp = timestamp(strings[0].get("timestamp"))
        yield (direct, Profile(stamp, name)) if direct else None
        return

    # Um único registro pode conter mais de uma pessoa. Cada posição consome
    # o limite, mesmo que haja um username no nível superior.
    represented = False
    for item in strings:
        if not isinstance(item, dict):
            yield None
            continue
        value = item.get("value")
        user = handle(value) or from_url(item.get("href")) or from_url(value)
        if not user and len(strings) == 1:
            user = handle(row.get("title"))
        if not user:
            yield None
            continue
        if user == direct:
            represented = True
        # Não transfira o nome e a data de uma pessoa para outro identificador.
        own_metadata = not direct or user == direct
        item_stamp = timestamp(item.get("timestamp")) or (stamp if own_metadata else 0)
        yield user, Profile(item_stamp, name if own_metadata else "")
    if direct and not represented:
        yield direct, Profile(stamp, name)
