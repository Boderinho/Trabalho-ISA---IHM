"""Gráficos da IHM (Plotly).

Dois tipos de gráfico por variável, como pede o enunciado:

- grafico_atual():     valor atual, em barra horizontal (bullet) com a escala
                       da variável. É um indicador analógico, sem ponteiro.
- grafico_historico(): linha do tempo com as últimas amostras do banco.

Regra de cor (ISA-101): linhas e barras em cinza-ardósia quando o valor é
normal. Âmbar e vermelho aparecem só para temperatura acima de 80 e 100 °C.
"""

import plotly.graph_objects as go

from parametros import (
    COR_AVISO, COR_AVISO_CLARO, COR_CRITICO, COR_CRITICO_CLARO,
    COR_ESCALA, COR_FUNDO_GRAFICO, COR_GRADE, COR_LINHA, COR_TEXTO,
    LIMITE_ALERTA, LIMITE_CRITICO, TETO_CONTADOR,
)

FONTE = "Arial, Helvetica, sans-serif"
ALTURA_ATUAL = 100
ALTURA_HISTORICO = 210

# Escalas "redondas" para o contador de produção total
_TETOS = [100, 250, 500, 1_000, 2_500, 5_000, 10_000, 25_000, TETO_CONTADOR]


def _base(fig: go.Figure, altura: int) -> go.Figure:
    fig.update_layout(
        height=altura,
        margin=dict(l=10, r=15, t=10, b=10),
        paper_bgcolor=COR_FUNDO_GRAFICO,
        plot_bgcolor=COR_FUNDO_GRAFICO,
        font=dict(family=FONTE, color=COR_TEXTO, size=12),
    )
    return fig


def _teto_contador(valor: int) -> int:
    for teto in _TETOS:
        if valor <= teto:
            return teto
    return TETO_CONTADOR


def _cor_barra_temperatura(valor: float) -> str:
    if valor > LIMITE_CRITICO:
        return COR_CRITICO
    if valor > LIMITE_ALERTA:
        return COR_AVISO
    return COR_LINHA


def _faixa_atual(variavel: dict, leitura: dict):
    """Escala (mínimo, máximo) e faixas coloridas do gráfico de valor atual."""
    chave = variavel["chave"]
    valor_total = leitura["producao_total"]

    if chave == "temperatura":
        minimo, maximo = variavel["minimo"], variavel["maximo"]
        faixas = [
            {"range": [minimo, LIMITE_ALERTA], "color": COR_ESCALA},
            {"range": [LIMITE_ALERTA, LIMITE_CRITICO], "color": COR_AVISO_CLARO},
            {"range": [LIMITE_CRITICO, maximo], "color": COR_CRITICO_CLARO},
        ]
        return minimo, maximo, faixas

    if chave == "producao_total":
        maximo = _teto_contador(valor_total)
    elif chave in ("pecas_aprovadas", "pecas_rejeitadas"):
        # Mostra a fatia do total: a barra cheia significa 100% das peças
        maximo = max(valor_total, 1)
    else:
        maximo = variavel.get("maximo", 1)

    minimo = variavel.get("minimo", 0)
    return minimo, maximo, [{"range": [minimo, maximo], "color": COR_ESCALA}]


def grafico_atual(variavel: dict, leitura: dict) -> go.Figure:
    """Valor atual da variável em barra horizontal com escala."""
    chave = variavel["chave"]
    valor = leitura[chave]

    if variavel["tipo"] == "bool":
        ligada = bool(valor)
        fig = go.Figure(go.Indicator(
            mode="gauge",
            value=1 if ligada else 0,
            domain={"x": [0.38, 1], "y": [0.2, 1]},
            gauge={
                "shape": "bullet",
                "axis": {"range": [0, 1], "tickvals": [0, 1],
                         "ticktext": ["Desligada", "Ligada"]},
                "bar": {"color": COR_LINHA, "thickness": 0.6},
                "bgcolor": COR_ESCALA,
                "borderwidth": 0,
            },
        ))
        fig.add_annotation(
            x=0.0, y=0.6, xref="paper", yref="paper", xanchor="left",
            text="Ligada" if ligada else "Desligada",
            showarrow=False, font=dict(size=26, family=FONTE, color=COR_TEXTO),
        )
        return _base(fig, ALTURA_ATUAL)

    minimo, maximo, faixas = _faixa_atual(variavel, leitura)
    unidade = f" {variavel['unidade']}" if variavel["unidade"] else ""
    casas = variavel.get("casas", 0)

    cor_barra = COR_LINHA
    if chave == "temperatura":
        cor_barra = _cor_barra_temperatura(valor)

    fig = go.Figure(go.Indicator(
        mode="number+gauge",
        value=valor,
        number={"suffix": unidade, "valueformat": f",.{casas}f",
                "font": {"size": 26, "family": FONTE, "color": COR_TEXTO}},
        domain={"x": [0.38, 1], "y": [0.2, 1]},
        gauge={
            "shape": "bullet",
            "axis": {"range": [minimo, maximo]},
            "bar": {"color": cor_barra, "thickness": 0.6},
            "steps": faixas,
            "bgcolor": COR_ESCALA,
            "borderwidth": 0,
        },
    ))
    return _base(fig, ALTURA_ATUAL)


def grafico_historico(df, variavel: dict) -> go.Figure:
    """Linha do tempo da variável com as últimas amostras."""
    chave = variavel["chave"]
    eh_bool = variavel["tipo"] == "bool"

    y = df[chave].astype(int) if eh_bool else df[chave]

    fig = go.Figure(go.Scatter(
        x=df["data_hora"],
        y=y,
        mode="lines",
        line=dict(color=COR_LINHA, width=2, shape="hv" if eh_bool else "linear"),
        name=variavel["rotulo"],
        hovertemplate="%{x|%H:%M:%S}<br>%{y}<extra></extra>",
    ))

    eixo_y = dict(gridcolor=COR_GRADE, zeroline=False, automargin=True)

    if eh_bool:
        eixo_y.update(range=[-0.15, 1.15], tickvals=[0, 1],
                      ticktext=["Desligada", "Ligada"])
    elif chave == "velocidade":
        eixo_y.update(range=[0, 2.1])
    elif chave == "temperatura":
        eixo_y.update(range=[20, 115])
        fig.add_hline(y=LIMITE_ALERTA, line_dash="dash", line_color=COR_AVISO,
                      line_width=1.5, annotation_text="80 °C",
                      annotation_position="top left",
                      annotation_font=dict(size=11, color=COR_TEXTO))
        fig.add_hline(y=LIMITE_CRITICO, line_dash="dash", line_color=COR_CRITICO,
                      line_width=1.5, annotation_text="100 °C",
                      annotation_position="top left",
                      annotation_font=dict(size=11, color=COR_TEXTO))
    else:
        eixo_y.update(rangemode="tozero")

    fig.update_xaxes(tickformat="%H:%M:%S", gridcolor=COR_GRADE, nticks=5)
    fig.update_yaxes(**eixo_y)
    fig.update_layout(hovermode="x unified", showlegend=False)

    return _base(fig, ALTURA_HISTORICO)