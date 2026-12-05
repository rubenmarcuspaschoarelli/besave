# BSV-72 · Captura web: rodada que trava termina sozinha, com aviso e com o último passo no log

**Papel:** Python (stdlib + `oracledb`) · **Pasta:** `tools/capture-web-apoio/` (+ `tools/tests/test_web_*.py`) ·
**Roda em:** PC do dono · **Depende de:** BSV-71 (em `main`). Lições 14, 28, 29, 31

## Contexto
A rodada agendada das 17:00 de 04/12 parou depois de gravar 4 ofertas. O log não tem nenhuma linha entre 17:02:11 e o
fim, que veio às ~17:30 pelo limite de 30 min da tarefa (`LastTaskResult` 0x41306, tarefa encerrada à força). O
Windows mata o processo, então:
- não sai resumo, nem `[meta]`, nem aviso no Telegram: só se soube olhando o log;
- `vistas.json` não é gravado (as ofertas gravadas voltam como `vista_oferta` na rodada seguinte; nada duplica);
- nada mostra **em qual passo** a rodada parou.

Não houve suspensão nem desligamento da máquina. A rodada anterior (12:00) e a seguinte rodaram normais.

O que o código tem hoje:
- **HTTP:** `timeout=20` do `urllib`, que vale **por operação de socket** (conectar, cada leitura). Um servidor que
  manda bytes devagar segura a requisição sem limite total.
- **Oracle** (`banco.py`, modo thick no PC): nenhum tempo-limite. `oracledb.connect` sem limite de conexão e as
  chamadas (`ja_vista`, `gravar`) sem `call_timeout`. Rede que some sem `RST` (pacote descartado) deixa a chamada
  esperando para sempre: o mesmo padrão da lição 31.
- **Rodada:** sem prazo próprio; quem encerra é o limite da tarefa (`agendar.ps1`, 30 min).

A causa da travada de 04/12 não está provada. Esta spec não depende dela: qualquer passo que trave passa a ter limite,
e a próxima travada mostra onde foi.

## Saídas
1. **Tempo-limite no Oracle.**
   - `call_timeout` na conexão (`Connection.call_timeout`, em ms), chave `db.call_timeout_s` (padrão **30**).
   - Tempo-limite na abertura da conexão, chave `db.conectar_timeout_s` (padrão **20**), pelo meio que o modo **thick**
     aceita (o PC usa thick). Verificar na documentação do `python-oracledb` 4.0.2 qual parâmetro vale em thick e em
     thin (regra 8); se em thick só der pelo descritor/Easy Connect, a spec aceita isso, e o README diz como.
   - Estouro do `call_timeout` (códigos verificados na documentação: em thin `DPY-4024`; em thick `DPI-1067`) =
     **erro de conexão**: a conexão é fechada e reaberta, nunca reutilizada.
   - `ja_vista` com estouro: reconecta e repete uma vez, como hoje; de novo → `BancoFora`, como hoje.
   - `gravar` com estouro: **não repete** o INSERT (o COMMIT pode ter acontecido). A oferta sai com o descarte
     `banco_timeout` (não permanente: não grava no estado local), a conexão é reaberta e a rodada segue. Se o COMMIT
     tinha acontecido, a rodada seguinte a descarta como `vista_fila`/`vista_oferta`. Dois `banco_timeout` seguidos
     na rodada → `BancoFora` (rodada interrompida, mensagem de banco fora de hoje).
2. **Limite total por requisição HTTP.** Cada requisição tem um prazo total de `http_total_s` (padrão **60**),
   além do `timeout` por operação. O corpo é lido em blocos e a leitura para ao passar do prazo. Estouro = falha
   de rede da tentativa (mesma regra de hoje: uma repetição, depois `SemResposta`).
3. **Prazo da rodada.** Chave `prazo_rodada_min` (padrão **25**, abaixo dos 30 da tarefa).
   - Conferido **antes de cada turno** e antes de cada oferta: passou do prazo → a rodada para de pedir e de gravar,
     e o fim é o de uma rodada normal: resumo, `[meta]`, `vistas.json`, `pausas.json`, `rodada encerrada`.
   - As ofertas lidas e não avaliadas entram em `nao_avaliadas` no resumo, fechando a conta.
   - Mensagem no Telegram, na mensagem única da rodada (Saída 7 da BSV-66), com o texto inteiro:
     `Captura web: rodada parou no prazo de 25 min (último passo: <passo>). Gravadas N oferta(s).`
     Se houver outros problemas, eles vêm na mesma mensagem, depois do prazo.
   - Um passo só (uma requisição ou uma chamada ao banco) não passa do prazo por mais que o próprio limite
     (Saídas 1 e 2): 25 min + 60 s < 30 min.
4. **Rodada interrompida por fora.** Arquivo `estado/rodada.em_curso` (JSON pequeno):
   - criado no início da rodada, com a hora de início;
   - regravado a **cada passo** com o passo atual: tipo (`http` ou `banco`), site, rótulo do menu ou `sitemap`, e a
     hora. Nada de URL completa, id de oferta da origem, slug, SQL, DSN ou segredo;
   - apagado no fim normal, inclusive no fim pelo prazo (Saída 3) e no `BancoFora`.
   - Se a rodada começa e o arquivo existe, a anterior foi morta por fora. A rodada avisa no Telegram, uma vez, antes
     de começar, com o texto inteiro:
     `Captura web: a rodada de <dd/mm hh:mm> não terminou (último passo às <hh:mm:ss>: <passo>).`
     Depois segue normal. Horas em Brasília (offset fixo -03:00).
   - Arquivo ilegível = aviso com `último passo desconhecido`, sem quebrar a rodada.
   - `--simular` não cria nem lê o arquivo.
5. **Passo no log.** Cada requisição e cada chamada ao banco escrevem uma linha `DEBUG` com o passo (mesmo formato da
   Saída 4). O nível do log continua `INFO`; a chave `log_debug: true` liga o `DEBUG` para investigar. O README diz
   quando usar.
6. **Config e README.**
   - `config.example.json` com `prazo_rodada_min`, `http_total_s`, `db.call_timeout_s`, `db.conectar_timeout_s` e
     `log_debug`. Valor inválido = padrão com WARN, como as outras chaves.
   - Validação: `prazo_rodada_min` + `http_total_s`/60 tem de ficar abaixo do limite da tarefa (30); se não ficar,
     WARN e o padrão.
   - README: os quatro limites, as duas mensagens novas, o arquivo `rodada.em_curso` (não apagar à mão com rodada em
     curso) e o descarte `banco_timeout`.

## Regras
1. O limite da tarefa no `agendar.ps1` (30 min) não muda; o programa termina antes dele.
2. Sem retry novo além dos desta spec; o INSERT nunca é repetido depois de um estouro.
3. Sem dependência nova; sem thread de vigia que mate o processo: os limites são do driver, do socket e do laço.
4. Nada de segredo, DSN, URL de afiliado ou perfil da vitrine `/social/` no log, no `rodada.em_curso` ou na mensagem.
5. Teste de linha e de mensagem compara o texto inteiro (lição 14). Testes sem rede, sem banco e com relógio simulado.

## Fora de escopo
- Descobrir a causa da travada de 04/12 (a Saída 4 mostra a próxima).
- Robô das lojas e robôs da inst1; horários e limite do agendamento; Promobit.

## Critério de aceite
- Testes, derivados das Saídas:
  - Oracle: `call_timeout` aplicado com o valor da config (ms); estouro em `ja_vista` reconecta e repete uma vez;
    estouro em `gravar` não repete o INSERT (contagem de `execute` comparada), conta `banco_timeout`, reabre a conexão
    e a rodada segue; dois `banco_timeout` seguidos → `BancoFora` e mensagem de banco fora inteira;
  - HTTP: corpo que chega devagar além de `http_total_s` → falha da tentativa, uma repetição, `SemResposta`;
    corpo que chega dentro do prazo → lido inteiro;
  - prazo: relógio simulado passa de 25 min no meio da rodada → nenhuma requisição nem gravação depois, resumo com
    `nao_avaliadas` fechando a conta, `[meta]`, `vistas.json` gravado e a mensagem inteira da Saída 3; 24:59 → segue;
  - `rodada.em_curso`: criado no início, com o passo atualizado a cada requisição e chamada ao banco; apagado no fim
    normal, no fim pelo prazo e no `BancoFora`; existente no início → aviso inteiro da Saída 4 antes da primeira
    requisição; ilegível → `último passo desconhecido`; nenhum segredo, URL ou slug no arquivo; `--simular` não toca;
  - config: valores inválidos e soma acima de 30 → padrão com WARN;
  - mutantes: `gravar` repetindo o INSERT; prazo conferido só entre turnos e não antes de cada oferta; `>` no lugar
    de `>=` no prazo; `rodada.em_curso` não apagado no fim pelo prazo; leitura HTTP sem o prazo total;
    `call_timeout` em segundos em vez de ms.
- `pytest` e `ruff check` do job `tools` verdes.
- **Real (dono, PC, branch da PR; bloqueia o merge)**, com a falha real (lição 29):
  1. **Banco que some sem resposta:** no meio de uma rodada manual, uma regra do Firewall do Windows bloqueia a saída
     para a porta do Oracle (descarta pacote, reproduz a travada). Esperado: estouro em ≤ `call_timeout_s`,
     `banco_timeout`/reconexão no log, rodada termina por conta própria com resumo e mensagem. Regra removida em
     seguida; o print mostra a regra antes e depois (sem IP).
  2. **Prazo:** uma rodada manual com `prazo_rodada_min: 2` → fim pelo prazo com a mensagem da Saída 3 no Telegram;
     a rodada seguinte, sem aviso de interrompida.
  3. **Morta por fora:** encerrar a tarefa no Agendador no meio de uma rodada; a rodada seguinte manda o aviso da
     Saída 4 com o último passo.
  4. A rodada agendada seguinte com a branch, normal: `[meta]` dos dois sites e nenhum aviso.
  5. Evidência redigida (regra 11): sem caminho com usuário, IP, DSN, token ou chat_id.

## Definition of done
PR para `develop` com código, testes, README, `config.example.json`, `validation.md` do Verifier independente (sensor de
discriminação) e evidência redigida. O resumo da PR propõe uma decisão para `docs/DECISOES.md`: todo robô do PC com
tempo-limite no banco e prazo da rodada abaixo do limite da tarefa, e o arquivo de passo em curso para travadas.
