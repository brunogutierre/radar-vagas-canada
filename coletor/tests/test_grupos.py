import pytest

from coletor.grupos import chave_cidade, classificar


@pytest.mark.parametrize(
    ("cidade", "esperado"),
    [
        ("Montréal", "montreal"),
        ("MONTREAL", "montreal"),
        ("St. John's", "saint john s"),
        ("Ste-Foy", "sainte foy"),
        ("Vaudreuil-Dorion", "vaudreuil dorion"),
        (None, ""),
    ],
)
def test_chave_cidade(cidade, esperado):
    assert chave_cidade(cidade) == esperado


@pytest.mark.parametrize(
    ("cidade", "provincia", "esperado"),
    [
        ("Montréal", "QC", ("quebec", "Montréal e região")),
        ("Lévis", "QC", ("quebec", "Québec e região")),
        ("Gatineau", "QC", ("quebec", None)),  # perto de Ottawa, mas é Quebec
        ("Moncton", "NB", ("atlantico", "New Brunswick")),
        ("Charlottetown", "pe", ("atlantico", "PEI")),
        ("Surrey", "BC", ("grandes_cidades", "Vancouver e região")),
        ("Mississauga", "ON", ("grandes_cidades", "Toronto e região")),
        ("Kanata", "ON", ("grandes_cidades", "Ottawa e região")),
        ("St. Albert", "AB", ("grandes_cidades", "Edmonton e região")),
        ("Red Deer", "AB", ("grandes_cidades", "Alberta (outras cidades)")),
        ("Kelowna", "BC", ("outros", None)),
        ("Winnipeg", "MB", ("outros", None)),
        (None, None, ("outros", None)),
    ],
)
def test_classificar(cidade, provincia, esperado):
    assert classificar(cidade, provincia) == esperado


def test_remoto_vence_a_cidade():
    assert classificar("Toronto", "ON", "remoto") == ("remoto", None)


def test_sobrescrita_do_banco_tem_prioridade():
    rurais = {("timmins", "ON"): ("rural", "Timmins (RCIP)")}
    assert classificar("Timmins", "ON", sobrescritas=rurais) == ("rural", "Timmins (RCIP)")
    assert classificar("Toronto", "ON", sobrescritas=rurais)[0] == "grandes_cidades"
