"""Dados fictícios e determinísticos. A demonstração nunca lê um arquivo pessoal."""

from __future__ import annotations

from datetime import date

from .model import PENDING, Profile, Results

DEMO_DAY = date(2026, 5, 16)


def sample():
    # Os pares de nomes e sobrenomes abaixo só existem no modo de demonstração.
    tags = ("luna.norte", "mar.cobalto", "iris.lunar", "caio.aurora", "brisa.pinhal",
            "leo.orbita", "lia.cedro", "rafa.onda", "noa.vale", "teo.nevoa")
    first = ("Luna", "Mar", "Íris", "Caio", "Brisa", "Leo", "Lia", "Rafa", "Noa", "Teo")
    last = ("Oliveira", "Nunes", "Silva", "Rocha", "Souza", "Lima", "Costa", "Rosa")
    base = 1778940000

    def names(start, total, step):
        profiles = {}
        for i in range(total):
            ix = i % len(tags)
            number = start + i // len(tags)
            login = f"{tags[ix]}_{number:02}"
            display = f"{first[ix]} {last[(i + i // len(tags)) % len(last)]}"
            profiles[login] = Profile(base - (i + 1) * step, display)
        return profiles

    both = names(1, 218, 101_492)
    return Results({
        "followers": {**both, **names(30, 166, 75_040)},
        "following": {**both, **names(60, 42, 102_260)},
        "close_friends": dict(list(both.items())[:36]),
        PENDING: names(80, 5, 157_650),
    })
