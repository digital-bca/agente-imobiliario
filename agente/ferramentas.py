"""Ferramentas que o modelo pode chamar.

O modelo decide QUAL ferramenta usar; as regras de negócio ficam aqui, no código.
Assim, uma resposta errada do modelo não cria visita em horário inválido.
"""

import json
from datetime import date, datetime

from .agenda import Agenda, ErroAgenda
from .imoveis import Catalogo

ESQUEMAS = [
    {
        "name": "buscar_imoveis",
        "description": "Busca imóveis disponíveis. Use antes de citar qualquer imóvel, preço ou link.",
        "input_schema": {
            "type": "object",
            "properties": {
                "finalidade": {"type": "string", "enum": ["locacao", "venda"]},
                "bairro": {"type": "string"},
                "quartos_min": {"type": "integer", "minimum": 0},
                "preco_max": {"type": "number", "description": "Valor máximo em reais."},
            },
            "required": ["finalidade"],
        },
    },
    {
        "name": "consultar_horarios",
        "description": "Lista os horários livres para visitar um imóvel em um dia.",
        "input_schema": {
            "type": "object",
            "properties": {
                "imovel_id": {"type": "string"},
                "dia": {"type": "string", "description": "Data no formato AAAA-MM-DD."},
            },
            "required": ["imovel_id", "dia"],
        },
    },
    {
        "name": "agendar_visita",
        "description": "Agenda a visita. Use só depois que o cliente confirmar imóvel, dia, horário e nome.",
        "input_schema": {
            "type": "object",
            "properties": {
                "imovel_id": {"type": "string"},
                "inicio": {"type": "string", "description": "Data e hora no formato AAAA-MM-DDTHH:MM."},
                "cliente": {"type": "string", "description": "Nome do cliente."},
            },
            "required": ["imovel_id", "inicio", "cliente"],
        },
    },
]


class Ferramentas:
    def __init__(self, catalogo: Catalogo, agenda: Agenda):
        self._catalogo = catalogo
        self._agenda = agenda
        self._funcoes = {
            "buscar_imoveis": self._buscar_imoveis,
            "consultar_horarios": self._consultar_horarios,
            "agendar_visita": self._agendar_visita,
        }

    def executar(self, nome: str, argumentos: dict) -> tuple[str, bool]:
        """Executa a ferramenta e devolve (resultado em JSON, houve_erro)."""
        funcao = self._funcoes.get(nome)
        if funcao is None:
            return self._erro(f"Ferramenta desconhecida: {nome}")
        try:
            return json.dumps(funcao(**argumentos), ensure_ascii=False), False
        except ErroAgenda as erro:
            return self._erro(str(erro))
        except (TypeError, ValueError, AttributeError):
            return self._erro("Argumentos inválidos. Confira os campos e os formatos.")

    @staticmethod
    def _erro(mensagem: str) -> tuple[str, bool]:
        return json.dumps({"erro": mensagem}, ensure_ascii=False), True

    def _exigir_imovel(self, imovel_id: str) -> dict:
        imovel = self._catalogo.obter(imovel_id)
        if imovel is None:
            raise ErroAgenda("Imóvel não encontrado. Busque os imóveis primeiro.")
        return imovel

    def _buscar_imoveis(self, finalidade, bairro=None, quartos_min=None, preco_max=None):
        return {"imoveis": self._catalogo.buscar(finalidade, bairro, quartos_min, preco_max)}

    def _consultar_horarios(self, imovel_id, dia):
        self._exigir_imovel(imovel_id)
        return {"dia": dia, "horarios": self._agenda.horarios_livres(imovel_id, date.fromisoformat(dia))}

    def _agendar_visita(self, imovel_id, inicio, cliente):
        imovel = self._exigir_imovel(imovel_id)
        quando = datetime.fromisoformat(inicio)
        visita_id = self._agenda.agendar(imovel_id, quando, cliente)
        return {"visita_id": visita_id, "imovel": imovel["titulo"], "inicio": inicio, "cliente": cliente}
