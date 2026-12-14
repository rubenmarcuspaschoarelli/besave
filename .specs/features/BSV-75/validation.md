# BSV-75 — validation.md

**Veredito:** PASS (código, testes e gates). A promoção para `main` continua bloqueada pelo teste real na inst1 (ver "Pendente do dono").

- **Verificado por:** Verifier sub-agente independente (autor ≠ verificador), sem alterar código de produção.
- **Faixa do diff:** `origin/develop..1e41456` (`feat(tools): pausa do redirect termina quando o tunel volta (BSV-75)`).
- **Referência:** `docs/specs/BSV-75.md` (a spec, não o código).
- **Arquivos:** `tools/capture-store-pages/core/bloqueio.py`, `core/redirecionamento.py`, `main.py`, `README.md`,
  `tools/tests/test_bsv75_lojas.py` (novo), `tools/tests/test_bsv73_lojas.py` (o fake ganhou `chaves_redirecionamento`).

## 1. Critérios de aceite × evidência

Todos os testes de comportamento rodam o laço real `_monitorar` (fixture `mon.rodar`, `tools/tests/test_bsv75_lojas.py:67-81`)
com `_processar_lote` e `PausaLojas` reais; `socket.create_connection`, `curl` (`subprocess.run`) e relógio são falsos.
Sem rede.

| # | Critério (spec) | Teste (file:line) | Implementação (file:line) | Status |
|---|---|---|---|---|
| C1 | Caso 11/12: pausa 06:03 com porta fechada, aberta a partir de 09:22 → na 1ª varredura depois (09:24) a linha da Saída 3 sai inteira, a próxima linha `promos.link` é a sonda, `voltou` inteiro, sem esperar 10:03 | `test_bsv75_lojas.py:111-136` (linha inteira `:13-14`, `count == 1` `:125`, depois do último `ainda bloqueada` inteiro `:123-126`, antes do redirect da 4 `:128`, `capturas == [4]` às 09:24 `:129`, `voltou` texto inteiro `:130-132`) | `bloqueio.py:142-153`, `main.py:563-573`, `main.py:1378` | PASS |
| C2 | Virada com sonda que falha → nova pausa; porta ainda aberta não antecipa; fechada → aberta antecipa de novo | `test_bsv75_lojas.py:155-180` | `bloqueio.py:148-150`; `registrar_bloqueio` não zera `porta` na mesma ocorrência | PASS |
| C3 | Porta sempre aberta numa pausa `bloqueado` → nenhuma antecipação; dura `pausa_minutos` | `test_bsv75_lojas.py:185-195` | `bloqueio.py:149` (só `fechada`→`aberta`) | PASS |
| C3b | Primeira medida da ocorrência só registra (Saída 2) | `test_bsv75_lojas.py:139-150` | `bloqueio.py:104`, `:148-150` | PASS |
| C4 | Estado por ocorrência (pausa nova não herda `fechada`) | `test_bsv75_lojas.py:200-218` | `bloqueio.py:54` (`_Estado.porta`), `:104` | PASS |
| C5 | Sem `proxy` / sem porta legível → nenhuma conexão | `test_bsv75_lojas.py:223-231` (`""`, sem porta, porta não numérica) | `redirecionamento.py:131-140`, `:145-147` | PASS |
| C6 | Pausa de outro motivo → nenhuma conexão | `test_bsv75_lojas.py:234-244` (PAGINA), `:247-258` (CLOUDFLARE) | `bloqueio.py:138-140`, `:145` | PASS |
| C7 | Valor de `proxy` nunca no log | `test_bsv75_lojas.py:263-271` (stdout+stderr+Telegram; proxy, host e porta) | `bloqueio.py:152` (só a chave) | PASS |
| C8 | Timeout 2 s, TCP sem enviar nada, resultado `aberta`/`fechada`, conexão fechada | `test_bsv75_lojas.py:276-297` (`(("127.0.0.1",1080),2)`, `TimeoutError`→`fechada`, `close`); no laço `:134-136` | `redirecionamento.py:24`, `:143-157` | PASS |
| S3 | Linha de log com o texto inteiro e a chave da pausa | `test_bsv75_lojas.py:13-14` comparada inteira com `\n` | `bloqueio.py:152` | PASS |
| S4 | Janela noturna: sonda só nas varreduras, sem laço novo | sem teste dedicado (testes passam `janela=None`) | `main.py:1378` dentro do `while True` já existente; nenhum laço/timer novo no diff | PASS por inspeção (lacuna L1) |
| S5 | README | — | `README.md:255-275` (sonda, só a virada, janela, proxy fora do log, "Dormir o PC continua parando") | PASS |
| R1 | Nenhuma mudança de `ST_CAPTURA`; sonda não toca banco nem navegador | `_sondar_tunel` só chama `PausaLojas`/`sondar_porta`; testes C1/C3 conferem `db.capturas` e `pagina.visitas` | `main.py:563-573` | PASS |
| R2 | Sem dependência nova (só `socket`, `urllib.parse`) | — | `redirecionamento.py:12` (`socket`), `urlparse` já importado | PASS |
| R3 | Textos de `em pausa`, `ainda bloqueada`, `voltou`, BSV-73/74 inalterados | `test_redirecionamento_lote.py`, `test_bsv73_lojas.py`, `test_bsv74_lojas.py` verdes; diff de `bloqueio.py` não toca esses f-strings | — | PASS |
| R4 | Texto inteiro (lição 14); sem rede, conexão e relógio falsos, laço exercitado | fixture `mon` `test_bsv75_lojas.py:40-94` | — | PASS |

## 2. Sensor de discriminação

Cópia isolada (`git worktree add --detach` em scratch, removida ao fim). Por mutante:
`python -m pytest tests/test_bsv75_lojas.py tests/test_redirecionamento_lote.py tests/test_bsv73_lojas.py tests/test_bsv74_lojas.py -q -p no:cacheprovider`
(base: 91 passed, 2 skipped). Lotes de 7–8.

| Mutante | Origem | Resultado | Morto por |
|---|---|---|---|
| a — antecipar com porta `aberta` sem virada (`if not porta == 'aberta'`) | spec | MORTO | `test_primeira_medida_aberta_so_registra`, `test_virada_com_sonda_que_falha…`, `test_bloqueado_com_porta_sempre_aberta…`, `test_pausa_nova_nao_herda…` |
| b3 — antecipar pausa de outro motivo (filtro de motivo fora de `chaves_redirecionamento` **e** de `medir_tunel`) | spec | MORTO | `test_pausa_de_outro_motivo_nao_conecta`, `test_cloudflare_fora_da_lista_nao_conecta` |
| b2 — só `chaves_redirecionamento` sem filtro de motivo | extra | MORTO | os mesmos dois |
| b — só a guarda de motivo de `medir_tunel` removida | extra | SOBREVIVEU — **equivalente**: o único chamador (`_sondar_tunel`) já recebe só chaves de `REDIRECIONAMENTO` | — |
| c — estado da porta guardado no `PausaLojas` (global), não no `_Estado` | spec | MORTO | `test_pausa_nova_nao_herda_fechada_da_anterior` |
| c2 — sem `e.porta = None` ao abrir a ocorrência | spec (variante "sem reset") | SOBREVIVEU — **equivalente**: a ocorrência só abre num `_Estado` novo (`registrar_sucesso` recria o estado; `medir_tunel` exige `ate != None`), então `porta` já é `None` | — |
| d — timeout ausente em `create_connection` | spec | MORTO | `test_caso_1112…` (`timeout == 2`), `test_sondar_porta_timeout_e_resultado` |
| d2 — `TIMEOUT_PORTA = 20` | extra | MORTO | os mesmos dois |
| e — texto da linha alterado | extra | MORTO | `test_caso_1112…`, `test_virada_com_sonda_que_falha…`, `test_proxy_nunca_aparece_no_log` |
| p — chave da pausa em maiúsculas na linha | extra | MORTO | os mesmos três |
| f — `proxy` impresso no log da sonda | extra | MORTO | `test_proxy_nunca_aparece_no_log` |
| g — sem porta legível vira `127.0.0.1:1080` | extra | MORTO | `test_sem_proxy_ou_sem_porta…[socks5h://127.0.0.1]` |
| g2 — sonda sem `proxy` usa endereço padrão | extra | MORTO | `test_sem_proxy_ou_sem_porta…[]` |
| h — primeira medida `aberta` antecipa (`anterior != 'aberta'`) | extra | MORTO | `test_primeira_medida_aberta_so_registra`, `test_bloqueado_com_porta_sempre_aberta…`, `test_pausa_nova_nao_herda…` |
| i — chamada `_sondar_tunel` fora do laço (removida) | extra | MORTO | `test_caso_1112…`, `test_virada_com_sonda_que_falha…`, `test_bloqueado…`, `test_proxy_nunca…` |
| j — sonda depois do filtro `_sem_lojas_em_pausa` (antecipa uma varredura tarde) | extra | MORTO | `test_caso_1112…`, `test_virada_com_sonda_que_falha…` |
| k — virada só loga, não vence a pausa | extra | MORTO | `test_caso_1112…`, `test_virada_com_sonda_que_falha…` |
| l — `except ConnectionRefusedError` (timeout escapa) | extra | MORTO | `test_sondar_porta_timeout_e_resultado`, `test_redirecionamento_lote.py::test_pau01…` |
| m — conexão não é fechada | extra | MORTO | `test_sondar_porta_timeout_e_resultado` |
| n — falha de conexão vira `aberta` | extra | MORTO | `test_caso_1112…`, `test_virada…`, `test_proxy_nunca…`, `test_sondar_porta…` |
| o — guarda só a primeira medida (antecipa a cada varredura depois de uma `fechada`) | extra | MORTO | `test_virada_com_sonda_que_falha…` |

Resultado: 19 de 19 mutantes não equivalentes mortos; 2 sobreviventes, ambos equivalentes (redundância defensiva), registrados acima.
Os quatro mutantes exigidos pela spec morreram (a, b3, c, d; a variante c2 é equivalente pelo motivo descrito).

## 3. Gates do job `tools`

- `cd tools && python -m pytest -q -p no:cacheprovider` → **1397 passed, 50 skipped** (293 s).
- `cd tools && python -m ruff check vps/ tests/ capture-web-apoio/` → **All checks passed!**
- Testes relevantes (4 arquivos) → 91 passed, 2 skipped.

## 4. Lacunas e observações (nenhuma bloqueia)

- **L1 (Saída 4, janela noturna):** sem teste com `janela` ligada; atendida por construção (a chamada está no `while True`
  existente, `main.py:1378`; o diff não cria laço). Risco baixo.
- **L2 (texto "antes do prazo"):** `chaves_redirecionamento` inclui ocorrência com pausa já vencida e sem sonda (chave
  sem linha na fila). Se a virada for medida nesse intervalo, a linha diz "pausa encerrada antes do prazo" com o prazo já
  passado. Só cosmético; a spec não trata o caso.
- **L3 (redundâncias):** a guarda de motivo em `medir_tunel` (`bloqueio.py:145`) e o `e.porta = None` (`bloqueio.py:104`)
  são defensivos e não observáveis pelo laço (mutantes b e c2 equivalentes).
- Varredura com o banco fora (`rows is None`) não sonda; coerente com "a cada varredura".

## 5. Pendente do dono (bloqueia a promoção para `main`)

Critério **Real** da spec, na inst1: robô reiniciado em `develop` com a BSV-75; túnel caído de verdade (PC dormindo
de noite, ou `Stop-ScheduledTask besave-tunel-residencial` em horário calmo até a pausa de `promos.link` aparecer no
log, e religar anotando o horário); conferir no log a linha
`[bloqueio] promos.link: tunel de volta (proxy aceita conexao); pausa encerrada antes do prazo.` na primeira
varredura depois de o túnel voltar (≤ 3 min fora da janela, mais o lote em andamento) e o `voltou` logo depois;
evidência redigida (regra 11: sem URL de afiliado, IP, porta, caminho com usuário, token, chat_id).
