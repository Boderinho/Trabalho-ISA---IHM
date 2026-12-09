# Documentação da IHM 1: Streamlit

Disciplina: Integração de Sistemas de Automação (IFES)  
Aluno: Davi Ferreira Rebouças Bodeiro  
Professor: Hilário Tomaz

Este documento descreve a IHM desenvolvida em Streamlit: suas funcionalidades, arquitetura, decisões de implementação, execução e testes realizados. Também apresenta as variáveis utilizadas, os endpoints de comunicação e exemplos das respostas fornecidas pelo web service.

---

## 1. Objetivo e escopo

Supervisionar a linha de esteira simulada, seguindo os princípios da ISA-101. A IHM:

- mostra o valor atual e o histórico de cada uma das seis variáveis (exigência do enunciado);
- mostra os alarmes ativos, ordenados por prioridade, e o histórico de alarmes;
- permite ligar e desligar a esteira;
- atualiza sozinha em intervalo configurável, com valor inicial de 2 s;
- inclui um assistente virtual integrado a um modelo de IA, capaz de responder perguntas sobre os dados registrados pela planta.

Fora do escopo desta IHM: a IHM do ScadaBR e as regras de automação, que ficam no web service no modo Streamlit.

## 2. Arquitetura

```text
Servidor Modbus (simulador)  <->  FastAPI + SQLite  <-- HTTP -->  IHM Streamlit
```

A IHM só conversa com o web service por HTTP. Ela não importa nada do simulador, do Modbus nem do banco. É o mesmo contrato que o ScadaBR utiliza.

| Camada | Pasta | Responsabilidade |
|---|---|---|
| Simulador e servidor Modbus | `simulador/` | Gera os valores. A planta só avança quando o bloco de registradores é lido |
| Web service | `api/` | Lê o Modbus, grava no SQLite, aplica as regras (modo `streamlit`) e entrega JSON |
| IHM | `ihm_streamlit/` | Apresenta os dados, envia o comando da esteira e disponibiliza o assistente virtual |

### 2.1 Endpoints usados pela IHM

| Endpoint | Função na IHM | Avança a planta? |
|---|---|---|
| `GET /ler_variaveis` | Valor atual das seis variáveis | **Sim, um passo por chamada** |
| `GET /listar_amostras?limite=N` | Dados dos gráficos históricos | Não |
| `GET /alarmes_ativos` | Painel de alarmes ativos | Não |
| `GET /listar_alarmes?limite=N` | Tabela de histórico de alarmes | Não |
| `POST /comandar_esteira` | Botão ligar e desligar | Não |

### 2.2 O que acontece em cada atualização

Cada execução do painel faz quatro requisições, nesta ordem:

1. `/ler_variaveis`: lê o Modbus (um passo da planta), grava a amostra no banco e aplica as regras.
2. `/listar_amostras`: busca as últimas amostras para os gráficos.
3. `/alarmes_ativos`: busca os alarmes ativos.
4. `/listar_alarmes`: busca o histórico de alarmes.

Só a primeira avança a simulação. As outras só consultam o banco e a memória da API.

**Consequências importantes:**

- Cada reexecução completa da página também executa o painel uma vez, e isso avança a planta um passo extra. Isso acontece ao mexer em um controle da barra lateral ou ao clicar em "Atualizar agora".
- O envio de uma mensagem no chat não avança a planta: o assistente utiliza apenas endpoints de consulta.
- Com **duas abas do navegador abertas**, a planta anda duas vezes mais rápido, porque cada aba chama `/ler_variaveis`. Na demonstração, use uma aba só.
- Com a atualização automática desligada, a planta só avança nas reexecuções completas.

## 3. Estrutura de arquivos

```text
Trabalho-ISA---IHM/
├── .streamlit/
│   └── config.toml           # tema neutro e configurações do Streamlit
├── api/
│   ├── main.py               # web service e endpoints
│   ├── regras.py             # regras de automação
│   └── planta_dao.py         # acesso ao banco SQLite
├── simulador/
│   ├── planta.py             # lógica da planta
│   └── servidor_modbus.py    # servidor Modbus TCP
├── ihm_streamlit/
│   ├── app.py                # tela principal: layout e atualização
│   ├── api_client.py         # requisições HTTP ao web service
│   ├── graficos.py           # gráficos Plotly
│   ├── parametros.py         # cores, limites e catálogo das variáveis
│   ├── assistente.py         # fluxo de atendimento do chat
│   ├── analise_dados.py      # tratamento e organização dos dados para a IA
│   └── llm.py                # comunicação com o modelo de IA
├── docs/
│   └── IHM_Streamlit_Documentacao.md
├── config.py                 # configuração compartilhada
└── requirements.txt          # dependências Python
```

**Observação sobre o arquivo de configuração:** o `config.toml` deve ficar em `.streamlit/` na raiz do projeto, pois a execução documentada parte da raiz. Na versão atual do repositório, ele está em `ihm_streamlit/.streamlit/`; portanto, deve ser movido para a localização indicada na estrutura acima para que seja encontrado nessa forma de execução.

| Arquivo | O que contém |
|---|---|
| `app.py` | Configuração da página, barra lateral, seções da tela, detecção do tema, formatação dos valores, fragmento com atualização automática e chat |
| `api_client.py` | Uma função por endpoint. Todas devolvem `(dados, erro)`. Trata API fora do ar, timeout, resposta inválida e o `{'Erro': ...}` que a API devolve quando o Modbus falha |
| `graficos.py` | `grafico_atual()` (barra com escala) e `grafico_historico()` (linha do tempo), mais as regras de cor. Recebem a paleta do tema ativo |
| `parametros.py` | Paletas dos temas claro e escuro, limites de temperatura, limites da regra de rejeição, ordem e rótulos dos níveis de alarme e a lista das seis variáveis |
| `assistente.py` | `responder(pergunta, historico)`: coordena a consulta aos dados, a montagem do contexto e a chamada ao modelo de IA |
| `analise_dados.py` | Organiza as amostras e os alarmes em um contexto textual, com resumo da execução, eventos da esteira, alarmes e últimas amostras |
| `llm.py` | Define as instruções do assistente e realiza a comunicação com o modelo Gemini por meio da interface compatível com a API da OpenAI |
| `config.toml` | Tema (fundo cinza, texto escuro), desligamento do envio de estatísticas de uso e remoção do botão Deploy |

### 3.1 Estado da sessão (`st.session_state`)

O Streamlit reexecuta o script inteiro a cada interação. O que precisa sobreviver fica na sessão:

| Chave | Conteúdo |
|---|---|
| `ultima_leitura` | Último dicionário recebido de `/ler_variaveis`. Permite continuar mostrando valores quando a API cai |
| `erro_comunicacao` | Mensagem do último erro de comunicação, ou `None` |
| `chat_historico` | Lista de mensagens do chat (`role` e `content`) |
| `ultimo_contexto` | Dados organizados e enviados ao modelo na última pergunta |

## 4. Plano de design

O design foi planejado antes do código, seguindo a skill `frontend-design`, com uma restrição: **o briefing manda**. Como o briefing é a ISA-101, a parte da skill que pede "ousadia estética" foi desligada. O que foi aproveitado foi o processo (decidir cor, tipografia e layout antes de codar), a contenção, a acessibilidade e o cuidado com os textos.

### 4.1 Paleta

A IHM tem duas paletas, uma para o tema claro e outra para o escuro, e usa a do tema que está ativo no navegador (`tema_atual()` em `app.py`). Os fundos dos gráficos são transparentes e herdam a cor do cartão.

O tema definido em `.streamlit/config.toml` (cinza claro) vale quando o arquivo é encontrado. Se não for, o Streamlit segue o tema do sistema, e os gráficos se adaptam do mesmo jeito.

| Papel | Tema claro | Tema escuro | Uso |
|---|---|---|---|
| Fundo da página | `#DADDE1` | tema do Streamlit | Cinza neutro (definido no `config.toml`) |
| Texto e rótulos | `#1F2933` | `#E6E9EC` | Texto e eixos |
| Valor normal | `#3E4C59` | `#B7C3CF` | Barras e linhas |
| Escala e grade | `#D3D8DE` e `#CBD2D9` | `#2E353C` e `#3B444C` | Fundo das barras e linhas de grade |
| Aviso | `#E0A100` | `#E0A100` | Âmbar, só para condição anormal |
| Crítico | `#C62828` | `#E05A5A` | Vermelho, só para condição crítica |
| Faixas da escala | `#F3DEA6` e `#E8B0B0` | `#6A571A` e `#6B3333` | Tons suaves de aviso e crítico |

Não há cor para "normal". Verde e azul não são usados como indicação de estado.

### 4.2 Tipografia e textos

- Uma família sans-serif do sistema, definida no tema. Os valores numéricos dos indicadores ficam em 26 px, e o restante em tamanho padrão.
- Texto em caixa normal (não em caixa alta). Hierarquia por tamanho e peso.
- Cada alarme tem **rótulo em texto e ícone**, e não depende só da cor.
- O mesmo termo para a mesma coisa em todo lugar (por exemplo, "esteira", e não "correia" ou "transportador").
- Mensagens de erro dizem o que aconteceu e o que a tela está mostrando: "Sem comunicação: web service indisponível em ... Os valores abaixo são da última leitura recebida."

### 4.3 Layout

```text
┌────────────────────┬───────────────────────────────────────────────────────┐
│ Barra lateral      │  Supervisão da linha de esteira                       │
│                    │  [faixa de erro de comunicação, se houver]            │
│ Linha de esteira   │  Última leitura (atual): 2026-12-01 10:57:44          │
│ (descrição)        │                                                       │
│ ────────────────   │  Alarmes ativos                                       │
│ Atualização auto.  │  [Crítico]  [Aviso]  [Informativo]   (por prioridade) │
│ Intervalo (s)      │                                                       │
│ Pontos no histórico│  Variáveis do processo                                │
│ [Atualizar agora]  │  ┌──────────┐ ┌──────────┐ ┌──────────┐               │
│ ────────────────   │  │ Estado   │ │Velocidade│ │Temperat. │               │
│ Web service: URL   │  │ Ligada   │ │ 1,37 m/s │ │ 95,0 °C  │  valor        │
│                    │  │ [barra]  │ │ [barra]  │ │ [barra]  │  valor atual  │
│                    │  │ [linha]  │ │ [linha]  │ │ [linha]  │  histórico    │
│                    │  │ legenda  │ │ legenda  │ │ legenda  │               │
│                    │  └──────────┘ └──────────┘ └──────────┘               │
│                    │  ┌──────────┐ ┌──────────┐ ┌──────────┐               │
│                    │  │ Produção │ │Aprovadas │ │Rejeitadas│  (mesma       │
│                    │  └──────────┘ └──────────┘ └──────────┘   estrutura)  │
│                    │                                                       │
│                    │  Comando da esteira   [Desligar esteira]              │
│                    │  Histórico de alarmes (tabela)                        │
│                    │  ▸ Dados das amostras (expansível)                    │
│                    │                                                       │
│                    │  Assistente virtual (chat com IA)                     │
└────────────────────┴───────────────────────────────────────────────────────┘
```

A ordem das seções vai do mais urgente para o mais detalhado. Cada variável ocupa sempre o mesmo lugar, com a mesma estrutura de cartão: rótulo e valor em destaque, barra do valor atual, gráfico histórico e uma linha de legenda.

## 5. Princípios da ISA-101 aplicados

Esta é a interpretação adotada neste projeto. Confira se bate com o que o professor espera.

| Princípio | Como foi aplicado |
|---|---|
| Fundo neutro e baixo contraste | Tema cinza claro. Sem gradientes, sombras ou decoração |
| Cor reservada para condição anormal | Cinza-ardósia para valores normais. Âmbar e vermelho só para temperatura acima de 80 e 100 °C e para alarmes de aviso e crítico |
| Prioridade de alarmes | Três níveis (crítico, aviso, informativo), mostrados em ordem. O crítico fica no topo |
| Alarme sem depender só da cor | Rótulo em texto e ícone em todos os alarmes |
| Posição e formato consistentes | Seis cartões iguais, sempre na mesma ordem |
| Valor numérico e indicador analógico | Cada cartão tem o número em destaque e uma barra com escala. Não há ponteiro nem mostrador circular |
| Contexto de tendência | Gráfico histórico com as linhas de 80 e 100 °C na temperatura |
| Qualidade do dado | Se a API cair, a tela mantém o último valor e avisa que ele está desatualizado |
| Comandos separados dos indicadores | Seção própria para o comando, com o estado atual ao lado do botão |
| Feedback do comando | Aviso na tela e atualização imediata do estado |

## 6. Detalhe das seções

### 6.1 Barra lateral

| Controle | Valores | Efeito |
|---|---|---|
| Atualização automática | ligada por padrão | Liga e desliga a atualização periódica |
| Intervalo de atualização (s) | 1 a 10, padrão 2 | Período entre atualizações |
| Pontos no histórico | 20 a 500, passo 10, padrão 100 | Quantas amostras entram nos gráficos |
| Atualizar agora | botão | Reexecuta a página e lê a planta uma vez |

Com 100 pontos e atualização a cada 2 s, os gráficos cobrem cerca de 3 min e 20 s.

### 6.2 Alarmes ativos

Os alarmes vêm de `/alarmes_ativos` e são ordenados por prioridade.

| Nível | Componente | Exemplo |
|---|---|---|
| Crítico | `st.error` com ícone | Proteção de temperatura atuou: esteira DESLIGADA até esfriar abaixo de 70 °C |
| Aviso | `st.warning` com ícone | Temperatura do motor acima de 80 °C |
| Informativo | Caixa neutra com borda | Esteira parada |

Sem alarmes, aparece uma caixa neutra com "Nenhum alarme ativo", sem cor de "tudo certo".

Com temperatura acima de 100 °C, os alarmes podem aparecer juntos (crítico, aviso e informativo). Isso é intencional: os níveis se acumulam e a ordem na tela resolve a prioridade. Depois do desligamento, o crítico permanece até a esteira religar (abaixo de 70 °C), o aviso de 80 °C é normalizado quando a temperatura chega a 78 °C ou menos e o informativo some quando a esteira volta a funcionar.

A regra de rejeição também pode gerar um alarme de aviso: ele é ativado quando a produção total atinge pelo menos 20 peças e a taxa de rejeição ultrapassa 10%.

### 6.3 Variáveis do processo

Seis cartões em duas linhas de três: **Estado da esteira, Velocidade, Temperatura** na primeira; **Produção total, Peças aprovadas, Peças rejeitadas** na segunda.

Todos os cartões têm a mesma estrutura, de cima para baixo:

1. **Rótulo e valor atual em destaque**, com `st.metric`. O texto ajusta-se à largura da coluna e ao tema, e por isso não é cortado. Números no formato brasileiro (`1,37 m/s`, `1.234 peças`).
2. **Barra do valor atual**: gráfico horizontal com escala, como pede o enunciado.
3. **Histórico**: linha do tempo com as últimas amostras do banco.
4. **Legenda** de uma linha, em todos os cartões, para que tenham a mesma altura.

**Barra do valor atual:**

| Variável | Escala | Observação |
|---|---|---|
| Estado da esteira | Bloco cheio quando ligada, vazio quando desligada | O texto do estado fica dentro do bloco |
| Velocidade | 0 a 2 m/s | |
| Temperatura | 25 a 110 °C | Faixas de 80 a 100 (âmbar suave) e 100 a 110 (vermelho suave). A barra muda de cor acima de 80 e de 100 |
| Produção total | Escala "redonda" que cresce (100, 250, 500 ... 65.535) | |
| Peças aprovadas | 0 até o total | A barra cheia significa 100% das peças |
| Peças rejeitadas | 0 até o total | |

**Histórico:**

| Variável | Eixo vertical |
|---|---|
| Estado da esteira | Degrau entre 0 e 1, com os rótulos "Desligada" e "Ligada" |
| Velocidade | 0 a 2,1 m/s |
| Temperatura | 20 a 115 °C, com linhas tracejadas em 80 (âmbar) e 100 °C (vermelho), rotuladas à direita |
| Contadores | A partir de zero, com escala automática |

**Legenda de cada cartão:**

| Cartão | Legenda |
|---|---|
| Estado da esteira | Comando na seção abaixo |
| Velocidade | Faixa de operação: 1,0 a 2,0 m/s |
| Temperatura | Aviso acima de 80 °C; crítico acima de 100 °C |
| Produção total | Aprovadas mais rejeitadas |
| Peças aprovadas | Percentual do total |
| Peças rejeitadas | Taxa de rejeição: percentual do total |

### 6.4 Comando da esteira

Mostra o estado atual e um botão que alterna entre "Desligar esteira" e "Ligar esteira". Ao clicar:

1. envia `POST /comandar_esteira`;
2. em caso de falha, mostra a mensagem de erro;
3. em caso de sucesso, mostra um aviso rápido (toast) e reexecuta o painel para exibir o novo estado.

Se a esteira está desligada e a temperatura passa de 100 °C, aparece uma legenda: a regra de proteção desliga a esteira de novo. Isso evita que o operador ache que o botão falhou.

### 6.5 Histórico de alarmes e dados das amostras

- **Histórico de alarmes:** tabela com os últimos 30 registros (data e hora, evento, nível e mensagem), do mais novo para o mais antigo.
- **Dados das amostras:** tabela expansível com as amostras usadas nos gráficos, da mais nova para a mais antiga. Equivale à tabela expansível do exemplo da disciplina.

### 6.6 Assistente virtual

O assistente virtual permite fazer perguntas em linguagem natural sobre o funcionamento da planta e os dados registrados no banco de dados.

A implementação é dividida em três módulos:

- `assistente.py`: coordena o fluxo de atendimento. Busca os dados no web service, chama a análise dos dados e encaminha o contexto e a pergunta ao modelo.
- `analise_dados.py`: organiza os dados recebidos em um contexto textual, com resumo da execução atual, eventos de parada e religamento da esteira, alarmes ativos, histórico de alarmes e últimas amostras.
- `llm.py`: contém as instruções do assistente e realiza a comunicação com o modelo Gemini por meio da interface compatível com a API da OpenAI.

O assistente utiliza os endpoints de consulta da API. Ele não envia comandos à esteira e não avança a simulação ao receber uma pergunta.

**Dados enviados ao modelo:**

| Informação | Conteúdo |
|---|---|
| Resumo da execução | Período analisado, quantidade de amostras, estado atual da esteira, produção, taxa de rejeição, ritmo médio e estatísticas de temperatura |
| Eventos da esteira | Paradas e religamentos, com indicação da causa provável |
| Alarmes | Alarmes ativos, contagem de ativações e normalizações e últimos eventos |
| Amostras | Tabela com as últimas 30 amostras |
| Histórico do chat | Até seis mensagens anteriores, para manter o contexto da conversa |

A análise identifica o trecho correspondente à execução atual da planta. Para isso, considera possíveis reinícios a partir de quedas nos contadores de produção ou de uma queda brusca de temperatura.

O chat fica **fora do fragmento** de atualização, então as atualizações automáticas não o interrompem. O histórico das mensagens fica armazenado em `st.session_state` durante a sessão. Também existe a opção de limpar a conversa e um campo expansível que permite visualizar os dados enviados ao assistente na última pergunta.

A integração utiliza o modelo definido em `llm.py`, cujo padrão atual é `gemini-3.5-flash-lite`. A autenticação é feita pela variável de ambiente `GEMINI_API_KEY`. O nome do modelo pode ser alterado pela variável `LLM_MODEL`.

Se não houver amostras registradas, o assistente informa que ainda não há dados suficientes. Se a chave não estiver configurada, faltar o pacote `openai` ou ocorrer uma falha na comunicação com o serviço de IA, a IHM apresenta uma mensagem de erro sem interromper o restante da supervisão.

## 7. Atualização automática

O exemplo da disciplina atualiza com `time.sleep()` seguido de `st.rerun()` no fim do script. Esta IHM usa `st.fragment(run_every=...)`.

```python
@st.fragment(run_every=intervalo if atualizacao_automatica else None)
def painel_supervisorio():
    ...
```

| | `sleep` + `rerun` (exemplo) | `st.fragment(run_every)` (adotado) |
|---|---|---|
| O que reexecuta | A página inteira | Só o painel |
| Chat durante a atualização | Reexecutado junto | Não é afetado |
| Bloqueio do script | `sleep` ocupa o script | Sem bloqueio |
| Complexidade | Simples | Um pouco maior |

A periodicidade fica na própria IHM (o controle da barra lateral), como pede o enunciado.

## 8. Tratamento de falhas

| Situação | Comportamento |
|---|---|
| API fora do ar, com dados já carregados | Faixa de erro, últimos valores mantidos e legenda "Última leitura (desatualizada)" |
| API fora do ar, sem nenhum dado | Faixa de erro e mensagem "Aguardando a primeira leitura do web service" |
| API no ar e Modbus fora | A API devolve `{'Erro': ...}`, e a IHM mostra a mesma faixa de erro com a mensagem recebida |
| Falha ao consultar alarmes ou histórico | Mensagem curta na própria seção, sem derrubar a tela |
| Falha ao enviar comando | Mensagem de erro ao lado do botão |
| Banco sem amostras | "Sem histórico disponível" nos cartões |
| Serviço de IA indisponível | O chat apresenta uma mensagem de erro; as demais seções da IHM continuam funcionando |

## 9. Como executar

### 9.1 Dependências

Crie e ative um ambiente virtual a partir da raiz do projeto.

```bash
python -m venv venv
```

No Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

Instale as dependências utilizadas pelo projeto:



```bash
pip install -r requirements.txt
```

### 9.2 Configuração do assistente virtual

Para utilizar o assistente, configure a chave de acesso ao serviço Gemini por meio da variável de ambiente `GEMINI_API_KEY`.

Uma opção é criar um arquivo `.env` na raiz do projeto:

```text
GEMINI_API_KEY=sua_chave_aqui
```

O arquivo `.env` não deve ser enviado ao GitHub, pois contém uma credencial privada. Inclua-o no `.gitignore`.


### 9.3 Ordem de execução

Três terminais, sempre na raiz (`Trabalho-ISA---IHM`), com o venv ativo:

```bash
python -m api.run_create_db              (só na primeira vez)
python -m simulador.servidor_modbus      (terminal 1)
python -m api.main                       (terminal 2)
streamlit run ihm_streamlit/app.py       (terminal 3)
```

A IHM abre em `http://localhost:8501`.

- A pasta `.streamlit/` precisa estar na raiz, porque o Streamlit procura o `config.toml` na pasta de onde o comando é executado.
- A API **não recarrega mais sozinha** ao salvar arquivos (`reload=False`). Depois de mudar `api/regras.py` ou `api/main.py`, reinicie a API (Ctrl+C e rode de novo). Para desenvolvimento com recarga automática, use `uvicorn api.main:app --reload`. A API possui uma rotina de restauração da memória das regras a partir do banco na primeira leitura após a inicialização.
- Para apontar para outro endereço da API: `set API_URL=http://outro-host:8000` (no `cmd`) antes de rodar.
- Para começar uma demonstração com o histórico limpo, apague `dados/planta.db`, rode `python -m api.run_create_db` de novo e reinicie o servidor Modbus.

## 10. Testes realizados

Ambiente dos testes: Python 3.12.3, Streamlit 1.67.0, Plotly 7.2.0 e pandas 3.0.6, com o servidor Modbus e a API reais rodando.

Os testes utilizaram o `AppTest` do Streamlit, que executa o app sem navegador.

| # | Teste | Resultado |
|---|---|---|
| 1 | Primeira execução do app | Sem exceções. Seções, botões, controles e legendas presentes |
| 2 | Cinco reexecuções seguidas | Cinco amostras novas no banco, uma por execução |
| 3 | Mensagem no chat | Fluxo de envio, histórico e chamada ao assistente presentes. A resposta do modelo depende de chave Gemini válida e conexão com o serviço |
| 4 | Botão da esteira | Desliga e religa de fato (confirmado na API), e o rótulo do botão alterna |
| 5 | Temperatura acima de 80 °C | Alarme de aviso exibido |
| 6 | Temperatura acima de 100 °C | Alarme crítico exibido, e a legenda de proteção aparece |
| 7 | API fora, com dados carregados | Faixa de erro e "Última leitura (desatualizada)" |
| 8 | API fora, sem dados | Faixa de erro e "Aguardando a primeira leitura" |
| 9 | Gráficos em casos limite | Totais zerados, contador em 65.535, temperatura crítica e histórico com 2 amostras, nos dois temas (72 figuras), todos sem erro. Escalas e cores conferidas por código |
| 10 | Repetição dos testes 1 a 8 após a reformulação dos cartões | Sem exceções. Valores no padrão brasileiro e legendas presentes nos seis cartões |

**Dois erros encontrados e corrigidos nos testes:**

1. `st.rerun(scope="fragment")` levanta erro quando chamado fora de uma reexecução de fragmento. Foi criada a função `reexecutar_para_mostrar_novo_estado()`, que tenta o rerun do fragmento e, se o Streamlit recusar, reexecuta a página inteira.
2. Sem nenhum dado, a faixa de erro dizia "Os valores abaixo são da última leitura recebida", o que não fazia sentido. Agora esse trecho só aparece quando existe uma leitura anterior.

## 11. Diferenças em relação ao documento de auditoria

O arquivo `Auditoria_Mudancas_Projeto_ISA.md` ficou desatualizado em alguns pontos. O que vale hoje:

| Assunto | Documento de auditoria | Situação atual |
|---|---|---|
| Registradores REAL | Inteiro × 100 e × 10, 1 registrador | Float32 em 2 registradores (mesmo método da prática) |
| Faixa dos contadores | 0 a 100.000 | 0 a 65.535 (1 registrador de 16 bits) |
| Mapa Modbus | Coil 0 e holding 0 a 4 | Coil 0 e holding 0 a 6 (veja `config.py`) |
| Tabelas do SQLite | `amostras` e `alarmes` | `amostra` e `alarme` (singular, como no exemplo do professor) |
| Campos de `alarme` | data/hora, regra, nível, mensagem | data/hora, alarme, nível, evento (ativo ou normalizado), mensagem |
| Endpoints | Previstos de forma genérica | `/ler_variaveis`, `/listar_amostras`, `/listar_alarmes`, `/alarmes_ativos`, `/comandar_esteira` |
| Comando da esteira | `POST /esteira` | `POST /comandar_esteira` |
| Modo de operação | Citado | Variável `MODO` em `config.py` (`streamlit` ou `scada`) |
| Estrutura de pastas | Não detalhada | Seção 3 |


## Apêndice A: variáveis e onde aparecem

| Variável | Tipo | Faixa | Registrador Modbus | Campo no JSON da API | Onde aparece |
|---|---|---|---|---|---|
| Estado da esteira | BOOL | 0 ou 1 | Coil 0 | `esteira_ligada` | Cartão 1, comando |
| Velocidade da esteira | REAL | 0 a 2 m/s | Holding 0-1 (float32) | `velocidade` | Cartão 2 |
| Temperatura do motor | REAL | 25 a 110 °C | Holding 2-3 (float32) | `temperatura` | Cartão 3 |
| Produção total | INT | 0 a 65.535 | Holding 4 | `producao_total` | Cartão 4 |
| Peças aprovadas | INT | 0 a 65.535 | Holding 5 | `pecas_aprovadas` | Cartão 5 |
| Peças rejeitadas | INT | 0 a 65.535 | Holding 6 | `pecas_rejeitadas` | Cartão 6 |

## Apêndice B: resposta de `/ler_variaveis`

```json
{
  "esteira_ligada": true,
  "velocidade": 1.52,
  "temperatura": 62.34,
  "producao_total": 340,
  "pecas_aprovadas": 322,
  "pecas_rejeitadas": 18,
  "data_hora": "2026-12-01 10:57:44",
  "alarmes_ativos": ["esteira_parada"]
}
```

Em caso de falha no Modbus, a API devolve `{"Erro": "Falha na leitura do servidor Modbus: ..."}`.

## Apêndice C: resposta de `/alarmes_ativos`

```json
[
  {"alarme": "temperatura_critica", "nivel": "critico", "mensagem": "Proteção de temperatura atuou: esteira DESLIGADA até esfriar abaixo de 70 °C"},
  {"alarme": "temperatura_elevada", "nivel": "aviso", "mensagem": "Temperatura do motor acima de 80 °C"},
  {"alarme": "esteira_parada", "nivel": "informativo", "mensagem": "Esteira parada"}
]
```