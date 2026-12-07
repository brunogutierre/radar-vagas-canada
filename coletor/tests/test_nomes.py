import pytest

from coletor.nomes import apelidos, chave, parte_legal, partes_nome, sem_acento


def test_sem_acento_remove_diacriticos():
    assert sem_acento("Québec Lévis Ltée") == "Quebec Levis Ltee"


@pytest.mark.parametrize(
    ("nome", "esperado"),
    [
        ("CGI Inc.", "cgi"),
        ("CGI INC", "cgi"),
        ("Les Tourbières Berger Ltée", "les tourbieres berger"),
        ("A & H Pizza Inc.", "a and h pizza"),
        ("H. A. PARTNERS LTD.", "h a partners"),
        ("  ", ""),
        (None, ""),
    ],
)
def test_chave_normaliza(nome, esperado):
    assert chave(nome) == esperado


def test_chave_iguala_grafias_diferentes():
    assert chave("Agropur coopérative") == chave("AGROPUR COOPERATIVE")
    assert chave("Solace Power Incorporated") == chave("Solace Power Inc.")


@pytest.mark.parametrize(
    ("nome", "esperado"),
    [
        ("D2D Restaurant Inc. o/a Tim Hortons", ["D2D Restaurant Inc.", "Tim Hortons"]),
        ("X Ltd dba Y", ["X Ltd", "Y"]),
        ("Tim Hortons Shediac (Corey Craig Ltd)", ["Tim Hortons Shediac", "Corey Craig Ltd"]),
        ("Shopify Inc.", ["Shopify Inc."]),
    ],
)
def test_partes_nome(nome, esperado):
    assert partes_nome(nome) == esperado


@pytest.mark.parametrize(
    ("nome", "esperado"),
    [
        # razão social antes do o/a
        ("BLUEMOUNT GROUP LIMITED o/a Genji Sushi", "BLUEMOUNT GROUP LIMITED"),
        # razão social entre parênteses (padrão das listas de NB)
        ("Tim Hortons Shediac (Corey Craig Ltd)", "Corey Craig Ltd"),
        ("MARY BROWN'S CHICKEN & TATERS ( C& A HOLDINGS)", "C& A HOLDINGS"),
        # sem pista de razão social: fica a primeira parte
        ("Dolma Food (Moncton)", "Dolma Food"),
        ("Shopify", "Shopify"),
    ],
)
def test_parte_legal(nome, esperado):
    assert parte_legal(nome) == esperado


def test_apelidos_inclui_partes_e_ignora_curtos():
    assert apelidos("Daloyde Holdings Ltd. o/a Mary Brown's Chicken and Taters") == {
        "daloyde holdings o a mary brown s chicken and taters",
        "daloyde holdings",
        "mary brown s chicken and taters",
    }
    assert apelidos("ABC Inc.") == set()  # "abc" é curto demais para servir de apelido
