"""Recalcula a pontuação das vagas já gravadas, depois de uma mudança nas regras.

- Usa os dados guardados (título, descrição, extras): não acessa as fontes.
- Preserva o acompanhamento (status, índice manual, anotações).
- Perfil que deixa de ter relevância perde a vaga só se ela ainda estiver intocada
  (status "novo", sem índice manual e sem eventos). Assim nada que alguém já mexeu some.
"""

import logging
from collections import Counter
from dataclasses import dataclass, field
from datetime import date

import psycopg

from coletor import repo
from coletor.coletar import PESSOAS, avaliar
from coletor.modelos import VagaBruta

log = logging.getLogger(__name__)


@dataclass
class ResumoRepontuar:
    vagas: int = 0
    mudancas: Counter = field(default_factory=Counter)  # ("bruno", "medio→alto"): n
    removidas: Counter = field(default_factory=Counter)  # "monica": n
    incluidas: Counter = field(default_factory=Counter)


def _vagas_gravadas(conn: psycopg.Connection) -> list[tuple[int, VagaBruta]]:
    linhas = conn.execute(
        """
        select id, fonte, externo_id, url, titulo, empresa_nome, cidade, provincia, modalidade,
               salario, descricao, publicada_em, extras
        from public.vaga where fechada_em is null order by id
        """
    ).fetchall()
    return [(r[0], VagaBruta(*r[1:])) for r in linhas]


def _indices_atuais(conn: psycopg.Connection) -> dict[tuple[int, str], str]:
    return {
        (vaga_id, pessoa): indice
        for vaga_id, pessoa, indice in conn.execute(
            "select vaga_id, pessoa_id, indice from public.vaga_pessoa"
        )
    }


_INTOCADA = """
    vaga_id = %(v)s and pessoa_id = %(p)s and status = 'novo' and indice_manual is null
    and not exists (
      select 1 from public.evento e where e.vaga_id = %(v)s and e.pessoa_id = %(p)s
    )
"""
_CONTAR_INTOCADA = "select count(*) from public.vaga_pessoa where" + _INTOCADA
_APAGAR_INTOCADA = "delete from public.vaga_pessoa where" + _INTOCADA


def _remover_intocada(conn: psycopg.Connection, vaga_id: int, pessoa: str, gravar: bool) -> bool:
    parametros = {"v": vaga_id, "p": pessoa}
    if not gravar:
        return conn.execute(_CONTAR_INTOCADA, parametros).fetchone()[0] > 0
    return conn.execute(_APAGAR_INTOCADA, parametros).rowcount > 0


def repontuar(
    conn: psycopg.Connection, *, gravar: bool = True, hoje: date | None = None
) -> ResumoRepontuar:
    hoje = hoje or date.today()
    resumo = ResumoRepontuar()
    refs = repo.carregar_referencias(conn)
    antes = _indices_atuais(conn)
    for vaga_id, vaga in _vagas_gravadas(conn):
        resumo.vagas += 1
        a = avaliar(vaga, refs, hoje)
        for pessoa in PESSOAS:
            anterior, nova = antes.get((vaga_id, pessoa)), a.pontuacoes[pessoa]
            if nova.relevancia == 0:
                if anterior and _remover_intocada(conn, vaga_id, pessoa, gravar):
                    resumo.removidas[pessoa] += 1
            elif anterior is None:
                resumo.incluidas[pessoa] += 1
            elif anterior != nova.indice:
                resumo.mudancas[(pessoa, f"{anterior}→{nova.indice}")] += 1
        if gravar:
            repo.gravar_vaga(conn, a.vaga, a.grupo, a.regiao, a.casamento, a.pontuacoes, a.rural)
    if gravar:
        conn.commit()
    return resumo
