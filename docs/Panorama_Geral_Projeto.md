# Panorama geral do projeto: IHM para uma linha de esteira

Disciplina: Integração de Sistemas de Automação (IFES), prof. Hilário Tomaz
Aluno: Davi Ferreira Rebouças Bodeiro

Este documento conta o projeto do começo ao fim: o que foi pedido, o cenário escolhido, como cada parte funciona, por que cada escolha foi feita e o que mudou pelo caminho. A linguagem é a mais simples possível. Os detalhes de código estão nos outros documentos (veja a última seção).

---

## 1. Resumo em uma página

**O problema.** Construir duas telas de supervisão (IHMs) para uma planta industrial simulada, seguindo a norma ISA-101. Uma tela em Streamlit e outra no ScadaBR. Os dados da planta vêm de um servidor Modbus, passam por um web service (FastAPI) e ficam gravados em um banco SQLite.

**A planta.** Uma esteira transportadora com motor. Peças são produzidas, classificadas (95% aprovadas, 5% rejeitadas) e contadas. O motor esquenta quando a esteira trabalha e esfria quando ela para.

**As seis variáveis.** Estado da esteira, velocidade, temperatura do motor, produção total, peças aprovadas e peças rejeitadas.

**As cinco regras de automação.**

1. Temperatura acima de 80 °C gera um alarme de aviso.
2. Temperatura acima de 100 °C desliga a esteira e gera um alarme crítico.
3. Abaixo de 70 °C, se foi a proteção que desligou, a esteira religa sozinha.
4. Esteira desligada gera um alarme informativo.
5. Rejeição acima de 10% (com pelo menos 20 peças) gera um alarme de aviso.

**O caminho dos dados.**

```
Servidor Modbus  <->  Web service (FastAPI) + banco SQLite  <->  IHM Streamlit
(simula a planta)     (lê, guarda, aplica regras)                 (mostra e comanda)
                                                              <->  IHM ScadaBR
```

**A regra de ouro do enunciado.** Os valores só são gerados quando alguém pede. Não existe um relógio rodando por conta própria: cada leitura do servidor Modbus faz a planta avançar um passo (cerca de 2 segundos de processo).

**Extra.** A IHM Streamlit tem um assistente virtual que responde perguntas sobre os dados gravados no banco.

**Orientação do professor que moldou o projeto.** O foco é a integração entre os serviços, não a sofisticação do simulador. Por isso o simulador é pequeno, e as regras ficam fora dele: no web service (modo Streamlit) ou dentro do ScadaBR (modo ScadaBR). As duas IHMs não rodam ao mesmo tempo.

## 2. O que o trabalho pede

| Item | Exigência |
|---|---|
| Tarefa | Dois protótipos de IHM para monitorar e controlar uma planta, seguindo a ISA-101 |
| Variáveis | De 5 a 10, com tipo e faixa de valores |
| Regras | No mínimo 5, envolvendo as variáveis |
| Simulação | Valores simulados por um servidor Modbus, gerados **somente quando há requisição** |
| Web service | FastAPI, que requisita os valores ao servidor Modbus |
| Banco | SQLite, com o valor de cada variável e a data e a hora |
| Periodicidade | Definida em cada IHM |
| Cada IHM | Um gráfico por variável mostrando o valor atual e um gráfico histórico por variável |
| Entrega | Pasta compactada com os arquivos exportados do ScadaBR e todos os códigos. Individual, 65 pontos, apresentação de até 20 minutos em 09/12/2026 |

## 3. O cenário escolhido

Uma **linha de produção com esteira**. A esteira tem um motor, as peças são produzidas e inspecionadas, e o resultado é contado: aprovada ou rejeitada.

Por que esse cenário? Ele tem variáveis dos três tipos exigidos (BOOL, REAL e INT), tem relações que dão boas regras (a temperatura depende de a esteira estar ligada, e a produção depende da velocidade) e é fácil de explicar.

O professor gostou do cenário, mas achou a primeira versão complexa demais. A primeira versão acompanhava cada peça individualmente, com sensores de entrada e de saída e uma região de inspeção. Isso foi cortado (seção 14).

## 4. Como o sistema é montado

### 4.1 Os blocos

| Bloco | Pasta | O que faz |
|---|---|---|
| Simulador e servidor Modbus | `simulador/` | Gera os valores da planta e os oferece pelo protocolo Modbus |
| Web service e banco | `api/` | Lê os valores do Modbus, grava no banco, aplica as regras e entrega os dados em JSON |
| IHM Streamlit | `ihm_streamlit/` | Mostra os dados, os alarmes e os gráficos, e permite comandar a esteira |
| IHM ScadaBR | `scadabr/` | A segunda tela de supervisão (em andamento, seção 12) |

**Regra de convivência:** as IHMs só conversam com o web service. Elas nunca falam direto com o Modbus nem com o banco. Isso faz as duas IHMs terem o mesmo contrato com o sistema.

### 4.2 O que acontece a cada atualização da tela

A IHM Streamlit faz quatro pedidos ao web service, nesta ordem:

1. **Ler as variáveis.** O web service lê o servidor Modbus (a planta avança um passo), grava a amostra no banco, aplica as regras e responde.
2. **Listar as últimas amostras.** Alimenta os gráficos históricos.
3. **Listar os alarmes ativos.**
4. **Listar o histórico de alarmes.**

Só o primeiro pedido faz a planta avançar. Os outros só consultam. Por isso uma tela aberta a cada 2 segundos equivale a uma planta que avança um passo a cada 2 segundos.

## 5. As seis variáveis

| Variável | Tipo | Faixa | Como é guardada no Modbus |
|---|---|---|---|
| Estado da esteira | BOOL | 0 ou 1 | Coil 0 (leitura e escrita) |
| Velocidade da esteira | REAL | 0 a 2 m/s | Registradores 0 e 1 (número de 32 bits) |
| Temperatura do motor | REAL | 25 a 110 °C | Registradores 2 e 3 (número de 32 bits) |
| Produção total | INT | 0 a 65.535 | Registrador 4 |
| Peças aprovadas | INT | 0 a 65.535 | Registrador 5 |
| Peças rejeitadas | INT | 0 a 65.535 | Registrador 6 |

Relação sempre verdadeira: **produção total = aprovadas + rejeitadas**.

### Por que essas escolhas

- **Seis variáveis.** O enunciado pede de 5 a 10. Seis cobre os três tipos de dado e as cinco regras, sem complicar.
- **Números reais em dois registradores.** Um registrador Modbus guarda só 16 bits. Para guardar um número com vírgula (como 1,37 m/s), o método usado na prática de sala (`encode_ieee`) divide o número em dois registradores. Foi o método adotado.
- **Contadores até 65.535.** A faixa pensada no começo era de 0 a 100.000, mas esse valor não cabe em 16 bits. A faixa foi ajustada ao que o registrador comporta.
- **O que ficou de fora:** sensor de entrada, sensor de saída e resultado da inspeção. Eles obrigavam a acompanhar cada peça no tempo e geravam o problema dos pulsos de 0,5 s, que a tela (consultando a cada 2 s) quase nunca conseguiria ver.

## 6. O simulador: como a planta funciona

O simulador é uma classe pequena (`Planta`) com um método principal, o **passo** (`tick`). Cada passo representa cerca de 2 segundos de processo.

### 6.1 O que acontece em cada passo

**Com a esteira ligada:**

1. **Velocidade.** Varia pouco em relação ao passo anterior (sorteio com desvio de 0,1 m/s) e fica sempre entre 1,0 e 2,0 m/s.
2. **Temperatura.** Sobe 0,4 °C para cada m/s de velocidade. A 1,5 m/s, sobe 0,6 °C por passo.
3. **Produção.** Em cada passo, uma peça é produzida com probabilidade igual à velocidade dividida por 6. A 2 m/s isso dá cerca de 10 peças por minuto. Com a velocidade média de 1,5 m/s, são cerca de 7,5 peças por minuto.
4. **Classificação.** Cada peça produzida é aprovada com 95% de chance e rejeitada com 5%. O total sobe junto com exatamente um dos dois contadores, e por isso a relação total = aprovadas + rejeitadas nunca quebra.

**Com a esteira desligada:**

1. A velocidade vai a zero.
2. A temperatura cai 0,5 °C por passo.

**Sempre:** a temperatura fica entre 25 e 110 °C (começa em 30 °C), e os contadores param em 65.535.

### 6.2 Por que a velocidade varia aos poucos

Na primeira versão a velocidade era sorteada do zero a cada leitura (qualquer valor entre 1 e 2). O gráfico ficava com ruído, com saltos que uma esteira real não faz. Com a variação pequena de um passo para o outro, o gráfico mostra uma curva contínua. O efeito colateral é que a velocidade fica um tempo colada nos limites de 1,0 e 2,0, o que aparece como trechos retos.

Ao religar a esteira, a velocidade recomeça em 1,5 m/s.

### 6.3 Números de calibração

Medidos em simulação:

| Situação | Resultado |
|---|---|
| Esteira sempre ligada, partindo de 30 °C | Chega a 80 °C em cerca de 2,8 minutos e a 100 °C em cerca de 3,9 minutos |
| Esfriamento de 100 °C a 70 °C, com a esteira desligada | Cerca de 2 minutos |
| Produção média | Cerca de 7,5 peças por minuto |
| Taxa de rejeição | Cerca de 5% (5,04% em uma amostra grande) |

Esses tempos foram escolhidos de propósito: o ciclo completo (aquece, alarme em 80 °C, desliga em 100 °C, esfria, religa) cabe nos 20 minutos de apresentação.

### 6.4 O que o simulador não faz

Ele **não decide nada**. Não liga nem desliga a esteira, não gera alarmes e não aplica regras. Ele só obedece ao comando de ligar ou desligar que recebe. Isso segue a orientação do professor de que as regras ficam fora do simulador.

## 7. O servidor Modbus

O servidor segue a estrutura da prática de sala (uma classe, `ModbusServer` sem bloquear, números reais com `encode_ieee`), com **uma diferença exigida pelo enunciado**: na prática, os valores eram gerados por um laço com pausa. No projeto, não existe laço.

**Como a planta avança só quando é lida.** O servidor tem um "tratador" que intercepta a leitura dos registradores. Cada leitura do bloco (endereço 0, sete registradores) faz a planta avançar um passo e publica os novos valores antes de responder.

Regras do servidor:

- Quem lê precisa pedir o **bloco inteiro em uma só requisição.** Duas requisições separadas fariam a planta avançar duas vezes.
- Ler só o comando da esteira, ou um endereço fora do bloco, **não** avança a planta.
- Escrever no comando da esteira liga ou desliga a planta. Escrever nos registradores de valores é **recusado**, porque eles são variáveis do processo.
- Um trava (lock) evita que duas conexões avancem a planta ao mesmo tempo.
- Porta usada: 5020.

### Erros da prática de sala que foram evitados

Ao estudar o código da prática, apareceram problemas que não foram copiados: o mapa de endereços do cliente estava deslocado em relação ao do servidor (a "pressão" lida era metade da temperatura), o cliente lia 1 registrador onde o número ocupa 2, os valores que não eram inteiros eram truncados e a verificação de valores vazios testava as chaves do dicionário em vez dos valores.

## 8. O web service e o banco de dados

### 8.1 Endpoints

| Endpoint | O que faz | Avança a planta? |
|---|---|---|
| `GET /ler_variaveis` | Lê o Modbus, grava a amostra, aplica as regras e devolve as seis variáveis | **Sim** |
| `GET /listar_amostras` | Últimas amostras do banco, em ordem de tempo | Não |
| `GET /listar_alarmes` | Histórico de alarmes | Não |
| `GET /alarmes_ativos` | Alarmes ativos agora, com nível e mensagem | Não |
| `POST /comandar_esteira` | Liga ou desliga a esteira | Não |

O padrão de código segue os exemplos do professor: modelos Pydantic, uma classe de acesso ao banco com uma conexão aberta e fechada por operação, um script separado para criar o banco e erros devolvidos como `{"Erro": "..."}`.

### 8.2 O banco

| Tabela | O que guarda |
|---|---|
| `amostra` | Data e hora, estado da esteira, velocidade, temperatura, total, aprovadas e rejeitadas. **Uma linha por chamada de `/ler_variaveis`** |
| `alarme` | Data e hora, nome do alarme, nível (crítico, aviso ou informativo), evento (ativado ou normalizado) e a mensagem |

O banco fica em `dados/planta.db` e é criado pelo script `run_create_db`. Ele não vai para o Git.

### 8.3 Dois modos de operação

Uma variável de ambiente, `MODO`, escolhe quem aplica as regras:

| Modo | Quem aplica as regras | Quando usar |
|---|---|---|
| `streamlit` (padrão) | O próprio web service | Demonstração da IHM Streamlit |
| `scada` | Ninguém no web service; as regras ficam no ScadaBR | Demonstração da IHM ScadaBR |

Assim as duas IHMs nunca brigam pelo comando da esteira.

### 8.4 Proteções do web service

- **Uma trava** envolve o conjunto "ler, aplicar regras e gravar", porque as consultas chegam em threads diferentes.
- **Recuperação do estado.** A memória das regras vive na memória do processo. Se a API reiniciasse com a esteira desligada pela proteção, ela esqueceria o motivo e a esteira nunca mais religaria (isso aconteceu na prática, seção 15). Hoje, na primeira leitura depois de um início, a API reconstrói essa memória a partir do banco.
- **Sem recarga automática.** A API não reinicia mais ao salvar arquivos, para evitar o problema acima durante uma demonstração.
- **Falha do Modbus não derruba a API.** Ela responde com um erro e volta a funcionar sozinha quando o servidor Modbus volta.

## 9. As regras de automação

### 9.1 As cinco regras

| # | Regra | O que acontece |
|---|---|---|
| 1 | Temperatura acima de 80 °C | Alarme de **aviso** |
| 2 | Temperatura acima de 100 °C | A esteira é **desligada** e o alarme **crítico** fica ativo |
| 3 | Esteira desligada pela proteção e temperatura abaixo de 70 °C | A esteira **religa sozinha** |
| 4 | Esteira desligada | Alarme **informativo** de esteira parada |
| 5 | Taxa de rejeição acima de 10%, com pelo menos 20 peças | Alarme de **aviso** |

### 9.2 Como a lógica funciona

**Histerese.** Se a esteira desligasse e ligasse no mesmo limite, ela ficaria "tremendo" ao redor dos 100 °C. Por isso a esteira desliga em 100 °C e só religa abaixo de 70 °C. Entre 70 e 100 ela fica parada. O alarme de 80 °C também tem margem: liga acima de 80 e só some abaixo de 78.

**Memória das regras.** O conjunto de regras guarda duas coisas:

- quais alarmes estão ativos agora;
- se a esteira foi desligada **pela proteção de temperatura** (e não por um operador).

Com a memória de alarmes, o sistema só registra no banco quando um alarme **muda de estado** (ativado ou normalizado). Sem isso, a mesma linha seria gravada a cada 2 segundos.

**Por que lembrar o motivo do desligamento.** A regra 3 só religa a esteira se foi a proteção que a desligou. Se um operador desligar a esteira de propósito, ela não pode religar sozinha só porque a temperatura está baixa.

**O alarme crítico dura até a esteira religar.** No começo, o alarme crítico existia só enquanto a temperatura estava acima de 100 °C, e sumia em 2 segundos, mesmo com a esteira parada por mais 2 minutos. Agora ele fica ativo até a esteira voltar. Por isso a mensagem é "Proteção de temperatura atuou: esteira desligada até esfriar abaixo de 70 °C", e não "temperatura acima de 100 °C".

**Alarmes se acumulam.** Acima de 100 °C aparecem juntos o crítico, o aviso de 80 °C e, na leitura seguinte, o informativo de esteira parada. É intencional. A ordem na tela resolve a prioridade.

**Comando do operador.** Quando o operador liga ou desliga pela IHM, a memória de "desligada pela proteção" é apagada. A regra não desfaz a decisão dele.

**Proteção contra memória velha.** Se o servidor Modbus for reiniciado e a planta nascer ligada, a regra descarta a memória antiga. Sem isso, o sistema desligaria a planta nova por um instante ou deixaria o alarme crítico preso.

### 9.3 A linha do tempo de uma proteção

Medida em simulação (momento do desligamento = 0 s):

| Momento | Temperatura | O que aparece |
|---|---|---|
| 0 s | 100,4 °C | Crítico e aviso de 80 °C; a esteira recebe o comando de desligar |
| 2 s | 99,9 °C | Crítico, aviso e esteira parada |
| 90 s | 77,9 °C | Crítico e esteira parada (o aviso de 80 °C já normalizou) |
| 122 s | 69,9 °C | A esteira religa. Os alarmes somem |

### 9.4 Onde as regras ficam em cada modo

| Modo | Onde |
|---|---|
| Streamlit | No web service (`api/regras.py`) |
| ScadaBR | Dentro do ScadaBR, com detectores de evento, pontos calculados e scripts (seção 12) |

## 10. IHM Streamlit

### 10.1 O que a tela tem

De cima para baixo:

1. **Alarmes ativos**, em ordem de prioridade (crítico, aviso, informativo).
2. **Variáveis do processo:** seis cartões iguais, em duas linhas de três. Cada cartão tem o **valor atual em destaque**, uma **barra com escala** (o gráfico do valor atual que o enunciado pede), o **gráfico histórico** e uma linha de legenda.
3. **Comando da esteira:** estado atual e um botão de ligar ou desligar.
4. **Histórico de alarmes:** tabela.
5. **Dados das amostras:** tabela expansível.
6. **Assistente virtual:** chat.

A barra lateral tem a atualização automática (ligada por padrão), o intervalo (de 1 a 10 s, padrão 2 s), o número de pontos do histórico (de 20 a 500, padrão 100) e o botão "Atualizar agora".

### 10.2 Como a tela se atualiza

A atualização automática usa um recurso do Streamlit que reexecuta **só o painel** a cada N segundos (`st.fragment` com `run_every`). O exemplo da disciplina usava uma pausa seguida de reexecução da página inteira. A escolha foi feita para o chat não ser reexecutado a cada 2 segundos.

### 10.3 Tratamento de falhas

| Situação | O que a tela faz |
|---|---|
| Web service fora do ar, com dados já carregados | Faixa de erro, mantém os últimos valores e marca a leitura como "desatualizada" |
| Web service fora do ar, sem dados | Faixa de erro e "Aguardando a primeira leitura" |
| Servidor Modbus fora | Mesma faixa de erro, com a mensagem da API |
| Falha ao consultar alarmes ou histórico | Mensagem curta na própria seção, sem derrubar a tela |

### 10.4 Visual

Tema cinza neutro. Cinza-ardósia para os valores normais. Âmbar e vermelho só para temperatura anormal e alarmes. A IHM tem uma paleta para o tema claro e outra para o escuro, e escolhe a do tema ativo no navegador. Os números dos cartões usam o formato brasileiro (`1,37 m/s`, `1.234 peças`).

O primeiro teste em tela mostrou números cortados nos gráficos, rótulos de eixo cortados e cartões de alturas diferentes. Tudo foi corrigido (o número saiu de dentro do gráfico, as margens cresceram e todos os cartões ganharam uma legenda).

## 11. Assistente virtual

**O que faz.** Responde, em linguagem natural, perguntas sobre os dados do banco: "qual foi a maior temperatura?", "quantas vezes a esteira parou e por quê?", "qual a taxa de rejeição?". Ele só consulta e não comanda a planta.

**Como funciona.**

1. Busca no web service as últimas 1.500 amostras, os alarmes e os alarmes ativos.
2. Calcula, em Python, um **resumo com os números prontos**: período, última leitura, produção, temperatura mínima, máxima e média, paradas da esteira (e a causa de cada uma), alarmes e as últimas 30 amostras.
3. Envia ao modelo de IA (Gemini, pelo endpoint compatível com a biblioteca OpenAI) o resumo, as últimas 6 mensagens do chat e a pergunta.
4. Mostra a resposta. Um expansor exibe exatamente o que foi enviado ao modelo.

**Por que o resumo é calculado em Python.** O exemplo da disciplina envia todas as linhas ao modelo. Modelos de linguagem erram contas sobre listas longas. Com o número já calculado, o modelo só precisa citá-lo. O contexto também fica pequeno (cerca de 3.500 caracteres).

**Execução atual.** Reiniciar o servidor Modbus zera a planta, mas o banco guarda tudo. O resumo considera só o trecho depois do último reinício (detectado por queda no total de peças ou por queda brusca de temperatura).

**Regras de resposta do modelo.** Responder só com base nos dados, não inventar, dizer quando não há dados suficientes, citar números e horários, não comandar a planta.

**Segurança.** A chave da IA fica no arquivo `.env`, que não vai para o Git (o repositório é público).

**Estado.** Funcionando, conforme informado pelo aluno com a chave configurada.

## 12. IHM ScadaBR (em andamento)

Esta parte foi desenvolvida pelo aluno no ScadaBR. O que se sabe e o que foi planejado:

**Leitura.** Um data source do tipo HTTP Retriever consulta o web service, com o modo `scada` ligado. Cada ponto extrai o seu valor da resposta por uma expressão regular. O JSON deve ser simples, só com números e chaves.

**Comando.** O HTTP Retriever só lê. Para o comando da esteira, o ScadaBR tem **scripts** que podem fazer uma chamada HTTP. Os scripts do aluno são `Ligar_Esteira`, `Desligar_Esteira`, `Desligar_Termico` e `Religar_Automatico`. O `Desligar_Termico` faz um POST em `/comandar_esteira` com `ligada: false`; presume-se que os demais sigam o mesmo modelo.

**Memória da proteção.** O ScadaBR não tem a memória "desligada pela proteção" que a API tem. Ela foi reproduzida com um ponto próprio (`DP_165286`), que o script `Desligar_Termico` marca e o `Religar_Automatico` desmarca.

**Regras no ScadaBR (planejadas).**

| Regra | Recurso previsto |
|---|---|
| Aviso a 80 °C | Detector de limite alto na temperatura |
| Desligar a 100 °C e alarme crítico | Detector de limite alto, com o script `Desligar_Termico` |
| Religar abaixo de 70 °C | Ponto calculado e detector, com o script `Religar_Automatico` |
| Esteira parada | Detector de estado binário |
| Rejeição acima de 10% | Ponto calculado com a taxa e detector de limite alto |

**Dois detalhes que apareceram nos scripts:**

- O objeto "Comandos para Datapoints" recebe o nome mostrado na coluna "Var" da tela do script (por exemplo `val_2`), e o código precisa usar exatamente esse nome.
- A função `writeDataPoint(xid, valor)` recebe o valor como **texto** (`"true"` ou `"false"`). Se o ponto não for gravável, ou se o usuário do script não tiver permissão, ela gera erro. Se o identificador não existir, ela não faz nada, sem avisar.

**Estado.** Eu validei os scripts num motor JavaScript equivalente ao do ScadaBR (Rhino), contra a API real, mas **não dentro do ScadaBR**. A montagem dos pontos, dos detectores e das visões gráficas depende do ambiente do aluno.

**Entrega.** O enunciado pede os arquivos exportados do ScadaBR dentro da pasta compactada.

## 13. Onde a norma ISA-101 aparece

Esta é a interpretação adotada. Confirme com o professor se bate com a dele.

| Princípio | Como foi aplicado |
|---|---|
| Fundo neutro e baixo contraste | Tema cinza claro, sem gradientes, sombras ou decoração |
| Cor só para condição anormal | Cinza-ardósia para o normal; âmbar e vermelho só para temperatura acima de 80 e 100 °C e para alarmes |
| Prioridade de alarmes | Três níveis, em ordem na tela, com o crítico no topo |
| Alarme sem depender só da cor | Rótulo em texto e ícone |
| Posição e formato consistentes | Seis cartões iguais, sempre na mesma ordem |
| Valor numérico mais indicador analógico | Número em destaque e barra com escala, sem ponteiro |
| Contexto de tendência | Histórico com as linhas de 80 e 100 °C |
| Qualidade do dado | Leitura marcada como "desatualizada" quando a comunicação cai |
| Comandos separados dos indicadores | Seção própria para o comando |

**Não implementado:** navegação entre telas (a IHM tem uma tela só), confirmação antes de um comando crítico, reconhecimento de alarme pelo operador e alarme sonoro.

## 14. Como o projeto mudou ao longo do caminho

O projeto começou mais ambicioso e foi simplificado depois da conversa com o professor.

| Assunto | Versão inicial | Versão atual | Motivo |
|---|---|---|---|
| Variáveis | 9 | 6 | Cortar o que exigia acompanhar cada peça |
| Peças | Rastreadas uma a uma, com identificador | Contadas por probabilidade | O foco é a integração, não o simulador |
| Sensores de entrada e saída | Pulsos de 0,5 s | Removidos | Uma tela que consulta a cada 2 s quase nunca veria um pulso de 0,5 s |
| Velocidade | Faixas sorteadas a cada 30 s e valores a cada 10 s | Passeio aleatório entre 1,0 e 2,0 m/s | Mais simples e com curva mais natural |
| Temperatura | Taxas diferentes por faixa de velocidade | Um coeficiente único | Mais simples, e o ciclo cabe nos 20 minutos |
| Tempo da simulação | Contínuo, com eventos em ordem cronológica | Um passo por leitura | O enunciado pede valores gerados só na requisição |
| Alarme de obstrução | Previsto | Removido | Era inalcançável (a peça nunca passava de 30 s) |
| Regras | 9, dentro do simulador | 5, fora do simulador | Orientação do professor |
| Referência de tempo | Relógio do simulador | Ritmo da consulta da IHM | A periodicidade fica na IHM, como o enunciado pede |
| Contador máximo | 100.000 | 65.535 | Um registrador Modbus tem 16 bits |
| Alarme crítico | Só com a temperatura acima de 100 °C | Dura até a esteira religar | Evitar um alarme crítico que some com a esteira ainda parada |

Em um dos momentos, a ideia de manter a janela de 0,5 s para os sensores e capturar os pulsos por eventos foi trocada por uma janela de 2,5 s (maior que o período de consulta). Depois o sensor inteiro saiu do projeto.

## 15. Problemas encontrados e como foram resolvidos

| Problema | Causa | Solução |
|---|---|---|
| O servidor Modbus se recusava a subir | O método `start()` da biblioteca não devolve valor, e o código testava esse retorno | Tratar a exceção de rede |
| Erro "No module named" ao rodar os arquivos | Rodar direto pelo botão de play perde a raiz do projeto | Rodar com `python -m pacote.modulo` a partir da raiz |
| A esteira desligou por temperatura e nunca religou | A API reiniciou (a recarga automática reiniciava ao salvar arquivos) e perdeu a memória da proteção | Desligar a recarga e recuperar a memória do banco |
| Alarmes ativos eram gravados de novo após o reinício | Mesma causa | Recuperação dos alarmes ativos pelo último evento gravado |
| Alarme crítico sumia em 2 s | Condição só de temperatura acima de 100 °C | Condição inclui "desligada pela proteção" |
| Alarme crítico preso após reiniciar só o Modbus | A memória antiga continuava valendo com a planta nova | Zerar a memória se a esteira está ligada com temperatura normal |
| Números cortados nos gráficos | O número era desenhado dentro do gráfico, em tamanho fixo | O número passou para um componente do Streamlit |
| Gráficos claros sobre página escura | O tema do arquivo de configuração não foi lido | Duas paletas, escolhidas pelo tema ativo |
| Erro ao reexecutar o painel após o comando | O recurso de reexecução parcial só vale dentro do fragmento | Recuo para a reexecução completa |
| Botão "Limpar conversa" só aparecia depois | Era desenhado antes de a pergunta ser processada | Movido para depois |
| Erro no script do ScadaBR | Nome da variável de contexto errado (`var_2` no lugar de `val_2`) | Usar o nome da coluna "Var" |

## 16. O que foi testado 

### Testado

- **Simulador:** calibração (tempos até 80 e 100 °C, produção, taxa de rejeição), invariantes (total = aprovadas + rejeitadas, limites das faixas) e repetibilidade com semente fixa.
- **Servidor Modbus:** um passo por leitura de bloco, leitura de comando sem avançar, comando da esteira, recusa de escrita nos registradores e porta ocupada.
- **Web service:** ciclo completo de proteção (desliga e religa), alarmes gravados uma vez por mudança, comando do operador, falha e volta do Modbus, reinício da API com e sem a esteira parada por temperatura.
- **IHM Streamlit:** execução sem erros, formatação dos valores, aviso e crítico em tela, queda do web service, comando e chat (com um modelo simulado).
- **Assistente:** o contexto com dados reais da API e em casos limite, e a chamada da biblioteca contra um servidor local que imita o endpoint.
- **Scripts do ScadaBR:** no motor Rhino, contra a API real, nos casos de sucesso, de Modbus fora e de API fora.


## 17. Como executar

Na raiz do projeto, com o ambiente virtual ativo:

```
pip install -r requirements.txt           (ou as bibliotecas listadas na documentação)
python -m api.run_create_db               (só na primeira vez)

python -m simulador.servidor_modbus       (terminal 1)
python -m api.main                        (terminal 2)
streamlit run ihm_streamlit/app.py        (terminal 3)
```

Para a demonstração com o ScadaBR, suba a API em modo `scada` (`set MODO=scada` no `cmd`) e use o ScadaBR no lugar do Streamlit. As duas IHMs não rodam ao mesmo tempo.

**Antes de apresentar:**

- Apague `dados/planta.db`, rode `python -m api.run_create_db` de novo e reinicie o servidor Modbus, para o histórico começar limpo (pare a API antes de apagar o banco).
- Use uma aba só do navegador. Cada aba aberta avança a planta.
- Não salve arquivos do projeto com a API rodando.
- Se reiniciar o servidor Modbus, reinicie a API junto.

## 18. Estrutura de pastas

```
Trabalho-ISA---IHM/
├── config.py                  # endereços Modbus, portas, caminho do banco e MODO
├── requirements.txt
├── .env.example               # modelo do .env (a chave fica no .env, fora do Git)
├── .gitignore
├── .streamlit/config.toml     # tema da IHM
├── simulador/
│   ├── planta.py              # a planta e o passo da simulação
│   ├── servidor_modbus.py     # servidor Modbus, planta avança a cada leitura
│   └── cliente_teste.py       # cliente para testar o servidor sozinho
├── api/
│   ├── main.py                # endpoints do FastAPI
│   ├── modbus_client.py       # leitura e comando no Modbus
│   ├── planta_dao.py          # acesso ao SQLite
│   ├── regras.py              # as regras de automação
│   └── run_create_db.py       # cria o banco
├── ihm_streamlit/
│   ├── app.py                 # a tela
│   ├── api_client.py          # pedidos HTTP ao web service
│   ├── graficos.py            # gráficos de valor atual e histórico
│   ├── parametros.py          # cores, limites e ajustes
│   ├── assistente.py          # fluxo do assistente
│   ├── analise_dados.py       # resumo dos dados para a IA
│   └── llm.py                 # chamada ao modelo de IA
├── scadabr/                   # scripts e exportação do ScadaBR
├── dados/                     # banco SQLite (gerado na execução)
└── docs/                      # documentação
```

## 19. Pontos para a apresentação

### Mensagens principais

1. **Arquitetura em camadas.** Modbus, web service com banco e IHM. As duas IHMs usam o mesmo web service.
2. **Valores gerados só na requisição.** Cada leitura do Modbus avança a planta um passo. Não há relógio rodando sozinho.
3. **Regras fora do simulador.** No web service (Streamlit) ou no ScadaBR, como o professor definiu.
4. **Dados persistidos.** Toda amostra e todo evento de alarme ficam no SQLite, com data e hora.
5. **Decisões de simplificação.** O foco é a integração, e o simulador foi mantido pequeno.


## Glossário

| Termo | Significado |
|---|---|
| **IHM** | Interface Homem-Máquina: a tela que o operador usa para ver e comandar a planta |
| **ISA-101** | Norma de projeto de interfaces para sistemas de automação |
| **Modbus TCP** | Protocolo industrial de comunicação, aqui usado para o servidor oferecer os valores da planta |
| **Coil** | Posição do Modbus que guarda um valor ligado ou desligado (aqui, o estado da esteira) |
| **Registrador (holding)** | Posição do Modbus que guarda um número de 16 bits |
| **FastAPI** | Biblioteca Python para criar o web service |
| **SQLite** | Banco de dados em um único arquivo |
| **Passo (tick)** | Um avanço da simulação, de cerca de 2 segundos de processo |
| **Histerese** | Usar limites diferentes para ligar e desligar, para evitar oscilação |
| **Fragmento** | Parte da tela do Streamlit que se atualiza sozinha, sem recarregar a página inteira |
| **Event detector** | Recurso do ScadaBR que reconhece uma condição (por exemplo, valor acima de um limite) |
| **Meta data point** | Ponto do ScadaBR calculado a partir de outros pontos |

## Mapa dos documentos

| Documento | Conteúdo |
|---|---|
| `Panorama_Geral_Projeto.md` | Este documento: visão completa e escolhas |
| `IHM_Streamlit_Documentacao.md` | Detalhes da IHM Streamlit: design, seções, testes e checklist |
| `Auditoria_Mudancas_Projeto_ISA.md` | Primeiro registro das mudanças (parcialmente desatualizado) |
