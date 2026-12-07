import ssl

import httpx
import pytest

from coletor.http import USER_AGENT, ClienteHttp, ErroHttp, contexto_tls12


class Relogio:
    """Relógio falso: `dormir` só avança o tempo, sem esperar de verdade."""

    def __init__(self) -> None:
        self.agora = 0.0
        self.esperas: list[float] = []

    def __call__(self) -> float:
        return self.agora

    def dormir(self, segundos: float) -> None:
        self.esperas.append(segundos)
        self.agora += segundos


def _cliente(respostas, relogio: Relogio, **kwargs) -> tuple[ClienteHttp, list[httpx.Request]]:
    pedidos: list[httpx.Request] = []
    fila = list(respostas)

    def responder(pedido: httpx.Request) -> httpx.Response:
        pedidos.append(pedido)
        item = fila.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    cliente = ClienteHttp(
        transporte=httpx.MockTransport(responder),
        dormir=relogio.dormir,
        relogio=relogio,
        **kwargs,
    )
    return cliente, pedidos


def test_envia_user_agent_generico():
    relogio = Relogio()
    cliente, pedidos = _cliente([httpx.Response(200, text="ok")], relogio)
    with cliente:
        assert cliente.get("https://a.ca/x").text == "ok"
    assert pedidos[0].headers["User-Agent"] == USER_AGENT


def test_respeita_intervalo_por_host():
    relogio = Relogio()
    respostas = [httpx.Response(200)] * 3
    cliente, _ = _cliente(respostas, relogio, intervalo_por_host={"a.ca": 5.0}, intervalo_padrao=0)
    cliente.get("https://a.ca/1")
    cliente.get("https://b.ca/1")  # outro host: não espera
    relogio.agora += 2
    cliente.get("https://a.ca/2")
    assert relogio.esperas == [3.0]


def test_tenta_de_novo_em_503_e_respeita_retry_after():
    relogio = Relogio()
    respostas = [httpx.Response(503, headers={"Retry-After": "7"}), httpx.Response(200)]
    cliente, pedidos = _cliente(respostas, relogio, intervalo_padrao=0)
    assert cliente.get("https://a.ca/").status_code == 200
    assert len(pedidos) == 2
    assert relogio.esperas == [7.0]


def test_espera_cresce_em_falhas_de_rede():
    relogio = Relogio()
    erro = httpx.ConnectError("caiu")
    cliente, _ = _cliente([erro, erro, httpx.Response(200)], relogio, intervalo_padrao=0)
    cliente.get("https://a.ca/")
    assert relogio.esperas == [2.0, 4.0]


def test_desiste_depois_das_tentativas():
    relogio = Relogio()
    cliente, pedidos = _cliente([httpx.Response(500)] * 3, relogio, intervalo_padrao=0)
    with pytest.raises(ErroHttp) as erro:
        cliente.get("https://a.ca/")
    assert erro.value.status == 500
    assert len(pedidos) == 3


def test_falha_de_rede_persistente_vira_erro_http():
    relogio = Relogio()
    erro = httpx.ConnectError("caiu")
    cliente, _ = _cliente([erro] * 3, relogio, intervalo_padrao=0)
    with pytest.raises(ErroHttp, match="caiu"):
        cliente.get("https://a.ca/")


def test_404_falha_sem_tentar_de_novo():
    relogio = Relogio()
    cliente, pedidos = _cliente([httpx.Response(404)], relogio, intervalo_padrao=0)
    with pytest.raises(ErroHttp) as erro:
        cliente.post("https://a.ca/", json={})
    assert erro.value.status == 404
    assert len(pedidos) == 1


def test_contexto_tls12_limita_versao_e_mantem_verificacao():
    contexto = contexto_tls12()
    assert contexto.maximum_version == ssl.TLSVersion.TLSv1_2
    assert contexto.verify_mode == ssl.CERT_REQUIRED
