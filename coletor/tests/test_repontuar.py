"""Recalcular a pontuação das vagas gravadas (precisa de RADAR_PG_TESTE)."""

from datetime import date

from coletor import cli, repo
from coletor.modelos import VagaBruta
from coletor.pontuar import Pontuacao
from coletor.repontuar import repontuar

HOJE = date(2026, 12, 6)


def _gravar(conn, externo_id: str, titulo: str, **pontos: Pontuacao) -> int:
    vaga = VagaBruta(fonte="jobbank", externo_id=externo_id, url=f"https://x/{externo_id}",
                     titulo=titulo, cidade="Laval", provincia="QC")  # fmt: skip
    return repo.gravar_vaga(conn, vaga, "quebec", None, None, pontos)


def _linhas(conn) -> list[tuple]:
    return conn.execute(
        "select v.titulo, vp.pessoa_id, vp.indice, vp.status from public.vaga_pessoa vp"
        " join public.vaga v on v.id = vp.vaga_id order by v.titulo, vp.pessoa_id"
    ).fetchall()


def _cenario(conn) -> int:
    antigo = Pontuacao(3, "medio", ["SAP/ERP"])
    _gravar(conn, "1", "SAP ABAP Developer", monica=antigo)
    tocada = _gravar(conn, "2", "SAP ABAP Consultant", monica=antigo)
    conn.execute("update public.vaga_pessoa set status = 'interessante' where vaga_id = %s",
                 (tocada,))  # fmt: skip
    _gravar(conn, "3", "Senior Angular Developer", bruno=Pontuacao(3, "medio", ["Angular"], 1))
    _gravar(conn, "4", "Business Analyst ERP", bruno=Pontuacao(1, "baixo", ["x"]))
    conn.commit()
    return tocada


def test_repontuar_atualiza_inclui_e_remove_so_o_intocado(banco):
    _cenario(banco)
    resumo = repontuar(banco, hoje=HOJE)
    assert resumo.vagas == 4
    # ABAP sai da Mônica (a "interessante" fica); Business Analyst sai do Bruno e entra nela
    assert resumo.removidas == {"monica": 1, "bruno": 1}
    assert resumo.incluidas == {"monica": 1}
    assert resumo.mudancas[("bruno", "medio→alto")] == 1
    assert _linhas(banco) == [
        ("Business Analyst ERP", "monica", "baixo", "novo"),
        ("SAP ABAP Consultant", "monica", "medio", "interessante"),
        ("Senior Angular Developer", "bruno", "alto", "novo"),
    ]
    motivos = banco.execute(
        "select motivos from public.vaga_pessoa where pessoa_id = 'bruno' and indice = 'alto'"
    ).fetchone()[0]
    assert motivos[0] == "+ Angular no título"


def test_vaga_com_anotacao_nao_some(banco):
    _cenario(banco)
    vaga_id = banco.execute("select id from public.vaga where externo_id = '1'").fetchone()[0]
    banco.execute(
        "insert into public.evento (vaga_id, pessoa_id, tipo, texto) values (%s, 'monica',"
        " 'nota', 'ligar amanhã')",
        (vaga_id,),
    )
    banco.commit()
    assert repontuar(banco, hoje=HOJE).removidas == {"bruno": 1}


def test_simulacao_nao_grava(banco):
    _cenario(banco)
    antes = _linhas(banco)
    resumo = repontuar(banco, gravar=False, hoje=HOJE)
    assert resumo.removidas == {"monica": 1, "bruno": 1}
    assert _linhas(banco) == antes


def test_cli_repontuar(banco, url_banco, monkeypatch, caplog):
    _cenario(banco)
    monkeypatch.setenv(cli.VARIAVEL_BANCO, url_banco)
    caplog.set_level("INFO")
    assert cli.main(["repontuar", "--dry-run"]) == 0
    assert "Vagas reavaliadas: 4 (simulação, nada gravado)" in caplog.text
    assert "monica: 1 vaga(s) intocada(s) deixam de aparecer" in caplog.text
    assert cli.main(["repontuar"]) == 0
    assert "Vagas reavaliadas: 4 (gravado)" in caplog.text
