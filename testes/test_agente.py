"""Testes sem chamada de rede: o modelo é trocado por respostas roteirizadas."""

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from types import SimpleNamespace

import pytest

from agente.agenda import Agenda, ErroAgenda
from agente.conversa import MAX_PASSOS, Conversa, ErroAgente
from agente.ferramentas import Ferramentas
from agente.imoveis import Catalogo

AGORA = datetime(2026, 3, 2, 10, 30)  # segunda-feira
TERCA_10H = datetime(2026, 3, 3, 10)


class ModeloFalso:
    def __init__(self, *respostas):
        self._respostas = list(respostas)
        self.messages = self

    def create(self, **_):
        resposta = self._respostas.pop(0)
        if isinstance(resposta, Exception):
            raise resposta
        return resposta


def fala(texto):
    return SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text=texto)])


def usa(nome, **argumentos):
    bloco = SimpleNamespace(type="tool_use", id="t1", name=nome, input=argumentos)
    return SimpleNamespace(stop_reason="tool_use", content=[bloco])


@pytest.fixture
def agenda(tmp_path):
    return Agenda(tmp_path / "teste.db", agora=lambda: AGORA)


@pytest.fixture
def ferramentas(agenda):
    return Ferramentas(Catalogo(), agenda)


def test_busca_aplica_filtros_e_ignora_acento():
    achados = Catalogo().buscar("locacao", bairro="conego", quartos_min=3, preco_max=2500)
    assert [i["id"] for i in achados] == ["L02"]


def test_busca_ordena_por_preco():
    assert [i["id"] for i in Catalogo().buscar("locacao")] == ["L03", "L04", "L01"]


def test_horarios_escondem_passado_ocupado_e_domingo(agenda):
    assert agenda.horarios_livres("L01", AGORA.date())[0] == "11:00"
    agenda.agendar("L01", TERCA_10H, "Ana")
    assert "10:00" not in agenda.horarios_livres("L01", TERCA_10H.date())
    assert "10:00" in agenda.horarios_livres("L02", TERCA_10H.date())
    assert agenda.horarios_livres("L01", date(2026, 3, 8)) == []


@pytest.mark.parametrize(
    "inicio",
    [
        datetime(2026, 3, 2, 9),  # passado
        datetime(2026, 3, 3, 12),  # almoço
        datetime(2026, 3, 8, 10),  # domingo
        datetime(2026, 9, 1, 10),  # longe demais
    ],
)
def test_agenda_recusa_horario_invalido(agenda, inicio):
    with pytest.raises(ErroAgenda):
        agenda.agendar("L01", inicio, "Ana")


def test_pedidos_simultaneos_geram_uma_so_visita(agenda):
    def tentar(n):
        try:
            return agenda.agendar("L01", TERCA_10H, f"Cliente {n}")
        except ErroAgenda:
            return None

    with ThreadPoolExecutor(8) as executor:
        resultados = list(executor.map(tentar, range(8)))
    assert sum(r is not None for r in resultados) == 1


@pytest.mark.parametrize(
    "nome, argumentos",
    [
        ("apagar_tudo", {}),
        ("agendar_visita", {"imovel_id": "X99", "inicio": "2026-03-03T10:00", "cliente": "Ana"}),
        ("agendar_visita", {"imovel_id": "L01", "inicio": "amanhã", "cliente": "Ana"}),
        ("agendar_visita", {"imovel_id": "L01", "inicio": "2026-03-03T10:00-03:00", "cliente": "Ana"}),
        ("agendar_visita", {"imovel_id": "L01"}),
    ],
)
def test_erro_do_modelo_vira_resultado_e_nao_derruba(ferramentas, nome, argumentos):
    conteudo, houve_erro = ferramentas.executar(nome, argumentos)
    assert houve_erro and "erro" in json.loads(conteudo)


def test_conversa_agenda_visita(ferramentas, agenda):
    modelo = ModeloFalso(
        usa("agendar_visita", imovel_id="L01", inicio="2026-03-03T10:00", cliente="Ana"),
        fala("Visita marcada para terça, às 10h."),
    )
    conversa = Conversa(modelo, ferramentas, agenda)
    assert conversa.responder("Pode marcar") == "Visita marcada para terça, às 10h."
    assert "10:00" not in agenda.horarios_livres("L01", TERCA_10H.date())
    assert conversa.historico[2]["content"][0]["is_error"] is False


def test_falha_no_meio_do_turno_restaura_historico(ferramentas, agenda):
    modelo = ModeloFalso(
        fala("Oi!"), usa("buscar_imoveis", finalidade="locacao"), ConnectionError(), fala("Voltei.")
    )
    conversa = Conversa(modelo, ferramentas, agenda)
    conversa.responder("Oi")
    with pytest.raises(ConnectionError):
        conversa.responder("Quero alugar")
    assert len(conversa.historico) == 2
    assert conversa.responder("Quero alugar") == "Voltei."


def test_limite_de_passos(ferramentas, agenda):
    modelo = ModeloFalso(*[usa("buscar_imoveis", finalidade="venda")] * MAX_PASSOS)
    with pytest.raises(ErroAgente):
        Conversa(modelo, ferramentas, agenda).responder("Oi")


def test_api_responde_e_esconde_detalhe_do_erro(monkeypatch, ferramentas, agenda):
    from fastapi.testclient import TestClient

    from agente import api

    modelo = ModeloFalso(fala("Olá!"), ErroAgente("detalhe interno"))
    monkeypatch.setattr(api, "_conversas", {})
    monkeypatch.setattr(api, "criar_conversa", lambda: Conversa(modelo, ferramentas, agenda))
    cliente = TestClient(api.app)
    corpo = {"conversa_id": "c1", "texto": "Oi"}
    assert cliente.post("/mensagens", json=corpo).json() == {"resposta": "Olá!"}
    falha = cliente.post("/mensagens", json=corpo)
    assert falha.status_code == 502 and "interno" not in falha.text
