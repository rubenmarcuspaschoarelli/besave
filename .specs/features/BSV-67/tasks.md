# BSV-67 Tasks

## Execution Plan

### Phase 1: Robô
T1 → T2

### Phase 2: VPS
T3 → T4

### Phase 3: Documentação
T5

### Phase 4: Lacunas do Verifier (ciclo 1)
T6

### Phase 5: Revisão do arquiteto
T7 → T8

### Phase 6: Teste real, passo 1 (28/11)
T9 → T10

### Phase 7: Teste real, passo 3 (29/11)
T11 → T12 → T13 → T14 → T15

```
T1 → T2
T2 → T3
T3 → T4
T4 → T5
T5 → T6
T6 → T7
T7 → T8
T8 → T9
T9 → T10
T10 → T11
T11 → T12
T12 → T13
T13 → T14
T14 → T15
```

## Task Breakdown

### T1: Tela de login, código e teto de pedidos ✅
**What**: `wa/pareamento.py` (seletores, `TelaWhatsApp`, leitura do código, máscara do número, teto 3/h e 12/dia persistido, mensagens, espera viva com batimento); fixtures redigidas da página real e simulador de teste.
**Where**: `tools/capture-chat-groups/wa/pareamento.py`, `tools/tests/fixtures/whatsapp/`
**Depends on**: none
**Reqs**: TEL-01, TEL-02, PAR-01..07, FIX-01
**Tests**: `tools/tests/test_pareamento.py`, `tools/tests/test_pareamento_pagina.py`
**Gate**: `cd tools && pytest tests/test_pareamento.py tests/test_pareamento_pagina.py && ruff check vps/ tests/`

### T2: Restauração da cópia e fiação no robô ✅
**What**: `wa/sessao.py` (restaurar uma vez, `restaurada_em`, `user_data.qr/`); `browser.abrir_whatsapp` detecta a tela, restaura, pareia; `monitor` passa batimento e config.
**Where**: `tools/capture-chat-groups/wa/{sessao,browser,monitor}.py`
**Depends on**: T1
**Reqs**: RES-01..03, TEL-01, PAR-03
**Tests**: `tools/tests/test_sessao_whatsapp.py`
**Gate**: `cd tools && pytest && ruff check vps/ tests/`

### T3: Cópia da sessão no reinício programado ✅
**What**: `reiniciar_whatsapp.sh`: `stop` + cópia (sem caches, `.nova` + `mv`, só com `Grupo aberto`) + `start`.
**Where**: `tools/vps/reiniciar_whatsapp.sh`
**Depends on**: T2
**Reqs**: COP-01..03
**Tests**: `tools/tests/test_reinicio_whatsapp.py`
**Gate**: `cd tools && pytest tests/test_reinicio_whatsapp.py && ruff check vps/ tests/`

### T4: Vigia: fase pareamento e reinício por memória ✅
**What**: `vigia_robos.py`: espera do pareamento sem reinício nem laço, lembrete de 6 h; vencido reinicia; RSS > limite dispara o reinício programado (1/60 min, aviso no 2º em 6 h).
**Where**: `tools/vps/vigia_robos.py`
**Depends on**: T3
**Reqs**: VIG-01, VIG-02, MEM-01, MEM-02
**Tests**: `tools/tests/test_vigia_pareamento.py`
**Gate**: `cd tools && pytest && ruff check vps/ tests/`

### T5: README, config de exemplo e .gitignore ✅
**What**: mensagens novas, chave `pareamento`, VNC, cópia e restauração à mão; `config.example.json`; `.gitignore` das pastas novas.
**Where**: `tools/capture-chat-groups/README.md` (novo), `tools/capture-chat-groups/conf/config.example.json`, `.gitignore`, `tools/vps/README.md`
**Depends on**: T4
**Reqs**: DOC-01
**Tests**: none (documentação)
**Gate**: `cd tools && pytest && ruff check vps/ tests/`

### T6: Lacunas do Verifier (ciclo 1) ✅
**What**: teste do retorno ao campo do número (mutante M19 sobrevivente), teto diário pelo `Vinculo` com a mensagem inteira, avisos do script comparados inteiros, continuação de linha perdida no vigia, comentário da unidade do reinício.
**Where**: `tools/tests/test_pareamento.py`, `tools/tests/test_reinicio_whatsapp.py`, `tools/vps/vigia_robos.py`, `tools/vps/systemd/besave-reinicio-whatsapp.service`
**Depends on**: T5
**Reqs**: PAR-04, PAR-05, COP-03
**Tests**: `tools/tests/test_pareamento.py`, `tools/tests/test_reinicio_whatsapp.py`
**Gate**: `cd tools && pytest && ruff check vps/ tests/`

### T7: Revisão do arquiteto ✅
**What**: cópia pulada (com aviso) quando algum processo ainda tem o perfil nos argumentos (Chromium principal fora do scope do robô); mensagem própria para o número recusado pelo campo.
**Where**: `tools/vps/reiniciar_whatsapp.sh`, `tools/capture-chat-groups/wa/pareamento.py`
**Depends on**: T6
**Reqs**: COP-02, COP-03, PAR-02
**Tests**: `tools/tests/test_reinicio_whatsapp.py`, `tools/tests/test_pareamento.py`, `tools/tests/test_pareamento_pagina.py`
**Gate**: `cd tools && pytest && ruff check vps/ tests/`

### T8: Lacuna do Verifier (ciclo 3) ✅
**What**: perfil no fim da linha do `ps` também segura a cópia (mutante M45 sobrevivente).
**Where**: `tools/tests/test_reinicio_whatsapp.py`
**Depends on**: T7
**Reqs**: COP-03
**Tests**: `tools/tests/test_reinicio_whatsapp.py`
**Gate**: `cd tools && pytest tests/test_reinicio_whatsapp.py && ruff check vps/ tests/`

### T9: Espera o perfil ficar livre antes da cópia ✅
**What**: no teste real (inst1, 28/11 11:18) um filho do Chromium terminando 1 s depois do scope fez a cópia ser pulada; a contagem repete a cada 1 s por até `BESAVE_ESPERA_PERFIL` s (20) e a linha de pulada traz pid e tipo de cada processo.
**Where**: `tools/vps/reiniciar_whatsapp.sh`, `tools/vps/README.md`
**Depends on**: T8
**Reqs**: COP-02, COP-03
**Tests**: `tools/tests/test_reinicio_whatsapp.py`
**Gate**: `cd tools && pytest tests/test_reinicio_whatsapp.py && ruff check vps/ tests/` (Windows e WSL)

### T10: awk não conta a si mesmo (Verifier, ciclo 5) ✅
**What**: o perfil entrava no `awk` como argumento (`-v p=`), e a linha do próprio `awk` no `ps` real casava: a cópia nunca aconteceria (provável causa real do FAIL das 11:18). O perfil passa pelo ambiente (`ENVIRON["P"]`) nos dois `awk`; testes com o `ps` real (só Linux, rodados no WSL).
**Where**: `tools/vps/reiniciar_whatsapp.sh`
**Depends on**: T9
**Reqs**: COP-02, COP-03
**Tests**: `tools/tests/test_reinicio_whatsapp.py`
**Gate**: WSL: `pytest tests/test_reinicio_whatsapp.py` (0 skip); Windows: `cd tools && pytest && ruff check vps/ tests/`

### T11: Modal de tentativas incorretas, código que invalida o anterior e vínculo neutro ✅
**What**: modal "Muitas tentativas incorretas" detectado antes e depois de cada pedido, OK clicado, bloqueio de `pareamento.bloqueio_min` (60) com aviso uma vez por bloqueio; mensagem do código com "vale ate" e "use so este"; `[sessao] vinculado` e mensagem neutra também pelo QR; `tela_de_login(page)`; fixture do modal reconstruída do print de 29/11 (DOM a confirmar) e página logada mínima.
**Where**: `tools/capture-chat-groups/wa/{pareamento,sessao}.py`, `tools/tests/fixtures/whatsapp/`
**Depends on**: T10
**Reqs**: PAR-01, PAR-03, BLQ-01, BLQ-02, BLQ-03
**Tests**: `tools/tests/test_pareamento.py`, `tools/tests/test_pareamento_pagina.py`, `tools/tests/test_sessao_whatsapp.py`
**Gate**: `cd tools && pytest tests/test_pareamento.py tests/test_sessao_whatsapp.py && ruff check vps/ tests/`; Chromium: `pytest tests/test_pareamento_pagina.py`

### T12: Logout no meio do rodízio ✅
**What**: timeout de `#side` no `abrir_grupo` com a tela de login na página → `[sessao] tela de login durante o rodizio`, sai do rodízio e entra no fluxo da partida (`sessao.entrar` com a página atual); resgate pendente depois.
**Where**: `tools/capture-chat-groups/wa/{monitor,browser,sessao}.py`
**Depends on**: T11
**Reqs**: RLG-01, RLG-02
**Tests**: `tools/tests/test_relogin_rodizio.py`, `tools/tests/test_sessao_whatsapp.py`
**Gate**: `cd tools && pytest && ruff check vps/ tests/`

### T13: Config editado com o robô rodando ✅
**What**: `estado.salvar` relê o `config.json` e preserva as chaves que não são `grupos`/`controle`; README: editar o config só com o robô parado, chave `bloqueio_min` e mensagens novas; `config.example.json`.
**Where**: `tools/capture-chat-groups/wa/estado.py`, `tools/capture-chat-groups/README.md`, `tools/capture-chat-groups/conf/config.example.json`
**Depends on**: T12
**Reqs**: CFG-01, DOC-01
**Tests**: `tools/tests/test_estado_config.py`
**Gate**: `cd tools && pytest && ruff check vps/ tests/`

### T14: Spec atualizada (#143): salvar atômico, teto sem pedidos falhos, vínculo pelo QR ✅
**What**: `estado.salvar` relê o disco, grava `grupos`/`controle` por cima, temporário + `replace` com modo e dono do arquivo, loga disco ilegível; o teto só conta o pedido em que a página mostrou um código (timeout e modal não contam); teste do vínculo pelo QR com e sem bloqueio.
**Where**: `tools/capture-chat-groups/wa/estado.py`, `tools/capture-chat-groups/wa/pareamento.py`
**Depends on**: T13
**Reqs**: CFG-01, BLQ-02, PAR-03, PAR-05
**Tests**: `tools/tests/test_estado_config.py`, `tools/tests/test_pareamento.py`
**Gate**: `cd tools && pytest && ruff check vps/ tests/`; WSL: `pytest tests/test_estado_config.py` (permissão, 0 skip)

### T15: Lacuna do Verifier (ciclo 7) ✅
**What**: modal que aparece depois de um código lido: OK clicado, só a mensagem de bloqueio, nenhum código ao Telegram, teto vazio (mutante M68b sobrevivente).
**Where**: `tools/tests/test_pareamento.py`
**Depends on**: T14
**Reqs**: BLQ-01
**Tests**: `tools/tests/test_pareamento.py`
**Gate**: `cd tools && pytest tests/test_pareamento.py && ruff check vps/ tests/`

## Test Coverage Matrix

| Req | Test file | Task |
| --- | --- | --- |
| TEL-01, TEL-02, PAR-01..07, FIX-01 | `tools/tests/test_pareamento.py`, `tools/tests/test_pareamento_pagina.py` | T1 |
| RES-01..03 | `tools/tests/test_sessao_whatsapp.py` | T2 |
| COP-01..03 | `tools/tests/test_reinicio_whatsapp.py` | T3 |
| VIG-01, VIG-02, MEM-01, MEM-02 | `tools/tests/test_vigia_pareamento.py` | T4 |
| DOC-01 | none (revisão) | T5 |

## Gate Check Commands

- quick: `cd tools && pytest tests/<arquivo>`
- build: `cd tools && pytest && ruff check vps/ tests/`
- página com Chromium (PC/WSL): venv com Playwright → `pytest tests/test_pareamento_pagina.py`
