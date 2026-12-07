"""Fixtures compartilhadas dos testes do coletor."""

import os
import sqlite3
from collections.abc import Iterator
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path

import httpx
import psycopg
import pytest
from psycopg import sql

from coletor.http import ClienteHttp

RAIZ = Path(__file__).resolve().parents[2]
SUPABASE = RAIZ / "supabase"
BANCO_TESTE = "radar_teste_coletor"
FIXTURES = Path(__file__).parent / "fixtures"

# Colunas da base local (empresas.db) usadas pelo seed
_COLUNAS_BASE = """
    chave text, nome text, outros_nomes text, provincias text, provincia_principal text,
    cidades text, tipo_empresa text, tem_lmia int, tem_aip int, aip_provincias text,
    primeiro_lmia text, ultimo_lmia text, ultimo_lmia_fim text, vagas_aprovadas int,
    programas text, global_talent_stream int, principais_nocs text, ramo_estimado text,
    bruno_sugestao int, bruno_nocs text, monica_sugestao int, monica_nocs text
"""

EMPRESAS_EXEMPLO = [
    {
        "chave": "levio conseils", "nome": "Levio Conseils",
        "outros_nomes": "Levio Conseils Inc. | Levio Conseils inc.", "provincias": "QC",
        "provincia_principal": "QC", "cidades": "Québec, Montréal", "tem_lmia": 1, "tem_aip": 0,
        "ultimo_lmia": "2026Q2", "ultimo_lmia_fim": "2026-06-30", "vagas_aprovadas": 704,
        "programas": "Global Talent Stream, High Wage", "global_talent_stream": 1,
        "principais_nocs": "2171-Information systems analysts; 21232-Software developers",
        "bruno_sugestao": 3, "bruno_nocs": "2171, 21232", "monica_sugestao": 3,
        "monica_nocs": "2171",
    },
    {  # franquias: o nome comercial "Tim Hortons" é de vários franqueados
        "chave": "corey craig", "nome": "Corey Craig Ltd o/a Tim Hortons", "provincias": "NB",
        "tem_lmia": 0, "tem_aip": 1, "aip_provincias": "NB",
        "bruno_sugestao": 0, "monica_sugestao": 1,
    },
    {
        "chave": "d2d restaurant", "nome": "D2D Restaurant Inc. o/a Tim Hortons",
        "provincias": "NS",
        "tem_lmia": 1, "tem_aip": 1, "aip_provincias": "NS",
        "bruno_sugestao": 0, "monica_sugestao": 2,
    },
    {  # sugestão baixa, mas LMIA recente em outra ocupação: entra
        "chave": "saskatchewan health authority", "nome": "Saskatchewan Health Authority",
        "provincias": "SK", "tem_lmia": 1, "tem_aip": 0, "bruno_sugestao": 0,
        "monica_sugestao": 0, "ultimo_lmia_fim": (date.today() - timedelta(days=200)).isoformat(),
    },
    {  # fora do recorte: sugestão baixa, sem AIP e LMIA antigo
        "chave": "pizza local", "nome": "Pizza Local Inc", "provincias": "ON", "tem_lmia": 1,
        "tem_aip": 0, "bruno_sugestao": 0, "monica_sugestao": 1, "ultimo_lmia_fim": "2018-03-31",
    },
]  # fmt: skip


@pytest.fixture
def base_local(tmp_path: Path) -> Path:
    """Base SQLite mínima no formato do empresas.db."""
    caminho = tmp_path / "empresas.db"
    with closing(sqlite3.connect(caminho)) as base, base:
        base.execute(f"create table empresas ({_COLUNAS_BASE})")
        for linha in EMPRESAS_EXEMPLO:
            colunas = ", ".join(linha)
            marcadores = ", ".join("?" for _ in linha)
            base.execute(
                f"insert into empresas ({colunas}) values ({marcadores})", list(linha.values())
            )
    return caminho


@pytest.fixture(scope="session")
def url_banco() -> str:
    """Banco limpo com o stub do Supabase e as migrações (precisa de RADAR_PG_TESTE)."""
    admin = os.environ.get("RADAR_PG_TESTE")
    if not admin:
        pytest.skip("RADAR_PG_TESTE não definida: testes de banco pulados")
    with psycopg.connect(admin, autocommit=True) as conn:
        nome = sql.Identifier(BANCO_TESTE)
        conn.execute(sql.SQL("drop database if exists {} with (force)").format(nome))
        conn.execute(sql.SQL("create database {}").format(nome))
    url = psycopg.conninfo.make_conninfo(admin, dbname=BANCO_TESTE)
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute((SUPABASE / "tests" / "stub_supabase.sql").read_text())
        for arquivo in sorted((SUPABASE / "migrations").glob("*.sql")):
            conn.execute(arquivo.read_text())
    return url


@pytest.fixture
def banco(url_banco: str) -> Iterator[psycopg.Connection]:
    """Conexão com as tabelas de dados zeradas antes de cada teste."""
    with psycopg.connect(url_banco) as conn:
        conn.execute(
            "truncate public.empresa, public.vaga, public.execucao, public.cidade_grupo"
            " restart identity cascade"
        )
        conn.commit()
        yield conn


def _responder_jobbank(requisicao: httpx.Request) -> httpx.Response:
    """Busca devolve a página gravada; qualquer vaga devolve a página de detalhe gravada."""
    vaga = "jobposting" in requisicao.url.path
    nome = "jobbank_vaga_direta.html" if vaga else "jobbank_busca.html"
    return httpx.Response(200, text=(FIXTURES / nome).read_text(encoding="utf-8"))


@pytest.fixture
def cliente_mock():
    """Fábrica de ClienteHttp sem rede nem espera (padrão: Job Bank gravado)."""

    def criar(responder=_responder_jobbank) -> ClienteHttp:
        transporte = httpx.MockTransport(responder)
        return ClienteHttp(transporte=transporte, intervalo_padrao=0, tentativas=1)

    return criar


@pytest.fixture
def responder_jobbank():
    return _responder_jobbank
