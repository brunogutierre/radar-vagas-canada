"""Descobre em qual plataforma de recrutamento cada empresa prioritária publica as vagas.

Para cada empresa (as de maior sugestão primeiro), tenta slugs derivados do nome nas quatro
plataformas. Um quadro só é aceito se tiver vaga no Canadá e, para evitar homônimos:
- quando a plataforma informa o nome (Greenhouse, SmartRecruiters), ele precisa bater;
- quando não informa (Lever, Ashby), o slug precisa ser o nome inteiro, não só a 1ª palavra.

O resultado vai para fonte_empresa (status 'ativa'); toda empresa procurada ganha
`ats_verificado_em`, e é procurada de novo depois de REVERIFICAR_DIAS.
"""

import logging
from dataclasses import dataclass, field

import psycopg
from psycopg.types.json import Jsonb
from rapidfuzz import fuzz

from coletor.fontes import ats
from coletor.http import ClienteHttp, ErroHttp
from coletor.nomes import chave

REVERIFICAR_DIAS = 180
LIMIAR_NOME = 85
TAMANHO_MINIMO_PALAVRA = 4
# Palavras que não identificam a empresa (o slug "canada" ou "groupe" seria de outra).
GENERICAS = frozenset({
    "canada", "canadian", "canadienne", "the", "of", "and", "de", "du", "des", "la", "le", "et",
    "group", "groupe", "services", "solutions", "technologies", "technology", "systems",
    "international", "holdings", "enterprises", "consulting", "conseils", "development",
    "developpement", "centre", "center", "productions", "studios",
})  # fmt: skip

log = logging.getLogger(__name__)

_CANDIDATAS = """
select e.id, e.nome
from public.empresa e
where greatest(e.bruno_sugestao, e.monica_sugestao) >= %(sugestao)s
  and (e.ats_verificado_em is null
       or e.ats_verificado_em < now() - make_interval(days => %(dias)s))
  and not exists (select 1 from public.fonte_empresa f where f.empresa_id = e.id)
order by greatest(e.bruno_sugestao, e.monica_sugestao) desc,
         e.ultimo_lmia desc nulls last, e.vagas_lmia desc, e.id
limit %(limite)s
"""


@dataclass(frozen=True, slots=True)
class Candidato:
    slug: str
    curto: bool  # só a primeira palavra do nome: exige confirmação do nome


@dataclass(frozen=True, slots=True)
class Achado:
    empresa_id: int
    empresa: str
    tipo: ats.Tipo
    slug: str
    vagas_canada: int


@dataclass
class ResumoDescoberta:
    verificadas: int = 0
    achados: list[Achado] = field(default_factory=list)
    erros: list[str] = field(default_factory=list)


def slugs(nome: str) -> list[Candidato]:
    """'Sony Pictures Imageworks Canada Inc.' → sonypicturesimageworks, sony-pictures-…, sony."""
    palavras = [p for p in chave(nome).split() if p not in GENERICAS]
    if not palavras:
        return []
    inteiros = dict.fromkeys(("".join(palavras), "-".join(palavras)))
    candidatos = [Candidato(s, curto=False) for s in inteiros]
    if len(palavras) > 1 and len(palavras[0]) >= TAMANHO_MINIMO_PALAVRA:
        candidatos.append(Candidato(palavras[0], curto=True))
    return candidatos


def nomes_batem(quadro: str, empresa: str) -> bool:
    a, b = chave(quadro), chave(empresa)
    if not a or not b:
        return False
    return a in b or b in a or fuzz.token_set_ratio(a, b) >= LIMIAR_NOME


def procurar(cliente: ClienteHttp, empresa_id: int, nome: str) -> Achado | None:
    """Primeiro quadro válido da empresa. ErroHttp (rede, bloqueio) sobe para quem chamou."""
    for candidato in slugs(nome):
        for tipo in ats.TIPOS:
            try:
                dados = ats.baixar(cliente, tipo, candidato.slug)
            except ats.SemQuadro:
                continue
            vagas = ats.LEITORES[tipo](dados, candidato.slug, nome)
            if not vagas:
                continue
            nome_quadro = ats.nome_do_quadro(cliente, tipo, candidato.slug, dados)
            if nome_quadro is not None and not nomes_batem(nome_quadro, nome):
                log.info("%s: %s/%s é de %r", nome, tipo, candidato.slug, nome_quadro)
                continue
            if nome_quadro is None and candidato.curto:
                continue
            return Achado(empresa_id, nome, tipo, candidato.slug, len(vagas))
    return None


def descobrir(
    conn: psycopg.Connection,
    cliente: ClienteHttp,
    *,
    limite: int = 100,
    sugestao_minima: int = 2,
    gravar: bool = True,
) -> ResumoDescoberta:
    resumo = ResumoDescoberta()
    empresas = conn.execute(
        _CANDIDATAS, {"sugestao": sugestao_minima, "dias": REVERIFICAR_DIAS, "limite": limite}
    ).fetchall()
    for empresa_id, nome in empresas:
        try:
            achado = procurar(cliente, empresa_id, nome)
        except ErroHttp as erro:
            # Não marca como verificada: tenta de novo na próxima rodada.
            resumo.erros.append(f"{nome}: {erro}")
            continue
        resumo.verificadas += 1
        if achado:
            resumo.achados.append(achado)
        if gravar:
            _gravar(conn, empresa_id, achado)
    return resumo


def _gravar(conn: psycopg.Connection, empresa_id: int, achado: Achado | None) -> None:
    if achado:
        # Outro CNPJ da mesma marca (ex.: duas entidades "Amazon") pode já ter o slug.
        conn.execute(
            """
            insert into public.fonte_empresa
              (empresa_id, tipo, slug, url, status, origem, config, verificada_em)
            values (%s, %s, %s, %s, 'ativa', 'descoberta', %s, now())
            on conflict (tipo, slug) do nothing
            """,
            (
                empresa_id, achado.tipo, achado.slug,
                ats.URLS[achado.tipo].format(slug=achado.slug),
                Jsonb({"vagas_canada": achado.vagas_canada}),
            ),
        )  # fmt: skip
    conn.execute("update public.empresa set ats_verificado_em = now() where id = %s", (empresa_id,))
    conn.commit()
