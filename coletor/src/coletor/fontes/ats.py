"""Vagas direto dos sites das empresas, pelas APIs públicas das plataformas de recrutamento.

Greenhouse, Lever, Ashby e SmartRecruiters publicam a lista de vagas de cada empresa em
JSON, sem login, para que outros sites as exibam. Cada empresa é identificada por um "slug"
(ex.: boards.greenhouse.io/levio → "levio"), guardado em fonte_empresa.

Só as vagas no Canadá (ou remotas no Canadá) entram. `externo_id` = "slug:id", porque o id
de algumas plataformas só é único dentro da empresa.
"""

import html
import re
from collections.abc import Callable, Iterator
from datetime import UTC, date, datetime
from typing import Any, Literal

from coletor.http import ClienteHttp, ErroHttp
from coletor.local import interpretar
from coletor.modelos import VagaBruta

Tipo = Literal["greenhouse", "lever", "ashby", "smartrecruiters"]
TIPOS: tuple[Tipo, ...] = ("greenhouse", "lever", "ashby", "smartrecruiters")
TAMANHO_MAXIMO_DESCRICAO = 4000
SMARTRECRUITERS_POR_PAGINA = 100
SMARTRECRUITERS_PAGINAS_MAXIMAS = 10

URLS: dict[Tipo, str] = {
    "greenhouse": "https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true",
    "lever": "https://api.lever.co/v0/postings/{slug}?mode=json",
    "ashby": "https://api.ashbyhq.com/posting-api/job-board/{slug}",
    "smartrecruiters": "https://api.smartrecruiters.com/v1/companies/{slug}/postings",
}


class SemQuadro(Exception):
    """A empresa não tem (mais) quadro de vagas nesta plataforma com este slug."""


def _texto_html(trecho: str | None) -> str | None:
    if not trecho:
        return None
    texto = re.sub(r"<[^>]+>", " ", html.unescape(trecho))
    return " ".join(html.unescape(texto).split())[:TAMANHO_MAXIMO_DESCRICAO] or None


def _data_iso(valor: str | None) -> date | None:
    if not valor:
        return None
    try:
        return datetime.fromisoformat(valor.replace("Z", "+00:00")).date()
    except ValueError:
        return None


def _vaga(
    tipo: Tipo, slug: str, empresa: str, id_: Any, url: str, titulo: str, local_texto: str | None,
    *, pais: str | None = None, remoto: bool = False, descricao: str | None = None,
    publicada_em: date | None = None,
) -> VagaBruta | None:  # fmt: skip
    local = interpretar(local_texto, pais)
    if local is None:
        return None
    modalidade = "remoto" if remoto else local.modalidade
    return VagaBruta(
        fonte=tipo,
        externo_id=f"{slug}:{id_}",
        url=url,
        titulo=titulo.strip(),
        empresa_nome=empresa,
        cidade=local.cidade,
        provincia=local.provincia,
        modalidade=modalidade,
        descricao=descricao,
        publicada_em=publicada_em,
        extras={"plataforma": tipo},
    )


def ler_greenhouse(dados: dict, slug: str, empresa: str) -> list[VagaBruta]:
    vagas = []
    for job in dados.get("jobs", []):
        escritorios = " / ".join(o.get("name", "") for o in job.get("offices") or [])
        local = (job.get("location") or {}).get("name") or ""
        # O escritório às vezes diz o país ("Canada") quando o local é só a cidade.
        texto = f"{local}, {escritorios}" if "canada" in escritorios.lower() else local
        vaga = _vaga(
            "greenhouse", slug, empresa, job["id"], job["absolute_url"], job["title"], texto,
            descricao=_texto_html(job.get("content")),
            publicada_em=_data_iso(job.get("first_published") or job.get("updated_at")),
        )  # fmt: skip
        if vaga:
            vagas.append(vaga)
    return vagas


def ler_lever(dados: list, slug: str, empresa: str) -> list[VagaBruta]:
    vagas = []
    for job in dados:
        categorias = job.get("categories") or {}
        criada = job.get("createdAt")
        vaga = _vaga(
            "lever", slug, empresa, job["id"], job["hostedUrl"], job["text"],
            categorias.get("location"), pais=job.get("country"),
            remoto=job.get("workplaceType") == "remote",
            descricao=(job.get("descriptionPlain") or "")[:TAMANHO_MAXIMO_DESCRICAO] or None,
            publicada_em=datetime.fromtimestamp(criada / 1000, UTC).date() if criada else None,
        )  # fmt: skip
        if vaga:
            vagas.append(vaga)
    return vagas


def ler_ashby(dados: dict, slug: str, empresa: str) -> list[VagaBruta]:
    vagas = []
    for job in dados.get("jobs", []):
        if job.get("isListed") is False:
            continue
        endereco = ((job.get("address") or {}).get("postalAddress")) or {}
        partes = [
            endereco.get("addressLocality"),
            endereco.get("addressRegion"),
            job.get("location"),
        ]
        pais = endereco.get("addressCountry")
        vaga = _vaga(
            "ashby", slug, empresa, job["id"], job["jobUrl"], job["title"],
            ", ".join(p for p in partes if p),
            pais="ca" if pais and "canada" in pais.lower() else ("xx" if pais else None),
            remoto=bool(job.get("isRemote")) or job.get("workplaceType") == "Remote",
            descricao=(job.get("descriptionPlain") or "")[:TAMANHO_MAXIMO_DESCRICAO] or None,
            publicada_em=_data_iso(job.get("publishedAt")),
        )  # fmt: skip
        if vaga:
            vagas.append(vaga)
    return vagas


def ler_smartrecruiters(dados: dict, slug: str, empresa: str) -> list[VagaBruta]:
    vagas = []
    for job in dados.get("content", []):
        local = job.get("location") or {}
        vaga = _vaga(
            "smartrecruiters", slug, empresa, job["id"],
            f"https://jobs.smartrecruiters.com/{slug}/{job['id']}", job["name"],
            local.get("fullLocation") or ", ".join(
                p for p in (local.get("city"), local.get("region")) if p
            ),
            pais=local.get("country"), remoto=bool(local.get("remote")),
            publicada_em=_data_iso(job.get("releasedDate")),
        )  # fmt: skip
        if vaga:
            vagas.append(vaga)
    return vagas


LEITORES: dict[Tipo, Callable[[Any, str, str], list[VagaBruta]]] = {
    "greenhouse": ler_greenhouse,
    "lever": ler_lever,
    "ashby": ler_ashby,
    "smartrecruiters": ler_smartrecruiters,
}


def _paginas_smartrecruiters(cliente: ClienteHttp, slug: str) -> Iterator[dict]:
    url = URLS["smartrecruiters"].format(slug=slug)
    for pagina in range(SMARTRECRUITERS_PAGINAS_MAXIMAS):
        offset = pagina * SMARTRECRUITERS_POR_PAGINA
        dados = cliente.get(
            url, params={"limit": SMARTRECRUITERS_POR_PAGINA, "offset": offset, "country": "ca"}
        ).json()
        yield dados
        if offset + SMARTRECRUITERS_POR_PAGINA >= dados.get("totalFound", 0):
            return


def baixar(cliente: ClienteHttp, tipo: Tipo, slug: str) -> Any:
    """JSON cru da plataforma. Levanta SemQuadro se o slug não existe (404 ou lista vazia
    no SmartRecruiters, que responde 200 para qualquer slug)."""
    try:
        if tipo == "smartrecruiters":
            paginas = list(_paginas_smartrecruiters(cliente, slug))
            if not any(p.get("totalFound") for p in paginas):
                raise SemQuadro(f"smartrecruiters:{slug}")
            return {"content": [job for p in paginas for job in p.get("content", [])]}
        return cliente.get(URLS[tipo].format(slug=slug)).json()
    except ErroHttp as erro:
        if erro.status == 404:
            raise SemQuadro(f"{tipo}:{slug}") from erro
        raise


def listar(cliente: ClienteHttp, tipo: Tipo, slug: str, empresa: str) -> list[VagaBruta]:
    """Vagas no Canadá da empresa nesta plataforma."""
    return LEITORES[tipo](baixar(cliente, tipo, slug), slug, empresa)


def nome_do_quadro(cliente: ClienteHttp, tipo: Tipo, slug: str, dados: Any) -> str | None:
    """Nome da empresa segundo a plataforma, quando ela informa (para validar a descoberta)."""
    if tipo == "greenhouse":
        try:
            return (
                cliente.get(f"https://boards-api.greenhouse.io/v1/boards/{slug}").json().get("name")
            )
        except ErroHttp:
            return None
    if tipo == "smartrecruiters":
        for job in dados.get("content", []):
            if nome := (job.get("company") or {}).get("name"):
                return nome
    return None
