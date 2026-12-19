"""Regras de comparação e contagens compartilhadas pelo terminal e pelo HTML."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import NamedTuple

# Solicitações recentes ou recebidas não são pedidos enviados ainda pendentes.
PENDING = "pending_follow_requests"
KINDS = {
    "followers": "Seguidores",
    "following": "Seguindo",
    "close_friends": "Melhores Amigos",
    PENDING: "pedidos enviados pendentes",
}


class ReportError(Exception):
    """Falha que pode ser explicada sem exibir registros pessoais."""


class Profile(NamedTuple):
    stamp: int = 0
    name: str = ""


Accounts = dict[str, Profile]


def date_br(day: date) -> str:
    return f"{day.day:02d}/{day.month:02d}/{day.year:04d}"


def br(number: int | None, partial: bool = False) -> str:
    if number is None:
        return "—"
    return f"{number:,}".replace(",", ".") + ("*" if partial else "")


@dataclass(slots=True)
class Results:
    # None distingue uma lista indisponível de um conjunto vazio de perfis.
    lists: dict[str, Accounts | None]
    warnings: list[str] = field(default_factory=list)
    unavailable: dict[str, str] = field(default_factory=dict)
    partial: set[str] = field(default_factory=set)

    @property
    def partial_comparison(self) -> bool:
        return "followers" in self.partial or "following" in self.partial

    def totals(self, mutual: int | None) -> tuple[str, str, str]:
        def count(kind: str) -> str:
            people = self.lists[kind]
            return br(len(people) if people is not None else None, kind in self.partial)

        return count("followers"), count("following"), br(mutual, self.partial_comparison)


@dataclass(frozen=True, slots=True)
class Category:
    key: str
    title: str
    description: str
    heading: str
    symbol: str
    people: list[str] | None
    source: Accounts
    empty_text: str
    partial: bool = False

    @property
    def count(self) -> str:
        return br(len(self.people) if self.people is not None else None, self.partial)


def alphabetical(user: str) -> tuple[str, str]:
    return user.replace(".", "").replace("_", ""), user


def recent(accounts: Accounts, exclude: Accounts | None = None) -> list[str]:
    users = (user for user in accounts if not exclude or user not in exclude)
    return sorted(users, key=lambda user: (-accounts[user].stamp, *alphabetical(user)))


def categories(report: Results) -> tuple[list[Category], int | None]:
    followers = report.lists["followers"]
    following = report.lists["following"]
    close = report.lists["close_friends"]
    pending = report.lists[PENDING]
    only_followers = only_following = mutual = None
    if followers is not None and following is not None:
        only_followers = recent(followers, following)
        only_following = recent(following, followers)
        # Os demais seguidores também estão em "seguindo". Dispensa um terceiro conjunto.
        mutual = len(followers) - len(only_followers)

    unavailable = "Comparação indisponível. São necessárias as listas completas de seguidores e de quem você segue."
    return [
        Category(
            "seguem", "Me seguem, mas não sigo", "Quem segue você e você não segue de volta",
            "Segue você desde", "entrando", only_followers, followers or {},
            unavailable if only_followers is None else "Nenhum perfil nesta lista de seguidores.",
            report.partial_comparison,
        ),
        Category(
            "sigo", "Sigo, mas não me seguem", "Quem você segue e não segue você de volta",
            "Você segue desde", "saindo", only_following, following or {},
            unavailable if only_following is None else "Nenhum perfil nesta lista de contas que você segue.",
            report.partial_comparison,
        ),
        Category(
            "amigos", "Melhores Amigos", "Melhores Amigos", "Nome no Instagram", "estrela",
            sorted(close, key=alphabetical) if close is not None else None, close or {},
            report.unavailable.get("close_friends", "Sua lista de Melhores Amigos está vazia."),
            "close_friends" in report.partial,
        ),
        Category(
            "pendentes", "Pendentes de seguir", "Pedidos que você enviou e que ainda aguardavam resposta",
            "Pedido enviado em", "relogio", recent(pending) if pending is not None else None, pending or {},
            report.unavailable.get(PENDING, "Você não tinha pedidos enviados pendentes na exportação."),
            PENDING in report.partial,
        ),
    ], mutual
