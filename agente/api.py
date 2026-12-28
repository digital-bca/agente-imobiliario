"""API HTTP de demonstração: uvicorn agente.api:app

As conversas ficam em memória e não há autenticação. Serve para rodar localmente.
"""

import logging
from threading import Lock

import anthropic
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .conversa import Conversa, ErroAgente, criar_conversa

load_dotenv()
log = logging.getLogger(__name__)
app = FastAPI(title="Agente imobiliário (demonstração)")

_conversas: dict[str, tuple[Conversa, Lock]] = {}
_trava = Lock()


class Mensagem(BaseModel):
    conversa_id: str = Field(min_length=1, max_length=64)
    texto: str = Field(min_length=1, max_length=2000)


class Resposta(BaseModel):
    resposta: str


@app.post("/mensagens")
def receber(mensagem: Mensagem) -> Resposta:
    with _trava:
        if mensagem.conversa_id not in _conversas:
            _conversas[mensagem.conversa_id] = (criar_conversa(), Lock())
        conversa, trava = _conversas[mensagem.conversa_id]
    # Mensagens da mesma conversa são tratadas em ordem, uma por vez.
    with trava:
        try:
            return Resposta(resposta=conversa.responder(mensagem.texto))
        except (ErroAgente, anthropic.APIError) as erro:
            log.exception("Falha ao responder")
            raise HTTPException(502, "Não foi possível responder agora.") from erro
