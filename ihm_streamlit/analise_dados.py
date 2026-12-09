"""Monta o contexto de dados enviado ao assistente.

O contexto tem cinco blocos:
    1. Resumo da execução atual
    2. Eventos da esteira (paradas e religamentos)
    3. Alarmes (ativos agora e contagem por tipo)
    4. Últimos eventos de alarme
    5. Últimas amostras (tabela)

"""

import pandas as pd

from parametros import (
    EVENTOS_CONTEXTO, LIMITE_CRITICO, LINHAS_TABELA_CONTEXTO, ROTULO_EVENTO,
    ROTULO_NIVEL,
)

# Em operação normal a temperatura cai no máximo 0,5 °C por amostra.
# Uma queda maior que esta, entre duas amostras seguidas, indica reinício.
QUEDA_BRUSCA_TEMPERATURA = 5.0


def _hora(instante) -> str:
    return f"{instante:%Y-%m-%d %H:%M:%S}"


def amostras_para_dataframe(amostras: list) -> pd.DataFrame:
    df = pd.DataFrame(amostras)
    df["data_hora"] = pd.to_datetime(df["data_hora"])
    df["esteira_ligada"] = df["esteira_ligada"].astype(bool)
    return df


def execucao_atual(df: pd.DataFrame):
    """Recorta o trecho depois do último reinício da planta.

    Retorna (trecho, quantidade de reinícios no histórico recebido).
    """
    reinicios = (
        (df["producao_total"].diff() < 0)
        | (df["temperatura"].diff() < -QUEDA_BRUSCA_TEMPERATURA)
    )

    if reinicios.any():
        inicio = reinicios[reinicios].index[-1]
        return df.loc[inicio:].reset_index(drop=True), int(reinicios.sum())

    return df.reset_index(drop=True), 0


def resumo_execucao(df: pd.DataFrame, reinicios: int) -> str:
    inicio, fim = df["data_hora"].iloc[0], df["data_hora"].iloc[-1]
    ultima = df.iloc[-1]
    minutos = (fim - inicio).total_seconds() / 60

    linhas = ["RESUMO DA EXECUÇÃO ATUAL"]
    linhas.append(
        f"Período: {_hora(inicio)} até {_hora(fim)} "
        f"({minutos:.1f} min, {len(df)} amostras)")

    if reinicios:
        linhas.append(
            f"A planta foi reiniciada {reinicios} vez(es) no histórico lido; "
            "os contadores voltam a zero em cada reinício. Este resumo "
            f"considera só a execução atual, iniciada em {_hora(inicio)}.")

    linhas.append(
        f"Última leitura ({_hora(fim)}): esteira "
        f"{'ligada' if ultima['esteira_ligada'] else 'desligada'}, "
        f"velocidade {ultima['velocidade']:.2f} m/s, "
        f"temperatura {ultima['temperatura']:.1f} °C")

    total = int(ultima["producao_total"])
    aprovadas = int(ultima["pecas_aprovadas"])
    rejeitadas = int(ultima["pecas_rejeitadas"])
    taxa = f"{100 * rejeitadas / total:.1f}%" if total else "sem peças contadas"
    linhas.append(
        f"Produção: total {total}, aprovadas {aprovadas}, "
        f"rejeitadas {rejeitadas}, taxa de rejeição {taxa}")
    if total and minutos > 0:
        linhas.append(f"Ritmo médio de produção: {total / minutos:.1f} peças/min")

    temperaturas = df["temperatura"]
    momento_maximo = df.loc[temperaturas.idxmax(), "data_hora"]
    linhas.append(
        f"Temperatura: mínima {temperaturas.min():.1f} °C, "
        f"máxima {temperaturas.max():.1f} °C (em {_hora(momento_maximo)}), "
        f"média {temperaturas.mean():.1f} °C")

    ligada = df[df["esteira_ligada"]]
    if len(ligada):
        v = ligada["velocidade"]
        linhas.append(
            f"Velocidade com a esteira ligada: mínima {v.min():.2f} m/s, "
            f"máxima {v.max():.2f} m/s, média {v.mean():.2f} m/s")
    else:
        linhas.append("Velocidade: a esteira não esteve ligada no período")

    paradas = int((~df["esteira_ligada"]).sum())
    linhas.append(
        f"Esteira desligada em {paradas} de {len(df)} amostras "
        f"({100 * paradas / len(df):.0f}%)")

    return "\n".join(linhas)


def eventos_esteira(df: pd.DataFrame) -> str:
    """Paradas e religamentos, com a causa provável de cada parada.

    Parada por temperatura: a última amostra com a esteira ligada tinha
    temperatura acima do limite crítico (mesmo critério da API).
    """
    ligada = df["esteira_ligada"].tolist()
    eventos = []
    por_temperatura = por_operador = 0

    for i in range(1, len(df)):
        instante = _hora(df["data_hora"].iloc[i])

        if ligada[i - 1] and not ligada[i]:
            anterior = df["temperatura"].iloc[i - 1]
            if anterior > LIMITE_CRITICO:
                por_temperatura += 1
                causa = f"proteção de temperatura (última leitura ligada: {anterior:.1f} °C)"
            else:
                por_operador += 1
                causa = f"comando do operador (temperatura {anterior:.1f} °C)"
            eventos.append(f"{instante} | parou | {causa}")

        elif not ligada[i - 1] and ligada[i]:
            eventos.append(
                f"{instante} | religou | temperatura {df['temperatura'].iloc[i]:.1f} °C")

    linhas = ["EVENTOS DA ESTEIRA"]
    linhas.append(
        f"Paradas: {por_temperatura + por_operador} "
        f"(por proteção de temperatura: {por_temperatura}; "
        f"por comando do operador: {por_operador})")

    if eventos:
        linhas.append(f"Últimos eventos (até {EVENTOS_CONTEXTO}):")
        linhas.extend(eventos[-EVENTOS_CONTEXTO:])
    else:
        linhas.append("Nenhuma parada ou religamento no período.")

    return "\n".join(linhas)


def resumo_alarmes(alarmes: list, ativos: list, inicio: pd.Timestamp) -> str:
    """Alarmes ativos agora e contagem de eventos desde o início da execução."""
    linhas = ["ALARMES"]

    if ativos:
        linhas.append("Ativos agora:")
        for alarme in ativos:
            linhas.append(
                f"- {ROTULO_NIVEL.get(alarme['nivel'], alarme['nivel'])}: "
                f"{alarme['mensagem']}")
    else:
        linhas.append("Ativos agora: nenhum")

    desde = _hora(inicio)
    recentes = [a for a in alarmes if a["data_hora"] >= desde]

    if not recentes:
        linhas.append("Nenhum evento de alarme na execução atual.")
        return "\n".join(linhas)

    contagem = {}
    for a in recentes:
        chave = (a["mensagem"], ROTULO_NIVEL.get(a["nivel"], a["nivel"]))
        contagem.setdefault(chave, {"ativo": 0, "normalizado": 0})
        contagem[chave][a["evento"]] += 1

    linhas.append("Eventos na execução atual (ativações e normalizações):")
    for (mensagem, nivel), c in contagem.items():
        linhas.append(
            f"- {nivel} | {mensagem} | ativado {c['ativo']}x, "
            f"normalizado {c['normalizado']}x")

    linhas.append("")
    linhas.append(f"ÚLTIMOS EVENTOS DE ALARME (até {EVENTOS_CONTEXTO}, do mais antigo ao mais novo)")
    for a in list(reversed(recentes))[-EVENTOS_CONTEXTO:]:
        linhas.append(
            f"{a['data_hora']} | {ROTULO_EVENTO.get(a['evento'], a['evento'])} | "
            f"{ROTULO_NIVEL.get(a['nivel'], a['nivel'])} | {a['mensagem']}")

    return "\n".join(linhas)


def tabela_amostras(df: pd.DataFrame) -> str:
    ultimas = df.tail(LINHAS_TABELA_CONTEXTO)

    linhas = [
        f"ÚLTIMAS {len(ultimas)} AMOSTRAS",
        "data_hora | esteira | velocidade (m/s) | temperatura (°C) | "
        "total | aprovadas | rejeitadas",
    ]
    for _, a in ultimas.iterrows():
        linhas.append(
            f"{_hora(a['data_hora'])} | "
            f"{'ligada' if a['esteira_ligada'] else 'desligada'} | "
            f"{a['velocidade']:.2f} | {a['temperatura']:.1f} | "
            f"{int(a['producao_total'])} | {int(a['pecas_aprovadas'])} | "
            f"{int(a['pecas_rejeitadas'])}")

    return "\n".join(linhas)


def montar_contexto(amostras: list, alarmes: list, ativos: list) -> str:
    """Contexto completo a partir dos dados devolvidos pela API."""
    df, reinicios = execucao_atual(amostras_para_dataframe(amostras))

    blocos = [
        resumo_execucao(df, reinicios),
        eventos_esteira(df),
        resumo_alarmes(alarmes, ativos, df["data_hora"].iloc[0]),
        tabela_amostras(df),
    ]

    return "\n\n".join(blocos)