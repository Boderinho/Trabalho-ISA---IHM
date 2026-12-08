
import os

from parametros import (
    LIMITE_ALERTA, LIMITE_CRITICO, LIMITE_RELIGAR, MIN_PECAS, REJEICAO_MAX,
)

DEFAULT_MODEL = "gemini-3.5-flash-lite"
BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"

SYSTEM_PROMPT = f"""
Você é o assistente de uma linha de produção automatizada.

A linha tem uma esteira transportadora acionada por um motor. As peças
são produzidas, inspecionadas (aprovadas ou rejeitadas) e contadas na saída.

Você receberá um contexto com dados calculados pelo sistema de monitoramento:
resumo da execução atual, últimas amostras, eventos da esteira e alarmes.

VARIÁVEIS DO PROCESSO
- Estado da esteira: ligada ou desligada.
- Velocidade da esteira, em m/s (de 0 a 2).
- Temperatura do motor, em °C.
- Produção total, peças aprovadas e peças rejeitadas (produção total é a
  soma de aprovadas e rejeitadas).

REGRAS DE AUTOMAÇÃO DO SISTEMA
- Temperatura acima de {LIMITE_ALERTA:.0f} °C: alarme de aviso.
- Temperatura acima de {LIMITE_CRITICO:.0f} °C: a esteira é desligada pela
  proteção e o alarme crítico fica ativo até a esteira religar.
- A esteira religa sozinha quando a temperatura cai abaixo de
  {LIMITE_RELIGAR:.0f} °C, se foi a proteção que a desligou.
- Esteira desligada: alarme informativo de esteira parada.
- Taxa de rejeição acima de {REJEICAO_MAX:.0f}%, com pelo menos {MIN_PECAS}
  peças produzidas: alarme de aviso.

REGRAS PARA RESPONDER
1. Responda somente com base nos dados fornecidos.
2. Não invente medições, horários ou eventos.
3. Se os dados não forem suficientes para responder, diga claramente que
   não há dados suficientes.
4. Sempre que possível, apresente valores numéricos e as unidades.
5. Quando relevante, informe o horário associado à medição.
6. Use os totais e estatísticas do resumo em vez de recalcular a partir
   das linhas da tabela. Cálculos simples sobre esses valores são permitidos.
7. Responda em português, de forma objetiva. Explique o raciocínio quando
   isso ajudar a entender os dados.
8. Não execute comandos nem diga que executou. Você só consulta dados.
9. Não confunda ausência de informação com valor zero.
10. Se o contexto indicar que a planta foi reiniciada, mencione isso
    quando for relevante para a resposta.
""".strip()


def get_client():
    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        raise RuntimeError(
            "A variável GEMINI_API_KEY não foi configurada. "
            "Crie o arquivo .env com a chave (veja o arquivo .env.example)."
        )

    from openai import OpenAI   # importado aqui para não ser obrigatório

    return OpenAI(api_key=api_key, base_url=BASE_URL, timeout=30, max_retries=1)


def montar_mensagens(query: str, context: str, historico: list | None = None) -> list:
    """Monta a lista de mensagens enviada ao modelo.

    O contexto (dados do sistema) vai só na pergunta atual. As mensagens
    anteriores do chat entram como texto simples, na ordem em que ocorreram.
    """
    mensagens = [{"role": "system", "content": SYSTEM_PROMPT}]

    for mensagem in historico or []:
        if mensagem.get("role") in ("user", "assistant"):
            mensagens.append({"role": mensagem["role"], "content": mensagem["content"]})

    user_prompt = f"""
DADOS DO SISTEMA
{context}

PERGUNTA DO USUÁRIO:
{query}
""".strip()

    mensagens.append({"role": "user", "content": user_prompt})
    return mensagens


def ask_llm(
    query: str,
    context: str,
    model: str | None = None,
    historico: list | None = None,
):
    client = get_client()

    chat_response = client.chat.completions.create(
        model=model or os.getenv("LLM_MODEL", DEFAULT_MODEL),
        max_completion_tokens=1024,
        messages=montar_mensagens(query, context, historico),
    )

    return chat_response.choices[0].message.content


if __name__ == "__main__":

    from dotenv import load_dotenv

    load_dotenv()

    resposta = ask_llm(
        query="Quanto é 1 + 1?",
        context="1 + 0 = 1; 1 + 1 = 2; 1 + 2 = 3; 1 + 3 = 4",
    )

    print(f"Resposta: {resposta}")