"""Orquestração da coleta sem banco: avaliação, detalhe com limite e falhas isoladas."""

from datetime import date

import httpx
import pytest

from coletor import coletar
from coletor.casar import Casador
from coletor.fontes import jobbank
from coletor.fontes.jobbank import Consulta
from coletor.http import ErroHttp
from coletor.modelos import VagaBruta
from coletor.repo import DadosEmpresa, Referencias

HOJE = date(2026, 12, 6)
LEVIO = DadosEmpresa("2026Q2", date(2026, 6, 30), True, (), 3, 3)


def _vaga(titulo: str, empresa: str = "Levio Conseils Inc.", **extras) -> VagaBruta:
    return VagaBruta(
        fonte="jobbank", externo_id=titulo, url="https://exemplo.ca", titulo=titulo,
        empresa_nome=empresa, cidade="Québec", provincia="QC", extras=extras,
    )  # fmt: skip


@pytest.fixture
def refs() -> Referencias:
    return Referencias(Casador([("levio conseils", 1)], {}), {1: LEVIO}, {})


# ---------------------------------------------------------------- avaliar


def test_avaliar_usa_contexto_da_empresa_casada(refs):
    a = coletar.avaliar(_vaga("Développeur Angular"), refs, HOJE)
    assert (a.grupo, a.casamento.empresa_id) == ("quebec", 1)
    assert a.pontuacoes["bruno"].indice == "alto"
    assert a.pontuacoes["monica"].relevancia == 0
    assert a.relevante


def test_avaliar_ignora_contexto_de_casamento_nao_confirmado():
    refs = Referencias(Casador([("alithya canada", 1)], {}), {1: LEVIO}, {})
    a = coletar.avaliar(_vaga("Développeur Angular", "Alythia Canada"), refs, HOJE)
    assert a.casamento is not None
    assert not a.casamento.confirmado
    assert "Empresa fora da base de LMIA/AIP" in a.pontuacoes["bruno"].motivos


def test_avaliar_sem_referencias():
    a = coletar.avaliar(_vaga("Truck driver"), None, HOJE)
    assert a.casamento is None
    assert not a.relevante


def test_aceita_sem_permis_vem_dos_extras(refs):
    a = coletar.avaliar(_vaga("software developer", "Outra", aceita_sem_permis=True), refs, HOJE)
    assert "+ Aceita quem não tem permis (provável LMIA)" in a.pontuacoes["bruno"].motivos


# ---------------------------------------------------------------- avaliar_novas


def test_so_relevantes_sao_detalhadas_ate_o_limite(refs):
    detalhadas = []

    def detalhar(vaga: VagaBruta) -> VagaBruta:
        detalhadas.append(vaga.titulo)
        return vaga

    novas = [_vaga("Truck driver"), _vaga("Java Developer"), _vaga("SAP Consultant")]
    resumo = coletar.Resumo()
    avaliacoes = coletar.avaliar_novas(novas, refs, detalhar, HOJE, resumo, limite_detalhes=1)
    assert detalhadas == ["Java Developer"]
    assert [a.vaga.titulo for a in avaliacoes] == ["Java Developer", "SAP Consultant"]
    assert resumo.detalhadas == 1


def test_detalhe_pode_descartar_vaga(refs):
    def detalhar(vaga: VagaBruta) -> VagaBruta:  # título original revela estágio
        return _vaga("Developer intern")

    avaliacoes = coletar.avaliar_novas(
        [_vaga("software developer")], refs, detalhar, HOJE, coletar.Resumo()
    )
    assert avaliacoes == []


def test_falha_no_detalhe_mantem_avaliacao_pelo_titulo(refs):
    def detalhar(vaga: VagaBruta) -> VagaBruta:
        raise ErroHttp("HTTP 503", 503)

    resumo = coletar.Resumo()
    avaliacoes = coletar.avaliar_novas([_vaga("Java Developer")], refs, detalhar, HOJE, resumo)
    assert len(avaliacoes) == 1
    assert resumo.erros == ["detalhe Java Developer: HTTP 503"]
    assert resumo.status == "parcial"


# ---------------------------------------------------------------- buscar_todas


def test_consulta_com_falha_nao_derruba_as_outras(cliente_mock, responder_jobbank):
    def responder(requisicao: httpx.Request) -> httpx.Response:
        if requisicao.url.params.get("fn21") == "99999":
            return httpx.Response(500)
        return responder_jobbank(requisicao)

    resumo = coletar.Resumo()
    consultas = [Consulta("ruim", {"fn21": "99999"}), Consulta("a", {"fn21": "1"}),
                 Consulta("b", {"fn21": "2"})]  # fmt: skip
    with cliente_mock(responder) as cliente:
        vagas = coletar.buscar_todas(cliente, consultas, 2, resumo)
    assert sorted(vagas) == ["50858321", "50864124", "50870589"]  # sem repetição
    assert len(resumo.erros) == 1
    assert resumo.erros[0].startswith("consulta ruim:")


def test_coletar_sem_banco_so_avalia(cliente_mock):
    with cliente_mock() as cliente:
        resumo = coletar.coletar_jobbank(None, cliente, [Consulta("a", {})], hoje=HOJE)
    assert (resumo.vistas, resumo.conhecidas, resumo.novas_relevantes) == (3, 0, 2)
    # o detalhe gravado é de uma vaga de desenvolvimento que cita Java: conta para o Bruno
    assert resumo.por_pessoa == {"bruno": 2, "monica": 2}
    assert resumo.detalhadas == 2
    assert resumo.detalhes()["erros"] == []
    assert {a.vaga.externo_id for a in resumo.avaliacoes} == {"50870589", "50864124"}
    assert all(a.vaga.fonte == jobbank.FONTE for a in resumo.avaliacoes)
