# Auditoria de mudanças do projeto: IHM para linha de esteira

Disciplina: Integração de Sistemas de Automação (IFES)
Aluno: Davi Ferreira Rebouças Bodeiro
Entrega e apresentação: 09/12/2026 (até 20 min, individual, 65 pontos)
Documento criado em: 26/11/2026

Este arquivo registra o que mudou em relação à especificação revisada de 24/11/2026, depois do alinhamento com o professor. Em caso de divergência, este documento vale mais que a especificação anterior.

---

## 1. Orientações do professor

1. O foco do trabalho é a integração entre os serviços. A modelagem do simulador deve ser simples.
2. As regras de automação ficam fora do simulador:
   - IHM Streamlit: as regras ficam no web service (FastAPI).
   - IHM ScadaBR: as regras ficam no próprio ScadaBR.
3. As duas IHMs não rodam ao mesmo tempo. Cada demonstração usa uma delas.

## 2. Arquitetura adotada

```
Servidor Modbus (simulador)  <->  FastAPI + SQLite  <->  Streamlit   (regras no FastAPI)
                                                    <->  ScadaBR     (regras no ScadaBR)
```

- O FastAPI é o único componente que se comunica com o servidor Modbus, nos dois modos.
- Cada IHM consulta a API em intervalo próprio (inicial: 2 s).
- O SQLite é gravado pelo FastAPI nos dois modos, com data e hora de cada amostra.
- O simulador só avança quando recebe uma leitura. Não existe laço independente.

## 3. Variáveis monitoradas (auditoria de dados)

Redução de 9 para 6 variáveis (o enunciado pede de 5 a 10).

| # | Variável | Tipo | Faixa | Unidade | Modbus | Escala no registrador | Origem do valor |
|---|---|---|---|---|---|---|---|
| 1 | Estado da esteira | BOOL | 0 ou 1 | - | coil 0 (leitura e escrita) | 0/1 | Comando externo (regras) |
| 2 | Velocidade da esteira | REAL | 0 a 2 | m/s | holding 0 | valor x 100 | Simulador |
| 3 | Temperatura do motor | REAL | 25 a 110 | °C | holding 1 | valor x 10 | Simulador |
| 4 | Produção total | INT | 0 a 100.000 | peças | holding 2 | 1:1 | Simulador |
| 5 | Peças aprovadas | INT | 0 a 100.000 | peças | holding 3 | 1:1 | Simulador |
| 6 | Peças rejeitadas | INT | 0 a 100.000 | peças | holding 4 | 1:1 | Simulador |

Relação mantida pelo simulador: produção total = aprovadas + rejeitadas.


## 4. Simulador

Cada leitura do bloco de registradores avança um passo de aproximadamente 2 s de processo.

- Esteira ligada:
  - velocidade sorteada entre 1,0 e 2,0 m/s;
  - temperatura sobe 0,4 x velocidade por passo;
  - uma peça é produzida com probabilidade velocidade/6 por passo (cerca de 10 peças/min a 2 m/s);
  - cada peça produzida é aprovada com 95% e rejeitada com 5% de probabilidade.
- Esteira desligada:
  - velocidade igual a 0;
  - temperatura cai 0,5 °C por passo.
- Temperatura limitada entre 25 e 110 °C. Inicial: 30 °C.
- O simulador não decide ligar nem desligar a esteira. Ele só obedece ao coil 0.

Os coeficientes (0,4 e 0,5) são provisórios e serão calibrados nos testes. Estimativa: 80 °C em cerca de 3 min e 100 °C em cerca de 4 min de operação contínua.

### Removido do simulador

- Rastreio individual de peças, posições e distâncias (12 m, 4 m e 8 m).
- Sorteio de faixa a cada 30 s e de velocidade a cada 10 s.
- Tabela de intervalos de entrada por faixa de velocidade.
- Modelo térmico por faixas de velocidade.
- Sensores com pulso ou janela de tempo.
- Alarme de obstrução.
- Passo fixo com acumulador, fila de eventos e lock de concorrência.
- Tabela de eventos de sensores.

## 5. Regras de automação

Estas regras ficam fora do simulador. Os limiares são propostos e podem ser ajustados.

| # | Regra | Streamlit (FastAPI) | ScadaBR |
|---|---|---|---|
| 1 | Temperatura > 80 °C: alarme de temperatura elevada | `if` no endpoint | Event detector de limite alto |
| 2 | Temperatura > 100 °C: desligar a esteira e gerar alarme crítico | API escreve 0 no coil 0 | A definir (ver seção 8) |
| 3 | Esteira desligada e temperatura < 70 °C: religar a esteira (histerese) | API escreve 1 no coil 0 | A definir (ver seção 8) |
| 4 | Esteira desligada: alarme de esteira parada | `if` no endpoint | Detector de estado binário |
| 5 | Rejeição > 10% com pelo menos 20 peças produzidas: alarme de qualidade | Cálculo no endpoint | Meta point + detector de limite alto |

Observações:
- O alarme é gravado apenas quando o estado muda, para não repetir a mesma linha a cada consulta.
- Os contadores (total, aprovadas, rejeitadas) são comportamento do processo e ficam no simulador.

## 6. Banco de dados SQLite

| Tabela | Campos | Uso |
|---|---|---|
| `amostras` | data/hora, estado da esteira, velocidade, temperatura, total, aprovadas, rejeitadas | Gráfico histórico das variáveis (nos dois modos) |
| `alarmes` | data/hora, regra, nível, mensagem | Modo Streamlit |

Estrutura provisória.

## 7. Requisitos de interface (mantidos)

- Valor atual e gráfico histórico para cada variável.
- Atualização periódica, inicialmente a cada 2 s.
- Indicação de estado da esteira, contadores de produção e alarmes.
- Princípios da ISA-101: fundo neutro, cor reservada para condição anormal, alarmes com prioridade.


## 8. Plano de execução

1. Servidor Modbus com o simulador (leitura avança um passo, coil 0 gravável).
2. FastAPI: leitura do Modbus, conversão de escalas, gravação no SQLite, endpoint de comando da esteira.
3. Regras no FastAPI.
4. IHM Streamlit (valores atuais, históricos, alarmes).
5. IHM ScadaBR e regras no supervisório, depois de conversar com o professor.
6. README, requirements, exportação do ScadaBR, testes e ensaio da apresentação.

## 9. Entregáveis

- Pasta compactada com os arquivos do projeto exportados do ScadaBR.
- Código do servidor Modbus e do simulador.
- Código do web service FastAPI e banco SQLite.
- Código da IHM Streamlit.
- README com instruções de execução.
- Apresentação de até 20 minutos.
