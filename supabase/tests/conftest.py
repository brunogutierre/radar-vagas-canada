"""Fixtures dos testes de banco.

Precisa de um Postgres descartável em RADAR_PG_TESTE (URL de superusuário), por exemplo:
    podman run -d --name radar-pg -e POSTGRES_PASSWORD=teste -p 54329:5432 postgres:17
    export RADAR_PG_TESTE=postgresql://postgres:teste@127.0.0.1:54329/postgres
Sem a variável, os testes são pulados.
"""

import os
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import psycopg
import pytest
from psycopg import sql

PASTA = Path(__file__).resolve().parent
MIGRACOES = sorted((PASTA.parent / "migrations").glob("*.sql"))
BANCO_TESTE = "radar_teste"

USUARIO_BRUNO = uuid.UUID("00000000-0000-0000-0000-00000000000b")
USUARIO_MONICA = uuid.UUID("00000000-0000-0000-0000-00000000000a")
USUARIO_ESTRANHO = uuid.UUID("00000000-0000-0000-0000-0000000000ee")


def _url_admin() -> str:
    url = os.environ.get("RADAR_PG_TESTE")
    if not url:
        pytest.skip("RADAR_PG_TESTE não definida: testes de banco pulados")
    return url


@pytest.fixture(scope="session")
def url_banco() -> str:
    """Cria um banco limpo, aplica o stub do Supabase e todas as migrações em ordem."""
    admin = _url_admin()
    with psycopg.connect(admin, autocommit=True) as conn:
        conn.execute(
            sql.SQL("drop database if exists {} with (force)").format(sql.Identifier(BANCO_TESTE))
        )
        conn.execute(sql.SQL("create database {}").format(sql.Identifier(BANCO_TESTE)))
    url = psycopg.conninfo.make_conninfo(admin, dbname=BANCO_TESTE)
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute((PASTA / "stub_supabase.sql").read_text())
        for arquivo in MIGRACOES:
            conn.execute(arquivo.read_text())
        _popular(conn)
    return url


def _popular(conn: psycopg.Connection) -> None:
    conn.execute(
        "insert into auth.users (id, email) values (%s, 'b@x'), (%s, 'm@x'), (%s, 'e@x')",
        (USUARIO_BRUNO, USUARIO_MONICA, USUARIO_ESTRANHO),
    )
    conn.execute(
        "insert into public.pessoa (id, nome, user_id) values"
        " ('bruno', 'Bruno', %s), ('monica', 'Mônica', %s)"
        " on conflict (id) do update set user_id = excluded.user_id",
        (USUARIO_BRUNO, USUARIO_MONICA),
    )
    conn.execute(
        "insert into public.empresa (chave, nome, bruno_sugestao)"
        " values ('levio conseils', 'Levio', 3)"
    )
    conn.execute(
        "insert into public.vaga (fonte, externo_id, url, titulo, empresa_id, grupo)"
        " select 'teste', '1', 'https://exemplo.ca/1', 'Développeur Angular', id, 'quebec'"
        " from public.empresa"
    )
    conn.execute(
        "insert into public.vaga_pessoa (vaga_id, pessoa_id, relevancia, indice)"
        " select id, 'bruno', 3, 'alto' from public.vaga"
    )


@pytest.fixture
def conn(url_banco: str) -> Iterator[psycopg.Connection]:
    """Conexão de superusuário dentro de uma transação desfeita no fim do teste."""
    with psycopg.connect(url_banco) as conexao, conexao.transaction(force_rollback=True):
        yield conexao


@contextmanager
def _como(conexao: psycopg.Connection, papel: str, usuario: uuid.UUID | None) -> Iterator[None]:
    """Troca de papel dentro de um savepoint.

    Em caso de erro, o rollback do savepoint desfaz o SET LOCAL; em caso de sucesso,
    o papel é restaurado explicitamente para o teste seguir como superusuário.
    """
    with conexao.transaction():
        conexao.execute(sql.SQL("set local role {}").format(sql.Identifier(papel)))
        conexao.execute(
            "select set_config('request.jwt.claim.sub', %s, true)",
            (str(usuario) if usuario else "",),
        )
        yield
        conexao.execute("reset role")
        conexao.execute("select set_config('request.jwt.claim.sub', '', true)")


@pytest.fixture
def como(conn: psycopg.Connection):
    """Executa um bloco como um papel do Supabase: como('authenticated', USUARIO_BRUNO)."""

    def _fabrica(papel: str, usuario: uuid.UUID | None = None):
        return _como(conn, papel, usuario)

    return _fabrica
