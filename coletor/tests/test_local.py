import pytest

from coletor.local import Local, interpretar


@pytest.mark.parametrize(
    ("texto", "pais", "esperado"),
    [
        ("Montreal", None, Local("Montreal", "QC", None)),
        ("Toronto, ON", None, Local("Toronto", "ON", None)),
        ("Vancouver, British Columbia, Canada", None, Local("Vancouver", "BC", None)),
        ("Trois-Rivières, Québec", None, Local("Trois-Rivières", "QC", None)),
        ("Québec, Canada", None, Local("Québec", "QC", None)),
        ("Remote - Canada", None, Local(None, None, "remoto")),
        ("Hybrid (Ottawa)", None, Local("Ottawa", "ON", "hibrido")),
        ("Télétravail, Québec", None, Local("Québec", "QC", "remoto")),
        ("Remote, US or Canada", None, Local(None, None, "remoto")),
        ("Remote", "CA", Local(None, None, "remoto")),
        ("Halifax, NS", "ca", Local("Halifax", "NS", None)),
        ("Some Town", "ca", Local("Some Town", None, None)),
    ],
)
def test_locais_no_canada(texto, pais, esperado):
    assert interpretar(texto, pais) == esperado


@pytest.mark.parametrize(
    ("texto", "pais"),
    [
        (None, None),
        ("", None),
        ("Remote", None),  # remoto de onde? sem país, fica de fora
        ("New York, NY", None),
        ("London, United Kingdom", None),
        ("Bengaluru, KA, India", "in"),
        ("Toronto, ON", "us"),  # país explícito manda
        ("Remote - USA", None),
    ],
)
def test_locais_fora_ou_desconhecidos(texto, pais):
    assert interpretar(texto, pais) is None
