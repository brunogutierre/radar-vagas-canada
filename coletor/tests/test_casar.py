import pytest

from coletor.casar import Casador, Casamento

EMPRESAS = [
    ("levio conseils", 1),
    ("conseillers en gestion et informatique cgi", 2),
    ("source code solutions", 3),
    ("daloyde holdings", 4),
    ("groupe technologies desjardins", 5),
    ("ibm", 6),
]
APELIDOS = {"mary brown s chicken and taters": 4, "cgi": 2}


@pytest.fixture(scope="module")
def casador() -> Casador:
    return Casador(EMPRESAS, APELIDOS)


@pytest.mark.parametrize(
    ("nome", "esperado"),
    [
        ("Levio Conseils Inc.", Casamento(1, 1.0, "exato")),
        ("CGI", Casamento(2, 1.0, "apelido")),
        ("Daloyde Holdings Ltd. o/a Something New", Casamento(4, 0.95, "parte")),
        ("Mary Brown's Chicken & Taters (Daloyde)", Casamento(4, 0.95, "parte")),
        ("IBM Canada Ltd", None),  # curto e diferente: sem similaridade
    ],
)
def test_casamentos_diretos(casador, nome, esperado):
    assert casador.casar(nome) == esperado


def test_similaridade_tolera_pequenas_diferencas(casador):
    casamento = casador.casar("Groupe Technologie Desjardins")
    assert casamento is not None
    assert casamento.empresa_id == 5
    assert casamento.metodo == "similaridade"
    assert casamento.confirmado


def test_nome_parecido_mas_menor_nao_casa(casador):
    # token_set_ratio daria 100 aqui; token_sort_ratio não
    assert casador.casar("Source Code") is None


def test_sugestao_fica_a_confirmar():
    casador = Casador([("alithya canada", 1)], {})
    casamento = casador.casar("Alythia Canada")
    assert casamento is not None
    assert not casamento.confirmado
    assert 0.85 <= casamento.confianca < 0.92


@pytest.mark.parametrize("nome", [None, "", "  ", "Inc."])
def test_nomes_vazios(casador, nome):
    assert casador.casar(nome) is None
