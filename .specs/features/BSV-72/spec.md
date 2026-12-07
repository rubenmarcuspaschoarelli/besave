# Spec BSV-72 · Captura web: tempo-limite no banco, prazo da rodada e aviso de rodada interrompida

**Feature:** `tools/capture-web-apoio/`
**Fonte:** `docs/specs/BSV-72.md`

## Assumptions

- PC usa modo thick; thin (AD-100) também deve funcionar. `call_timeout` disponível em ambos os modos (oracledb ≥ 2.x); `tcp_connect_timeout` disponível em thin; em thick, documenta em README.
- Erros de timeout Oracle: thin = `DPY-4024`, thick = `DPI-1067` (verificados na doc 4.0.2).
- Limite da tarefa no Agendador = 30 min; `prazo_rodada_min + http_total_s/60` deve ficar abaixo disso.
- `--simular` não cria nem lê `estado/rodada.em_curso`.

## Requirements

**REQ-01** WHEN `db.call_timeout_s` está na config, o sistema SHALL aplicar `Connection.call_timeout = call_timeout_s * 1000` (ms) em cada conexão Oracle recém-aberta.

**REQ-02** WHEN `db.conectar_timeout_s` está na config e o modo é thin, o sistema SHALL passar `tcp_connect_timeout` ao `oracledb.connect()`; em thick, o parâmetro não é passado e o README documenta a alternativa.

**REQ-03** WHEN `call_timeout` estoura numa chamada de `ja_vista`, o sistema SHALL reconectar e repetir uma vez; na segunda falha SHALL levantar `BancoFora`.

**REQ-04** WHEN `call_timeout` estoura numa chamada de `gravar`, o sistema SHALL NÃO repetir o INSERT, SHALL registrar descarte `banco_timeout` (não-permanente, não grava no estado local), SHALL reabrir a conexão e SHALL continuar a rodada.

**REQ-05** WHEN dois `banco_timeout` ocorrem consecutivamente em `gravar` na mesma rodada, o sistema SHALL levantar `BancoFora` com a mensagem de banco fora.

**REQ-06** WHEN o corpo de uma requisição HTTP demora mais de `http_total_s` segundos desde o início da requisição, o sistema SHALL tratar como falha de rede (OSError/TimeoutError), retry uma vez, depois levantar `SemResposta`.

**REQ-07** WHEN `prazo_rodada_min` minutos passam desde o início da rodada, verificado antes de cada turno e antes de cada oferta, o sistema SHALL parar de pedir e de gravar.

**REQ-08** WHEN a rodada para pelo prazo, o sistema SHALL completar o fim normal: resumo com `nao_avaliadas` fechando a conta, `[meta]`, gravar `vistas.json` e `pausas.json`, logar `rodada encerrada`.

**REQ-09** WHEN a rodada para pelo prazo, o sistema SHALL incluir na mensagem única do Telegram: `Captura web: rodada parou no prazo de <N> min (último passo: <passo>). Gravadas N oferta(s).`

**REQ-10** WHEN a rodada começa e `estado/rodada.em_curso` não existe e não é `--simular`, o sistema SHALL criar o arquivo com a hora de início (ISO 8601 BRT).

**REQ-11** WHEN cada passo (requisição HTTP ou chamada ao banco) é executado, o sistema SHALL regravar `rodada.em_curso` com tipo (`http`/`banco`), site, rótulo e hora; sem URL, id, slug, SQL, DSN ou segredo.

**REQ-12** WHEN a rodada termina normalmente (inclusive por prazo e BancoFora), o sistema SHALL apagar `rodada.em_curso`.

**REQ-13** WHEN a rodada começa e `estado/rodada.em_curso` existe, o sistema SHALL avisar no Telegram com o texto exato: `Captura web: a rodada de <dd/mm hh:mm> não terminou (último passo às <hh:mm:ss>: <passo>).`

**REQ-14** WHEN `rodada.em_curso` existe mas é ilegível, o aviso SHALL usar `último passo desconhecido`.

**REQ-15** WHEN `log_debug: true` está na config, o sistema SHALL habilitar nível DEBUG no logger.

**REQ-16** WHEN cada passo (requisição HTTP ou chamada ao banco) é executado, o sistema SHALL logar uma linha DEBUG com o passo no mesmo formato de REQ-11.

**REQ-17** WHEN valores inválidos ou `prazo_rodada_min + http_total_s/60 >= 30` são configurados, o sistema SHALL logar WARN e usar os padrões.

## Acceptance Criteria

**AC-01** `call_timeout` aplicado em ms com o valor da config; erros DPY-4024/DPI-1067 detectados como timeout.
**AC-02** Estouro em `ja_vista` reconecta e repete uma vez; segundo estouro → `BancoFora`.
**AC-03** Estouro em `gravar` não repete o INSERT (contagem de `execute` comparada); conta `banco_timeout`; reabre conexão; rodada segue.
**AC-04** Dois `banco_timeout` seguidos → `BancoFora` com mensagem de banco fora inteira.
**AC-05** Corpo HTTP lento além de `http_total_s` → falha da tentativa, uma repetição, `SemResposta`; corpo dentro do prazo → lido inteiro.
**AC-06** Relógio simulado passa de `prazo_rodada_min` min → nenhuma requisição nem gravação depois; resumo com `nao_avaliadas`, `[meta]`, `vistas.json` gravado; mensagem inteira da Saída 3.
**AC-07** 1 segundo antes do prazo → rodada segue.
**AC-08** `rodada.em_curso` criado no início (sem `--simular`), atualizado a cada passo, apagado no fim normal, no fim pelo prazo e no `BancoFora`; nenhum segredo no conteúdo.
**AC-09** Arquivo existente no início → aviso inteiro (texto exato); ilegível → `último passo desconhecido`.
**AC-10** `--simular` não toca `rodada.em_curso`.
**AC-11** Valores inválidos e soma acima de 30 → padrão com WARN.
**AC-12** Mutantes cobertos: `gravar` repetindo INSERT; prazo conferido só entre turnos; `>` em vez de `>=`; `em_curso` não apagado no fim do prazo; HTTP sem prazo total; `call_timeout` em segundos em vez de ms.
