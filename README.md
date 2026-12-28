# Agente de IA para atendimento imobiliário

Assistente que conversa com o cliente, busca imóveis e agenda visitas. É uma versão pequena, feita para estudo e demonstração, com **imóveis fictícios**.

A ideia vem do [CorretorZap](https://corretorzap.com.br), produto que criei para imobiliárias. Este repositório não contém código nem dados dele.

## Como funciona

```mermaid
flowchart LR
    C[Cliente] --> A[Agente]
    A <--> M[Modelo de linguagem]
    A <--> F[Ferramentas]
    F --> I[(Imóveis)]
    F --> V[(Agenda SQLite)]
```

O modelo entende o pedido e escolhe a ferramenta: `buscar_imoveis`, `consultar_horarios` ou `agendar_visita`. O código executa, devolve o resultado, e o modelo escreve a resposta.

## Decisões de projeto

- **As regras ficam no código, não no prompt.** O modelo pode errar uma data; a agenda recusa horário passado, domingo ou fora do expediente.
- **O banco impede conflito de horário.** Uma restrição `UNIQUE` garante uma única visita por imóvel e horário, mesmo com pedidos simultâneos.
- **Erro de ferramenta volta para o modelo.** Em vez de derrubar a conversa, o agente pode explicar e oferecer outra opção.
- **Falha no meio da resposta desfaz o turno.** O histórico continua válido para a próxima mensagem.
- **Há limite de passos.** O agente não fica preso chamando ferramentas sem parar.

## Como rodar

Requer Python 3.11 ou mais novo e uma chave da [API da Anthropic](https://platform.claude.com).

```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env           # Windows: copy .env.example .env
```

Preencha a chave no `.env` e converse pelo terminal:

```bash
python -m agente
```

Ou suba a API e teste em `http://127.0.0.1:8000/docs`:

```bash
uvicorn agente.api:app
```

## Testes

```bash
pip install -r requirements-dev.txt
python -m pytest
```

Os testes não usam a internet nem precisam de chave: o modelo é substituído por respostas roteirizadas. Eles verificam o código, não a qualidade das respostas do modelo.

## Limites

- As conversas ficam em memória e somem quando a API reinicia.
- A API não tem autenticação. Não a exponha na internet.
- Não há integração com o WhatsApp nesta versão.
- Falta uma avaliação automática das respostas do modelo.
