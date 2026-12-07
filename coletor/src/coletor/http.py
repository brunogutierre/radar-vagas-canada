"""Cliente HTTP "educado" usado por todos os adaptadores.

- Intervalo mínimo entre requisições ao mesmo host (ex.: Crawl-delay do robots.txt).
- Novas tentativas com espera crescente em 429, 5xx e falhas de rede; respeita Retry-After.
- Outros erros 4xx falham na hora: tentar de novo não resolve.
- User-Agent genérico e identificável, sem dados pessoais.
"""

import logging
import ssl
import time
from collections.abc import Callable
from types import TracebackType
from typing import Self
from urllib.parse import urlsplit

import httpx

USER_AGENT = "Mozilla/5.0 (compatible; radar-vagas/0.1)"
TIMEOUT_SEGUNDOS = 30.0
STATUS_REPETIVEIS = frozenset({429, 500, 502, 503, 504})
ESPERA_MAXIMA = 60.0

log = logging.getLogger(__name__)


class ErroHttp(Exception):
    """Falha definitiva numa requisição (depois das novas tentativas, se cabíveis)."""

    def __init__(self, mensagem: str, status: int | None = None) -> None:
        super().__init__(mensagem)
        self.status = status


def contexto_tls12() -> ssl.SSLContext:
    """Contexto TLS limitado à versão 1.2.

    Alguns servidores (ex.: jobbank.gc.ca) não completam o handshake TLS 1.3 com o
    OpenSSL 3.5+, cuja mensagem inicial ficou maior por causa das chaves pós-quânticas;
    em TLS 1.2 a conexão é imediata. Usar só nos hosts que precisam.
    """
    contexto = ssl.create_default_context()
    contexto.maximum_version = ssl.TLSVersion.TLSv1_2
    return contexto


class ClienteHttp:
    def __init__(
        self,
        *,
        verificar_tls: ssl.SSLContext | bool = True,
        intervalo_por_host: dict[str, float] | None = None,
        intervalo_padrao: float = 1.0,
        tentativas: int = 3,
        espera_base: float = 2.0,
        transporte: httpx.BaseTransport | None = None,
        dormir: Callable[[float], None] = time.sleep,
        relogio: Callable[[], float] = time.monotonic,
    ) -> None:
        self._intervalos = intervalo_por_host or {}
        self._intervalo_padrao = intervalo_padrao
        self._tentativas = tentativas
        self._espera_base = espera_base
        self._dormir = dormir
        self._relogio = relogio
        self._ultima_por_host: dict[str, float] = {}
        self._cliente = httpx.Client(
            headers={"User-Agent": USER_AGENT, "Accept-Language": "en-CA,fr-CA;q=0.8"},
            timeout=TIMEOUT_SEGUNDOS,
            follow_redirects=True,
            verify=verificar_tls,
            transport=transporte,
        )

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        tipo: type[BaseException] | None,
        erro: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.fechar()

    def fechar(self) -> None:
        self._cliente.close()

    def get(self, url: str, **kwargs) -> httpx.Response:
        return self.requisitar("GET", url, **kwargs)

    def post(self, url: str, **kwargs) -> httpx.Response:
        return self.requisitar("POST", url, **kwargs)

    def requisitar(self, metodo: str, url: str, **kwargs) -> httpx.Response:
        host = urlsplit(url).hostname or ""
        for tentativa in range(1, self._tentativas + 1):
            self._respeitar_intervalo(host)
            try:
                resposta = self._cliente.request(metodo, url, **kwargs)
            except httpx.TransportError as erro:
                if tentativa == self._tentativas:
                    raise ErroHttp(f"{metodo} {url}: {erro}") from erro
                self._esperar_nova_tentativa(tentativa, None, f"falha de rede: {erro}")
                continue
            if resposta.status_code in STATUS_REPETIVEIS and tentativa < self._tentativas:
                self._esperar_nova_tentativa(
                    tentativa, resposta.headers.get("Retry-After"), f"HTTP {resposta.status_code}"
                )
                continue
            if resposta.is_error:
                raise ErroHttp(
                    f"{metodo} {url}: HTTP {resposta.status_code}", status=resposta.status_code
                )
            return resposta
        raise AssertionError("inalcançável")  # pragma: no cover

    def _respeitar_intervalo(self, host: str) -> None:
        intervalo = self._intervalos.get(host, self._intervalo_padrao)
        ultima = self._ultima_por_host.get(host)
        if ultima is not None:
            falta = intervalo - (self._relogio() - ultima)
            if falta > 0:
                self._dormir(falta)
        self._ultima_por_host[host] = self._relogio()

    def _esperar_nova_tentativa(self, tentativa: int, retry_after: str | None, motivo: str) -> None:
        espera = self._espera_base * 2 ** (tentativa - 1)
        if retry_after and retry_after.isdigit():
            espera = float(retry_after)
        espera = min(espera, ESPERA_MAXIMA)
        log.warning("%s; nova tentativa em %.0f s", motivo, espera)
        self._dormir(espera)
