"""Gravação no banco e rodada completa (precisa de RADAR_PG_TESTE)."""

from datetime import date

import pytest

from coletor import cli, coletar, repo
from coletor.casar import Casamento
from coletor.fontes import jobbank
from coletor.fontes.jobbank import Consulta
from coletor.modelos import VagaBruta
from coletor.pontuar import Pontuacao

HOJE = date(2026, 12, 6)
VAGA = VagaBruta(
    fonte="jobbank", externo_id="1", url="https://exemplo.ca/1", titulo="Développeur Angular",
    empresa_nome="Levio", cidade="Québec", provincia="QC", extras={"a": 1},
)  # fmt: skip
PONTOS = {
    "bruno": Pontuacao(3, "alto", ["Angular"], 1),
    "monica": Pontuacao(0, "baixo"),
}


def _empresa(conn, chave="levio conseils") -> int:
    return conn.execute(
        "insert into public.empresa (chave, nome, ultimo_lmia, aip_provincias, bruno_sugestao)"
        " values (%s, 'Levio', '2026Q2', '{NS}', 3) returning id",
        (chave,),
    ).fetchone()[0]


def test_carregar_referencias(banco):
    empresa = _empresa(banco)
    banco.execute(
        "insert into public.empresa_alias (alias_chave, empresa_id, origem)"
        " values ('levio', %s, 'manual')",
        (empresa,),
    )
    banco.execute(
        "insert into public.cidade_grupo (cidade_chave, cidade, provincia, grupo, regiao)"
        " values ('saint john s', 'St. John''s', 'NL', 'atlantico', 'St. John''s')"
    )
    refs = repo.carregar_referencias(banco)
    assert refs.casador.casar("Levio").empresa_id == empresa
    assert refs.empresas[empresa].contexto("bruno").sugestao == 3
    assert refs.empresas[empresa].contexto("monica").aip_provincias == ("NS",)
    assert refs.sobrescritas == {("saint john s", "NL"): ("atlantico", "St. John's")}


def test_gravar_vaga_so_perfis_relevantes(banco):
    empresa = _empresa(banco)
    vaga_id = repo.gravar_vaga(
        banco, VAGA, "quebec", None, Casamento(empresa, 1.0, "exato"), PONTOS
    )
    linhas = banco.execute(
        "select pessoa_id, relevancia, indice, motivos, prioridade, status"
        " from public.vaga_pessoa where vaga_id = %s",
        (vaga_id,),
    ).fetchall()
    assert linhas == [("bruno", 3, "alto", ["Angular"], 1, "novo")]


def test_gravar_vaga_registra_rural(banco):
    from coletor.rural import carregar

    elegivel = carregar().avaliar("Timmins", "ON", "13110", None)
    vaga_id = repo.gravar_vaga(banco, VAGA, "rural", "Timmins e região", None, PONTOS, elegivel)
    assert banco.execute(
        "select grupo, rural, rural_comunidade from public.vaga where id = %s", (vaga_id,)
    ).fetchone() == ("rural", "ocupacao", "Timmins e região (FCIP)")


def test_regravar_preserva_acompanhamento_e_junta_extras(banco):
    empresa = _empresa(banco)
    vaga_id = repo.gravar_vaga(
        banco, VAGA, "quebec", None, Casamento(empresa, 1.0, "exato"), PONTOS
    )
    banco.execute("update public.vaga_pessoa set status = 'interessante', indice_manual = 'baixo'")
    nova = VagaBruta(**{**{f: getattr(VAGA, f) for f in VAGA.__dataclass_fields__},
                        "descricao": None, "extras": {"b": 2}})  # fmt: skip
    mesmo_id = repo.gravar_vaga(banco, nova, "quebec", None, None, PONTOS)
    assert mesmo_id == vaga_id
    assert banco.execute(
        "select empresa_id, extras from public.vaga where id = %s", (vaga_id,)
    ).fetchone() == (empresa, {"a": 1, "b": 2})
    assert banco.execute("select status, indice_manual from public.vaga_pessoa").fetchone() == (
        "interessante",
        "baixo",
    )


def test_marcar_vistas_e_existentes(banco):
    repo.gravar_vaga(banco, VAGA, "quebec", None, None, PONTOS)
    banco.execute("update public.vaga set ultima_vez = now() - interval '3 days'")
    assert repo.externos_existentes(banco, "jobbank", ["1", "2"]) == {"1"}
    assert repo.marcar_vistas(banco, "jobbank", ["1"]) == 1
    assert banco.execute(
        "select ultima_vez > now() - interval '1 minute' from public.vaga"
    ).fetchone() == (True,)


def test_execucao_registra_inicio_e_fim(banco):
    execucao = repo.iniciar_execucao(banco, "jobbank")
    repo.finalizar_execucao(
        banco, execucao, status="ok", vistas=10, novas=2, erros=0, detalhes={"x": 1}
    )
    assert banco.execute(
        "select fonte, status, vagas_vistas, vagas_novas, detalhes, terminada_em is not null"
        " from public.execucao"
    ).fetchone() == ("jobbank", "ok", 10, 2, {"x": 1}, True)


# ---------------------------------------------------------------- rodada completa


def test_rodadas_seguidas_nao_duplicam(banco, cliente_mock):
    consultas = [Consulta("a", {})]
    with cliente_mock() as cliente:
        primeira = coletar.coletar_jobbank(banco, cliente, consultas, hoje=HOJE)
        banco.execute("update public.vaga_pessoa set status = 'descartada'")
        banco.commit()
        segunda = coletar.coletar_jobbank(banco, cliente, consultas, hoje=HOJE)
    assert (primeira.novas_relevantes, segunda.novas_relevantes, segunda.conhecidas) == (2, 0, 2)
    assert banco.execute("select count(*) from public.vaga").fetchone() == (2,)
    assert banco.execute("select distinct status from public.vaga_pessoa").fetchall() == [
        ("descartada",)
    ]


def test_simulacao_nao_grava(banco, cliente_mock):
    with cliente_mock() as cliente:
        resumo = coletar.coletar_jobbank(banco, cliente, [Consulta("a", {})], gravar=False)
    assert resumo.novas_relevantes == 2
    assert banco.execute("select count(*) from public.vaga").fetchone() == (0,)


# ---------------------------------------------------------------- CLI


@pytest.fixture
def jobbank_falso(monkeypatch, cliente_mock):
    monkeypatch.setattr(jobbank, "cliente_padrao", cliente_mock)
    monkeypatch.setattr(cli.consultas, "JOBBANK", [Consulta("a", {})])


def test_cli_coletar_registra_execucao(banco, url_banco, jobbank_falso, monkeypatch):
    monkeypatch.setenv(cli.VARIAVEL_BANCO, url_banco)
    assert cli.main(["coletar"]) == 0
    assert banco.execute(
        "select status, vagas_vistas, vagas_novas from public.execucao"
    ).fetchall() == [("ok", 3, 2)]


def test_cli_coletar_registra_erro(banco, url_banco, jobbank_falso, monkeypatch):
    def quebrar(*args, **kwargs):
        raise RuntimeError("bug")

    monkeypatch.setenv(cli.VARIAVEL_BANCO, url_banco)
    monkeypatch.setattr(coletar, "coletar_jobbank", quebrar)
    with pytest.raises(RuntimeError):
        cli.main(["coletar"])
    status, detalhes = banco.execute("select status, detalhes from public.execucao").fetchone()
    assert status == "erro"
    assert "bug" in detalhes["erro"]


def test_cli_coletar_sem_banco(jobbank_falso, monkeypatch):
    monkeypatch.delenv(cli.VARIAVEL_BANCO, raising=False)
    assert cli.main(["coletar", "--dry-run"]) == 0
    with pytest.raises(SystemExit, match=cli.VARIAVEL_BANCO):
        cli.main(["coletar"])


def test_conectar_desliga_prepared_statements(url_banco):
    with repo.conectar(url_banco) as conn:
        assert conn.prepare_threshold is None
