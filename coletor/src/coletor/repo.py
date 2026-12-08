"""Leitura e gravação no banco (Postgres/Supabase) usadas pelo coletor.

O coletor conecta com a service role: ignora a RLS, mas só toca nas colunas que são dele.
Status, índice manual e notas (editados no app) nunca são sobrescritos aqui.
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date

import psycopg
from psycopg.types.json import Jsonb

from coletor.casar import Casador, Casamento
from coletor.grupos import Sobrescritas, chave_cidade
from coletor.modelos import VagaBruta
from coletor.pontuar import ContextoEmpresa, Pontuacao
from coletor.rural import Elegibilidade


def conectar(url: str) -> psycopg.Connection:
    """Conexão sem prepared statements: funciona também no pooler do Supabase em modo
    transação (porta 6543), que não os suporta. O recomendado é o Session pooler (5432)."""
    return psycopg.connect(url, prepare_threshold=None)


@dataclass(frozen=True, slots=True)
class DadosEmpresa:
    """Contexto da empresa para a pontuação (o de cada perfil sai de `sugestao_*`)."""

    ultimo_lmia: str | None
    ultimo_lmia_fim: date | None
    global_talent: bool
    aip_provincias: tuple[str, ...]
    bruno_sugestao: int
    monica_sugestao: int

    def contexto(self, pessoa: str) -> ContextoEmpresa:
        return ContextoEmpresa(
            ultimo_lmia=self.ultimo_lmia,
            ultimo_lmia_fim=self.ultimo_lmia_fim,
            global_talent=self.global_talent,
            aip_provincias=self.aip_provincias,
            sugestao=self.bruno_sugestao if pessoa == "bruno" else self.monica_sugestao,
        )


@dataclass(frozen=True, slots=True)
class Referencias:
    """Tudo que o coletor precisa ler do banco antes de processar as vagas."""

    casador: Casador
    empresas: dict[int, DadosEmpresa]
    sobrescritas: Sobrescritas


def carregar_referencias(conn: psycopg.Connection) -> Referencias:
    linhas = conn.execute(
        "select id, chave, ultimo_lmia, ultimo_lmia_fim, global_talent, aip_provincias,"
        " bruno_sugestao, monica_sugestao from public.empresa"
    ).fetchall()
    empresas = {r[0]: DadosEmpresa(r[2], r[3], r[4], tuple(r[5]), r[6], r[7]) for r in linhas}
    apelidos = dict(conn.execute("select alias_chave, empresa_id from public.empresa_alias"))
    sobrescritas = {
        (chave_cidade(cidade), prov): (grupo, regiao)
        for cidade, prov, grupo, regiao in conn.execute(
            "select cidade, provincia, grupo, regiao from public.cidade_grupo"
        )
    }
    casador = Casador(((r[1], r[0]) for r in linhas), apelidos)
    return Referencias(casador, empresas, sobrescritas)


def externos_existentes(conn: psycopg.Connection, fonte: str, ids: Iterable[str]) -> set[str]:
    """Quais destas vagas já estão no banco."""
    return {
        r[0]
        for r in conn.execute(
            "select externo_id from public.vaga where fonte = %s and externo_id = any(%s)",
            (fonte, list(ids)),
        )
    }


def marcar_vistas(conn: psycopg.Connection, fonte: str, ids: Sequence[str]) -> int:
    """Atualiza `ultima_vez` das vagas que continuam anunciadas."""
    cur = conn.execute(
        "update public.vaga set ultima_vez = now() where fonte = %s and externo_id = any(%s)",
        (fonte, list(ids)),
    )
    return cur.rowcount


def gravar_vaga(
    conn: psycopg.Connection,
    vaga: VagaBruta,
    grupo: str,
    regiao: str | None,
    casamento: Casamento | None,
    pontuacoes: dict[str, Pontuacao],
    rural: Elegibilidade | None = None,
) -> int:
    """Insere (ou atualiza) a vaga e a pontuação de cada perfil relevante. Devolve o id."""
    vaga_id = conn.execute(
        """
        insert into public.vaga (
          fonte, externo_id, url, titulo, empresa_nome, empresa_id, match_conf, cidade,
          provincia, grupo, regiao, modalidade, salario, descricao, publicada_em, extras,
          rural, rural_comunidade
        ) values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        on conflict (fonte, externo_id) do update set
          titulo = excluded.titulo,
          grupo = excluded.grupo,
          regiao = excluded.regiao,
          rural = excluded.rural,
          rural_comunidade = excluded.rural_comunidade,
          descricao = coalesce(excluded.descricao, vaga.descricao),
          empresa_id = coalesce(vaga.empresa_id, excluded.empresa_id),
          match_conf = coalesce(vaga.match_conf, excluded.match_conf),
          extras = vaga.extras || excluded.extras,
          ultima_vez = now()
        returning id
        """,
        (
            vaga.fonte, vaga.externo_id, vaga.url, vaga.titulo, vaga.empresa_nome,
            casamento.empresa_id if casamento else None,
            casamento.confianca if casamento else None,
            vaga.cidade, vaga.provincia, grupo, regiao, vaga.modalidade, vaga.salario,
            vaga.descricao, vaga.publicada_em, Jsonb(vaga.extras),
            rural.situacao if rural else None, rural.rotulo if rural else None,
        ),
    ).fetchone()[0]  # fmt: skip
    for pessoa, p in pontuacoes.items():
        if p.relevancia == 0:
            continue
        conn.execute(
            """
            insert into public.vaga_pessoa
              (vaga_id, pessoa_id, relevancia, indice, motivos, prioridade)
            values (%s, %s, %s, %s, %s, %s)
            on conflict (vaga_id, pessoa_id) do update set
              relevancia = excluded.relevancia, indice = excluded.indice,
              motivos = excluded.motivos, prioridade = excluded.prioridade
            """,
            (vaga_id, pessoa, p.relevancia, p.indice, Jsonb(p.motivos), p.prioridade),
        )
    return vaga_id


def iniciar_execucao(conn: psycopg.Connection, fonte: str) -> int:
    cur = conn.execute("insert into public.execucao (fonte) values (%s) returning id", (fonte,))
    conn.commit()
    return cur.fetchone()[0]


def finalizar_execucao(
    conn: psycopg.Connection,
    execucao_id: int,
    *,
    status: str,
    vistas: int,
    novas: int,
    erros: int,
    detalhes: dict,
) -> None:
    conn.execute(
        """
        update public.execucao set terminada_em = now(), status = %s, vagas_vistas = %s,
          vagas_novas = %s, erros = %s, detalhes = %s
        where id = %s
        """,
        (status, vistas, novas, erros, Jsonb(detalhes), execucao_id),
    )
    conn.commit()
