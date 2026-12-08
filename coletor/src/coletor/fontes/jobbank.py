"""Adaptador do Job Bank (jobbank.gc.ca), o site oficial de vagas do governo do Canadá.

Por que esta fonte vem primeiro:
- empregadores que pedem LMIA em geral precisam anunciar no Job Bank;
- o Job Bank também agrega anúncios de outros sites (Indeed, Talent.com, Jobillico,
  CareerBeacon...), por um canal oficial.

Usa a página de busca (HTML), que traz mais campos que o feed Atom: modalidade
(presencial/híbrido/remoto), se foi publicada direto no Job Bank e o site de origem.
O robots.txt pede 5 s entre requisições; o cliente HTTP respeita isso.
"""

import html as html_lib
import logging
import re
from collections.abc import Iterator
from dataclasses import dataclass, field, replace
from datetime import date, datetime
from urllib.parse import urlencode

from selectolax.lexbor import LexborHTMLParser, LexborNode

from coletor.http import ClienteHttp, contexto_tls12
from coletor.modelos import Modalidade, VagaBruta

FONTE = "jobbank"
HOST = "www.jobbank.gc.ca"
URL_BUSCA = f"https://{HOST}/jobsearch/jobsearch"
URL_VAGA = f"https://{HOST}/jobsearch/jobposting/{{id}}"
INTERVALO_SEGUNDOS = 5.0  # Crawl-delay do robots.txt
RESULTADOS_POR_PAGINA = 25
PAGINAS_MAXIMAS = 40
TAMANHO_MAXIMO_DESCRICAO = 4000

log = logging.getLogger(__name__)

# Texto do selo "telework" (vistos: "On site", "Hybrid"; remoto por precaução)
_MODALIDADES: tuple[tuple[str, Modalidade], ...] = (
    ("hybrid", "hibrido"),
    ("remote", "remoto"),
    ("on site", "presencial"),
)
_RE_LOCAL = re.compile(r"^(?P<cidade>.+?)\s*\((?P<prov>[A-Z]{2})\)\s*$")


@dataclass(frozen=True, slots=True)
class Consulta:
    """Uma busca no Job Bank: por ocupação (NOC) ou por palavra-chave."""

    nome: str
    parametros: dict[str, str | tuple[str, ...]] = field(default_factory=dict)
    so_rural: bool = False  # só interessam as vagas das comunidades do programa Rural

    @property
    def noc(self) -> str | None:
        """O NOC das vagas desta consulta, quando ela filtra por um só."""
        noc = self.parametros.get("fn21")
        return noc if isinstance(noc, str) else None


def url_busca(consulta: Consulta, pagina: int = 1, dias: int | None = 2) -> str:
    """URL da página de resultados, mais recentes primeiro.

    `dias=2` limita às vagas publicadas nas últimas 48 h (rodada diária);
    `dias=None` traz todas as vagas ativas (carga inicial).
    """
    parametros = {**consulta.parametros, "sort": "D"}
    if dias is not None:
        parametros["fage"] = str(dias)
    if pagina > 1:
        parametros["page"] = str(pagina)
    return f"{URL_BUSCA}?{urlencode(parametros, doseq=True)}"


def _texto(no: LexborNode | None) -> str | None:
    if no is None:
        return None
    texto = re.sub(r"\s+", " ", no.text(deep=True, separator=" ")).strip()
    return texto or None


def _data(texto: str | None) -> date | None:
    if not texto:
        return None
    try:
        return datetime.strptime(texto, "%B %d, %Y").date()
    except ValueError:
        return None


def _vaga_do_artigo(artigo: LexborNode, consulta: Consulta) -> VagaBruta | None:
    id_artigo = artigo.attributes.get("id") or ""
    externo_id = id_artigo.removeprefix("article-")
    titulo = _texto(artigo.css_first(".noctitle"))
    if not externo_id.isdigit() or not titulo:
        return None

    cidade = provincia = None
    if local := artigo.css_first("li.location"):
        for inv in local.css(".wb-inv"):
            inv.decompose()
        if m := _RE_LOCAL.match(_texto(local) or ""):
            cidade, provincia = m.group("cidade"), m.group("prov")

    salario = _texto(artigo.css_first("li.salary"))
    if salario:
        salario = salario.removeprefix("Salary").strip() or None

    modalidade_texto = (_texto(artigo.css_first(".flag .telework")) or "").lower()
    origem = _texto(artigo.css_first("li.source .job-source .wb-inv"))

    extras: dict[str, str | bool] = {"consulta": consulta.nome}
    if consulta.noc:
        extras["noc"] = consulta.noc
    if consulta.so_rural:
        extras["so_rural"] = True
    if origem:
        extras["origem_anuncio"] = origem
    if artigo.css_first(".flag .postedonJB") is not None:
        extras["publicada_no_jobbank"] = True
    if metodo := _texto(artigo.css_first(".flag .appmethod")):
        extras["forma_candidatura"] = metodo

    return VagaBruta(
        fonte=FONTE,
        externo_id=externo_id,
        url=URL_VAGA.format(id=externo_id),
        titulo=titulo,
        empresa_nome=_texto(artigo.css_first("li.business")),
        cidade=cidade,
        provincia=provincia,
        modalidade=next((m for chave, m in _MODALIDADES if chave in modalidade_texto), None),
        salario=salario,
        publicada_em=_data(_texto(artigo.css_first("li.date"))),
        extras=extras,
    )


def ler_pagina(html: str, consulta: Consulta) -> tuple[list[VagaBruta], int | None]:
    """Extrai as vagas de uma página de resultados e o total informado pelo site."""
    arvore = LexborHTMLParser(html)
    total = None
    if contador := arvore.css_first("#results-count"):
        digitos = re.sub(r"\D", "", contador.text())
        total = int(digitos) if digitos else None
    vagas = [v for a in arvore.css("article") if (v := _vaga_do_artigo(a, consulta))]
    return vagas, total


def buscar(cliente: ClienteHttp, consulta: Consulta, dias: int | None = 2) -> Iterator[VagaBruta]:
    """Percorre as páginas de resultados de uma consulta."""
    vistos = 0
    for pagina in range(1, PAGINAS_MAXIMAS + 1):
        html = cliente.get(url_busca(consulta, pagina, dias)).text
        vagas, total = ler_pagina(html, consulta)
        yield from vagas
        vistos += len(vagas)
        if len(vagas) < RESULTADOS_POR_PAGINA or (total is not None and vistos >= total):
            return
    log.warning("Consulta %s: parou no limite de %d páginas", consulta.nome, PAGINAS_MAXIMAS)


def cliente_padrao() -> ClienteHttp:
    """Cliente com o Crawl-delay do Job Bank e TLS 1.2 (ver `contexto_tls12`)."""
    return ClienteHttp(
        intervalo_por_host={HOST: INTERVALO_SEGUNDOS}, verificar_tls=contexto_tls12()
    )


# ---------------------------------------------------------------- página da vaga


@dataclass(frozen=True, slots=True)
class Detalhe:
    """O que a página de uma vaga acrescenta à linha da busca."""

    titulo_original: str | None = None
    descricao: str | None = None
    valida_ate: date | None = None
    tipo_emprego: str | None = None
    quem_pode: tuple[str, ...] = ()
    site_empresa: str | None = None
    idiomas: str | None = None
    noc: str | None = None

    @property
    def aceita_sem_permis(self) -> bool:
        """Vaga aberta a quem ainda não tem permis: o empregador pretende pedir LMIA."""
        return any("without a valid canadian work permit" in q.lower() for q in self.quem_pode)

    @property
    def so_cidadaos(self) -> bool:
        """A lista de quem pode se candidatar não inclui residente temporário (permis)."""
        return bool(self.quem_pode) and not any(
            "temporary resident" in q.lower() or "work permit" in q.lower() for q in self.quem_pode
        )


def _texto_html(trecho: str) -> str:
    """Texto puro de um trecho que pode vir com HTML escapado (anúncios de parceiros)."""
    arvore = LexborHTMLParser(f"<div>{html_lib.unescape(trecho)}</div>")
    return re.sub(r"\s+", " ", arvore.text(separator=" ")).strip()


def ler_detalhe(html: str) -> Detalhe:
    arvore = LexborHTMLParser(html)
    titulo_original = None
    if fonte := arvore.css_first(".source-title-inner"):
        if rotulo := fonte.css_first(".orig-title-label"):
            rotulo.decompose()
        titulo_original = _texto(fonte)
    descricao = None
    if no := arvore.css_first('[property="description"]'):
        descricao = _texto_html(no.html or "")[:TAMANHO_MAXIMO_DESCRICAO] or None
    valida_ate = None
    if no := arvore.css_first('[property="validThrough"]'):
        try:
            valida_ate = date.fromisoformat((_texto(no) or "")[:10])
        except ValueError:
            valida_ate = None
    tipo = arvore.css_first('[property="employmentType"]')
    idiomas = None
    for titulo in arvore.css("#comparisonchart h4"):
        if (_texto(titulo) or "").lower() in ("languages", "langues"):
            proximo = titulo.next
            while proximo is not None and proximo.tag in ("-text", "-comment"):
                proximo = proximo.next
            idiomas = _texto(proximo) if proximo is not None else None
    site = arvore.css_first('[property="hiringOrganization"] a.external')
    return Detalhe(
        titulo_original=titulo_original,
        descricao=descricao,
        valida_ate=valida_ate,
        tipo_emprego=_texto(tipo),
        quem_pode=tuple(t for li in arvore.css(".job-audience li") if (t := _texto(li))),
        site_empresa=site.attributes.get("href") if site else None,
        idiomas=idiomas,
        noc=_texto(arvore.css_first(".aa_jobbank_job_noccode")),
    )


def detalhar(cliente: ClienteHttp, vaga: VagaBruta) -> VagaBruta:
    """Completa a vaga com a página dela: título original, descrição e requisitos.

    Uma requisição por vaga (com o Crawl-delay): usar só nas vagas novas e relevantes.
    """
    detalhe = ler_detalhe(cliente.get(vaga.url).text)
    extras: dict[str, str | bool] = dict(vaga.extras)
    if detalhe.titulo_original:
        extras["titulo_noc"] = vaga.titulo
    if detalhe.valida_ate:
        extras["valida_ate"] = detalhe.valida_ate.isoformat()
    if detalhe.tipo_emprego:
        extras["tipo_emprego"] = detalhe.tipo_emprego
    if detalhe.quem_pode:
        extras["quem_pode"] = "; ".join(detalhe.quem_pode)
        extras["aceita_sem_permis"] = detalhe.aceita_sem_permis
        extras["so_cidadaos"] = detalhe.so_cidadaos
    if detalhe.idiomas:
        extras["idiomas"] = detalhe.idiomas
    if detalhe.noc:
        extras["noc"] = detalhe.noc
    if detalhe.site_empresa:
        extras["site_empresa"] = detalhe.site_empresa
    return replace(
        vaga,
        titulo=detalhe.titulo_original or vaga.titulo,
        descricao=detalhe.descricao or vaga.descricao,
        extras=extras,
    )
