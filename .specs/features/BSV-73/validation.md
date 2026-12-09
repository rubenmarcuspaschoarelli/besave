# BSV-73 — Validation Report

**Veredito global: PASS**
**Verificador:** Verifier independente (subagente)
**Data:** 2026-12-09
**Rodada:** 2 (M7 corrigido pelo autor; re-verificado)

---

## 1. Resultado dos testes

```
test_bsv73_lojas.py — 20 passed in 1.03s
test_pausa_lojas.py + test_redirecionamento_lote.py +
test_reconexao_lojas.py + test_navegador_lote.py — 71 passed in 9.97s
```

---

## 2. Tabela de requisitos (spec-anchored outcome check)

| ID | Requisito | Evidência | Status |
|---|---|---|---|
| REQ-S1a | `_sem_lojas_em_pausa` consulta `cache_lojas.get(id_oferta)` antes de `_chave_pausa` | `main.py:1207-1210` | PASS |
| REQ-S1b | Retorno é `(ficam, retidas)` onde `retidas` é `dict` | `main.py:1204, 1216` | PASS |
| REQ-S1c | `_processar_lote` atualiza `cache_lojas[id_oferta] = loja` após resolver redirect | `main.py:695-698` | PASS |
| REQ-S2 | SQL de `ler_fila` contém `DS_TIPO_ORIGEM = 'MANUAL' THEN 0` e `ID_OFERTA` como desempate | `core/oracle_db.py:439` | PASS |
| REQ-S3a | `ler_atraso_alerta_min` lê `monitor.atraso_alerta_min` do config | `core/estado.py:233-236` | PASS |
| REQ-S3b | Ausente ou inválido (`<= 0` ou bool ou string) retorna padrão 60 com WARN para inválido | `core/estado.py:234-240` | PASS |
| REQ-S3c | `ler_atraso_lembrete_min` lê `monitor.atraso_lembrete_min` do config | `core/estado.py:246-249` | PASS |
| REQ-S3d | Ausente ou inválido retorna padrão 120 com WARN para inválido | `core/estado.py:247-253` | PASS |
| REQ-S3e | `_monitorar` chama `avisador_atraso.avisar` quando `idade >= alerta_min` fora da janela noturna | `main.py:1315-1329` | PASS |
| REQ-S3f | Quando normaliza, chama `avisador_atraso.avisar` com texto "fila em dia" | `main.py:1333-1339` | PASS |
| REQ-S4a | `_idade_mais_antiga([])` retorna 0.0 | `main.py:1167-1168` | PASS |
| REQ-S4b | Linhas sem `DT_CAPTACAO` → retorna 0.0 | `main.py:1170-1173` (generator vazio → default=0.0) | PASS |
| REQ-S4c | Linhas com `DT_CAPTACAO` → retorna máximo em minutos | `main.py:1170-1173` | PASS |
| REQ-S4d | `_imprimir_ritmo` imprime linha com `[ritmo]`, P/ok/erro/duplicadas/retidas/pendentes, `mais antiga M min` | `main.py:1192-1197` | PASS |

---

## 3. Sensor de discriminação (mutantes)

Arquivos injetados e restaurados em cópia temporária; worktree limpo após cada mutante.

| ID | Arquivo | Mutação | Resultado |
|---|---|---|---|
| M1 | `main.py:1207` | `cache_lojas.get(id_oferta)` → `None` | **MORTO** (3 falhas: cache_hit, retorno_dict, duas_lojas) |
| M2 | `main.py:1213` | `retidas[loja] = retidas.get(loja, 0) + 1` → `retidas['x'] = 1` | **MORTO** (4 falhas) |
| M3 | `main.py:1216` | `return (ficam, retidas)` → `return (ficam, sum(retidas.values()))` | **MORTO** (5 falhas) |
| M4 | `main.py:1170` | `max(...)` → `min(...)` em `_idade_mais_antiga` | **MORTO** (1 falha: s4_idade_calcula) |
| M5 | `main.py:1182` | `P = grav + err` → `P = grav` em `_imprimir_ritmo` | **MORTO** (1 falha: s4_ritmo_formata) |
| M6 | `core/oracle_db.py:439` | Remove `CASE WHEN DS_TIPO_ORIGEM = 'MANUAL' THEN 0 ELSE 1 END,` do ORDER BY | **MORTO** (1 falha: s2_sql_manual) |
| M7 | `core/estado.py:237` | `valor > 0` → `valor >= 0` em `ler_atraso_alerta_min` | **MORTO** (Rodada 2) |

### Rodada 1 — M7 sobrevivente (referência)

Na rodada 1, M7 sobreviveu porque não havia teste com `{"atraso_alerta_min": 0}`. O código estava correto; o gap era de cobertura.

### Rodada 2 — M7 morto

Dois testes de fronteira adicionados pelo autor:
- `test_bsv73_s3_ler_alerta_min_zero_invalido` (`test_bsv73_lojas.py:187`)
- `test_bsv73_s3_ler_lembrete_min_zero_invalido` (`test_bsv73_lojas.py:196`)

Com M7 injetado (`valor >= 0`), `valor=0` retorna `0.0` em vez de `60`. O teste `test_bsv73_s3_ler_alerta_min_zero_invalido` falha em `assert result == 60` (obteve `0.0`). M7 morto. Worktree restaurado; suite: 20 passed.

---

## 4. Veredito

**PASS** — todos os 7 mutantes mortos; 20 testes passando; nenhum sobrevivente.

