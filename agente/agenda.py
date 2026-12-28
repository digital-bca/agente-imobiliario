"""Agenda de visitas em SQLite."""

import sqlite3
from collections.abc import Callable
from contextlib import closing
from datetime import date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

FUSO = ZoneInfo("America/Sao_Paulo")
HORARIOS = [time(h) for h in (9, 10, 11, 14, 15, 16, 17)]


class ErroAgenda(ValueError):
    """Pedido de visita inválido. A mensagem volta para o modelo, que explica ao cliente."""


def agora_local() -> datetime:
    return datetime.now(FUSO).replace(tzinfo=None)


class Agenda:
    def __init__(self, banco: str | Path = "visitas.db", agora: Callable[[], datetime] = agora_local):
        self._banco = str(banco)
        self.agora = agora
        with closing(self._conectar()) as con, con:
            # O UNIQUE é a garantia real contra conflito: mesmo com dois pedidos
            # simultâneos, o banco aceita só um.
            con.execute(
                """CREATE TABLE IF NOT EXISTS visitas (
                    id INTEGER PRIMARY KEY,
                    imovel_id TEXT NOT NULL,
                    inicio TEXT NOT NULL,
                    cliente TEXT NOT NULL,
                    UNIQUE (imovel_id, inicio)
                )"""
            )

    def _conectar(self) -> sqlite3.Connection:
        return sqlite3.connect(self._banco, timeout=10)

    def horarios_livres(self, imovel_id: str, dia: date) -> list[str]:
        if dia.weekday() == 6:
            return []
        with closing(self._conectar()) as con:
            linhas = con.execute(
                "SELECT inicio FROM visitas WHERE imovel_id = ? AND inicio LIKE ?",
                (imovel_id, f"{dia.isoformat()}%"),
            ).fetchall()
        ocupados = {linha[0] for linha in linhas}
        candidatos = [datetime.combine(dia, h) for h in HORARIOS]
        return [
            c.strftime("%H:%M")
            for c in candidatos
            if c > self.agora() and c.isoformat(timespec="minutes") not in ocupados
        ]

    def agendar(self, imovel_id: str, inicio: datetime, cliente: str) -> int:
        if not cliente.strip():
            raise ErroAgenda("Informe o nome do cliente.")
        if inicio <= self.agora():
            raise ErroAgenda("Esse horário já passou.")
        if inicio.date() > self.agora().date() + timedelta(days=60):
            raise ErroAgenda("Só agendamos visitas para os próximos 60 dias.")
        if inicio.weekday() == 6 or inicio.time() not in HORARIOS:
            raise ErroAgenda("Fora do horário de visitas. Consulte os horários livres.")
        try:
            with closing(self._conectar()) as con, con:
                cursor = con.execute(
                    "INSERT INTO visitas (imovel_id, inicio, cliente) VALUES (?, ?, ?)",
                    (imovel_id, inicio.isoformat(timespec="minutes"), cliente.strip()),
                )
                return cursor.lastrowid
        except sqlite3.IntegrityError as erro:
            raise ErroAgenda("Esse horário acabou de ser ocupado. Ofereça outro.") from erro
