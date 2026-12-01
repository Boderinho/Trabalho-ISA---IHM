# Documentação da IHM 1: Streamlit

Disciplina: Integração de Sistemas de Automação (IFES)
Aluno: Davi Ferreira Rebouças Bodeiro
Documento criado em: 01/12/2026. Entrega e apresentação: 09/12/2026.

Este documento descreve a IHM desenvolvida em Streamlit: o que ela faz, como foi construída, por que cada decisão foi tomada, como executar e o que foi testado. A última seção lista o que ainda precisa ser verificado no navegador.

---

## 1. Objetivo e escopo

Supervisionar a linha de esteira simulada, seguindo os princípios da ISA-101. A IHM:

- mostra o valor atual e o histórico de cada uma das seis variáveis (exigência do enunciado);
- mostra os alarmes ativos, ordenados por prioridade, e o histórico de alarmes;
- permite ligar e desligar a esteira;
- atualiza sozinha em intervalo configurável, com valor inicial de 2 s;
- inclui um chat de assistente virtual. **Por enquanto é só a interface**: a resposta é fixa e não há chamada a nenhum modelo de IA.

Fora do escopo desta IHM: a IHM do ScadaBR, a integração do assistente com IA e as regras de automação (que ficam no web service, no modo Streamlit).

## 2. Arquitetura

```
Servidor Modbus (simulador)  <->  FastAPI + SQLite  <-- HTTP -->  IHM Streamlit
```

A IHM só conversa com o web service por HTTP. Ela não importa nada do simulador, do Modbus nem do banco. É o mesmo contrato que o ScadaBR vai usar.

| Camada | Pasta | Responsabilidade |
|---|---|---|
| Simulador e servidor Modbus | `simulador/` | Gera os valores. A planta só avança quando o bloco de registradores é lido |
| Web service | `api/` | Lê o Modbus, grava no SQLite, aplica as regras (modo `streamlit`) e entrega JSON |
| IHM | `ihm_streamlit/` | Apresenta os dados e envia o comando da esteira |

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

- Toda reexecução completa da página também executa o painel uma vez, e isso avança a planta um passo extra. Isso acontece ao mexer em um controle da barra lateral, ao clicar em "Atualizar agora" e ao enviar uma mensagem no chat.
- Com **duas abas do navegador abertas**, a planta anda duas vezes mais rápido, porque cada aba chama `/ler_variaveis`. Na demonstração, use uma aba só.
- Com a atualização automática desligada, a planta só avança nas reexecuções completas.

## 3. Estrutura de arquivos

```
Trabalho-ISA---IHM/
├── .streamlit/
│   └── config.toml           # tema neutro (precisa ficar na raiz, de onde se roda o streamlit)
├── ihm_streamlit/
│   ├── app.py                # tela principal: layout, seções e fragmento de atualização
│   ├── api_client.py         # requisições HTTP ao web service
│   ├── graficos.py           # gráficos Plotly (valor atual e histórico)
│   ├── parametros.py         # cores, limites e catálogo das variáveis
│   └── assistente.py         # chat (somente interface)
└── docs/
    └── IHM_Streamlit_Documentacao.md
```

| Arquivo | O que contém |
|---|---|
| `app.py` | Configuração da página, barra lateral, seções da tela, fragmento com atualização automática e chat. Tem 304 linhas |
| `api_client.py` | Uma função por endpoint. Todas devolvem `(dados, erro)`. Trata API fora do ar, timeout, resposta inválida e o `{'Erro': ...}` que a API devolve quando o Modbus falha |
| `graficos.py` | `grafico_atual()` (barra com escala) e `grafico_historico()` (linha do tempo), mais as regras de cor |
| `parametros.py` | Paleta, limites de temperatura, ordem e rótulos dos níveis de alarme e a lista das seis variáveis |
| `assistente.py` | `responder(pergunta)`, que devolve uma resposta fixa. É o ponto onde a IA entra depois |
| `config.toml` | Tema (fundo cinza, texto escuro) e desligamento do envio de estatísticas de uso |

### 3.1 Estado da sessão (`st.session_state`)

O Streamlit reexecuta o script inteiro a cada interação. O que precisa sobreviver fica na sessão:

| Chave | Conteúdo |
|---|---|
| `ultima_leitura` | Último dicionário recebido de `/ler_variaveis`. Permite continuar mostrando valores quando a API cai |
| `erro_comunicacao` | Mensagem do último erro de comunicação, ou `None` |
| `chat_historico` | Lista de mensagens do chat (`role` e `content`) |

## 4. Plano de design

O design foi planejado antes do código, seguindo a skill `frontend-design`, com uma restrição: **o briefing manda**. Como o briefing é a ISA-101, a parte da skill que pede "ousadia estética" foi desligada. O que foi aproveitado foi o processo (decidir cor, tipografia e layout antes de codar), a contenção, a acessibilidade e o cuidado com os textos.

### 4.1 Paleta

| Papel | Cor | Uso |
|---|---|---|
| Fundo da página | `#DADDE1` | Cinza claro neutro |
| Cartões e gráficos | `#EEF0F2` | Fundo dos cartões e dos gráficos |
| Texto | `#1F2933` | Cinza muito escuro |
| Valor normal | `#3E4C59` | Cinza-ardósia: linhas, barras, botões |
| Escala e grade | `#D3D8DE` e `#CBD2D9` | Fundo das barras e linhas de grade |
| Aviso | `#E0A100` | Âmbar: só para condição anormal |
| Crítico | `#C62828` | Vermelho: só para condição crítica |

Não há cor para "normal". Verde e azul não são usados como indicação de estado.

### 4.2 Tipografia e textos

- Uma família sans-serif do sistema, definida no tema. Os valores numéricos dos indicadores ficam em 26 px, e o restante em tamanho padrão.
- Texto em caixa normal (não em caixa alta). Hierarquia por tamanho e peso.
- Cada alarme tem **rótulo em texto e ícone**, e não depende só da cor.
- O mesmo termo para a mesma coisa em todo lugar (por exemplo, "esteira", e não "correia" ou "transportador").
- Mensagens de erro dizem o que aconteceu e o que a tela está mostrando: "Sem comunicação: web service indisponível em ... Os valores abaixo são da última leitura recebida."

### 4.3 Layout

```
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
│ ────────────────   │  │ Estado   │ │Velocidade│ │Temperatura│              │
│ Web service: URL   │  │ barra    │ │ barra    │ │ barra     │              │
│                    │  │ histórico│ │ histórico│ │ histórico │              │
│                    │  └──────────┘ └──────────┘ └──────────┘               │
│                    │  ┌──────────┐ ┌──────────┐ ┌──────────┐               │
│                    │  │ Produção │ │Aprovadas │ │Rejeitadas│               │
│                    │  └──────────┘ └──────────┘ └──────────┘               │
│                    │                                                       │
│                    │  Comando da esteira   [Desligar esteira]              │
│                    │  Histórico de alarmes (tabela)                        │
│                    │  ▸ Dados das amostras (expansível)                    │
│                    │                                                       │
│                    │  Assistente virtual (chat)                            │
└────────────────────┴───────────────────────────────────────────────────────┘
```

A ordem das seções vai do mais urgente para o mais detalhado. Cada variável ocupa sempre o mesmo lugar, com a mesma estrutura de cartão.

## 5. Princípios da ISA-101 aplicados

Esta é a interpretação adotada neste projeto. Confira se bate com o que o professor espera.

| Princípio | Como foi aplicado |
|---|---|
| Fundo neutro e baixo contraste | Tema cinza claro. Sem gradientes, sombras ou decoração |
| Cor reservada para condição anormal | Cinza-ardósia para valores normais. Âmbar e vermelho só para temperatura acima de 80 e 100 °C e para alarmes de aviso e crítico |
| Prioridade de alarmes | Três níveis (crítico, aviso, informativo), mostrados em ordem. O crítico fica no topo |
| Alarme sem depender só da cor | Rótulo em texto e ícone em todos os alarmes |
| Posição e formato consistentes | Seis cartões iguais, sempre na mesma ordem |
| Valor numérico e indicador analógico | Cada cartão tem o número e uma barra com escala. Não há ponteiro nem mostrador circular |
| Contexto de tendência | Gráfico histórico com as linhas de 80 e 100 °C na temperatura |
| Qualidade do dado | Se a API cair, a tela mantém o último valor e avisa que ele está desatualizado |
| Comandos separados dos indicadores | Seção própria para o comando, com o estado atual ao lado do botão |
| Feedback do comando | Aviso na tela e atualização imediata do estado |

**Não implementado** (e deve ser dito na apresentação, se o professor perguntar):

- navegação hierárquica entre telas (a IHM tem uma tela só);
- confirmação antes de um comando crítico;
- reconhecimento de alarme pelo operador, silenciamento e alarme sonoro (isso é gestão de alarmes, e foge do escopo do protótipo).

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
| Crítico | `st.error` com ícone | Temperatura acima de 100 °C: esteira desligada |
| Aviso | `st.warning` com ícone | Temperatura do motor acima de 80 °C |
| Informativo | Caixa neutra com borda | Esteira parada |

Sem alarmes, aparece uma caixa neutra com "Nenhum alarme ativo", sem cor de "tudo certo".

Com temperatura acima de 100 °C, três alarmes aparecem juntos (crítico, aviso e informativo). Isso é intencional: os níveis se acumulam e a ordem na tela resolve a prioridade.

### 6.3 Variáveis do processo

Seis cartões em duas linhas de três: **Estado da esteira, Velocidade, Temperatura** na primeira; **Produção total, Peças aprovadas, Peças rejeitadas** na segunda.

Cada cartão tem dois gráficos, como pede o enunciado:

**Valor atual** (barra horizontal com escala e número):

| Variável | Escala | Observação |
|---|---|---|
| Estado da esteira | 0 a 1, com os rótulos "Desligada" e "Ligada" | O texto do estado aparece ao lado |
| Velocidade | 0 a 2 m/s | |
| Temperatura | 25 a 110 °C | Faixas de 80 a 100 (âmbar claro) e 100 a 110 (vermelho claro). A barra muda de cor acima de 80 e de 100 |
| Produção total | Escala "redonda" que cresce (100, 250, 500 ... 65.535) | |
| Peças aprovadas | 0 até o total | A barra cheia significa 100% das peças |
| Peças rejeitadas | 0 até o total | Abaixo do gráfico aparece a taxa de rejeição |

**Histórico** (linha do tempo com as últimas amostras do banco):

| Variável | Eixo vertical |
|---|---|
| Estado da esteira | Degrau entre 0 e 1, com os rótulos "Desligada" e "Ligada" |
| Velocidade | 0 a 2,1 m/s |
| Temperatura | 20 a 115 °C, com linhas tracejadas em 80 (âmbar) e 100 °C (vermelho) |
| Contadores | A partir de zero, com escala automática |

### 6.4 Comando da esteira

Mostra o estado atual e um botão que alterna entre "Desligar esteira" e "Ligar esteira". Ao clicar:

1. envia `POST /comandar_esteira`;
2. em caso de falha, mostra a mensagem de erro;
3. em caso de sucesso, mostra um aviso rápido (toast) e reexecuta o painel para exibir o novo estado.

Se a esteira está desligada e a temperatura passa de 100 °C, aparece uma legenda: a regra de proteção desliga a esteira de novo. Isso evita que o operador ache que o botão falhou.

### 6.5 Histórico de alarmes e dados das amostras

- **Histórico de alarmes:** tabela com os últimos 30 registros (data e hora, evento, nível e mensagem), do mais novo para o mais antigo.
- **Dados das amostras:** tabela expansível com as amostras usadas nos gráficos, da mais nova para a mais antiga. Equivale à tabela expansível do exemplo da disciplina.

### 6.6 Assistente virtual (somente interface)

Segue o padrão do exemplo da disciplina: histórico em `st.session_state`, mensagens com `st.chat_message` e entrada com `st.chat_input`. A resposta vem de `assistente.responder()`, que hoje devolve um texto fixo avisando que o assistente ainda não está conectado.

O chat fica **fora do fragmento** de atualização, então as atualizações automáticas não o interrompem.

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

## 9. Relação com o exemplo da disciplina

| Exemplo do professor | Neste projeto |
|---|---|
| `app.py` com `layout="wide"` | `ihm_streamlit/app.py`, mesmo layout |
| Barra lateral com intervalo e execução contínua | Barra lateral com atualização automática, intervalo e janela do histórico |
| `st.metric` por variável | Barra com escala e número por variável |
| `px.line` em abas | Grade de seis gráficos de linha (todos visíveis ao mesmo tempo) |
| Eventos como `st.warning` e `st.info` | Alarmes ativos por prioridade e tabela de histórico |
| Tabela em `st.expander` | "Dados das amostras" |
| `chat_history`, `st.chat_message`, `st.chat_input` | Mesmo padrão em "Assistente virtual" |
| `llm.py` (`ask_llm`) | `assistente.py` (resposta fixa, a ser trocada) |
| `database.py` | `api_client.py` (a IHM acessa o banco pela API) |
| `automation.py` | `api/regras.py` (as regras ficam no web service) |
| `simulation.py` | `simulador/` (servidor Modbus) |
| `data_analysis.py` (contexto para a IA) | Ainda não existe. Será criado na integração do assistente |
| `time.sleep` + `st.rerun` | `st.fragment(run_every)`, pelos motivos da seção 7 |

## 10. Como executar

### 10.1 Dependências

No ambiente virtual, a partir da raiz:

```
pip install streamlit plotly pandas requests fastapi uvicorn pyModbusTCP
```

O `plotly` é novo no projeto (o `requirements.txt` antigo não o tinha). Depois de instalar, gere o arquivo de novo com `pip freeze > requirements.txt`.

### 10.2 Ordem de execução

Três terminais, sempre na raiz (`Trabalho-ISA---IHM`), com o venv ativo:

```
python -m api.run_create_db              (só na primeira vez)
python -m simulador.servidor_modbus      (terminal 1)
python -m api.main                       (terminal 2)
streamlit run ihm_streamlit/app.py       (terminal 3)
```

A IHM abre em `http://localhost:8501`.

- A pasta `.streamlit/` precisa estar na raiz, porque o Streamlit procura o `config.toml` na pasta de onde o comando é executado.
- Para apontar para outro endereço da API: `set API_URL=http://outro-host:8000` (no `cmd`) antes de rodar.
- Para começar uma demonstração com o histórico limpo, apague `dados/planta.db`, rode `python -m api.run_create_db` de novo e reinicie o servidor Modbus.

## 11. Testes realizados

Ambiente dos testes: Python 3.12.3, Streamlit 1.67.0 (a mesma versão do seu `requirements.txt`), Plotly 7.2.0 e pandas 3.0.6, com o servidor Modbus e a API reais rodando.

Os testes usaram o `AppTest` do Streamlit, que executa o app sem navegador.

| # | Teste | Resultado |
|---|---|---|
| 1 | Primeira execução do app | Sem exceções. Seções, botões, controles e legendas presentes |
| 2 | Cinco reexecuções seguidas | Cinco amostras novas no banco, uma por execução |
| 3 | Mensagem no chat | Aparecem a pergunta e a resposta provisória |
| 4 | Botão da esteira | Desliga e religa de fato (confirmado na API), e o rótulo do botão alterna |
| 5 | Temperatura acima de 80 °C | Alarme de aviso exibido |
| 6 | Temperatura acima de 100 °C | Alarme crítico exibido, e a legenda de proteção aparece |
| 7 | API fora, com dados carregados | Faixa de erro e "Última leitura (desatualizada)" |
| 8 | API fora, sem dados | Faixa de erro e "Aguardando a primeira leitura" |
| 9 | Gráficos em casos limite | Totais zerados, contador em 65.535, temperatura crítica e histórico com 2 amostras, todos sem erro. Escalas e cores conferidas por código |

**Dois erros encontrados e corrigidos nos testes:**

1. `st.rerun(scope="fragment")` levanta erro quando chamado fora de uma reexecução de fragmento. Foi criada a função `reexecutar_para_mostrar_novo_estado()`, que tenta o rerun do fragmento e, se o Streamlit recusar, reexecuta a página inteira.
2. Sem nenhum dado, a faixa de erro dizia "Os valores abaixo são da última leitura recebida", o que não fazia sentido. Agora esse trecho só aparece quando existe uma leitura anterior.

## 12. O que ainda precisa ser verificado no navegador

Não consegui abrir um navegador no meu ambiente. **Nada do que está nesta lista foi visto em tela.**

- [ ] **Aparência.** Proporções dos cartões, legibilidade dos números das barras, posição do texto do estado ("Ligada" e "Desligada") e das legendas 80 e 100 °C nos gráficos. Os gráficos foram montados em código e verificados por valores, mas não renderizados em imagem.
- [ ] **Atualização periódica.** Conferir se o painel atualiza no intervalo escolhido, e se mudar o intervalo ou desligar a atualização automática tem efeito imediato.
- [ ] **Botão da esteira** no navegador: o estado deve atualizar logo após o clique.
- [ ] **Cintilação.** Com 12 gráficos reenviados a cada 2 s, pode haver piscar ou lentidão. Se acontecer, aumente o intervalo para 3 ou 4 s, ou reduza os pontos do histórico.
- [ ] **Expansor "Dados das amostras".** Verificar se ele continua aberto durante as atualizações. Se fechar sozinho, mova a tabela para fora do fragmento.
- [ ] **Tema.** Conferir se as cores do tema (`config.toml`) foram aplicadas e se o contraste está bom no seu monitor.
- [ ] **Chat fixo no rodapé.** A caixa de mensagem deve ficar presa na parte de baixo da janela.
- [ ] **Python 3.14** na sua máquina (os testes foram em 3.12).

## 13. Limitações e decisões em aberto

1. **Limites duplicados.** Os valores 80 e 100 °C existem em `api/regras.py` e em `ihm_streamlit/parametros.py`. Se um mudar, o outro precisa mudar junto (há um comentário nos dois lugares).
2. **Nível e mensagem dos alarmes** vêm da API. A IHM só traduz o rótulo do nível (`critico` vira "Crítico").
3. **Alarme crítico curto.** Enquanto o `regras.py` não mantiver o crítico ativo até a esteira religar, ele aparece e some em poucos segundos, mesmo com a esteira ainda parada. É um ponto de `regras.py` já levantado antes, e a IHM funciona nos dois casos.
4. **Valores duplicados entre abas.** Cada aba aberta chama `/ler_variaveis` (item 2.2).
5. **Sem controle de acesso.** Qualquer pessoa com acesso à IHM pode ligar e desligar a esteira.
6. **O histórico mistura execuções.** Reiniciar o servidor Modbus zera a planta mas não o banco. Para demonstrar, comece com o banco limpo.

## 14. Diferenças em relação ao documento de auditoria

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

## 15. Próximos passos

1. Rodar a IHM no navegador e passar pela lista da seção 12.
2. Decidir sobre o alarme crítico no `regras.py` (seção 13, item 3).
3. Atualizar o documento de auditoria com a tabela da seção 14.
4. Escrever o `README` e regenerar o `requirements.txt` (agora com `plotly`).
5. IHM do ScadaBR, depois da conversa com o professor sobre o comando da esteira.
6. Integração do assistente com IA: criar um módulo que monte o contexto a partir de `/listar_amostras` e `/listar_alarmes` e trocar o conteúdo de `assistente.responder()`.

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
  {"alarme": "temperatura_critica", "nivel": "critico", "mensagem": "Temperatura acima de 100 °C: esteira desligada"},
  {"alarme": "temperatura_elevada", "nivel": "aviso", "mensagem": "Temperatura do motor acima de 80 °C"},
  {"alarme": "esteira_parada", "nivel": "informativo", "mensagem": "Esteira parada"}
]
```

A ordem da lista não é a de prioridade. A IHM reordena por nível antes de exibir.