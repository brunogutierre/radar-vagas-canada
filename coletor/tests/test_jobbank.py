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
    assert talent.extras == {"consulta": "noc-13110", "origem_anuncio": "Talent.com"}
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
