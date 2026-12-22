"""Rodada nos quadros de vagas das empresas (fonte_empresa com status 'ativa').

Diferente do Job Bank, a plataforma devolve a lista COMPLETA de vagas da empresa, com a
descrição. Então:
1. vagas novas são avaliadas direto (sem ler página de detalhe);
2. as que continuam na lista têm `ultima_vez` atualizada;
3. as que sumiram da lista ganham `fechada_em` (a empresa tirou o anúncio);
4. quadro que falha FALHAS_PARA_QUEBRAR vezes seguidas vira 'quebrada' e sai da rodada.
"""

import logging
from dataclasses import dataclass
from datetime import date

import psycopg

from coletor import repo
from coletor.coletar import PESSOAS, Resumo, avaliar
from coletor.fontes import ats
from coletor.http import ClienteHttp, ErroHttp

FONTE_EXECUCAO = "ats"
FALHAS_PARA_QUEBRAR = 3

log = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class Quadro:
    id: int
    empresa: str
    tipo: ats.Tipo
    slug: str


def quadros_ativos(conn: psycopg.Connection) -> list[Quadro]:
    linhas = conn.execute(
        """
        select f.id, e.nome, f.tipo, f.slug
        from public.fonte_empresa f join public.empresa e on e.id = f.empresa_id
        where f.status = 'ativa' and f.tipo = any(%s)
        order by f.id
        """,
        (list(ats.TIPOS),),
    ).fetchall()
    return [Quadro(*linha) for linha in linhas]


def _registrar_falha(conn: psycopg.Connection, quadro: Quadro) -> None:
    conn.execute(
        """
        update public.fonte_empresa set
          falhas_seguidas = falhas_seguidas + 1,
          status = case when falhas_seguidas + 1 >= %s then 'quebrada' else status end,
          verificada_em = now()
        where id = %s
        """,
        (FALHAS_PARA_QUEBRAR, quadro.id),
    )


def _registrar_sucesso(conn: psycopg.Connection, quadro: Quadro, ids: list[str]) -> int:
    """Zera as falhas, marca as vistas e fecha as que sumiram. Devolve quantas fechou."""
    conn.execute(
        "update public.fonte_empresa set falhas_seguidas = 0, verificada_em = now(),"
        " ultimo_sucesso_em = now() where id = %s",
        (quadro.id,),
    )
    repo.marcar_vistas(conn, quadro.tipo, ids)
    return conn.execute(
        """
        update public.vaga set fechada_em = now()
        where fonte = %s and externo_id like %s and fechada_em is null
          and not (externo_id = any(%s))
        """,
        (quadro.tipo, f"{quadro.slug}:%", ids),
    ).rowcount


def coletar_ats(
    conn: psycopg.Connection,
    cliente: ClienteHttp,
    *,
    gravar: bool = True,
    hoje: date | None = None,
) -> Resumo:
    hoje = hoje or date.today()
    resumo = Resumo()
    refs = repo.carregar_referencias(conn)
    fechadas = 0
    for quadro in quadros_ativos(conn):
        try:
            vagas = ats.listar(cliente, quadro.tipo, quadro.slug, quadro.empresa)
        except (ats.SemQuadro, ErroHttp) as erro:
            resumo.erros.append(f"{quadro.tipo}/{quadro.slug}: {erro}")
            log.warning("Quadro %s/%s falhou: %s", quadro.tipo, quadro.slug, erro)
            if gravar:
                _registrar_falha(conn, quadro)
            continue
        resumo.vistas += len(vagas)
        ids = [v.externo_id for v in vagas]
        conhecidas = repo.externos_existentes(conn, quadro.tipo, ids)
        resumo.conhecidas += len(conhecidas)
        for vaga in vagas:
            if vaga.externo_id in conhecidas:
                continue
            avaliacao = avaliar(vaga, refs, hoje)
            if avaliacao.relevante:
                resumo.avaliacoes.append(avaliacao)
        if gravar:
            fechadas += _registrar_sucesso(conn, quadro, ids)

    resumo.novas_relevantes = len(resumo.avaliacoes)
    resumo.por_pessoa = {
        p: sum(a.pontuacoes[p].relevancia > 0 for a in resumo.avaliacoes) for p in PESSOAS
    }
    if gravar:
        for a in resumo.avaliacoes:
            repo.gravar_vaga(conn, a.vaga, a.grupo, a.regiao, a.casamento, a.pontuacoes, a.rural)
        conn.commit()
    log.info("Vagas que saíram dos quadros (fechadas): %d", fechadas)
    return resumo
