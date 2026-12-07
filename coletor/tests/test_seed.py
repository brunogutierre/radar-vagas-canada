import pytest

from coletor import cli, seed


def _por_chave(base_local):
    return {e.chave: (e, origem) for e, origem in seed.ler_base(base_local)}


def test_ler_base_aplica_recorte(base_local):
    assert set(_por_chave(base_local)) == {
        "levio conseils",
        "corey craig",
        "d2d restaurant",
        "saskatchewan health authority",
    }


def test_ler_base_converte_listas_e_tipos(base_local):
    levio, origem = _por_chave(base_local)["levio conseils"]
    assert origem == "lmia"
    assert levio.outros_nomes == ["Levio Conseils Inc.", "Levio Conseils inc."]
    assert levio.cidades == ["Québec", "Montréal"]
    assert levio.principais_nocs == [
        "2171-Information systems analysts",
        "21232-Software developers",
    ]
    assert levio.programas_lmia == ["Global Talent Stream", "High Wage"]
    assert levio.global_talent is True
    assert levio.vagas_lmia == 704


def test_ler_base_empresa_so_aip(base_local):
    corey, origem = _por_chave(base_local)["corey craig"]
    assert origem == "aip"
    assert corey.vagas_lmia == 0
    assert corey.outros_nomes == []


def test_apelidos_descartam_nome_de_franquia(base_local):
    apelidos = seed.calcular_apelidos(seed.ler_base(base_local))
    assert "tim hortons" not in apelidos  # dois franqueados diferentes
    assert apelidos["corey craig"] == ("corey craig", "aip")
    assert apelidos["levio conseils"] == ("levio conseils", "lmia")


def test_apelido_igual_a_chave_pertence_a_essa_empresa():
    a = seed.EmpresaSeed(**_minimo("alpha", "Alpha Inc o/a Beta"))
    b = seed.EmpresaSeed(**_minimo("beta", "Beta Ltd"))
    apelidos = seed.calcular_apelidos([(a, "lmia"), (b, "aip")])
    assert apelidos["beta"] == ("beta", "aip")
    assert apelidos["alpha"] == ("alpha", "lmia")


def _minimo(chave: str, nome: str) -> dict:
    vazio = {c: [] for c in seed.COLUNAS if c.endswith(("s", "nocs"))}
    return {
        **{c: None for c in seed.COLUNAS},
        **vazio,
        "chave": chave,
        "nome": nome,
        "vagas_lmia": 0,
        "global_talent": False,
        "bruno_sugestao": 0,
        "monica_sugestao": 0,
    }


def test_executar_sem_banco_so_conta(base_local):
    assert seed.executar(base_local, None) == {"empresas": 4, "apelidos": 6}


# ---------------------------------------------------------------- banco


def test_gravar_insere_empresas_e_apelidos(base_local, banco, url_banco):
    assert seed.executar(base_local, url_banco) == {"empresas": 4, "apelidos": 6}
    linha = banco.execute(
        "select cidades, global_talent, ultimo_lmia_fim from public.empresa"
        " where chave = 'levio conseils'"
    ).fetchone()
    assert linha[0] == ["Québec", "Montréal"]
    assert linha[1] is True
    assert str(linha[2]) == "2026-06-30"


def test_gravar_e_idempotente_e_preserva_anotacoes(base_local, banco, url_banco):
    seed.executar(base_local, url_banco)
    banco.execute("update public.empresa set notas = 'Usa Angular' where chave = 'levio conseils'")
    banco.execute(
        "insert into public.empresa_alias (alias_chave, empresa_id, origem)"
        " select 'levio', id, 'manual' from public.empresa where chave = 'levio conseils'"
    )
    banco.commit()

    seed.executar(base_local, url_banco)

    assert banco.execute("select count(*) from public.empresa").fetchone()[0] == 4
    assert banco.execute(
        "select notas from public.empresa where chave = 'levio conseils'"
    ).fetchone() == ("Usa Angular",)
    origens = dict(banco.execute("select alias_chave, origem from public.empresa_alias"))
    assert origens["levio"] == "manual"
    assert len(origens) == 7  # 6 do seed + 1 manual


# ---------------------------------------------------------------- CLI


def test_cli_seed_dry_run(base_local, caplog):
    caplog.set_level("INFO")
    assert cli.main(["seed", "--base", str(base_local), "--dry-run"]) == 0
    assert "seriam gravadas: 4" in caplog.text


def test_cli_seed_exige_url_do_banco(base_local, monkeypatch):
    monkeypatch.delenv(cli.VARIAVEL_BANCO, raising=False)
    with pytest.raises(SystemExit, match=cli.VARIAVEL_BANCO):
        cli.main(["seed", "--base", str(base_local)])
