"""Gráficos da IHM (Plotly).

Dois tipos de gráfico por variável, como pede o enunciado:

- grafico_atual():     valor atual em uma barra horizontal com a escala da
                       variável (o número em si aparece acima, em st.metric).
- grafico_historico(): linha do tempo com as últimas amostras do banco.

Regra de cor (ISA-101): barras e linhas em cinza-ardósia quando o valor é
normal. Âmbar e vermelho aparecem só para temperatura acima de 80 e 100 °C.

Todas as funções recebem a paleta do tema ativo (parametros.paleta). Os
fundos são transparentes, então os gráficos herdam a cor do cartão.

Cuidados de layout (corrigidos após os primeiros testes em tela):
- Nenhum texto é desenhado dentro do gráfico além dos rótulos dos eixos
  e do texto do estado. Os números ficam fora, em st.metric, que se ajusta
  à largura da coluna.
- Os eixos usam automargin para os rótulos não serem cortados.
- Os rótulos das linhas de 80 e 100 °C ficam à direita, longe dos rótulos
  do eixo vertical.
"""

import plotly.graph_objects as go

from parametros import LIMITE_ALERTA, LIMITE_CRITICO, TETO_CONTADOR

FONTE = "Arial, Helvetica, sans-serif"
ALTURA_BARRA = 72
ALTURA_BARRA_ESTADO = 44
ALTURA_HISTORICO = 210

# Escalas "redondas" para o contador de produção total
_TETOS = [100, 250, 500, 1_000, 2_500, 5_000, 10_000, 25_000, TETO_CONTADOR]


def _base(fig: go.Figure, altura: int, p: dict, margem: dict) -> go.Figure:
    fig.update_layout(
        height=altura,
        margin=margem,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=FONTE, color=p["texto"], size=12),
        separators=",.",          # decimal com vírgula, milhar com ponto
    )
    return fig


def _teto_contador(valor: int) -> int:
    for teto in _TETOS:
        if valor <= teto:
            return teto
    return TETO_CONTADOR


def _cor_barra(chave: str, valor: float, p: dict) -> str:
    if chave == "temperatura":
        if valor > LIMITE_CRITICO:
            return p["critico"]
        if valor > LIMITE_ALERTA:
            return p["aviso"]
    return p["linha"]


def _escala(variavel: dict, leitura: dict, p: dict):
    """Escala (mínimo, máximo) e faixas de fundo da barra de valor atual."""
    chave = variavel["chave"]
    total = leitura["producao_total"]

    if chave == "temperatura":
        minimo, maximo = variavel["minimo"], variavel["maximo"]
        faixas = [
            (minimo, LIMITE_ALERTA, p["escala"]),
            (LIMITE_ALERTA, LIMITE_CRITICO, p["aviso_claro"]),
            (LIMITE_CRITICO, maximo, p["critico_claro"]),
        ]
        return minimo, maximo, faixas

    if chave == "producao_total":
        maximo = _teto_contador(total)
    elif chave in ("pecas_aprovadas", "pecas_rejeitadas"):
        # Fatia do total: a barra cheia significa 100% das peças
        maximo = max(total, 1)
    else:
        maximo = variavel.get("maximo", 1)

    minimo = variavel.get("minimo", 0)
    return minimo, maximo, [(minimo, maximo, p["escala"])]


def _formato_tick(variavel: dict) -> str:
    if variavel["tipo"] == "int":
        return ",d"
    return ".1f" if variavel.get("casas", 0) >= 2 else ".0f"


def grafico_atual(variavel: dict, leitura: dict, p: dict) -> go.Figure:
    """Valor atual da variável em barra horizontal com escala."""
    chave = variavel["chave"]
    valor = leitura[chave]
    fig = go.Figure()

    # Estado (BOOL): bloco cheio quando ligada, vazio quando desligada
    if variavel["tipo"] == "bool":
        ligada = bool(valor)
        fig.add_shape(type="rect", x0=0, x1=1, y0=0, y1=1, line_width=0,
                      fillcolor=p["linha"] if ligada else p["escala"])
        fig.add_annotation(
            x=0.5, y=0.5, showarrow=False,
            text="Ligada" if ligada else "Desligada",
            font=dict(size=14, family=FONTE,
                      color=p["sobre_barra"] if ligada else p["texto"]))
        fig.update_xaxes(range=[0, 1], visible=False, fixedrange=True)
        fig.update_yaxes(range=[0, 1], visible=False, fixedrange=True)
        return _base(fig, ALTURA_BARRA_ESTADO, p, dict(l=10, r=15, t=5, b=5))

    # Valores numéricos: faixas de fundo e barra do valor
    minimo, maximo, faixas = _escala(variavel, leitura, p)

    for inicio, fim, cor in faixas:
        fig.add_shape(type="rect", x0=inicio, x1=fim, y0=0, y1=1,
                      fillcolor=cor, line_width=0, layer="below")

    valor_na_escala = min(max(valor, minimo), maximo)
    fig.add_shape(type="rect", x0=minimo, x1=valor_na_escala, y0=0.2, y1=0.8,
                  fillcolor=_cor_barra(chave, valor, p), line_width=0)

    # Ponto invisível: garante que os eixos sejam desenhados com a escala certa
    fig.add_trace(go.Scatter(x=[minimo, maximo], y=[0, 0], mode="markers",
                             marker=dict(opacity=0), hoverinfo="skip"))

    fig.update_xaxes(
        range=[minimo, maximo], showgrid=False, zeroline=False, fixedrange=True,
        ticks="outside", ticklen=3, tickcolor=p["grade"], nticks=5,
        tickformat=_formato_tick(variavel), automargin=True,
        tickfont=dict(size=11, color=p["texto"]))
    fig.update_yaxes(range=[0, 1], visible=False, fixedrange=True)
    fig.update_layout(showlegend=False)

    return _base(fig, ALTURA_BARRA, p, dict(l=10, r=22, t=5, b=25))


def grafico_historico(df, variavel: dict, p: dict) -> go.Figure:
    """Linha do tempo da variável com as últimas amostras."""
    chave = variavel["chave"]
    unidade = f" {variavel['unidade']}" if variavel["unidade"] else ""
    eh_bool = variavel["tipo"] == "bool"

    if eh_bool:
        y = df[chave].astype(int)
        textos = ["Ligada" if v else "Desligada" for v in y]
        hover = "%{text}<extra></extra>"
    else:
        y = df[chave]
        textos = None
        formato = ",d" if variavel["tipo"] == "int" else f".{variavel.get('casas', 1)}f"
        hover = f"%{{y:{formato}}}{unidade}<extra></extra>"

    fig = go.Figure(go.Scatter(
        x=df["data_hora"], y=y, text=textos, mode="lines",
        line=dict(color=p["linha"], width=2, shape="hv" if eh_bool else "linear"),
        hovertemplate=hover,
    ))

    eixo_y = dict(gridcolor=p["grade"], zeroline=False, automargin=True,
                  tickfont=dict(size=11, color=p["texto"]))

    if eh_bool:
        eixo_y.update(range=[-0.15, 1.15], tickvals=[0, 1],
                      ticktext=["Desligada", "Ligada"])
    elif chave == "velocidade":
        eixo_y.update(range=[0, 2.1])
    elif chave == "temperatura":
        eixo_y.update(range=[20, 115])
        for limite, cor, texto in ((LIMITE_ALERTA, p["aviso"], "80 °C"),
                                   (LIMITE_CRITICO, p["critico"], "100 °C")):
            fig.add_hline(
                y=limite, line_dash="dash", line_color=cor, line_width=1.5,
                annotation_text=texto, annotation_position="top right",
                annotation_font=dict(size=11, color=p["texto"]))
    else:
        eixo_y.update(rangemode="tozero")

    fig.update_xaxes(
        tickformat="%H:%M:%S", hoverformat="%H:%M:%S", nticks=4,
        gridcolor=p["grade"], automargin=True,
        tickfont=dict(size=11, color=p["texto"]))
    fig.update_yaxes(**eixo_y)
    fig.update_layout(hovermode="x unified", showlegend=False)

    return _base(fig, ALTURA_HISTORICO, p, dict(l=10, r=15, t=10, b=30))