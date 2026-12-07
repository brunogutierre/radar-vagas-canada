"""Carga das empresas no banco a partir da base local (empresas.db).

A base local é gerada fora deste repositório a partir das listas oficiais de LMIA e AIP
(ver README principal). Aqui entram só as empresas relevantes para o radar:
- sugestão >= 2 para algum perfil (ocupações de interesse);
- designadas no AIP;
- com LMIA nos últimos ANOS_LMIA_RECENTE anos, em qualquer ocupação: quem tem permis
  fechado precisa de empregador disposto a pedir LMIA, então esse histórico vale por si só.

A carga é idempotente:
  * empresas: upsert pela `chave`; dados oficiais são atualizados, mas `notas` e `site`
    (editados no app) são preservados;
  * apelidos de origem lmia/aip são recriados; apelidos manuais ou confirmados no app ficam.
"""

import sqlite3
from collections import defaultdict
from collections.abc import Iterable, Iterator
from contextlib import closing
from dataclasses import astuple, dataclass, fields
from datetime import date
from pathlib import Path

import psycopg

from coletor import repo
from coletor.nomes import apelidos

SUGESTAO_MINIMA = 2
ANOS_LMIA_RECENTE = 3

_SQL_BASE = f"""
select chave, nome, outros_nomes, provincias, provincia_principal, cidades, tipo_empresa,
       primeiro_lmia, ultimo_lmia, ultimo_lmia_fim, vagas_aprovadas, programas,
       global_talent_stream, aip_provincias, principais_nocs, ramo_estimado,
       bruno_sugestao, bruno_nocs, monica_sugestao, monica_nocs, tem_lmia
from empresas
where bruno_sugestao >= {SUGESTAO_MINIMA} or monica_sugestao >= {SUGESTAO_MINIMA} or tem_aip
   or ultimo_lmia_fim >= :corte
"""


@dataclass(frozen=True, slots=True)
class EmpresaSeed:
    """Uma linha da tabela `empresa` (mesma ordem das colunas usadas no COPY)."""

    chave: str
    nome: str
    outros_nomes: list[str]
    provincias: list[str]
    provincia_principal: str | None
    cidades: list[str]
    tipo_empresa: str | None
    primeiro_lmia: str | None
    ultimo_lmia: str | None
    ultimo_lmia_fim: str | None
    vagas_lmia: int
    programas_lmia: list[str]
    global_talent: bool
    aip_provincias: list[str]
    principais_nocs: list[str]
    ramo_estimado: str | None
    bruno_sugestao: int
    bruno_nocs: list[str]
    monica_sugestao: int
    monica_nocs: list[str]


COLUNAS = [f.name for f in fields(EmpresaSeed)]


def _lista(valor: str | None, separador: str = ",") -> list[str]:
    if not valor:
        return []
    return [p.strip() for p in valor.split(separador) if p.strip()]


def ler_base(caminho: Path, hoje: date | None = None) -> Iterator[tuple[EmpresaSeed, str]]:
    """Lê as empresas relevantes da base local.

    Devolve pares (empresa, origem), em que origem é 'lmia' ou 'aip' (só AIP, sem LMIA).
    """
    hoje = hoje or date.today()
    corte = hoje.replace(year=hoje.year - ANOS_LMIA_RECENTE).isoformat()
    with closing(sqlite3.connect(f"file:{caminho}?mode=ro", uri=True)) as base:
        base.row_factory = sqlite3.Row
        for r in base.execute(_SQL_BASE, {"corte": corte}):
            empresa = EmpresaSeed(
                chave=r["chave"],
                nome=r["nome"],
                outros_nomes=_lista(r["outros_nomes"], "|"),
                provincias=_lista(r["provincias"]),
                provincia_principal=r["provincia_principal"],
                cidades=_lista(r["cidades"]),
                tipo_empresa=r["tipo_empresa"],
                primeiro_lmia=r["primeiro_lmia"],
                ultimo_lmia=r["ultimo_lmia"],
                ultimo_lmia_fim=r["ultimo_lmia_fim"],
                vagas_lmia=r["vagas_aprovadas"] or 0,
                programas_lmia=_lista(r["programas"]),
                global_talent=bool(r["global_talent_stream"]),
                aip_provincias=_lista(r["aip_provincias"]),
                principais_nocs=_lista(r["principais_nocs"], ";"),
                ramo_estimado=r["ramo_estimado"],
                bruno_sugestao=r["bruno_sugestao"],
                bruno_nocs=_lista(r["bruno_nocs"]),
                monica_sugestao=r["monica_sugestao"],
                monica_nocs=_lista(r["monica_nocs"]),
            )
            yield empresa, "lmia" if r["tem_lmia"] else "aip"


def calcular_apelidos(empresas: Iterable[tuple[EmpresaSeed, str]]) -> dict[str, tuple[str, str]]:
    """Apelido → (chave da empresa, origem), só para apelidos sem ambiguidade.

    Um apelido que é a chave de uma empresa pertence a ela. Os demais só valem se
    apontarem para uma única empresa: o mesmo nome comercial de franquia ("Tim Hortons")
    em vários franqueados é descartado.
    """
    origem_por_chave: dict[str, str] = {}
    candidatos: dict[str, set[str]] = defaultdict(set)
    for empresa, origem in empresas:
        origem_por_chave[empresa.chave] = origem
        for nome in (empresa.nome, *empresa.outros_nomes):
            for apelido in apelidos(nome):
                candidatos[apelido].add(empresa.chave)
    resultado = {}
    for apelido, donos in candidatos.items():
        if apelido in origem_por_chave:
            dono = apelido
        elif len(donos) == 1:
            dono = next(iter(donos))
        else:
            continue
        resultado[apelido] = (dono, origem_por_chave[dono])
    return resultado


_SQL_UPSERT_EMPRESA = f"""
insert into public.empresa ({", ".join(COLUNAS)})
select {", ".join(COLUNAS)} from _empresa_seed
on conflict (chave) do update set
  {", ".join(f"{c} = excluded.{c}" for c in COLUNAS if c != "chave")},
  atualizado_em = now()
"""


def gravar(
    conn: psycopg.Connection, empresas: list[EmpresaSeed], apelidos_: dict[str, tuple[str, str]]
) -> dict[str, int]:
    """Grava empresas e apelidos numa única transação. Devolve contagens."""
    with conn.transaction():
        conn.execute(
            f"create temp table _empresa_seed on commit drop as"
            f" select {', '.join(COLUNAS)} from public.empresa with no data"
        )
        with conn.cursor().copy(f"copy _empresa_seed ({', '.join(COLUNAS)}) from stdin") as copy:
            for empresa in empresas:
                copy.write_row(astuple(empresa))
        upsert = conn.execute(_SQL_UPSERT_EMPRESA)

        conn.execute("delete from public.empresa_alias where origem in ('lmia', 'aip')")
        conn.execute(
            "create temp table _alias_seed (alias_chave text, chave text, origem text)"
            " on commit drop"
        )
        with conn.cursor().copy("copy _alias_seed from stdin") as copy:
            for apelido, (chave, origem) in apelidos_.items():
                copy.write_row((apelido, chave, origem))
        alias = conn.execute(
            """
            insert into public.empresa_alias (alias_chave, empresa_id, origem)
            select a.alias_chave, e.id, a.origem
            from _alias_seed a join public.empresa e on e.chave = a.chave
            on conflict (alias_chave) do nothing
            """
        )
    return {"empresas": upsert.rowcount, "apelidos": alias.rowcount}


def executar(base: Path, url_banco: str | None) -> dict[str, int]:
    """Lê a base local e grava no banco (ou só conta, se url_banco for None)."""
    pares = list(ler_base(base))
    apelidos_ = calcular_apelidos(pares)
    if url_banco is None:
        return {"empresas": len(pares), "apelidos": len(apelidos_)}
    with repo.conectar(url_banco) as conn:
        return gravar(conn, [e for e, _ in pares], apelidos_)
