"""Acesso ao web service (FastAPI) por HTTP.

É o único módulo da IHM que fala com a rede. A IHM não importa nada do
simulador, do Modbus nem do banco: tudo passa pela API, como no ScadaBR.

Padrão das funções (igual ao dos exemplos de requests da disciplina):
cada uma devolve a dupla (dados, erro). Em caso de sucesso, erro é None.
Em caso de falha, dados é None e erro traz uma mensagem legível. O erro
pode vir da rede (API fora do ar) ou da própria API, que devolve
{'Erro': '...'} quando não consegue falar com o servidor Modbus.
"""

import os

import pandas as pd
import requests

URL_API = os.getenv("API_URL", "http://localhost:8000")
TIMEOUT = 5  # s

_sessao = requests.Session()


def _requisitar(metodo: str, caminho: str, **kwargs):
    try:
        resposta = _sessao.request(
            metodo, f"{URL_API}{caminho}", timeout=TIMEOUT, **kwargs)
        resposta.raise_for_status()
        dados = resposta.json()
    except requests.exceptions.ConnectionError:
        return None, f"web service indisponível em {URL_API}"
    except requests.exceptions.Timeout:
        return None, "o web service não respondeu a tempo"
    except (requests.exceptions.RequestException, ValueError) as erro:
        return None, f"resposta inválida do web service ({erro.__class__.__name__})"

    if isinstance(dados, dict) and "Erro" in dados:
        return None, dados["Erro"]

    return dados, None


def ler_variaveis():
    """Avança a planta em um passo e devolve as seis variáveis.

    É a única chamada que avança a simulação. Use no máximo uma vez por
    atualização da tela.
    """
    return _requisitar("GET", "/ler_variaveis")


def listar_amostras(limite: int):
    """Últimas amostras gravadas, em ordem cronológica (não avança a planta)."""
    return _requisitar("GET", "/listar_amostras", params={"limite": limite})


def listar_alarmes(limite: int = 30):
    """Histórico de alarmes, do mais novo para o mais antigo."""
    return _requisitar("GET", "/listar_alarmes", params={"limite": limite})


def alarmes_ativos():
    """Alarmes ativos agora, com nível e mensagem."""
    return _requisitar("GET", "/alarmes_ativos")


def comandar_esteira(ligada: bool):
    """Liga ou desliga a esteira."""
    return _requisitar("POST", "/comandar_esteira", json={"ligada": ligada})


def amostras_para_dataframe(amostras: list) -> pd.DataFrame:
    """Converte a lista de amostras em DataFrame com data_hora como datetime."""
    df = pd.DataFrame(amostras)
    if not df.empty:
        df["data_hora"] = pd.to_datetime(df["data_hora"])
    return df