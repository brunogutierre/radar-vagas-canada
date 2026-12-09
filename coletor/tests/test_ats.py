"""Leitores das plataformas de recrutamento, com respostas inventadas no formato real."""

from datetime import date

import httpx
import pytest

from coletor.fontes import ats
from coletor.http import ClienteHttp

GREENHOUSE = {
    "jobs": [
        {
            "id": 101,
            "title": "Senior Angular Developer ",
            "absolute_url": "https://job-boards.greenhouse.io/acme/jobs/101",
            "location": {"name": "Montreal"},
            "offices": [{"name": "Canada"}],
            "first_published": "2026-12-01T10:00:00-05:00",
            "content": "&lt;p&gt;Angular &amp;amp; RxJS&lt;/p&gt;",
        },
        {
            "id": 102,
            "title": "Backend Engineer",
            "absolute_url": "https://job-boards.greenhouse.io/acme/jobs/102",
            "location": {"name": "Austin, TX"},
            "offices": [{"name": "United States"}],
            "updated_at": "2026-12-02T10:00:00-05:00",
        },
    ]
}
LEVER = [
    {
        "id": "a-1",
        "text": "Full Stack Developer",
        "hostedUrl": "https://jobs.lever.co/acme/a-1",
        "categories": {"location": "Kanata, ON"},
        "country": "CA",
        "workplaceType": "hybrid",
        "createdAt": 1780345360758,
        "descriptionPlain": "Java e Angular",
    },
    {
        "id": "a-2",
        "text": "Remote Developer",
        "hostedUrl": "https://jobs.lever.co/acme/a-2",
        "categories": {"location": "Remote"},
        "country": "CA",
        "workplaceType": "remote",
    },
    {"id": "a-3", "text": "Dev", "hostedUrl": "u", "categories": {"location": "Paris"}},
]
ASHBY = {
    "jobs": [
        {
            "id": "x1",
            "title": "SAP MM Analyst",
            "jobUrl": "https://jobs.ashbyhq.com/acme/x1",
            "location": "Toronto",
            "isListed": True,
            "address": {"postalAddress": {"addressLocality": "Toronto", "addressRegion": "ON",
                                          "addressCountry": "Canada"}},
            "publishedAt": "2026-11-30T12:00:00.000+00:00",
            "descriptionPlain": "S/4HANA",
        },
        {"id": "x2", "title": "Oculta", "jobUrl": "u", "location": "Toronto", "isListed": False},
        {
            "id": "x3",
            "title": "Remote US",
            "jobUrl": "u",
            "location": "Remote",
            "isRemote": True,
            "address": {"postalAddress": {"addressCountry": "United States"}},
        },
    ]
}  # fmt: skip
SMART = {
    "totalFound": 2,
    "content": [
        {
            "id": "744",
            "name": "Analyste fonctionnel SAP",
            "company": {"name": "Acme Inc."},
            "releasedDate": "2026-12-07T20:10:56.616Z",
            "location": {"city": "Laval", "region": "QC", "country": "ca", "remote": False,
                         "fullLocation": "Laval, QC, Canada"},
        },
        {
            "id": "745",
            "name": "Fora",
            "location": {"city": "Bengaluru", "country": "in", "fullLocation": "Bengaluru, India"},
        },
    ],
}  # fmt: skip


def test_greenhouse_so_canada_com_descricao_sem_html():
    [vaga] = ats.ler_greenhouse(GREENHOUSE, "acme", "Acme")
    assert vaga.fonte == "greenhouse"
    assert vaga.externo_id == "acme:101"
    assert vaga.titulo == "Senior Angular Developer"
    assert (vaga.cidade, vaga.provincia) == ("Montreal", "QC")
    assert vaga.descricao == "Angular & RxJS"
    assert vaga.publicada_em == date(2026, 12, 1)
    assert vaga.empresa_nome == "Acme"
    assert vaga.extras == {"plataforma": "greenhouse"}


def test_lever_usa_pais_e_modalidade():
    vagas = ats.ler_lever(LEVER, "acme", "Acme")
    assert [v.externo_id for v in vagas] == ["acme:a-1", "acme:a-2"]
    assert (vagas[0].cidade, vagas[0].provincia, vagas[0].descricao) == (
        "Kanata", "ON", "Java e Angular",
    )  # fmt: skip
    assert vagas[0].publicada_em == date(2026, 6, 1)
    assert vagas[1].modalidade == "remoto"


def test_ashby_ignora_ocultas_e_outros_paises():
    [vaga] = ats.ler_ashby(ASHBY, "acme", "Acme")
    assert (vaga.titulo, vaga.cidade, vaga.provincia) == ("SAP MM Analyst", "Toronto", "ON")
    assert vaga.publicada_em == date(2026, 11, 30)


def test_smartrecruiters_monta_url_publica():
    [vaga] = ats.ler_smartrecruiters(SMART, "acme", "Acme")
    assert vaga.url == "https://jobs.smartrecruiters.com/acme/744"
    assert (vaga.cidade, vaga.provincia) == ("Laval", "QC")


def _cliente(rotas: dict[str, httpx.Response]) -> ClienteHttp:
    def responder(pedido: httpx.Request) -> httpx.Response:
        for trecho, resposta in rotas.items():
            if trecho in str(pedido.url):
                return resposta
        return httpx.Response(404)

    return ClienteHttp(transporte=httpx.MockTransport(responder), dormir=lambda _: None)


def test_listar_e_slug_inexistente():
    cliente = _cliente({"boards/acme/jobs": httpx.Response(200, json=GREENHOUSE)})
    assert [v.externo_id for v in ats.listar(cliente, "greenhouse", "acme", "Acme")] == ["acme:101"]
    with pytest.raises(ats.SemQuadro):
        ats.listar(cliente, "lever", "outra", "Outra")


def test_smartrecruiters_pagina_e_trata_lista_vazia_como_inexistente():
    pedidos = []

    def responder(pedido: httpx.Request) -> httpx.Response:
        pedidos.append(dict(pedido.url.params))
        if "acme" not in str(pedido.url):
            return httpx.Response(200, json={"totalFound": 0, "content": []})
        offset = int(pedido.url.params["offset"])
        job = {**SMART["content"][0], "id": str(offset)}
        return httpx.Response(200, json={"totalFound": 150, "content": [job]})

    cliente = ClienteHttp(transporte=httpx.MockTransport(responder), dormir=lambda _: None)
    vagas = ats.listar(cliente, "smartrecruiters", "acme", "Acme")
    assert [v.externo_id for v in vagas] == ["acme:0", "acme:100"]
    assert pedidos[0] == {"limit": "100", "offset": "0", "country": "ca"}
    with pytest.raises(ats.SemQuadro):
        ats.baixar(cliente, "smartrecruiters", "vazia")


def test_erro_que_nao_e_404_sobe():
    cliente = _cliente({"api.lever.co": httpx.Response(403)})
    with pytest.raises(ats.ErroHttp):
        ats.baixar(cliente, "lever", "acme")


def test_nome_do_quadro():
    cliente = _cliente(
        {"boards/acme": httpx.Response(200, json={"name": "Acme Corp"}),
         "boards/quebrado": httpx.Response(500)}
    )  # fmt: skip
    assert ats.nome_do_quadro(cliente, "greenhouse", "acme", {}) == "Acme Corp"
    assert ats.nome_do_quadro(cliente, "greenhouse", "quebrado", {}) is None
    assert ats.nome_do_quadro(cliente, "smartrecruiters", "acme", SMART) == "Acme Inc."
    assert ats.nome_do_quadro(cliente, "lever", "acme", LEVER) is None
