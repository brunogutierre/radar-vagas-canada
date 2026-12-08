from datetime import date
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import httpx

from coletor.fontes import jobbank
from coletor.fontes.jobbank import Consulta
from coletor.http import ClienteHttp

FIXTURE = Path(__file__).parent / "fixtures" / "jobbank_busca.html"
CONSULTA = Consulta("noc-13110", {"fn21": "13110"})


def _parametros(url: str) -> dict[str, list[str]]:
    return parse_qs(urlsplit(url).query)


def test_url_busca_diaria_ordena_por_data_e_limita_48h():
    params = _parametros(jobbank.url_busca(CONSULTA))
    assert params == {"fn21": ["13110"], "sort": ["D"], "fage": ["2"]}


def test_url_busca_carga_inicial_paginada():
    params = _parametros(jobbank.url_busca(CONSULTA, pagina=3, dias=None))
    assert params == {"fn21": ["13110"], "sort": ["D"], "page": ["3"]}


def test_ler_pagina_extrai_total_e_vagas():
    vagas, total = jobbank.ler_pagina(FIXTURE.read_text(encoding="utf-8"), CONSULTA)
    assert total == 435
    assert [v.externo_id for v in vagas] == ["50870589", "50858321", "50864124"]


def test_vaga_publicada_direto_no_jobbank():
    vaga = jobbank.ler_pagina(FIXTURE.read_text(encoding="utf-8"), CONSULTA)[0][0]
    assert vaga.fonte == "jobbank"
    assert vaga.url == "https://www.jobbank.gc.ca/jobsearch/jobposting/50870589"
    assert vaga.titulo == "administrative assistant"
    assert vaga.empresa_nome == "MARCHÉ LABEL TERRE INC"
    assert (vaga.cidade, vaga.provincia) == ("Québec", "QC")
    assert vaga.modalidade == "presencial"
    assert vaga.salario == "$26.00 hourly"
    assert vaga.publicada_em == date(2026, 12, 5)
    assert vaga.extras == {
        "consulta": "noc-13110",
        "noc": "13110",
        "origem_anuncio": "Job Bank",
        "publicada_no_jobbank": True,
        "forma_candidatura": "Direct Apply",
    }


def test_vaga_agregada_de_outro_site():
    vagas, _ = jobbank.ler_pagina(FIXTURE.read_text(encoding="utf-8"), CONSULTA)
    hibrida, talent = vagas[1], vagas[2]
    assert hibrida.modalidade == "hibrido"
    assert hibrida.extras["origem_anuncio"] == "indeed.com"
    assert talent.modalidade is None
    assert talent.extras == {
        "consulta": "noc-13110",
        "noc": "13110",
        "origem_anuncio": "Talent.com",
    }
    assert (talent.cidade, talent.provincia) == ("Lethbridge", "AB")


def test_ler_pagina_ignora_artigos_estranhos():
    html = (
        '<article id="x"><span class="noctitle">t</span></article>'
        '<article id="article-1"></article>'
    )
    assert jobbank.ler_pagina(html, CONSULTA) == ([], None)


def _artigo(n: int) -> str:
    return f'<article id="article-{n}"><span class="noctitle">dev {n}</span></article>'


def _cliente_paginas(paginas: list[str]) -> tuple[ClienteHttp, list[str]]:
    urls: list[str] = []

    def responder(pedido: httpx.Request) -> httpx.Response:
        urls.append(str(pedido.url))
        return httpx.Response(200, text=paginas[len(urls) - 1])

    return ClienteHttp(transporte=httpx.MockTransport(responder), intervalo_padrao=0), urls


def test_buscar_percorre_paginas_ate_o_total():
    cheia = "".join(_artigo(i) for i in range(25))
    segunda = "".join(_artigo(i) for i in range(25, 50))
    contador = '<span id="results-count">50</span>'
    cliente, urls = _cliente_paginas([contador + cheia, contador + segunda])
    vagas = list(jobbank.buscar(cliente, CONSULTA, dias=None))
    assert len(vagas) == 50
    assert len(urls) == 2  # o total foi atingido: não pede a 3ª página


def test_buscar_para_em_pagina_incompleta():
    cliente, urls = _cliente_paginas(["".join(_artigo(i) for i in range(3))])
    assert len(list(jobbank.buscar(cliente, CONSULTA))) == 3
    assert len(urls) == 1


def test_buscar_respeita_limite_de_paginas(monkeypatch, caplog):
    monkeypatch.setattr(jobbank, "PAGINAS_MAXIMAS", 2)
    cheia = "".join(_artigo(i) for i in range(25))
    cliente, _ = _cliente_paginas([cheia, cheia])
    assert len(list(jobbank.buscar(cliente, CONSULTA))) == 50
    assert "limite de 2 páginas" in caplog.text


def test_cliente_padrao_respeita_crawl_delay():
    cliente = jobbank.cliente_padrao()
    assert cliente._intervalos == {jobbank.HOST: 5.0}
    cliente.fechar()


# ---------------------------------------------------------------- página da vaga

DIRETA = Path(__file__).parent / "fixtures" / "jobbank_vaga_direta.html"
PARCEIRO = Path(__file__).parent / "fixtures" / "jobbank_vaga_parceiro.html"


def test_detalhe_de_vaga_publicada_no_jobbank():
    d = jobbank.ler_detalhe(DIRETA.read_text(encoding="utf-8"))
    assert d.titulo_original is None
    assert "Computer and technology knowledge: Angular.js" in d.descricao
    assert d.valida_ate == date(2026, 12, 26)
    assert d.tipo_emprego == "Permanent employment Full time"
    assert d.quem_pode == (
        "a Canadian citizen",
        "a permanent resident of Canada",
        "a temporary resident of Canada with a valid work permit",
    )
    assert not d.aceita_sem_permis
    assert not d.so_cidadaos
    assert d.idiomas == "English"
    assert d.site_empresa == "http://www.mewlogic.com"


def test_detalhe_de_vaga_de_parceiro_desescapa_html():
    d = jobbank.ler_detalhe(PARCEIRO.read_text(encoding="utf-8"))
    assert d.titulo_original == "RQ2 - Software Developer - Senior"
    assert d.descricao.startswith("RQ11712 - Software Developer - Senior")
    assert "<" not in d.descricao
    assert "&lt;" not in d.descricao
    assert len(d.descricao) <= jobbank.TAMANHO_MAXIMO_DESCRICAO
    assert d.quem_pode == ()


def test_aceita_sem_permis():
    d = jobbank.Detalhe(
        quem_pode=("Other candidates with or without a valid Canadian work permit",)
    )
    assert d.aceita_sem_permis
    assert not d.so_cidadaos


def test_so_cidadaos_quando_nao_aceita_residente_temporario():
    d = jobbank.Detalhe(quem_pode=("a Canadian citizen", "a permanent resident of Canada"))
    assert d.so_cidadaos
    assert not jobbank.Detalhe().so_cidadaos  # sem a lista, não dá para afirmar


def test_detalhar_completa_a_vaga():
    vaga = jobbank.ler_pagina(FIXTURE.read_text(encoding="utf-8"), CONSULTA)[0][0]
    cliente, _ = _cliente_paginas([PARCEIRO.read_text(encoding="utf-8")])
    completa = jobbank.detalhar(cliente, vaga)
    assert completa.titulo == "RQ2 - Software Developer - Senior"
    assert completa.extras["titulo_noc"] == "administrative assistant"
    assert completa.extras["valida_ate"] == "2026-12-13"
    assert "quem_pode" not in completa.extras
    assert completa.descricao


def test_detalhar_vaga_direta_registra_quem_pode():
    vaga = jobbank.ler_pagina(FIXTURE.read_text(encoding="utf-8"), CONSULTA)[0][0]
    cliente, _ = _cliente_paginas([DIRETA.read_text(encoding="utf-8")])
    completa = jobbank.detalhar(cliente, vaga)
    assert completa.titulo == vaga.titulo
    assert completa.extras["aceita_sem_permis"] is False
    assert completa.extras["so_cidadaos"] is False
    assert completa.extras["idiomas"] == "English"
    assert completa.extras["noc"] == "21232"  # o da página vale mais que o da consulta
    assert completa.extras["site_empresa"] == "http://www.mewlogic.com"
    assert completa.extras["tipo_emprego"] == "Permanent employment Full time"


def test_detalhe_de_pagina_vazia():
    assert jobbank.ler_detalhe("<html></html>") == jobbank.Detalhe()


def test_consulta_com_varios_nocs():
    consulta = Consulta("rural", {"fn21": ("12200", "14100")}, so_rural=True)
    assert consulta.noc is None  # não dá para saber qual NOC cada vaga tem
    assert "fn21=12200&fn21=14100" in jobbank.url_busca(consulta)
    vaga = jobbank.ler_pagina(FIXTURE.read_text(encoding="utf-8"), consulta)[0][0]
    assert vaga.extras["so_rural"] is True
    assert "noc" not in vaga.extras
