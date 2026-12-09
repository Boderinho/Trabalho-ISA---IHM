"""Assistente virtual: responde perguntas sobre os dados gravados no banco.

Fluxo de cada pergunta:
    1. busca as amostras e os alarmes no web service (HTTP, como o resto da IHM);
    2. monta o contexto de dados (analise_dados.py);
    3. envia o contexto, o histórico recente do chat e a pergunta ao modelo (llm.py).

Os dados vêm só dos endpoints de consulta, então perguntar ao assistente
não avança a planta.

"""

import api_client
import analise_dados
import llm
from parametros import (
    ALARMES_CONTEXTO, AMOSTRAS_CONTEXTO, MENSAGENS_HISTORICO,
)


class AssistenteIndisponivel(Exception):
    """O assistente não conseguiu responder. A mensagem é para o usuário."""


MENSAGEM_SEM_DADOS = (
    "Ainda não há amostras registradas no banco de dados. "
    "Deixe a IHM atualizando por alguns instantes e pergunte de novo."
)


def _historico_para_o_modelo(historico: list | None) -> list:
    """Últimas mensagens do chat, sem as mensagens de erro."""
    validas = [m for m in (historico or []) if not m.get("erro")]
    return validas[-MENSAGENS_HISTORICO:]


def responder(pergunta: str, historico: list | None = None):
    """Devolve (resposta, contexto enviado ao modelo).

    `historico` são as mensagens anteriores do chat (sem a pergunta atual).
    Levanta AssistenteIndisponivel se não for possível responder.
    """
    amostras, erro = api_client.listar_amostras(AMOSTRAS_CONTEXTO)
    if erro:
        raise AssistenteIndisponivel(
            f"Não consegui ler os dados no web service: {erro}.")

    if not amostras:
        return MENSAGEM_SEM_DADOS, ""

    # Sem os alarmes o assistente ainda responde sobre as variáveis
    alarmes, _ = api_client.listar_alarmes(ALARMES_CONTEXTO)
    ativos, _ = api_client.alarmes_ativos()

    contexto = analise_dados.montar_contexto(amostras, alarmes or [], ativos or [])

    try:
        resposta = llm.ask_llm(
            pergunta, contexto, historico=_historico_para_o_modelo(historico))
    except RuntimeError as erro_chave:
        # get_client() levanta RuntimeError quando falta a chave
        raise AssistenteIndisponivel(str(erro_chave)) from erro_chave
    except ImportError as erro_pacote:
        raise AssistenteIndisponivel(
            "O pacote `openai` não está instalado. "
            "Rode: pip install openai python-dotenv") from erro_pacote
    except Exception as erro_modelo:
        detalhe = str(erro_modelo).strip().splitlines()[0][:200] if str(erro_modelo) else ""
        raise AssistenteIndisponivel(
            "O serviço de IA retornou um erro "
            f"({erro_modelo.__class__.__name__}). Confira a chave, a conexão "
            f"com a internet e a cota. {detalhe}") from erro_modelo

    if not resposta:
        raise AssistenteIndisponivel("O serviço de IA devolveu uma resposta vazia.")

    return resposta, contexto