"""Entrada dos alertas por e-mail: receber_alerta() com segredo e o que anon pode fazer."""

import psycopg
import pytest

REMETENTE = "LinkedIn Job Alerts <jobalerts-noreply@linkedin.com>"


def _receber(conn, segredo, mensagem="m1", remetente=REMETENTE, html="<p>vaga</p>"):
    return conn.execute(
        "select public.receber_alerta(%s, %s, %s, 'Angular: 3 vagas', now(), %s)",
        (segredo, mensagem, remetente, html),
    ).fetchone()[0]


@pytest.fixture
def segredo(conn) -> str:
    return conn.execute("select privado.gerar_segredo_alertas()").fetchone()[0]


def test_segredo_guardado_so_como_hash(conn, segredo):
    assert len(segredo) == 64
    hashes = conn.execute("select hash from privado.segredo").fetchall()
    assert len(hashes) == 1
    assert segredo.encode() not in hashes[0][0]


def test_gerar_de_novo_troca_o_segredo(conn, segredo, como):
    novo = conn.execute("select privado.gerar_segredo_alertas()").fetchone()[0]
    assert novo != segredo
    with pytest.raises(psycopg.errors.InvalidAuthorizationSpecification), como("anon"):
        _receber(conn, segredo)


def test_anon_com_segredo_insere_uma_vez(conn, segredo, como):
    with como("anon"):
        assert _receber(conn, segredo) == "novo"
        assert _receber(conn, segredo) == "repetido"
    linha = conn.execute(
        "select remetente, assunto, html, processado_em from public.alerta_email"
    ).fetchall()
    assert linha == [(REMETENTE, "Angular: 3 vagas", "<p>vaga</p>", None)]


@pytest.mark.parametrize("errado", [None, "", "x" * 64])
def test_segredo_errado_recusa(conn, segredo, como, errado):
    with pytest.raises(psycopg.errors.InvalidAuthorizationSpecification), como("anon"):
        _receber(conn, errado)


def test_sem_segredo_gerado_recusa(conn, como):
    with pytest.raises(psycopg.errors.InvalidAuthorizationSpecification), como("anon"):
        _receber(conn, "qualquer")


@pytest.mark.parametrize(
    ("remetente", "aceito"),
    [
        ("Indeed <alert@indeed.com>", True),
        ("alertes@jobillico.com", True),
        ("Talent.com <alerts@mail.talent.com>", True),
        ("Eluta <jobs@eluta.ca>", True),
        ("Banco <aviso@meubanco.com>", False),
        ("Golpe <x@linkedin.com.golpe.io>", False),
        ("sem endereço", False),
    ],
)
def test_so_remetentes_dos_sites(conn, segredo, como, remetente, aceito):
    if aceito:
        with como("anon"):
            assert _receber(conn, segredo, remetente=remetente) == "novo"
        return
    with pytest.raises(psycopg.errors.InvalidParameterValue), como("anon"):
        _receber(conn, segredo, remetente=remetente)


def test_email_grande_demais(conn, segredo, como):
    with pytest.raises(psycopg.errors.StringDataRightTruncation), como("anon"):
        _receber(conn, segredo, html="x" * 2_000_001)


@pytest.mark.parametrize("papel", ["anon", "authenticated"])
def test_tabela_fechada_para_a_api(conn, como, papel):
    with pytest.raises(psycopg.errors.InsufficientPrivilege), como(papel):
        conn.execute("select count(*) from public.alerta_email")


@pytest.mark.parametrize(
    ("papel", "funcao", "esperado"),
    [
        ("anon", "public.receber_alerta(text,text,text,text,timestamptz,text)", True),
        ("authenticated", "public.receber_alerta(text,text,text,text,timestamptz,text)", False),
        ("anon", "privado.gerar_segredo_alertas()", False),
        ("authenticated", "privado.gerar_segredo_alertas()", False),
    ],
)
def test_quem_executa_o_que(conn, papel, funcao, esperado):
    tem = conn.execute("select has_function_privilege(%s, %s, 'EXECUTE')", (papel, funcao))
    assert tem.fetchone()[0] is esperado


def test_anon_nao_ve_o_esquema_privado(conn):
    tem = conn.execute("select has_schema_privilege('anon', 'privado', 'USAGE')")
    assert tem.fetchone()[0] is False
