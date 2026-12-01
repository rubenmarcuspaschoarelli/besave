# BSV-69 — Validation

**Verifier:** agente independente (sub-agente fork; autor ≠ verificador)
**Data:** 2026-11-30
**Veredito: PASS**

---

## Critérios de aceite vs. evidência

| ID | Requisito | Evidência | Status |
|----|-----------|-----------|--------|
| CRE-01 | WHEN o 1.º clique não leva à tela do número em 10 s e a página continua no QR, THEN clica de novo (2/3), loga `clico de novo (2/3).` e aguarda mais 10 s. | `test_segundo_clique_leva_ao_numero_sem_linha_de_falha` (pareamento.py:238–243) + Chromium `test_segundo_clique_no_link_leva_ao_numero` (test_pareamento_pagina.py:179) | ✅ PASS |
| CRE-02 | WHEN os 3 cliques consecutivos falham, THEN levanta `TimeoutError` com `passo = "campo do numero"` e linhas `(2/3)` e `(3/3)` no log. | `test_campo_que_nao_aparece_depois_do_link_e_campo_do_numero` + `test_tres_cliques_ignorados_passo_campo_do_numero` (test_pareamento.py) | ✅ PASS |
| CRE-03 | WHEN o clique leva a tela diferente do número e do QR, THEN não clica de novo. | `test_clique_que_leva_a_outra_tela_nao_clica_de_novo` — verifica `passo != "link do numero"` após TimeoutError (pareamento.py:240) | ✅ PASS |
| CRE-04 | WHEN o 1.º clique já leva ao número, THEN nenhuma linha de retry é logada. | `test_primeiro_clique_funciona_sem_linha_de_retry` — capsys.out vazio (test_pareamento.py) | ✅ PASS |
| CRE-05 | WHEN `_pedir` captura exceção, THEN linha de log inclui `; tela: X`. | `test_timeout_em_cada_passo_sai_no_log_com_o_passo` — parametrize com 6 variantes de tela (test_pareamento.py:620–637) | ✅ PASS |

---

## Sensor de discriminação (mutantes)

| ID | Mutante | Resultado | Morto por |
|----|---------|-----------|-----------|
| M1 | Remover o loop de retry (clique único) | **MORTO** | `test_campo_que_nao_aparece_depois_do_link_e_campo_do_numero` — esperava 2 linhas de retry, got 0 |
| M2 | Remover `self.estado() != QR` (nunca re-clica depois de tela diferente) | **MORTO** | `test_clique_que_leva_a_outra_tela_nao_clica_de_novo` — esperava TimeoutError imediato sem re-click |
| M3 | `tentativa == 3` → `tentativa == 4` (permite 4.º clique) | **MORTO** | `test_tres_cliques_ignorados_passo_campo_do_numero` — esperava `TimeoutError` após 3 cliques; mutante faz 4 cliques e não levanta (log mostra `(4/3)`) |
| M4 | Remover `; tela: {tela_atual}` da mensagem em `_pedir` | **MORTO** | `test_timeout_em_cada_passo_sai_no_log_com_o_passo` — expected string com `tela: desconhecida`, got string sem |

---

## Cobertura de testes

| Suite | Resultado |
|-------|-----------|
| `pytest tests/test_pareamento.py` (unit) | **59/59 passed** |
| `pytest tests/test_pareamento_pagina.py` (Chromium) | **16/16 passed** |

Comandos executados:
```
# unit
cd tools && python -m pytest tests/test_pareamento.py -x -q
# Chromium
C:\git\besave\tools\capture-chat-groups\.venv\Scripts\python.exe -m pytest tests/test_pareamento_pagina.py -x -q
```

---

## Checklist de regras do contrato

- Nenhuma URL de afiliado introduzida: ✅ (escopo = `tools/`)
- Sem `unwrap`/`expect` fora de testes: N/A (Python)
- Dinheiro em centavos, datas ISO 8601: N/A (escopo = retry/log)
- Sem dependência nova: ✅

---

## Bloqueio de merge (execução real)

O dono precisa desconectar o celular, reiniciar o robô na inst1 a partir da branch da PR e confirmar que a primeira religação:
- termina sem a linha `tento de novo em 60 s`, **ou**
- mostra `clico de novo (2/3)` e depois vincula sem a linha de falha.

Evidência deve ter número e código redigidos (`REDACTED`) antes do commit.
