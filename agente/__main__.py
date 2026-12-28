"""Conversa pelo terminal: python -m agente"""

import os
import sys

from dotenv import load_dotenv

from .conversa import ErroAgente, criar_conversa


def main() -> int:
    load_dotenv()
    if not os.getenv("ANTHROPIC_API_KEY"):
        print("Defina ANTHROPIC_API_KEY no arquivo .env (veja .env.example).", file=sys.stderr)
        return 1

    import anthropic

    conversa = criar_conversa()
    print("Escreva sua mensagem. Para encerrar, digite 'sair'.\n")
    while True:
        try:
            texto = input("Você: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if texto.lower() == "sair":
            return 0
        if not texto:
            continue
        try:
            print(f"\nAssistente: {conversa.responder(texto)}\n")
        except (ErroAgente, anthropic.APIError) as erro:
            print(f"\n[não consegui responder: {erro}]\n", file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
