"""Ciclo do agente: modelo -> ferramenta -> modelo, até haver uma resposta para o cliente."""

import os

from .agenda import Agenda
from .ferramentas import ESQUEMAS, Ferramentas
from .imoveis import Catalogo

MODELO_PADRAO = "claude-haiku-5-5"
MAX_PASSOS = 6
DIAS = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]

INSTRUCOES = """Você é a assistente virtual de uma imobiliária fictícia e atende por mensagem.

- Descubra se o cliente quer alugar ou comprar e o que é importante para ele. Uma pergunta por vez.
- Só cite imóveis, preços, links e horários que vieram das ferramentas. Nunca invente.
- Antes de agendar, confirme imóvel, dia, horário e nome do cliente.
- Só diga que a visita está marcada se agendar_visita tiver funcionado.
- Se nada atender ao pedido, diga isso e sugira mudar um dos filtros.
- Se perguntarem, diga que é uma assistente de IA.
- Escreva em português, em mensagens curtas, sem tabelas nem títulos.

Agora são {agora}."""


class ErroAgente(RuntimeError):
    """O agente não conseguiu concluir a resposta."""


class Conversa:
    def __init__(self, cliente_llm, ferramentas: Ferramentas, agenda: Agenda, modelo: str | None = None):
        self._llm = cliente_llm
        self._ferramentas = ferramentas
        self._agenda = agenda
        self._modelo = modelo or os.getenv("MODELO", MODELO_PADRAO)
        self.historico: list[dict] = []

    def responder(self, texto: str) -> str:
        inicio = len(self.historico)
        self.historico.append({"role": "user", "content": texto})
        try:
            return self._executar_ciclo()
        except Exception:
            # Um turno pela metade deixaria o histórico inválido para a próxima chamada.
            del self.historico[inicio:]
            raise

    def _executar_ciclo(self) -> str:
        for _ in range(MAX_PASSOS):
            resposta = self._llm.messages.create(
                model=self._modelo,
                max_tokens=1024,
                system=self._instrucoes(),
                tools=ESQUEMAS,
                messages=self.historico,
            )
            if resposta.stop_reason not in ("end_turn", "tool_use"):
                raise ErroAgente(f"Resposta interrompida: {resposta.stop_reason}")

            self.historico.append({"role": "assistant", "content": resposta.content})
            if resposta.stop_reason == "end_turn":
                texto = "".join(b.text for b in resposta.content if b.type == "text").strip()
                if not texto:
                    raise ErroAgente("O modelo não devolveu texto.")
                return texto

            self.historico.append({"role": "user", "content": self._usar_ferramentas(resposta.content)})
        raise ErroAgente("O agente passou do limite de passos.")

    def _usar_ferramentas(self, blocos) -> list[dict]:
        resultados = []
        for bloco in blocos:
            if bloco.type != "tool_use":
                continue
            conteudo, houve_erro = self._ferramentas.executar(bloco.name, bloco.input)
            resultados.append(
                {"type": "tool_result", "tool_use_id": bloco.id, "content": conteudo, "is_error": houve_erro}
            )
        return resultados

    def _instrucoes(self) -> str:
        agora = self._agenda.agora()
        return INSTRUCOES.format(agora=f"{DIAS[agora.weekday()]}, {agora:%Y-%m-%d %H:%M}")


def criar_conversa() -> Conversa:
    """Monta uma conversa com as dependências reais. Exige ANTHROPIC_API_KEY."""
    import anthropic

    agenda = Agenda(os.getenv("BANCO", "visitas.db"))
    return Conversa(anthropic.Anthropic(), Ferramentas(Catalogo(), agenda), agenda)
