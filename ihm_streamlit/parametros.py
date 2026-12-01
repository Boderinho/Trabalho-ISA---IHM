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
COR_FUNDO_GRAFICO = "#EEF0F2"   # igual ao secondaryBackgroundColor do tema
COR_LINHA = "#3E4C59"           # cinza-ardósia: valores normais
COR_ESCALA = "#D3D8DE"          # fundo neutro da escala de valor atual
COR_GRADE = "#CBD2D9"
COR_TEXTO = "#1F2933"
COR_AVISO = "#E0A100"           # âmbar: aviso
COR_CRITICO = "#C62828"         # vermelho: crítico
COR_AVISO_CLARO = "#F3DEA6"     # faixa de aviso na escala (tom claro)
COR_CRITICO_CLARO = "#E8B0B0"   # faixa crítica na escala (tom claro)

# --- Limites de temperatura ---------------------------------------------
# Devem coincidir com LIMITE_ALERTA e LIMITE_CRITICO de api/regras.py.
LIMITE_ALERTA = 80.0
LIMITE_CRITICO = 100.0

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