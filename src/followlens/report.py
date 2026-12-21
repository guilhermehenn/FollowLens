"""Monta as quatro listas e grava o relatório HTML autocontido."""

from __future__ import annotations

import base64
import errno
import hashlib
import html
import json
import math
import os
import re
from datetime import date, datetime, tzinfo
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple, TextIO

from . import __version__
from .assets import FONT_BOLD, FONT_LICENSE, FONT_NORMAL, JAVASCRIPT, STYLES, TEMPLATE
from .model import Category, Results, ReportError, categories, date_br
from .profiles import handle

MONTHS = "jan fev mar abr mai jun jul ago set out nov dez".split()
ARCHIVE_RX = re.compile(
    r"instagram[-_]([a-zA-Z0-9_.]{1,30})[-_]([0-9]{4}[-_][0-9]{2}[-_][0-9]{2})(?=$|[. _-])",
    re.I | re.ASCII,
)


@lru_cache(maxsize=4)
def contours(index: int) -> str:
    """Ilustrações vetoriais do cartão, sem imagens externas."""
    paths = []
    for i in range(18):
        t = i / 17
        cx, cy, rad = 166 - 11*t, 64 + 5*t, 27 + 61*t
        points = []
        for j in range(121):
            a = 2 * math.pi * j / 120
            amp = 0.015 + 0.13*t
            radius = rad * (1 + amp * math.sin((3+index)*a+index+t*4.2)
                            + amp * 0.42 * math.cos(2*a-t*3.3))
            x = cx + radius*math.cos(a)*(1+t*0.26)
            y = cy + radius*math.sin(a)
            points.append(f"{x:.1f},{y:.1f}")
        paths.append('<path d="M' + " ".join(points) + 'Z"/>')
    return ('<svg viewBox="0 0 224 128" class="waves" aria-hidden="true" '
            'fill="none" stroke="currentColor" stroke-width=".9">' + "".join(paths) + '</svg>')


def tab_html(index: int, group: Category) -> str:
    total = "indisponível"
    if group.people is not None:
        total = group.count.rstrip("*") + (" perfil" if len(group.people) == 1 else " perfis")
        if group.partial:
            total += ", resultado parcial"
    cls = " wide-number" if len(group.count) >= 7 else ""
    return f'''<a class="category {group.key}{cls}" id="show-{group.key}" href="#{group.key}" aria-controls="{group.key}" aria-label="{group.title}, {total}">
    {contours(index)}<span class="badge"><svg class="i" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><use href="#{group.symbol}"/></svg></span>
    <span class="amount">{group.count}</span><span class="clabel">{group.title}</span>
    </a>'''


def date_pt(day: date) -> str:
    return f"{day.day} {MONTHS[day.month-1]} {day.year:04d}"


@lru_cache(maxsize=512)
def report_dates(day: date) -> tuple[str, str]:
    """Muitos perfis compartilham a data. O horário dos pedidos continua individual."""
    return day.isoformat(), date_pt(day)


class ReportRow(NamedTuple):
    """Formato de cada item em template.profiles, consumido por report.js."""

    user: str
    name: str
    timestamp: int
    iso: str
    label: str


def report_row(user: str, group: Category, tz: tzinfo | None) -> ReportRow:
    profile = group.source[user]
    pending = group.key == "pendentes"
    name = profile.name if pending or group.key == "amigos" else ""
    if group.key != "amigos" and profile.stamp:
        try:
            moment = datetime.fromtimestamp(profile.stamp, tz)
            iso, label = report_dates(moment.date())
            if pending:
                if tz is None:
                    moment = moment.astimezone()
                return ReportRow(user, name, profile.stamp, moment.isoformat(timespec="seconds"), label)
            return ReportRow(user, name, profile.stamp, iso, label)
        except (ValueError, OSError, OverflowError):
            # A faixa de datas de fromtimestamp depende do sistema operacional.
            pass
    return ReportRow(user, name, 0, "", "")


def static_row(row: ReportRow, demo: bool) -> str:
    """Lista legível e navegável mesmo quando o navegador desativa JavaScript."""
    user = row.user
    name = f"<bdi>{html.escape(row.name)}</bdi>" if row.name else ""
    hour = " · " + row.iso[11:16] if len(row.iso) > 10 else ""
    when = f'<time datetime="{row.iso}">{row.label}{hour}</time>' if row.iso else ""
    profile = f"@{user}"
    if not demo:
        profile = (
            f'<a class="profile" href="https://www.instagram.com/{user}/" '
            f'target="_blank" rel="noopener noreferrer">@{user}</a>'
        )
    return f'<li data-u="{user}">{profile}{name}{when}</li>\n'


def write_section(out: TextIO, group: Category, tz: tzinfo | None, demo: bool) -> None:
    attrs = ' data-unavailable="true"' if group.people is None else ""
    if not group.people:
        attrs += ' data-empty="true"'
    zone = ""
    if group.key == "pendentes" and group.people:
        label = "fuso local da geração" if tz is None else str(tz).replace("-", "−")
        zone = f' · <span class="zone">{html.escape(label)}</span>'
    out.write(
        f'<section class="listing {group.key}" id="{group.key}" aria-labelledby="show-{group.key}"{attrs}>\n'
        f'<h2 class="list-heading">{group.description} <span>({group.count})</span>{zone}</h2>\n'
    )
    if not group.people:
        out.write(f'<p class="list-empty">{html.escape(group.empty_text)}</p></section>\n')
        return

    out.write(
        '<div class="table-wrap">\n'
        f'<div class="columns"><span>Usuário</span><span>{group.heading}</span><span>Instagram</span></div>\n'
        f'<ol class="page" role="list" aria-label="{group.description}"></ol>\n'
    )
    # Lotes limitam os temporários mesmo para nomes Unicode. O navegador só cria
    # elementos de lista para a página pedida ou para a impressão.
    batch_size = 1024
    for start in range(0, len(group.people), batch_size):
        users = group.people[start:start + batch_size]
        rows = [report_row(user, group, tz) for user in users]
        payload = json.dumps(rows, ensure_ascii=False, separators=(",", ":"))
        out.write('<template class="profiles">' + html.escape(payload, quote=False) + '</template>\n')
        out.write(f'<noscript><ol class="static-list" role="list" start="{start + 1}">\n')
        out.writelines(static_row(row, demo) for row in rows)
        out.write('</ol></noscript>\n')
    out.write('</div></section>\n')


def archive_info(source: Path) -> tuple[str, date | None]:
    candidate = source
    if source.is_dir():
        for part in ("followers_and_following", "connections"):
            if candidate.name.lower() == part:
                candidate = candidate.parent
    match = ARCHIVE_RX.match(candidate.name)
    if not match:
        return "", None
    try:
        stamp = date.fromisoformat(match.group(2).replace("_", "-"))
    except ValueError:
        stamp = None
    return handle(match.group(1)), stamp


def write_html(out: TextIO, report: Results, groups: list[Category], mutual: int | None,
               user: str, day: date, date_label: str, tz: tzinfo | None, demo: bool = False) -> None:
    followers, following, both = report.totals(mutual)
    formatted = date_br(day)
    # O conteúdo do script é fixo. Os perfis ficam fora dele e são escapados para HTML.
    js = "\n" + JAVASCRIPT + "\n"
    digest = base64.b64encode(hashlib.sha256(js.encode("utf-8")).digest()).decode("ascii")
    fields = {
        "VERSION": __version__,
        "ACCOUNT": "@" + html.escape(user) if user else "Minha conta",
        "DATE_SHORT": date_pt(day), "DATE_ISO": day.isoformat(), "DATE_BR": formatted,
        "DATE_LABEL": date_label + " ",
        "FOOTNOTE": "Os dados refletem a exportação e podem ter mudado.",
        "WARNINGS": "".join(f"<p>{html.escape(msg)}</p>" for msg in report.warnings),
        "FOLLOWERS": followers, "FOLLOWING": following, "BOTH": both,
        "PROFILE_ACTION": (
            '<span class="profile example">Exemplo</span>' if demo else
            '<a class="profile" target="_blank" rel="noopener noreferrer">'
            '<span class="full">Ver perfil</span><span class="short">Perfil</span>'
            '<svg class="i" viewBox="0 0 24 24" aria-hidden="true"><use href="#external"/></svg></a>'
        ),
        "TABS": "\n".join(tab_html(i, g) for i, g in enumerate(groups)),
        "CSS": STYLES.replace("{{FONT_NORMAL}}", FONT_NORMAL).replace("{{FONT_BOLD}}", FONT_BOLD),
        "JS": JAVASCRIPT, "HASH": digest, "LICENSE": FONT_LICENSE.replace("--", "—"),
    }
    if demo:
        fields.update(
            FOOTNOTE="Demonstração com dados fictícios.",
            LINK_NOTE="Os links de perfil estão desativados.",
            WARNINGS='<p><strong>Demonstração</strong> · Os perfis são fictícios e os links estão desativados.</p>',
        )
    else:
        fields["LINK_NOTE"] = "Os perfis abrem no Instagram em uma nova aba."
    # Um único passe evita reinterpretar marcações que apareçam nos nomes.
    # As linhas são gravadas aos poucos para não duplicar o relatório na memória.
    offset = 0
    for match in re.finditer(r"\{\{([A-Z_]+)\}\}", TEMPLATE):
        out.write(TEMPLATE[offset:match.start()])
        key = match.group(1)
        if key == "SECTIONS":
            for group in groups:
                write_section(out, group, tz, demo)
        else:
            out.write(fields[key])
        offset = match.end()
    out.write(TEMPLATE[offset:])


def create_file(default_path: Path, requested: Path | None) -> tuple[Path, TextIO]:
    first = requested if requested else default_path
    if first.suffix.lower() != ".html":
        raise ReportError("A saída deve ser um arquivo com extensão .html.")
    if not first.parent.is_dir():
        raise ReportError("A pasta de destino não existe. Escolha uma pasta existente.")
    for i in range(1, 10001):
        target = first if i == 1 else first.with_name(f"{first.stem}-{i}.html")
        try:
            stream = open(target, "x", encoding="utf-8", newline="\n",
                          opener=lambda path, flags: os.open(path, flags, 0o600))
        except FileExistsError:
            if requested:
                raise ReportError("O arquivo de saída já existe. Use outro nome ou omita -o para numerar as cópias.") from None
        else:
            return target, stream
    raise ReportError("Há muitos relatórios com o mesmo nome. Selecione outra saída com -o.")


class SavedReport(NamedTuple):
    path: Path
    groups: list[Category]
    mutual: int | None
    account: str
    day: date
    date_label: str
    relocated: bool = False


def writable_target(directory: Path, filename: str, output: Path | None,
                    alternatives: tuple[Path, ...] = ()) -> tuple[Path, TextIO, bool]:
    """Sem -o, tenta pastas alternativas quando a pasta de origem recusa a gravação."""
    try:
        path, stream = create_file(directory / filename, output)
        return path, stream, False
    except OSError as exc:
        if output is not None or not (isinstance(exc, PermissionError) or exc.errno == errno.EROFS):
            raise
        failure = exc
    for folder in alternatives:
        try:
            if folder.resolve() == directory.resolve():
                continue
            path, stream = create_file(folder / filename, None)
            return path, stream, True
        except (OSError, ReportError):
            continue
    raise failure


def save_report(source: Path, report: Results, output: Path | None, account: str,
                export_date: date | None, tz: tzinfo | None, demo: bool = False,
                alternatives: tuple[Path, ...] = ()) -> SavedReport:
    """Gera o HTML somente depois da leitura. Nunca substitui uma saída anterior."""
    output = output.expanduser().absolute() if output else None
    groups, mutual = categories(report)
    original_user, original_day = archive_info(source) if not demo else ("", None)
    if account and not handle(account):
        raise ReportError("Identificador de conta inválido.")
    account = handle(account) or original_user
    known_day = export_date or original_day
    day = known_day or datetime.now(tz).date()
    date_label = "Exportação de" if known_day else "Gerado em"
    if demo:
        date_label = "Demonstração de"
    directory = source if source.is_dir() else source.parent
    filename = "FollowLens-Demo.html" if demo else f'FollowLens-{account or "conexoes"}-{day.isoformat()}.html'
    path, stream, relocated = writable_target(directory, filename, output, alternatives)
    identity = os.fstat(stream.fileno())
    try:
        with stream:
            write_html(stream, report, groups, mutual, account, day, date_label, tz, demo)
    except BaseException:
        try:
            if os.path.samestat(identity, path.lstat()):
                path.unlink()
        except OSError:
            pass
        raise
    return SavedReport(path, groups, mutual, account, day, date_label, relocated)
