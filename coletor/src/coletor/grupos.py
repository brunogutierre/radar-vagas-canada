"""Classifica a localização de uma vaga no grupo de caminho de PR.

Grupos:
- remoto: trabalho 100% remoto (a cidade pesa menos);
- quebec: tudo no Quebec (residência atual; regras de imigração próprias);
- atlantico: NB, NS, PE, NL (Programa de Imigração do Atlântico, AIP);
- grandes_cidades: Vancouver, Toronto e Ottawa com seus arredores, e Alberta
  (Express Entry);
- rural: comunidades dos pilotos RCIP/FCIP (vêm do banco, tabela cidade_grupo);
- outros: demais locais fora do Quebec (também Express Entry).
"""

import re
from collections.abc import Mapping

from coletor.modelos import Modalidade
from coletor.nomes import sem_acento

ATLANTICO = frozenset({"NB", "NS", "PE", "NL"})
NOME_PROVINCIA = {"NB": "New Brunswick", "NS": "Nova Scotia", "PE": "PEI", "NL": "Newfoundland"}

_REGIOES: dict[tuple[str, str], frozenset[str]] = {
    ("BC", "Vancouver e região"): frozenset({
        "vancouver", "burnaby", "surrey", "richmond", "coquitlam", "north vancouver",
        "west vancouver", "new westminster", "delta", "langley", "port coquitlam", "port moody",
        "maple ridge", "pitt meadows", "white rock", "abbotsford", "mission", "chilliwack",
    }),
    ("ON", "Toronto e região"): frozenset({
        "toronto", "mississauga", "brampton", "markham", "vaughan", "richmond hill", "oakville",
        "burlington", "hamilton", "milton", "oshawa", "whitby", "ajax", "pickering", "newmarket",
        "aurora", "north york", "scarborough", "etobicoke", "york", "east york", "concord",
        "woodbridge", "maple", "thornhill", "stoney creek", "caledon", "bolton", "georgetown",
        "halton hills", "king city", "stouffville", "uxbridge", "clarington", "bowmanville",
    }),
    ("ON", "Ottawa e região"): frozenset({
        "ottawa", "kanata", "nepean", "orleans", "gloucester", "stittsville", "barrhaven",
        "manotick", "carp", "vanier",
    }),
    ("AB", "Calgary e região"): frozenset({
        "calgary", "airdrie", "cochrane", "okotoks", "chestermere", "rocky view county",
        "high river", "strathmore",
    }),
    ("AB", "Edmonton e região"): frozenset({
        "edmonton", "st albert", "sherwood park", "spruce grove", "leduc", "fort saskatchewan",
        "nisku", "acheson", "stony plain", "beaumont", "strathcona county", "parkland county",
    }),
}  # fmt: skip
_QUEBEC: dict[str, frozenset[str]] = {
    "Montréal e região": frozenset({
        "montreal", "laval", "longueuil", "brossard", "boucherville", "terrebonne",
        "repentigny", "saint laurent", "dorval", "pointe claire", "kirkland", "anjou",
        "lachine", "saint leonard", "mirabel", "blainville", "boisbriand", "saint jerome",
        "vaudreuil dorion", "chateauguay", "saint hubert", "mascouche", "saint eustache",
        "beloeil", "chambly", "saint jean sur richelieu", "verdun", "lasalle",
    }),
    "Québec e região": frozenset({
        "quebec", "levis", "sainte foy", "beauport", "charlesbourg", "l ancienne lorette",
        "saint augustin de desmaures", "boischatel",
    }),
}  # fmt: skip

Sobrescritas = Mapping[tuple[str, str], tuple[str, str | None]]


def chave_cidade(cidade: str | None) -> str:
    """Forma canônica do nome da cidade: 'Montréal' e 'MONTREAL' → 'montreal'."""
    texto = sem_acento(cidade or "").lower()
    texto = re.sub(r"\b(st|ste)\b\.?", lambda m: "saint" if m.group(1) == "st" else "sainte", texto)
    return " ".join(re.sub(r"[^a-z0-9]+", " ", texto).split())


# As listas acima são escritas de forma legível; aqui passam pela mesma normalização
# das cidades das vagas ("st albert" → "saint albert").
_REGIOES = {k: frozenset(map(chave_cidade, v)) for k, v in _REGIOES.items()}
_QUEBEC = {k: frozenset(map(chave_cidade, v)) for k, v in _QUEBEC.items()}


def classificar(
    cidade: str | None,
    provincia: str | None,
    modalidade: Modalidade | None = None,
    sobrescritas: Sobrescritas | None = None,
) -> tuple[str, str | None]:
    """Devolve (grupo, região) de uma vaga.

    `sobrescritas` vem da tabela cidade_grupo (ex.: comunidades rurais) e tem prioridade
    sobre as regras fixas, exceto para vagas remotas.
    """
    if modalidade == "remoto":
        return "remoto", None
    prov = (provincia or "").upper()
    cidade_k = chave_cidade(cidade)
    if sobrescritas and (cidade_k, prov) in sobrescritas:
        return sobrescritas[(cidade_k, prov)]
    if prov == "QC":
        regiao = next((r for r, cidades in _QUEBEC.items() if cidade_k in cidades), None)
        return "quebec", regiao
    if prov in ATLANTICO:
        return "atlantico", NOME_PROVINCIA[prov]
    for (prov_regiao, regiao), cidades in _REGIOES.items():
        if prov == prov_regiao and cidade_k in cidades:
            return "grandes_cidades", regiao
    if prov == "AB":
        return "grandes_cidades", "Alberta (outras cidades)"
    return "outros", None
