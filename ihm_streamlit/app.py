"""IHM 1: supervisão da linha de esteira em Streamlit (ISA-101).

Execução (a partir da raiz do projeto, com a API e o servidor Modbus no ar):
    streamlit run ihm_streamlit/app.py

Estrutura da tela (de cima para baixo):
    1. Alarmes ativos         prioridade: crítico, aviso, informativo
    2. Variáveis do processo  seis cartões (valor atual + histórico)
    3. Comando da esteira     ligar e desligar
    4. Histórico de alarmes   tabela
    5. Dados das amostras     tabela (expansível)
    6. Assistente virtual     chat (somente interface)

Atualização: as seções 1 a 5 ficam em um fragmento que se reexecuta sozinho
a cada N segundos (st.fragment com run_every). O chat fica fora do
fragmento e não é interrompido pelas atualizações.

Cada execução do fragmento chama /ler_variaveis uma vez, e isso avança a
planta em um passo.
"""

import pandas as pd
import streamlit as st
from streamlit.errors import StreamlitAPIException

import api_client
import assistente
import graficos
from parametros import (
    INTERVALO_PADRAO, JANELA_PADRAO, LIMITE_CRITICO, ORDEM_NIVEL,
    ROTULO_EVENTO, ROTULO_NIVEL, VARIAVEIS,
)

CONFIG_GRAFICO = {"displayModeBar": False}

st.set_page_config(
    page_title="IHM - Linha de esteira",
    page_icon="🏭",
    layout="wide",
)

# --- Estado da sessão ------------------------------------------------------
# O Streamlit reexecuta o script inteiro a cada interação; o que precisa
# sobreviver entre as execuções fica em st.session_state.
ESTADO_INICIAL = {
    "ultima_leitura": None,      # último dicionário recebido de /ler_variaveis
    "erro_comunicacao": None,    # mensagem do último erro de comunicação
    "chat_historico": [],        # mensagens do assistente virtual
}
for chave, valor in ESTADO_INICIAL.items():
    if chave not in st.session_state:
        st.session_state[chave] = valor


# --- Barra lateral: controles da própria IHM -------------------------------
st.sidebar.title("Linha de esteira")
st.sidebar.markdown(
    "Protótipo de IHM (ISA-101) para supervisão de uma esteira "
    "transportadora com inspeção de peças."
)
st.sidebar.divider()

atualizacao_automatica = st.sidebar.toggle(
    "Atualização automática", value=True)

intervalo = st.sidebar.slider(
    "Intervalo de atualização (s)",
    min_value=1, max_value=10, value=INTERVALO_PADRAO)

janela = st.sidebar.slider(
    "Pontos no histórico",
    min_value=20, max_value=500, value=JANELA_PADRAO, step=10)

# O clique reexecuta o app, e o fragmento lê a planta uma vez.
st.sidebar.button("Atualizar agora", width="stretch")

st.sidebar.divider()
st.sidebar.caption(f"Web service: {api_client.URL_API}")


# --- Acesso aos dados ------------------------------------------------------
def atualizar_leitura():
    """Lê a planta uma vez e guarda o resultado na sessão."""
    leitura, erro = api_client.ler_variaveis()
    if erro:
        st.session_state.erro_comunicacao = erro
    else:
        st.session_state.erro_comunicacao = None
        st.session_state.ultima_leitura = leitura


# --- Seções da tela --------------------------------------------------------
def secao_estado_comunicacao():
    erro = st.session_state.erro_comunicacao
    leitura = st.session_state.ultima_leitura

    if erro:
        complemento = (" Os valores abaixo são da última leitura recebida."
                       if leitura is not None else "")
        st.error(f"Sem comunicação: {erro}.{complemento}", icon="🚫")
    if leitura is not None:
        situacao = "desatualizada" if erro else "atual"
        st.caption(f"Última leitura ({situacao}): {leitura['data_hora']}")


def secao_alarmes_ativos():
    st.subheader("Alarmes ativos")

    alarmes, erro = api_client.alarmes_ativos()

    if erro:
        st.caption("Não foi possível consultar os alarmes ativos.")
        return

    if not alarmes:
        with st.container(border=True):
            st.caption("Nenhum alarme ativo.")
        return

    # Crítico primeiro, depois aviso, depois informativo
    alarmes = sorted(alarmes, key=lambda a: ORDEM_NIVEL.get(a["nivel"], 99))

    for alarme in alarmes:
        texto = f"**{ROTULO_NIVEL.get(alarme['nivel'], alarme['nivel'])}:** {alarme['mensagem']}"
        if alarme["nivel"] == "critico":
            st.error(texto, icon="🚨")
        elif alarme["nivel"] == "aviso":
            st.warning(texto, icon="⚠️")
        else:
            with st.container(border=True):
                st.markdown(texto)


def secao_variaveis(df: pd.DataFrame):
    st.subheader("Variáveis do processo")

    leitura = st.session_state.ultima_leitura
    if leitura is None:
        st.info("Aguardando a primeira leitura do web service.")
        return

    # Duas linhas de três cartões: estado e movimento, depois produção
    colunas = [*st.columns(3), *st.columns(3)]

    for variavel, coluna in zip(VARIAVEIS, colunas):
        chave = variavel["chave"]
        titulo = variavel["rotulo"]

        with coluna, st.container(border=True):
            st.markdown(f"**{titulo}**")

            st.plotly_chart(
                graficos.grafico_atual(variavel, leitura),
                theme=None, config=CONFIG_GRAFICO, key=f"atual_{chave}")

            if df.empty:
                st.caption("Sem histórico disponível.")
            else:
                st.plotly_chart(
                    graficos.grafico_historico(df, variavel),
                    theme=None, config=CONFIG_GRAFICO, key=f"historico_{chave}")

            if chave == "pecas_rejeitadas" and leitura["producao_total"] > 0:
                taxa = 100 * leitura["pecas_rejeitadas"] / leitura["producao_total"]
                st.caption(f"Taxa de rejeição: {taxa:.1f}% do total")


def reexecutar_para_mostrar_novo_estado():
    """Reexecuta a tela para exibir o estado da esteira logo após o comando.

    Quando o clique reexecuta só o fragmento (caso normal no navegador),
    basta reexecutar o fragmento. Fora desse contexto, o Streamlit recusa
    scope="fragment", então reexecuta o app inteiro.
    """
    try:
        st.rerun(scope="fragment")
    except StreamlitAPIException:
        st.rerun()


def secao_comando_esteira():
    st.subheader("Comando da esteira")

    leitura = st.session_state.ultima_leitura
    if leitura is None:
        st.caption("Disponível após a primeira leitura.")
        return

    ligada = leitura["esteira_ligada"]

    with st.container(border=True):
        coluna_estado, coluna_botao = st.columns([2, 3])

        coluna_estado.markdown(
            f"Estado atual: **{'ligada' if ligada else 'desligada'}**")

        rotulo = "Desligar esteira" if ligada else "Ligar esteira"

        if coluna_botao.button(rotulo, key="botao_esteira"):
            _, erro = api_client.comandar_esteira(not ligada)

            if erro:
                st.error(f"Falha ao enviar o comando: {erro}")
            else:
                st.toast(f"Comando enviado: esteira {'desligada' if ligada else 'ligada'}.")
                reexecutar_para_mostrar_novo_estado()

        if not ligada and leitura["temperatura"] > LIMITE_CRITICO:
            st.caption(
                f"Com a temperatura acima de {LIMITE_CRITICO:.0f} °C, a regra de "
                "proteção desliga a esteira de novo."
            )


def secao_historico_alarmes():
    st.subheader("Histórico de alarmes")

    lista, erro = api_client.listar_alarmes(30)

    if erro:
        st.caption("Não foi possível consultar o histórico de alarmes.")
        return
    if not lista:
        st.caption("Nenhum alarme registrado até o momento.")
        return

    df = pd.DataFrame(lista)
    df["evento"] = df["evento"].map(ROTULO_EVENTO).fillna(df["evento"])
    df["nivel"] = df["nivel"].map(ROTULO_NIVEL).fillna(df["nivel"])
    df = df.rename(columns={
        "data_hora": "Data e hora", "evento": "Evento",
        "nivel": "Nível", "mensagem": "Mensagem",
    })

    st.dataframe(
        df[["Data e hora", "Evento", "Nível", "Mensagem"]],
        hide_index=True, height=250)


def secao_dados_amostras(df: pd.DataFrame):
    with st.expander("Dados das amostras"):
        if df.empty:
            st.caption("Nenhuma amostra registrada.")
            return

        tabela = df.rename(columns={
            "data_hora": "Data e hora",
            "esteira_ligada": "Esteira ligada",
            "velocidade": "Velocidade (m/s)",
            "temperatura": "Temperatura (°C)",
            "producao_total": "Produção total",
            "pecas_aprovadas": "Aprovadas",
            "pecas_rejeitadas": "Rejeitadas",
        })
        st.dataframe(tabela.iloc[::-1], hide_index=True)


# --- Fragmento com atualização automática ---------------------------------
# run_every=None desliga a atualização periódica. O fragmento ainda roda uma
# vez a cada reexecução completa do app (por exemplo, ao mudar um controle).
@st.fragment(run_every=intervalo if atualizacao_automatica else None)
def painel_supervisorio():
    atualizar_leitura()

    amostras, erro_historico = api_client.listar_amostras(janela)
    df = (api_client.amostras_para_dataframe(amostras)
          if not erro_historico else pd.DataFrame())

    secao_estado_comunicacao()
    secao_alarmes_ativos()
    secao_variaveis(df)
    secao_comando_esteira()
    secao_historico_alarmes()
    secao_dados_amostras(df)


st.title("Supervisão da linha de esteira")

painel_supervisorio()


# --- Assistente virtual (somente interface) --------------------------------
st.header("Assistente virtual")
st.caption(
    "Interface em desenvolvimento: as perguntas ainda não são enviadas "
    "a um modelo de IA."
)

for mensagem in st.session_state.chat_historico:
    with st.chat_message(mensagem["role"]):
        st.markdown(mensagem["content"])

pergunta = st.chat_input("Pergunte sobre os dados coletados ...")

if pergunta:
    with st.chat_message("user"):
        st.markdown(pergunta)
    st.session_state.chat_historico.append({"role": "user", "content": pergunta})

    resposta = assistente.responder(pergunta)

    with st.chat_message("assistant"):
        st.markdown(resposta)
    st.session_state.chat_historico.append({"role": "assistant", "content": resposta})