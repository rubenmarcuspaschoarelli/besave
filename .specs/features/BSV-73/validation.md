# BSV-73 — Validation Report

**Veredito global: PASS**
**Verificador:** Verifier independente (fork, não o autor)
**Data:** 2026-12-09
**Rodada:** 3 (pós-revisão da PR; CI verde confirmado)

---

## 1. Resultado dos testes

```
Suíte completa tools/:
  1356 passed, 48 skipped in 276.67s (exit code 0)

BSV-73 (test_bsv73_lojas.py + test_batimento_lojas.py):
  52 passed in 1.25s

Ruff check (arquivos de teste da PR):
  tests/test_bsv73_lojas.py      — All checks passed
  tests/test_batimento_lojas.py  — All checks passed
  tests/test_publicacao_pendente.py — All checks passed

Ruff erros em main.py / oracle_db.py: 15 / 8 (pré-existentes; mesmo count
em origin/develop — nenhum erro novo introduzido pela PR).
```

---

## 2. Tabela de requisitos (spec-anchored outcome check)

| ID | Requisito (spec §Critério de aceite) | Teste(s) | Evidência `file:line` | Status |
|---|---|---|---|---|
| REQ-S1a | Cache `id→loja` consultado antes de `_chave_pausa`; meli.la em pausa retida sem redirect | `test_bsv73_s1_cache_hit_loja_pausada_retida` | `main.py:1207-1210` | PASS |
| REQ-S1b | Retorno `(ficam, dict[str,int])` — não mais int | `test_bsv73_s1_retorno_e_dict_por_loja` | `main.py:1204-1216` | PASS |
| REQ-S1c | `_processar_lote` grava `cache_lojas[id] = loja` após redirect | `test_bsv73_s1c_lote_popula_cache_apos_redirect` | `main.py:696-699` | PASS |
| REQ-S1d | 50 meli.la: 1ª varredura = 50 redirects; 2ª = 0 (cache filtra antes de `_processar_lote`) | `test_bsv73_s1_50_meli_la_1a_redir_1_por_linha_2a_zero` | `main.py:1207-1211`, `test_bsv73_lojas.py:408-445` | PASS |
| REQ-S1e | Lote misto (50 retidas + 3 novas) processa só as 3 | `test_bsv73_s1_lote_misto_processa_so_novas` | `test_bsv73_lojas.py:448-463` | PASS |
| REQ-S2a | SQL com `CASE WHEN DS_TIPO_ORIGEM = 'MANUAL' THEN 0 ELSE 1 END, ID_OFERTA` quando `manual_primeiro=True` | `test_bsv73_s2_sql_manual_primeiro_full` | `oracle_db.py:439-441`, `test_bsv73_lojas.py:496-505` | PASS |
| REQ-S2b | SQL sem CASE WHEN quando `manual_primeiro=False` | `test_bsv73_s2_sql_id_oferta_so_sem_manual` | `oracle_db.py:441`, `test_bsv73_lojas.py:508-517` | PASS |
| REQ-S2c | `_monitorar` chama `_ler_pendentes_resiliente` com `manual_primeiro=True` | `test_bsv73_s2_monitorar_passa_manual_primeiro` | `main.py:1296-1297`, `test_bsv73_lojas.py:520-543` | PASS |
| REQ-S2d | Modo lote (`_ler_pendentes`) passa `manual_primeiro=False` | `test_bsv73_s2_lote_usa_id_oferta_so` | `main.py:1479-1480` (via `_ler_pendentes`), `test_bsv73_lojas.py:546-560` | PASS |
| REQ-S3a | Padrão `alerta_min=60`; inválido → 60 + WARN | `test_bsv73_s3_ler_alerta_min_padrao_quando_ausente`, `test_bsv73_s3_ler_alerta_min_invalido_usa_padrao`, `test_bsv73_s3_ler_alerta_min_zero_invalido` | `test_bsv73_lojas.py:152-198` | PASS |
| REQ-S3b | 59 min → sem aviso; 60 min → aviso inteiro (texto exato) | `test_bsv73_s3_59min_sem_aviso`, `test_bsv73_s3_60min_aviso_completo` | `main.py:1321`, `test_bsv73_lojas.py:630-649` | PASS |
| REQ-S3c | 119 min → sem lembrete; 120 min → lembrete (texto exato) | `test_bsv73_s3_119min_sem_lembrete`, `test_bsv73_s3_120min_lembrete` | `main.py:1335`, `test_bsv73_lojas.py:652-686` | PASS |
| REQ-S3d | Normaliza → texto "fila em dia" inteiro | `test_bsv73_s3_normaliza_fila_em_dia` | `main.py:1338-1344`, `test_bsv73_lojas.py:689-698` | PASS |
| REQ-S3e | Retidas não disparam alerta de idade | `test_bsv73_s3_retidas_nao_disparam_alerta` | `main.py:1302-1306`, `test_bsv73_lojas.py:701-708` | PASS |
| REQ-S3f | Janela noturna → sem alerta | `test_bsv73_s3_janela_noturna_sem_aviso` | `main.py:1315-1319`, `test_bsv73_lojas.py:711-718` | PASS |
| REQ-S4a | `[ritmo]` linha inteira (texto exato, lição 14) | `test_bsv73_s4_ritmo_linha_inteira` | `main.py:1192-1198`, `test_bsv73_lojas.py:332-350` | PASS |
| REQ-S4b | Hora sem trabalho → `processadas 0` (linha inteira) | `test_bsv73_s4_hora_sem_trabalho_linha_processadas_0` | `main.py:1276-1281`, `test_bsv73_lojas.py:353-371` | PASS |

---

## 3. Sensor de discriminação (mutantes)

Mutantes injetados em `main.py` ou `oracle_db.py`, suíte rodada com
`python -m pytest tests/test_bsv73_lojas.py tests/test_batimento_lojas.py -x -q`,
código restaurado após cada mutante. Worktree limpo confirmado.

| ID | Arquivo | Mutação | Morto por | Status |
|---|---|---|---|---|
| M1 | `main.py:1208` | `cache_lojas.get(id_oferta) →  None` (bypass cache, usa só `_chave_pausa`) | `test_bsv73_s1_cache_hit_loja_pausada_retida` (`test_bsv73_lojas.py:57`) | **MORTO** |
| M2 | `main.py:699` | `cache_lojas[_id_cache] = loja` → nunca executado (`if False and ...`) | `test_bsv73_s1c_lote_popula_cache_apos_redirect` (`test_bsv73_lojas.py:405`) | **MORTO** |
| M3 | `main.py:1321` | `idade_min >= alerta_min` → `idade_min > alerta_min` | `test_bsv73_s3_60min_aviso_completo` (`test_bsv73_lojas.py:638`) | **MORTO** |
| M4 | `main.py:1302,1321` | `_idade_mais_antiga(rows)` → `_idade_mais_antiga(rows_original)` + `if rows_original` (retidas contam na idade) | `test_bsv73_s3_retidas_nao_disparam_alerta` (`test_bsv73_lojas.py:701`) | **MORTO** |
| M5 | `oracle_db.py:439` | Remove `CASE WHEN DS_TIPO_ORIGEM = 'MANUAL' THEN 0 ELSE 1 END,` do ORDER BY | `test_bsv73_s2_sql_manual_primeiro` (`test_bsv73_lojas.py:129`) | **MORTO** |
| M6 | `main.py:1304` | `ritmo_atual['retidas'] = total_retidas` → `+= total_retidas` (acumulação) | `test_bsv73_m6_retidas_snapshot_nao_acumulada` (`test_bsv73_lojas.py:720`) | **MORTO** (ver nota abaixo) |
| M7 | `main.py:1296` | `_ler_pendentes_resiliente(..., manual_primeiro=True)` → sem o kwarg | `test_bsv73_s2_monitorar_passa_manual_primeiro` (`test_bsv73_lojas.py:520`) | **MORTO** |

### Nota M6 (gap detectado e corrigido nesta rodada)

Na 1ª injeção de M6, o mutante **sobreviveu**: nenhum teste verificava
`ritmo['retidas']` via `_monitorar` com múltiplas varreduras na mesma hora.
Os testes de ritmo existentes chamam `_imprimir_ritmo` diretamente com um
dict fixo, sem passar pelo laço. O Verifier adicionou:

- `test_bsv73_m6_retidas_snapshot_nao_acumulada` (`test_bsv73_lojas.py:720`):
  2 varreduras na hora 10 com 2 retidas cada → virada para hora 11 →
  `ritmo['retidas']` capturado via mock de `_imprimir_ritmo` → assert == 2.

Após adição do teste, M6 foi injetado novamente e morreu.
Commit: `59afe7c` (`test(tools): BSV-73 adicionar teste que mata mutante M6`).

---

## 4. Veredito final

**PASS** — 7/7 mutantes mortos; 1356 testes passando (48 skipped, 0 falhas);
ruff verde nos arquivos da PR; nenhum erro novo introduzido em arquivos
de produção.
