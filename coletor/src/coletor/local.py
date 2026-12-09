"""Interpreta o local de vagas vindas de fontes sem formato fixo (sites das empresas, alertas).

Exemplos: "Montreal", "Toronto, ON", "Vancouver, British Columbia, Canada",
"Remote - Canada", "Kanata, ON", "Hybrid (Ottawa)". Devolve cidade, província (sigla) e
modalidade, ou None quando o local não é no Canadá (ou não dá para saber).
"""

import re
from dataclasses import dataclass

from coletor.grupos import chave_cidade
from coletor.modelos import Modalidade

PROVINCIAS: dict[str, tuple[str, ...]] = {
    "AB": ("alberta",),
    "BC": ("british columbia", "colombie britannique"),
    "MB": ("manitoba",),
    "NB": ("new brunswick", "nouveau brunswick"),
    "NL": ("newfoundland and labrador", "newfoundland", "terre neuve et labrador"),
    "NS": ("nova scotia", "nouvelle ecosse"),
    "NT": ("northwest territories",),
    "NU": ("nunavut",),
    "ON": ("ontario",),
    "PE": ("prince edward island", "ile du prince edouard"),
    "QC": ("quebec province", "province of quebec", "province de quebec"),
    "SK": ("saskatchewan",),
    "YT": ("yukon",),
}

# Cidades que aparecem sozinhas ("Montreal") nos sites das empresas. "quebec" sozinho é a
# cidade (e a província ao mesmo tempo): QC de qualquer jeito.
CIDADES: dict[str, str] = {
    **dict.fromkeys(("montreal", "quebec", "laval", "gatineau", "sherbrooke", "longueuil",
                     "levis", "trois rivieres", "saguenay", "brossard", "saint laurent"), "QC"),
    **dict.fromkeys(("toronto", "ottawa", "mississauga", "brampton", "markham", "vaughan",
                     "kanata", "waterloo", "kitchener", "london", "hamilton", "oakville",
                     "burlington", "guelph", "kingston", "windsor", "richmond hill",
                     "north york", "sudbury", "greater sudbury", "barrie", "oshawa"), "ON"),
    **dict.fromkeys(("vancouver", "burnaby", "surrey", "victoria", "kelowna", "richmond",
                     "north vancouver", "coquitlam", "nanaimo", "kamloops"), "BC"),
    **dict.fromkeys(("calgary", "edmonton", "red deer", "lethbridge"), "AB"),
    **dict.fromkeys(("winnipeg", "brandon", "steinbach"), "MB"),
    **dict.fromkeys(("regina", "saskatoon", "moose jaw"), "SK"),
    **dict.fromkeys(("halifax", "dartmouth"), "NS"),
    **dict.fromkeys(("moncton", "fredericton", "saint john", "dieppe"), "NB"),
    **dict.fromkeys(("st john s", "saint john s"), "NL"),
    "charlottetown": "PE",
}  # fmt: skip

_REMOTO = re.compile(r"\b(remote|remot[eo]|teletravail|a distance|work from home|wfh)\b")
_HIBRIDO = re.compile(r"\b(hybrid|hybride)\b")
_CANADA = re.compile(r"\bcanada\b")
_FORA = re.compile(
    r"\b(united states|usa|us|u s|united kingdom|uk|india|france|mexico|germany|"
    r"philippines|australia|brazil|ireland|poland|spain|portugal|netherlands)\b"
)


# Separa "Cidade, Prov" e "Remote - Canada", mas não "Trois-Rivières".
_SEPARADOR = re.compile(r"\s[-\u2013]\s|[,/|()]")


@dataclass(frozen=True, slots=True)
class Local:
    cidade: str | None
    provincia: str | None
    modalidade: Modalidade | None


def _provincia_no_texto(partes: list[str]) -> str | None:
    for parte in partes:
        if parte.upper() in PROVINCIAS and len(parte) == 2:
            return parte.upper()
        for sigla, nomes in PROVINCIAS.items():
            if parte in nomes:
                return sigla
    return None


def interpretar(texto: str | None, pais: str | None = None) -> Local | None:
    """`pais` (código ISO, quando a fonte informa) desempata locais sem país no texto."""
    if not texto and not pais:
        return None
    bruto = (texto or "").strip()
    k = chave_cidade(bruto)
    modalidade: Modalidade | None = (
        "remoto" if _REMOTO.search(k) else "hibrido" if _HIBRIDO.search(k) else None
    )
    partes = [chave_cidade(p) for p in _SEPARADOR.split(bruto) if chave_cidade(p)]
    provincia = _provincia_no_texto(partes)
    cidade_conhecida = next((p for p in partes if p in CIDADES), None)
    if provincia is None and cidade_conhecida and not _FORA.search(k):
        # "London" sozinho é Ontário; "London, United Kingdom" não.
        provincia = CIDADES[cidade_conhecida]

    no_canada = (pais or "").lower() == "ca" or provincia is not None or bool(_CANADA.search(k))
    if (
        not no_canada
        or (pais and pais.lower() != "ca")
        or (_FORA.search(k) and not provincia and not _CANADA.search(k))
    ):
        return None

    ignorar = {"canada", "remote", "hybrid", "hybride", "teletravail", "on site", "onsite"}
    cidade = next(
        (p for p in _SEPARADOR.split(bruto)
         if (c := chave_cidade(p)) and c not in ignorar and _provincia_no_texto([c]) is None
         and not _REMOTO.search(c) and not _HIBRIDO.search(c)
         and not _CANADA.search(c) and not _FORA.search(c)),
        None,
    )  # fmt: skip
    return Local(cidade.strip() if cidade else None, provincia, modalidade)
