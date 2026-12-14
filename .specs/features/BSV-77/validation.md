# BSV-77 — validation.md

**Result:** PASS

**Veredito:** PASS (ciclo de correção 1, código de produção inalterado, testes e gates). As lacunas L1 e L2 do ciclo 0
foram fechadas com testes em `e3d1325`; os mutantes `k` e `r` agora morrem; 17/17 mutantes mortos no total. A promoção
para `main` continua bloqueada pelo teste real na inst1 (ver §5).

- **Verificado por:** Verifier independente (sub-agente), autor ≠ verificador, sem alterar código de produção.
- **Faixa do diff:** `origin/develop (3e4d6fb)..e3d1325`: `3899e04` (`feat(tools): descarta retida pelo tunel ha mais de 24 h (BSV-77)`)
  e `e3d1325` (`test(tools): releitura do descarte e DT_CAPTACAO nula (BSV-77)`; só testes e o espaço do `_obs`;
  `git diff 3899e04 e3d1325 -- tools/capture-store-pages/main.py tools/capture-store-pages/core` vazio).
- **Referência:** `docs/specs/BSV-77.md` no branch `origin/docs/bsv-77-descarte-retidas` (a spec, não o código).
- **Arquivos:** `tools/capture-store-pages/main.py`, `core/bloqueio.py`, `core/redirecionamento.py`,
  `conf/config.example.json`, `tools/vps/README.md`, `tools/tests/test_bsv77_lojas.py` (novo); ciclo 1: `test_bsv77_lojas.py` (+2 testes), `config.example.json` (espaço do `_obs`).

## 1. Critérios de aceite × evidência

Os testes de comportamento rodam o laço real `_monitorar` (fixture `mon.rodar`, `tools/tests/test_bsv77_lojas.py:51-93`)
com `_processar_lote` e `PausaLojas` reais; banco (`DbFila`, `:31-48`), `curl`, porta do proxy (`create_connection`
recusado, `:71-73`), relógio (`Rel.now`, `:57-62`) e `DT_CAPTACAO` falsos. Sem rede, sem Oracle. Linhas de log e
Telegram comparadas inteiras (`texto_descarte`, `:26-28`, com `\n`).

| # | Critério (spec) | Teste (file:line) | Implementação (file:line) | Status |
|---|---|---|---|---|
| A1 | Caso 14/12: 3×25 h, 2×23 h, 1 MANUAL 30 h, 1 `loja_nao_implementada` 30 h → só as 3 de 25 h com `descartada_tunel_24h`; linha da Saída 4 inteira com `3` e `4 seguem retidas`; varredura seguinte não descarta de novo | `test_bsv77_lojas.py:114-129` (`db.erros ==` exato `:123`, uma linha `:124`, texto inteiro `:125`, 2ª varredura `:127-129`) | `main.py:1276-1318`, `main.py:1430` | PASS |
| A2 | Fronteira: exatamente N h não descarta; N h + 1 min descarta | `test_bsv77_lojas.py:134-138` | `main.py:1299` (`agora - dt > corte`) | PASS |
| A3 | `promos.link` 25 h com túnel no ar e sem pausa → processada | `test_bsv77_lojas.py:143-146` | `main.py:1283` (sem chave aberta, devolve `rows`) | PASS |
| A4 | Amazon direta 25 h com pausa `promos.link` aberta → não descartada | `test_bsv77_lojas.py:149-154` | `main.py:1291-1294` | PASS |
| A5 | Pausa `AFILIADO` / `CLOUDFLARE` com linhas de 25 h → nada descartado | `test_bsv77_lojas.py:159-166`, `:169-177` | `main.py:1282` → `bloqueio.py` `chaves_redirecionamento` (só `REDIRECIONAMENTO`) | PASS |
| A6 | Linha `promos.link` resolvida no cache como `amazon` + pausa `promos.link` aberta → chave pela URL, descartada | `test_bsv77_lojas.py:182-199` (cache preenchido na 1ª varredura `:191`, `:197`) | `main.py:1291` (`_chave_pausa` da URL, não `_loja_da_linha`) | PASS |
| A7 | Pausa vencida com sonda que falhou (ocorrência aberta, `em_pausa` falso) → descarta | `test_bsv77_lojas.py:204-215` (pré-condição `:208`) | `main.py:1282` (`ate is not None`, não `em_pausa`) | PASS |
| A8 | `descartar_retidas_horas` = 0 → nada; = 6 → corte 6 h e `descartada_tunel_6h`; `-1`/`"x"` → 24 com WARN | `test_bsv77_lojas.py:220-225`, `:228-234`, `:237-246` (WARN inteiro `:245`); unidade `:268-276` (`"6"`, `True`, `None`, `nan`) | `redirecionamento.py:89-100`, `main.py:1283`, `:1286`, `:1426-1429` | PASS |
| A9 | `marcar_erro` falha numa linha → WARN, as outras seguem, a linha volta na seguinte | `test_bsv77_lojas.py:281-294` (WARN inteiro `:288-289`, `2 … 1 seguem` `:290`, 2ª varredura `:292-294`) | `main.py:1301-1313` | PASS |
| A10 | `voltou` e lembrete com 3 descartadas: texto de hoje + ` 3 descartada(s) por ter(em) mais de 24 h.`, retidas sem as 3; sem descarte idênticos aos de hoje | `test_bsv77_lojas.py:307-314`, `:317-325`, `:328-333`, `:336-342` (strings inteiras, `==` na lista) | `bloqueio.py:59-63`, `:93-100`, `:153`, `:182` | PASS |
| A11 | Mutantes da spec (em_pausa, cache, MANUAL, nao_impl, qualquer motivo, retidas) | §2: todos mortos | — | PASS |
| A12 | Suíte do job `tools` e `ruff` verdes | §3 | — | PASS |
| S1 | Config com `_obs`, padrão 24, `0` desliga, inválido → 24 + WARN, **relido a cada varredura** | valores: A8. Releitura: `test_bsv77_lojas.py:249-258` (24 → 6 entre duas varreduras da mesma execução; `descartada_tunel_6h`, linha inteira) | `conf/config.example.json:39-41`; `main.py:1426` (dentro do `while`) | PASS (L1 fechada no ciclo 1) |
| S2 | Condições: ocorrência aberta `REDIRECIONAMENTO` pela chave da URL; `DT_CAPTACAO` **existe** e > N h; não `MANUAL`; não `loja_nao_implementada`; depois da sonda e antes do lote | A1–A7; `DT_CAPTACAO` nula: `test_bsv77_lojas.py:261-265` (nula fica, conta em `seguem`, linha inteira) | `main.py:1291-1300`; ordem `main.py:1424` (sonda) → `:1430` (descarte) → `:1432` (lote) | PASS (L2 fechada no ciclo 1) |
| S3 | `marcar_erro` com `descartada_tunel_<N>h` (N inteiro); nada em `OFERTA`; sai das retidas da ocorrência; falha → WARN, segue retida, ciclo não para | A1, A8, A9, A10 | `main.py:1286`, `:1302` (mesmo caminho do `'9'`, `oracle_db.py:645`), `bloqueio.py:98`, `main.py:1303-1304` | PASS |
| S4 | Uma linha de log por chave por varredura com descarte, texto inteiro, sem URL nem proxy | A1 (`count == 1`), `test_bsv77_lojas.py:347-353` | `main.py:1314-1317` (só chave, números, `<N>`) | PASS |
| S5 | Telegram: nenhuma mensagem nova; frase no fim do lembrete e do `voltou` com total da ocorrência | A10 | `bloqueio.py:59-63`, `:153`, `:182`; contador zera com `_Estado()` novo ao `voltou` | PASS |
| S6 | Medida do atraso: descartadas saem no mesmo ciclo | indireto: mutante `t` (descartada segue no lote) morto em A1 | `main.py:1430` antes de `_sem_ocorrencia_de_pausa`/medida | PASS |
| S7 | README: o quê, por quê, 24 h, `0`, SQL de devolução | — | `tools/vps/README.md:169-181` (SQL idêntico ao da spec, quebrado em 2 linhas) | PASS |
| R1 | Só `REDIRECIONAMENTO` descarta | A5, mutante `e` | `bloqueio.py` `chaves_redirecionamento` | PASS |
| R2 | `MANUAL` nunca | A1, mutante `c` | `main.py:1298-1300` | PASS |
| R3 | Sem dependência nova; WhatsApp, túnel, banco intactos | diff: só `import math` (stdlib); nenhum arquivo fora de `tools/capture-store-pages/`, `tools/tests/`, `tools/vps/README.md` | — | PASS |
| R4 | Textos BSV-55/58/73/74/75 iguais sem descarte | A10 (`==`); suítes `test_redirecionamento_lote`, `test_bsv73/74/75_lojas` verdes | `_frase_descarte` devolve `''` (`bloqueio.py:61-62`) | PASS |
| R5 | Texto inteiro; sem rede/Oracle; laço exercitado | fixture `mon` | — | PASS |

## 2. Sensor de discriminação

Cópia isolada por ciclo (`git worktree add --detach <TEMP>/bsv77-mut… <commit>`, removida ao fim com
`git worktree remove --force`); `git status --porcelain` do worktree real igual antes e depois. Por mutante, a partir de
`tools/` da cópia: `python -m pytest tests/test_bsv77_lojas.py -q -p no:cacheprovider -x`.
Ciclo 0 em `3899e04` (base 19 passed, lotes de 8, 8 e 1); ciclo 1 em `e3d1325` (base 21 passed, lote de 8: `k`, `r` e
amostra dos já mortos).

| id | mutante | ciclo 0 (`3899e04`) | ciclo 1 (`e3d1325`) | teste que matou (último ciclo) |
|---|---|---|---|---|
| a | descartar só com `em_pausa(chave)` em vez de ocorrência aberta | MORTO | MORTO | `test_pausa_vencida_ocorrencia_aberta_descarta` |
| b | chave por `_loja_da_linha` (cache id → loja) em vez da URL | MORTO | MORTO | `test_linha_resolvida_no_cache_como_amazon_e_descartada_pela_chave_da_url` |
| c | sem o filtro `MANUAL` | MORTO | MORTO | `test_caso_1412_so_as_tres_de_25h_sao_descartadas` |
| d | sem o filtro `loja_nao_implementada` | MORTO | — | `test_caso_1412_so_as_tres_de_25h_sao_descartadas` |
| e | descartar em ocorrência aberta de qualquer motivo | MORTO | — | `test_pausa_afiliado_nao_descarta` |
| f | `descartar` não tira o id de `retidas` | MORTO | MORTO | `test_voltou_com_tres_descartadas` |
| g | `>` → `>=` na idade | MORTO | MORTO | `test_fronteira_exatamente_n_horas_nao_descarta` |
| h | `0` não desliga (`if not chaves` só) | MORTO | — | `test_zero_desliga` |
| i1 | frase de descarte sempre presente | MORTO | — | `test_voltou_sem_descarte_igual_ao_de_hoje` |
| i2 | frase de descarte sempre ausente | MORTO | — | `test_voltou_com_tres_descartadas` |
| j | falha de gravação descarta mesmo assim (`if ok` → `if True`) | MORTO | MORTO | `test_falha_ao_gravar_uma_linha_warn_e_volta_na_seguinte` |
| m | `seguem` não contado (sempre 0) | MORTO | — | `test_caso_1412_so_as_tres_de_25h_sao_descartadas` |
| n | rótulo com `horas` float (`descartada_tunel_6.0h`) | MORTO | — | `test_seis_horas` |
| o | WARN de valor inválido nunca impresso | MORTO | — | `test_invalido_vira_24_com_warn[-1--1]` |
| t | descartada continua no lote (sem `continue`) | MORTO | — | `test_caso_1412_so_as_tres_de_25h_sao_descartadas` |
| k | `descartar_retidas_horas` lido só na 1ª varredura (cacheado no `_monitorar`) | SOBREVIVEU | **MORTO** | `test_valor_relido_a_cada_varredura` |
| r | sem a checagem `dt is not None` (`DT_CAPTACAO` nula levanta `TypeError` no laço) | SOBREVIVEU | **MORTO** | `test_dt_captacao_nula_nao_e_descartada` (`TypeError`) |

Resultado final: 17/17 mortos (os 10 obrigatórios a–j mortos nos dois ciclos em que rodaram). "—" = não reaplicado no
ciclo 1; o código de produção não mudou entre os ciclos e os testes que os mataram continuam iguais.

## 3. Gates do job `tools`

```
cd tools && python -m pytest -q -p no:cacheprovider
ciclo 0 (3899e04): 1416 passed, 50 skipped in 370.46s (0:06:10)
ciclo 1 (e3d1325): 1418 passed, 50 skipped in 407.00s (0:06:47)

cd tools && python -m ruff check vps/ tests/ capture-web-apoio/
All checks passed!          (ruff 0.17.2; ciclos 0 e 1)
```

Os 50 pulados são os testes só-Linux de outras pastas (lição 32); nenhum em `test_bsv77_lojas.py` (21 passed no ciclo 1).

## 4. Ciclo de correção 1 e lacunas

**Ciclo 0 (`3899e04`): FAIL** por dois mutantes sobreviventes (`k`, `r`). **Ciclo 1 (`e3d1325`): PASS.**

Fechadas no ciclo 1 (só testes, sem mudar produção):
- **L1 — Saída 1, releitura:** `test_bsv77_lojas.py:249-258` troca 24 → 6 entre duas varreduras da mesma execução; mata `k`.
- **L2 — Saída 2, `DT_CAPTACAO` nula:** `test_bsv77_lojas.py:261-265`, a nula segue retida e conta em `seguem`; mata `r`.
- **L6 — cosmético:** `config.example.json:41` voltou a `"_obs": "…"`.

Aceitas pelo autor, levadas ao resumo da PR (não bloqueiam; precisão da spec):
- **L3 — `<N>` com valor fracionário:** `0.5` dá corte de 30 min e rótulo `descartada_tunel_0h`; `6.5` dá rótulo `6h`
  (`main.py:1285-1287`). Posição do autor: rótulo inteiro é o que a spec pede. A spec não proíbe fração; o dono decide.
- **L4 — WARN de valor inválido uma vez por valor** (`main.py:1427-1429`), contra a cada leitura em
  `monitor.atraso_alerta_min` (`core/estado.py:253`). Posição do autor: o valor é relido a cada 3 min e o WARN repetido seria
  ruído. Fallback e formato seguem o padrão; só a frequência difere.
- **L5 — varredura em que a sonda vê a porta voltar:** a ocorrência segue aberta e o descarte ainda roda nela. Conforme a spec
  ("inclui a pausa vencida cuja sonda ainda não deu certo") e com o descarte manual de 14/12.
- **L7 — `conf/config.json`** (Saída 1) não é versionado; fica para o teste real.

## 5. Pendente fora deste ambiente (bloqueia a promoção para `main`)

Execução real na inst1, com ordem do dono para cada passo (critério "Real" da spec):
1. Robô reiniciado em `develop` com a BSV-77; `config.json` com permissão 600 antes e depois.
2. Queda real do túnel (lição 29): PC suspenso > 24 h, ou `descartar_retidas_horas = 1` + `Stop-ScheduledTask
   besave-tunel-residencial` por ~90 min em horário calmo, religar e voltar o valor para `24`.
3. Log com a linha da Saída 4 inteira; `SELECT` confere `ST_CAPTURA='9'` e `DS_CAPTURA='descartada_tunel_<N>h'` só em
   `promos.link` não `MANUAL` com mais de N h; `voltou` com a frase da Saída 5.
4. Devolução opcional pelo SQL do README.
5. Evidência redigida (regra 11).
