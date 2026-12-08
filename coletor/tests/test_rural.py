from datetime import date

import pytest

from coletor import coletar
from coletor.modelos import VagaBruta
from coletor.pontuar import pontuar
from coletor.rural import carregar

HOJE = date(2026, 12, 8)


@pytest.fixture(scope="module")
def rural():
    return carregar()


def test_dados_empacotados(rural):
    ids = {c.id for c in rural.comunidades}
    assert len(ids) == 18  # 14 RCIP + 6 FCIP; Sudbury e Timmins estão nos dois
    assert {"sudbury", "timmins", "peninsule-acadienne", "kelowna", "pictou-county"} <= ids


@pytest.mark.parametrize(
    ("cidade", "prov", "noc", "empresa", "esperado"),
    [
        ("Timmins", "ON", "13110", "Extendicare (Timmins)", ("designada", "FCIP")),
        ("TIMMINS", "ON", "13110", "Outra Empresa", ("ocupacao", "FCIP")),
        ("Timmins", "ON", "21232", None, ("comunidade", "RCIP/FCIP")),
        ("Kapuskasing", "ON", "12200", None, ("ocupacao", "RCIP/FCIP")),
        ("Vernon", "BC", "13100", "Doane Grant Thornton LLP", ("designada", "RCIP")),
        ("Caraquet", "NB", "13110", "UNI Coopération financière", ("designada", "FCIP")),
        ("Sault Ste. Marie", "ON", None, "KPMG", ("designada", "RCIP")),  # NOCs não publicados
        ("Sudbury", "ON", "13110", "Acme", ("ocupacao", "FCIP")),
    ],
)
def test_situacao(rural, cidade, prov, noc, empresa, esperado):
    e = rural.avaliar(cidade, prov, noc, empresa)
    assert (e.situacao, e.programa) == esperado


def test_fora_das_comunidades(rural):
    assert rural.avaliar("Toronto", "ON", "13110", None) is None
    assert rural.avaliar("Timmins", "QC", "13110", None) is None  # mesma cidade, outra província
    assert rural.avaliar(None, None, None, None) is None


def test_rotulo_e_grupo(rural):
    timmins = rural.avaliar("Timmins", "ON", "13110", None)
    acadie = rural.avaliar("Shippagan", "NB", "13110", None)
    assert timmins.rotulo == "Timmins e região (FCIP)"
    assert timmins.grupo_rural
    assert not acadie.grupo_rural  # no Atlântico a vaga continua no grupo do AIP


# ---------------------------------------------------------------- pontuação


def test_admin_da_monica_sobe_no_rural(rural):
    elegivel = rural.avaliar("Timmins", "ON", "13110", "Extendicare (Timmins)")
    fora = pontuar("monica", "Administrative assistant", hoje=HOJE, extras={"noc": "13110"})
    dentro = pontuar("monica", "Administrative assistant", hoje=HOJE, extras={"noc": "13110"},
                     rural=elegivel)  # fmt: skip
    assert (fora.relevancia, fora.indice) == (1, "baixo")
    assert (dentro.relevancia, dentro.indice) == (2, "alto")
    assert dentro.motivos[0] == "+ Empresa designada no Rural: Timmins e região (FCIP)"


def test_ocupacao_do_perfil_aparece_so_no_rural(rural):
    elegivel = rural.avaliar("Vernon", "BC", "12200", None)
    titulo = "bookkeeper"
    assert pontuar("monica", titulo, hoje=HOJE, extras={"noc": "12200"}).relevancia == 0
    p = pontuar("monica", titulo, hoje=HOJE, extras={"noc": "12200"}, rural=elegivel)
    assert (p.relevancia, p.indice) == (2, "medio")
    assert "+ Ocupação do seu perfil (NOC 12200)" in p.motivos
    assert "+ Ocupação prioritária no Rural: North Okanagan-Shuswap (RCIP)" in p.motivos


def test_so_a_comunidade_nao_da_pontos(rural):
    local = rural.avaliar("Timmins", "ON", None, None)
    p = pontuar("bruno", "Angular Developer", hoje=HOJE, rural=local)
    assert p.indice == "medio"
    assert "Comunidade do Rural: Timmins e região (RCIP/FCIP)" in p.motivos
    assert pontuar("monica", "bookkeeper", hoje=HOJE, extras={"noc": "12200"},
                   rural=local).relevancia == 0  # fmt: skip


# ---------------------------------------------------------------- coleta


def _vaga(titulo, cidade, prov, **extras) -> VagaBruta:
    return VagaBruta(fonte="jobbank", externo_id="1", url="https://x/1", titulo=titulo,
                     empresa_nome="Extendicare (Timmins)", cidade=cidade, provincia=prov,
                     extras=extras)  # fmt: skip


def test_avaliar_poe_vaga_rural_no_grupo_rural():
    a = coletar.avaliar(_vaga("administrative assistant", "Timmins", "ON", noc="13110"), None, HOJE)
    assert (a.grupo, a.regiao) == ("rural", "Timmins e região")
    assert a.rural.situacao == "designada"
    assert a.pontuacoes["monica"].relevancia == 2


def test_vaga_rural_e_detalhada_mesmo_sem_titulo_relevante():
    a = coletar.avaliar(_vaga("bookkeeper", "Timmins", "ON"), None, HOJE)
    assert not a.relevante
    assert a.vale_detalhar  # o NOC vem na página da vaga
    assert not coletar.avaliar(_vaga("bookkeeper", "Toronto", "ON"), None, HOJE).vale_detalhar


def test_remoto_continua_remoto():
    vaga = VagaBruta(fonte="jobbank", externo_id="2", url="https://x/2", titulo="SAP MM Analyst",
                     cidade="Timmins", provincia="ON", modalidade="remoto")  # fmt: skip
    assert coletar.avaliar(vaga, None, HOJE).grupo == "remoto"


def test_consulta_so_rural_descarta_vagas_de_fora():
    fora = coletar.avaliar(
        _vaga("accounts payable clerk", "Toronto", "ON", so_rural=True), None, HOJE
    )
    dentro = coletar.avaliar(_vaga("accounts payable clerk", "Timmins", "ON", so_rural=True,
                                   noc="12200"), None, HOJE)  # fmt: skip
    assert not fora.vale_detalhar
    assert dentro.pontuacoes["monica"].relevancia == 2  # 1 (AP/AR) + NOC do perfil no Rural
    assert dentro.rural.situacao == "designada"
