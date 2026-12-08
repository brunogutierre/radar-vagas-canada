"""Regras de acesso (RLS + privilégios de coluna) e gatilhos do esquema."""

import psycopg
import pytest
from conftest import USUARIO_BRUNO, USUARIO_ESTRANHO, USUARIO_MONICA

TABELAS = [
    "pessoa", "empresa", "empresa_alias", "comunidade_rural", "empresa_rural",
    "cidade_grupo", "fonte_empresa", "vaga", "vaga_pessoa", "evento", "execucao",
    "v_vaga_pessoa", "alerta_email",
]  # fmt: skip


def _contar(conn, tabela: str) -> int:
    return conn.execute(f"select count(*) from public.{tabela}").fetchone()[0]


# ---------------------------------------------------------------- leitura


@pytest.mark.parametrize("tabela", TABELAS)
def test_anon_nao_le_nada(conn, como, tabela):
    with pytest.raises(psycopg.errors.InsufficientPrivilege), como("anon"):
        _contar(conn, tabela)


def test_usuario_logado_sem_perfil_nao_ve_linhas(conn, como):
    with como("authenticated", USUARIO_ESTRANHO):
        assert _contar(conn, "vaga") == 0
        assert _contar(conn, "empresa") == 0


@pytest.mark.parametrize("usuario", [USUARIO_BRUNO, USUARIO_MONICA])
def test_membros_veem_tudo(conn, como, usuario):
    with como("authenticated", usuario):
        assert _contar(conn, "vaga") == 1
        assert _contar(conn, "vaga_pessoa") == 1
        assert _contar(conn, "pessoa") == 2


def test_visao_usa_indice_manual_quando_existe(conn, como):
    conn.execute("update public.vaga_pessoa set indice_manual = 'baixo', prioridade = 1")
    with como("authenticated", USUARIO_BRUNO):
        linha = conn.execute(
            "select indice, indice_efetivo, empresa, prioridade, extras from public.v_vaga_pessoa"
        )
        assert linha.fetchone() == ("alto", "baixo", "Levio", 1, {})


@pytest.mark.parametrize(
    ("papel", "privilegio", "esperado"),
    [
        ("authenticated", "SELECT", True),
        ("authenticated", "UPDATE", False),
        ("authenticated", "INSERT", False),
        ("anon", "SELECT", False),
    ],
)
def test_privilegios_da_visao(conn, papel, privilegio, esperado):
    tem = conn.execute(
        "select has_table_privilege(%s, 'public.v_vaga_pessoa', %s)", (papel, privilegio)
    ).fetchone()[0]
    assert tem is esperado


def test_visao_respeita_rls_de_quem_consulta(conn, como):
    with como("authenticated", USUARIO_ESTRANHO):
        assert _contar(conn, "v_vaga_pessoa") == 0


# ---------------------------------------------------------------- escrita


def test_membro_muda_status_e_gera_evento(conn, como):
    with como("authenticated", USUARIO_MONICA):
        conn.execute("update public.vaga_pessoa set status = 'cadastro_feito'")
        evento = conn.execute("select tipo, de, para, autor from public.evento").fetchone()
    assert evento == ("status", "novo", "cadastro_feito", USUARIO_MONICA)


def test_indice_manual_gera_evento(conn, como):
    with como("authenticated", USUARIO_BRUNO):
        conn.execute("update public.vaga_pessoa set indice_manual = 'medio'")
        assert conn.execute("select tipo, para from public.evento").fetchone() == (
            "indice",
            "medio",
        )


def test_membro_nao_altera_pontuacao_do_coletor(conn, como):
    with pytest.raises(psycopg.errors.InsufficientPrivilege), como("authenticated", USUARIO_BRUNO):
        conn.execute("update public.vaga_pessoa set relevancia = 0")


def test_estranho_nao_altera_status(conn, como):
    with como("authenticated", USUARIO_ESTRANHO):
        cur = conn.execute("update public.vaga_pessoa set status = 'recusado'")
        assert cur.rowcount == 0


def test_membro_registra_nota_em_nome_proprio(conn, como):
    with como("authenticated", USUARIO_BRUNO):
        conn.execute(
            "insert into public.evento (vaga_id, pessoa_id, tipo, texto)"
            " select id, 'bruno', 'nota', 'Mandei CV pelo site' from public.vaga"
        )
        assert conn.execute("select autor from public.evento").fetchone() == (USUARIO_BRUNO,)


def test_membro_nao_registra_nota_em_nome_de_outro(conn, como):
    with pytest.raises(psycopg.errors.InsufficientPrivilege), como("authenticated", USUARIO_BRUNO):
        conn.execute(
            "insert into public.evento (vaga_id, pessoa_id, tipo, texto, autor)"
            " select id, 'bruno', 'nota', 'x', %s from public.vaga",
            (USUARIO_MONICA,),
        )


def test_nota_exige_texto(conn, como):
    with pytest.raises(psycopg.errors.CheckViolation), como("authenticated", USUARIO_BRUNO):
        conn.execute(
            "insert into public.evento (vaga_id, pessoa_id, tipo)"
            " select id, 'bruno', 'nota' from public.vaga"
        )


def test_membro_nao_apaga_eventos(conn, como):
    with pytest.raises(psycopg.errors.InsufficientPrivilege), como("authenticated", USUARIO_BRUNO):
        conn.execute("delete from public.evento")


def test_membro_anota_empresa_mas_nao_muda_dados_oficiais(conn, como):
    with como("authenticated", USUARIO_BRUNO):
        conn.execute("update public.empresa set notas = 'Usa Angular 17', site = 'levio.ca'")
    with pytest.raises(psycopg.errors.InsufficientPrivilege), como("authenticated", USUARIO_BRUNO):
        conn.execute("update public.empresa set bruno_sugestao = 0")


def test_membro_nao_cria_vagas(conn, como):
    with pytest.raises(psycopg.errors.InsufficientPrivilege), como("authenticated", USUARIO_BRUNO):
        conn.execute(
            "insert into public.vaga (fonte, externo_id, url, titulo) values ('x', '2', 'u', 't')"
        )


def test_membro_cadastra_fonte_manual(conn, como):
    sql_insert = (
        "insert into public.fonte_empresa (empresa_id, tipo, slug, origem)"
        " select id, 'greenhouse', 'levio', %s from public.empresa"
    )
    with como("authenticated", USUARIO_BRUNO):
        conn.execute(sql_insert, ("manual",))
    with pytest.raises(psycopg.errors.InsufficientPrivilege), como("authenticated", USUARIO_BRUNO):
        conn.execute(sql_insert.replace("'levio'", "'levio2'"), ("descoberta",))


# ---------------------------------------------------------------- coletor


def test_coletor_ignora_rls_e_grava_vagas(conn, como):
    with como("service_role"):
        conn.execute(
            "insert into public.vaga (fonte, externo_id, url, titulo) values ('x', '2', 'u', 't')"
        )
        conn.execute("insert into public.execucao (fonte, status) values ('jobbank', 'ok')")
        assert _contar(conn, "vaga") == 2


def test_anon_nao_executa_eh_membro(conn, como):
    with pytest.raises(psycopg.errors.InsufficientPrivilege), como("anon"):
        conn.execute("select public.eh_membro()")


def test_atualizado_em_muda_no_update(conn):
    conn.execute("update public.empresa set atualizado_em = '2020-01-01'")
    conn.execute("update public.empresa set notas = 'x'")
    depois = conn.execute("select atualizado_em::date from public.empresa").fetchone()[0]
    assert depois.year > 2020
