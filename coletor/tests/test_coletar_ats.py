"""Rodada nos quadros das empresas (precisa de RADAR_PG_TESTE)."""

from datetime import date

import httpx

from coletor import cli, coletar_ats

HOJE = date(2026, 12, 8)


def _vaga(id_, titulo, local="Montreal", texto="Angular, TypeScript, RxJS"):
    return {
        "id": id_, "title": titulo, "absolute_url": f"https://gh/{id_}",
        "location": {"name": local}, "content": f"&lt;p&gt;{texto}&lt;/p&gt;",
    }  # fmt: skip


def _preparar(banco, *quadros):
    empresa = banco.execute(
        "insert into public.empresa (chave, nome, bruno_sugestao, ultimo_lmia)"
        " values ('levio', 'Levio', 3, '2026Q2') returning id"
    ).fetchone()[0]
    for tipo, slug, status in quadros:
        banco.execute(
            "insert into public.fonte_empresa (empresa_id, tipo, slug, status)"
            " values (%s, %s, %s, %s)",
            (empresa, tipo, slug, status),
        )
    banco.commit()
    return empresa


def _cliente(cliente_mock, jobs, status=200):
    def responder(pedido: httpx.Request) -> httpx.Response:
        if "boards/levio/jobs" in str(pedido.url):
            return httpx.Response(status, json={"jobs": jobs})
        return httpx.Response(404)

    return cliente_mock(responder)


def test_grava_relevantes_casadas_com_a_empresa(banco, cliente_mock):
    empresa = _preparar(banco, ("greenhouse", "levio", "ativa"), ("workday", "x", "ativa"))
    jobs = [_vaga(1, "Senior Angular Developer"), _vaga(2, "Chef cuisinier", texto="Cuisine"),
            _vaga(3, "Angular Developer", "Austin, TX")]  # fmt: skip
    resumo = coletar_ats.coletar_ats(banco, _cliente(cliente_mock, jobs), hoje=HOJE)

    assert (resumo.vistas, resumo.novas_relevantes, resumo.erros) == (2, 1, [])
    vaga = banco.execute(
        "select fonte, externo_id, empresa_id, grupo, descricao from public.vaga"
    ).fetchone()
    assert vaga == ("greenhouse", "levio:1", empresa, "quebec", "Angular, TypeScript, RxJS")
    indice = banco.execute("select indice from public.vaga_pessoa where pessoa_id = 'bruno'")
    assert indice.fetchone() == ("alto",)
    quadro = banco.execute(
        "select falhas_seguidas, ultimo_sucesso_em is not null from public.fonte_empresa"
        " where tipo = 'greenhouse'"
    ).fetchone()
    assert quadro == (0, True)


def test_conhecidas_atualizadas_e_sumidas_fechadas(banco, cliente_mock):
    _preparar(banco, ("greenhouse", "levio", "ativa"))
    jobs = [_vaga(1, "Senior Angular Developer"), _vaga(2, "Angular Lead")]
    coletar_ats.coletar_ats(banco, _cliente(cliente_mock, jobs), hoje=HOJE)

    resumo = coletar_ats.coletar_ats(banco, _cliente(cliente_mock, jobs[:1]), hoje=HOJE)
    assert (resumo.conhecidas, resumo.novas_relevantes) == (1, 0)
    fechadas = banco.execute(
        "select externo_id from public.vaga where fechada_em is not null"
    ).fetchall()
    assert fechadas == [("levio:2",)]


def test_quadro_que_falha_vira_quebrado(banco, cliente_mock):
    _preparar(banco, ("greenhouse", "levio", "ativa"))
    cliente = _cliente(cliente_mock, [], status=404)
    for _ in range(coletar_ats.FALHAS_PARA_QUEBRAR):
        resumo = coletar_ats.coletar_ats(banco, cliente, hoje=HOJE)
        banco.commit()
    assert len(resumo.erros) == 1
    assert banco.execute("select status from public.fonte_empresa").fetchone() == ("quebrada",)
    assert coletar_ats.quadros_ativos(banco) == []


def test_dry_run_nao_grava(banco, cliente_mock):
    _preparar(banco, ("greenhouse", "levio", "ativa"))
    cliente = _cliente(cliente_mock, [_vaga(1, "Senior Angular Developer")])
    resumo = coletar_ats.coletar_ats(banco, cliente, gravar=False, hoje=HOJE)
    assert resumo.novas_relevantes == 1
    assert banco.execute("select count(*) from public.vaga").fetchone() == (0,)


def test_cli_coletar_ats_registra_execucao(banco, cliente_mock, monkeypatch, url_banco, caplog):
    _preparar(banco, ("greenhouse", "levio", "ativa"))
    cliente = _cliente(cliente_mock, [_vaga(1, "Senior Angular Developer")])
    monkeypatch.setenv("RADAR_DB_URL", url_banco)
    monkeypatch.setattr(cli, "ClienteHttp", lambda: cliente)
    caplog.set_level("INFO")
    assert cli.main(["coletar-ats"]) == 0
    assert "novas relevantes: 1" in caplog.text
    execucao = banco.execute("select fonte, status, vagas_novas from public.execucao")
    assert execucao.fetchone() == ("ats", "ok", 1)
