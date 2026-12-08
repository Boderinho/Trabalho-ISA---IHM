"""Parâmetros de apresentação da IHM: cores, limites e catálogo de variáveis.

Tudo que é "dado fixo" da tela fica aqui. O app.py e o graficos.py só
consomem estas constantes, então mudar uma faixa ou uma cor não exige
mexer na lógica da tela.
"""

# --- Atualização ---------------------------------------------------------
INTERVALO_PADRAO = 2        # s, período inicial de consulta (enunciado)
JANELA_PADRAO = 100         # pontos do histórico (100 pontos = ~3 min a 2 s)
TETO_CONTADOR = 65_535      # limite de 1 registrador Modbus (16 bits)

# --- Paleta (ISA-101: base neutra, cor só para condição anormal) ---------
# Duas versões, para o tema claro e o escuro do Streamlit. A IHM escolhe a
# paleta pelo tema que está ativo (veja tema_atual() em app.py), então os
# gráficos ficam legíveis nos dois. Os fundos dos gráficos são transparentes
# e usam a cor do cartão.
PALETAS = {
    "light": {
        "texto": "#1F2933",          # texto e rótulos dos eixos
        "linha": "#3E4C59",          # cinza-ardósia: valores normais
        "escala": "#D3D8DE",         # fundo neutro da barra de valor atual
        "grade": "#CBD2D9",          # linhas de grade
        "aviso": "#E0A100",          # âmbar: aviso
        "critico": "#C62828",        # vermelho: crítico
        "aviso_claro": "#F3DEA6",    # faixa de aviso na escala (tom claro)
        "critico_claro": "#E8B0B0",  # faixa crítica na escala (tom claro)
        "sobre_barra": "#FFFFFF",    # texto escrito sobre a barra escura
    },
    "dark": {
        "texto": "#E6E9EC",
        "linha": "#B7C3CF",
        "escala": "#2E353C",
        "grade": "#3B444C",
        "aviso": "#E0A100",
        "critico": "#E05A5A",
        "aviso_claro": "#6A571A",
        "critico_claro": "#6B3333",
        "sobre_barra": "#1B1F23",
    },
}


def paleta(tema: str) -> dict:
    """Paleta do tema ("light" ou "dark"). Tema desconhecido usa o claro."""
    return PALETAS.get(tema, PALETAS["light"])


# --- Limites das regras --------------------------------------------------
# Devem coincidir com as constantes de api/regras.py.
LIMITE_ALERTA = 80.0
LIMITE_CRITICO = 100.0
LIMITE_RELIGAR = 70.0
REJEICAO_MAX = 10.0         # % de peças rejeitadas
MIN_PECAS = 20              # mínimo de peças para a regra de rejeição valer

# --- Níveis de alarme (mesmos valores de NIVEIS em api/main.py) ----------
ORDEM_NIVEL = {"critico": 0, "aviso": 1, "informativo": 2}
ROTULO_NIVEL = {"critico": "Crítico", "aviso": "Aviso", "informativo": "Informativo"}
ROTULO_EVENTO = {"ativo": "Ativado", "normalizado": "Normalizado"}

# --- Catálogo das seis variáveis (ordem = ordem dos cartões na tela) ------
# tipo: "bool" (estado), "real" (valor contínuo) ou "int" (contador)
VARIAVEIS = [
    {"chave": "esteira_ligada", "rotulo": "Estado da esteira", "unidade": "",
     "tipo": "bool"},
    {"chave": "velocidade", "rotulo": "Velocidade da esteira", "unidade": "m/s",
     "tipo": "real", "minimo": 0.0, "maximo": 2.0, "casas": 2},
    {"chave": "temperatura", "rotulo": "Temperatura do motor", "unidade": "°C",
     "tipo": "real", "minimo": 25.0, "maximo": 110.0, "casas": 1},
    {"chave": "producao_total", "rotulo": "Produção total", "unidade": "peças",
     "tipo": "int"},
    {"chave": "pecas_aprovadas", "rotulo": "Peças aprovadas", "unidade": "peças",
     "tipo": "int"},
    {"chave": "pecas_rejeitadas", "rotulo": "Peças rejeitadas", "unidade": "peças",
     "tipo": "int"},
]

# --- Assistente virtual --------------------------------------------------
AMOSTRAS_CONTEXTO = 1500    # amostras lidas do banco (cerca de 50 min a 2 s)
LINHAS_TABELA_CONTEXTO = 30 # últimas amostras enviadas em forma de tabela
ALARMES_CONTEXTO = 200      # eventos de alarme lidos do banco
EVENTOS_CONTEXTO = 15       # últimos eventos de alarme e de esteira enviados
MENSAGENS_HISTORICO = 6     # mensagens anteriores do chat enviadas ao modelo

# Rótulo do botão -> pergunta enviada ao assistente
SUGESTOES = {
    "Maior temperatura": "Qual foi a maior temperatura registrada e quando ela ocorreu?",
    "Produção e rejeição": "Quantas peças foram produzidas e qual é a taxa de rejeição?",
    "Paradas da esteira": "Quantas vezes a esteira parou e por qual motivo?",
    "Alarmes": "Quais alarmes ocorreram e quais estão ativos agora?",
}