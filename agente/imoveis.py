"""Catálogo de imóveis e busca por filtros."""

import json
import unicodedata
from pathlib import Path

ARQUIVO_PADRAO = Path(__file__).resolve().parent.parent / "dados" / "imoveis.json"


def _normalizar(texto: str) -> str:
    """Remove acentos e maiúsculas: 'Cônego' e 'conego' passam a ser iguais."""
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return sem_acento.lower().strip()


class Catalogo:
    def __init__(self, arquivo: Path = ARQUIVO_PADRAO):
        self._imoveis = json.loads(Path(arquivo).read_text(encoding="utf-8"))

    def obter(self, imovel_id: str) -> dict | None:
        return next((i for i in self._imoveis if i["id"] == imovel_id), None)

    def buscar(
        self,
        finalidade: str,
        bairro: str | None = None,
        quartos_min: int | None = None,
        preco_max: float | None = None,
        limite: int = 3,
    ) -> list[dict]:
        """Devolve os imóveis que atendem a todos os filtros, do mais barato ao mais caro."""
        encontrados = [
            i
            for i in self._imoveis
            if i["finalidade"] == finalidade
            and (not bairro or _normalizar(bairro) in _normalizar(i["bairro"]))
            and (quartos_min is None or i["quartos"] >= quartos_min)
            and (preco_max is None or i["preco"] <= preco_max)
        ]
        return sorted(encontrados, key=lambda i: i["preco"])[:limite]
