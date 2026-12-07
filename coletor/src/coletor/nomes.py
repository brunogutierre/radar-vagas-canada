"""Normalização de nomes de empresas.

Os nomes nas listas oficiais (LMIA, AIP) e nos anúncios de vaga são digitados à mão:
"CGI Inc.", "CGI INC", "Conseillers en gestion et informatique CGI inc." etc.
A função `chave` gera uma forma canônica para comparar nomes sem depender de
maiúsculas, acentos, pontuação ou sufixos legais.

Mesma regra usada para gerar a base de empresas; mudanças aqui exigem regerar o seed.
"""

import re
import unicodedata

SUFIXOS_LEGAIS = frozenset(
    {
        "inc", "incorporated", "ltd", "limited", "ltee", "corp", "corporation", "co",
        "company", "ulc", "llp", "lp", "llc", "plc", "cie", "enr", "senc", "sec", "the",
    }
)  # fmt: skip

# "Razão social o/a Nome comercial", "X dba Y", "X faisant affaires sous Y"
_RE_OA = re.compile(
    r"\s+(?:o/a|o\.a\.|operating as|dba|d/b/a|s/n|faisant affaires sous)\s+", re.IGNORECASE
)
_RE_PARENTESES = re.compile(r"^(.*?)\s*\((.*?)\)\s*$")
# Palavras que indicam razão social (e não nome comercial)
_RE_LEGAL = re.compile(
    r"\b(inc|incorporated|ltd|limited|ltee|corp|corporation|holdings|enterprises|ulc|llc"
    r"|llp|lp|co|cooperative|association|society|societe)\b"
)
TAMANHO_MINIMO_APELIDO = 4


def sem_acento(texto: str) -> str:
    """Remove acentos e outros sinais diacríticos."""
    decomposto = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in decomposto if not unicodedata.combining(c))


def chave(nome: str | None) -> str:
    """Forma canônica do nome: minúsculas, sem acentos, pontuação e sufixos legais.

    >>> chave("Conseillers en gestion et informatique CGI Inc.")
    'conseillers en gestion et informatique cgi'
    """
    texto = sem_acento(nome or "").lower().replace("&", " and ")
    texto = re.sub(r"[^a-z0-9]+", " ", texto)
    return " ".join(p for p in texto.split() if p not in SUFIXOS_LEGAIS)


def partes_nome(nome: str) -> list[str]:
    """Separa razão social e nome comercial ('o/a', 'dba' ou parênteses)."""
    partes = [p.strip() for p in _RE_OA.split(nome) if p.strip()]
    if len(partes) == 1 and (m := _RE_PARENTESES.match(nome)):
        partes = [m.group(1).strip(), m.group(2).strip()]
    return partes


def parte_legal(nome: str) -> str:
    """Entre as partes do nome, a que parece razão social (tem Inc, Ltd, Holdings...).

    Em franquias ("Tim Hortons (Corey Craig Ltd)") é a razão social que identifica
    a empresa; o nome comercial é compartilhado por vários franqueados.
    """
    partes = partes_nome(nome)
    legais = [p for p in partes if _RE_LEGAL.search(sem_acento(p).lower())]
    if legais:
        return legais[0]
    return partes[0] if partes else nome


def apelidos(nome: str) -> set[str]:
    """Chaves alternativas de um nome: a completa e a de cada parte."""
    candidatos = {nome, *partes_nome(nome)}
    if m := _RE_PARENTESES.match(nome):
        candidatos |= {m.group(1), m.group(2)}
    chaves = {chave(c) for c in candidatos}
    return {c for c in chaves if len(c) >= TAMANHO_MINIMO_APELIDO}
