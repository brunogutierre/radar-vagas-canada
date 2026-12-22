"""Descoberta dos quadros de vagas (slugs, validação do nome e gravação)."""

import httpx
import pytest

from coletor import cli, descobrir
from coletor.descobrir import Candidato

VAGA_GH = {
    "id": 1, "title": "Angular Dev", "absolute_url": "https://gh/1",
    "location": {"name": "Toronto, ON"},
}  # fmt: skip
VAGA_LEVER = {
    "id": "l1", "text": "Dev", "hostedUrl": "https://lever/l1",
    "categories": {"location": "Montreal"}, "country": "CA",
}  # fmt: skip


def test_slugs_do_nome():
    assert descobrir.slugs("Sony Pictures Imageworks Canada Inc.") == [
        Candidato("sonypicturesimageworks", curto=False),
        Candidato("sony-pictures-imageworks", curto=False),
        Candidato("sony", curto=True),
    ]
    assert descobrir.slugs("Levio Conseils") == [Candidato("levio", curto=False)]
    assert descobrir.slugs("Groupe Canada Inc.") == []


@pytest.mark.parametrize(
    ("quadro", "empresa", "esperado"),
    [
        ("Levio", "Levio Conseils", True),
        ("Rodeo FX", "Rodeo Fx", True),
        ("Sony Pictures Imageworks", "Sony Pictures Imageworks Canada Inc.", True),
        ("Sony Music", "Sony Pictures Imageworks Canada Inc.", False),
        ("", "Levio", False),
    ],
)
def test_nomes_batem(quadro, empresa, esperado):
    assert descobrir.nomes_batem(quadro, empresa) is esperado


def _responder(rotas: dict[str, httpx.Response]):
    def responder(pedido: httpx.Request) -> httpx.Response:
        caminho = pedido.url.path
        for final, resposta in rotas.items():
            if caminho.endswith(final):
                return resposta
        if "smartrecruiters" in str(pedido.url):
            return httpx.Response(200, json={"totalFound": 0, "content": []})
        return httpx.Response(404)

    return responder


def test_procurar_valida_nome_e_slug_curto(cliente_mock):
    cliente = cliente_mock(
        _responder({
            # "sony" no Greenhouse é de outra empresa; "sony" no Lever não tem nome: recusado
            "boards/sony/jobs": httpx.Response(200, json={"jobs": [VAGA_GH]}),
            "boards/sony": httpx.Response(200, json={"name": "Sony Music"}),
            "postings/sony": httpx.Response(200, json=[VAGA_LEVER]),
            # o nome inteiro no Lever é aceito
            "postings/sony-pictures-imageworks": httpx.Response(200, json=[VAGA_LEVER]),
        })
    )  # fmt: skip
    achado = descobrir.procurar(cliente, 7, "Sony Pictures Imageworks Canada Inc.")
    assert (achado.tipo, achado.slug, achado.vagas_canada) == (
        "lever", "sony-pictures-imageworks", 1,
    )  # fmt: skip


def test_procurar_ignora_quadro_sem_vagas_no_canada(cliente_mock):
    fora = {**VAGA_GH, "location": {"name": "Austin, TX"}}
    cliente = cliente_mock(
        _responder({"boards/acme/jobs": httpx.Response(200, json={"jobs": [fora]})})
    )
    assert descobrir.procurar(cliente, 1, "Acme") is None


def _empresa(banco, chave, nome, sugestao):
    return banco.execute(
        "insert into public.empresa (chave, nome, bruno_sugestao) values (%s, %s, %s) returning id",
        (chave, nome, sugestao),
    ).fetchone()[0]


def test_descobrir_grava_achados_e_marca_verificadas(banco, cliente_mock):
    levio = _empresa(banco, "levio", "Levio", 3)
    outra = _empresa(banco, "outra", "Outra Empresa", 2)
    _empresa(banco, "baixa", "Baixa", 1)  # sugestão < 2: fica de fora
    banco.commit()
    cliente = cliente_mock(
        _responder({
            "boards/levio/jobs": httpx.Response(200, json={"jobs": [VAGA_GH]}),
            "boards/levio": httpx.Response(200, json={"name": "Levio"}),
        })
    )  # fmt: skip

    resumo = descobrir.descobrir(banco, cliente)
    assert resumo.verificadas == 2
    assert [(a.empresa, a.tipo, a.slug) for a in resumo.achados] == [
        ("Levio", "greenhouse", "levio")
    ]
    fonte = banco.execute(
        "select empresa_id, tipo, slug, status, config from public.fonte_empresa"
    ).fetchall()
    assert fonte == [(levio, "greenhouse", "levio", "ativa", {"vagas_canada": 1})]
    verificadas = banco.execute(
        "select id from public.empresa where ats_verificado_em is not null order by id"
    ).fetchall()
    assert verificadas == [(levio,), (outra,)]

    # Na rodada seguinte não há mais candidatas (achadas ou verificadas há pouco).
    assert descobrir.descobrir(banco, cliente).verificadas == 0


def test_erro_de_rede_nao_marca_verificada(banco, cliente_mock):
    _empresa(banco, "levio", "Levio", 3)
    banco.commit()
    cliente = cliente_mock(lambda _: httpx.Response(503))
    resumo = descobrir.descobrir(banco, cliente)
    assert (resumo.verificadas, len(resumo.erros)) == (0, 1)
    assert banco.execute(
        "select count(*) from public.empresa where ats_verificado_em is null"
    ).fetchone() == (1,)


def test_cli_descobrir_ats(banco, cliente_mock, monkeypatch, url_banco, caplog):
    _empresa(banco, "levio", "Levio", 3)
    banco.commit()
    cliente = cliente_mock(_responder({}))
    monkeypatch.setenv("RADAR_DB_URL", url_banco)
    monkeypatch.setattr(cli, "ClienteHttp", lambda: cliente)
    caplog.set_level("INFO")
    assert cli.main(["descobrir-ats", "--limite", "5", "--dry-run"]) == 0
    assert "Empresas procuradas: 1; quadros achados: 0" in caplog.text
    assert banco.execute(
        "select count(*) from public.empresa where ats_verificado_em is null"
    ).fetchone() == (1,)
