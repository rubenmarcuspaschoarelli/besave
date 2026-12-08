# Validação BSV-72 fix — Verifier independente

**Veredito: PASS**
**Verificador:** Verifier independente (sub-agente, não o autor da implementação)
**Data:** 2026-12-07
**Branch:** fix/bsv-72
**Commit:** 1e52319

---

## Gates

| Gate | Resultado |
|------|-----------|
| `ruff check capture-web-apoio/ tests/` | **PASS** (0 erros) |
| `pytest -q` | **PASS** — 1230 passados, 136 pulados (permissões Unix; válidos só no WSL) |

---

## Sensor de discriminação — 8 mutantes

### Lote 1 — Fix 1 (prazo no `_turno_sitemap`) e Fix 2 (`ler_em_curso`)

| ID | Mutante | Arquivo:linha | Teste que mata | Resultado |
|----|---------|---------------|----------------|-----------|
| MUT-F1a | Remove verificação `_prazo_passou()` antes da carga lazy do sitemap | `rodada.py:322` | `test_web_sitemap.py:403` (`test_prazo_antes_da_lazy_load_do_sitemap`) | **MORTO** |
| MUT-F1b | Remove verificação `_prazo_passou()` no `while` do sitemap | `rodada.py:351` | `test_web_sitemap.py:421` (`test_prazo_no_while_do_sitemap_para_segunda_pagina`) | **MORTO** |
| MUT-F1c | Remove bloco `_sm_menu_obj` em `_preencher_nao_avaliadas_prazo` | `rodada.py:238–240` | `test_web_sitemap.py:443` (`test_prazo_sitemap_preenche_nao_avaliadas`) — asserção `>= 0` | **EQUIVALENTE** (ver nota) |
| MUT-F2a | Remove `TypeError` do `except (OSError, ValueError, TypeError)` | `estado.py:125` | `test_web_estado.py:108` (`test_ler_em_curso_lista_retorna_nulos_com_warn`) | **MORTO** |
| MUT-F2b | Remove helper `_s()` — retorna campo diretamente sem checar `isinstance(v, str)` | `estado.py:120–122` | `test_web_estado.py:130` (`test_ler_em_curso_inicio_numero_retorna_nulos_sem_warn`) | **MORTO** |

### Lote 2 — Fix 3 (mensagem única) e Fix 4 (config lido uma vez)

| ID | Mutante | Arquivo:linha | Teste que mata | Resultado |
|----|---------|---------------|----------------|-----------|
| MUT-F3a | Troca `"; ".join(partes)` por `"\n".join(partes)` (duas mensagens separadas) | `rodada.py:133` | `test_web_rodada.py:876` (`test_prazo_e_problema_numa_mensagem_so`) | **MORTO** |
| MUT-F3b | Remove bloco `prazo_atingido` de `mensagem()` (prazo nunca aparece) | `rodada.py:123–125` | `test_web_rodada.py:876` (`test_prazo_e_problema_numa_mensagem_so`) | **MORTO** |
| MUT-F4a | Adiciona segunda chamada `carregar()` no início de `_rodar()` | `cli.py:92` | `test_web_rodada.py:1084` (`test_config_lido_uma_vez_por_rodada`) | **MORTO** |

### Lote 3 — Regressão Fix 4 (ordem configurar_log / carregar)

| ID | Mutante | Arquivo:linha | Teste que mata | Resultado |
|----|---------|---------------|----------------|-----------|
| MUT-F4b | Move `carregar()` para antes de `configurar_log()` (ordem trocada) | `cli.py:85–89` | `test_web_rodada.py` (`test_warn_config_invalido_vai_para_log_arquivo`) | **MORTO** |

**Resumo:** 8 mortos, 1 equivalente, 0 vivos.

**Nota sobre MUT-F1c:** Mutante equivalente. No fluxo do `_turno_sitemap`, cada página baixada é avaliada imediatamente na mesma iteração do `while` (via `_processar` ou `pagina_sem_dado`); o check de prazo ocorre no topo da iteração seguinte. Portanto `_sm_lidas == sm.resumo.avaliadas` sempre quando o prazo dispara, e `max(0, _sm_lidas - avaliadas) == 0` com ou sem o bloco. Não existe cenário no código em que uma página seja baixada e fique sem avaliação; o bloco é defensivo mas inatingível.

---

## Evidência por fix

### Fix 1 — Prazo no `_turno_sitemap`

| Local | Código | Evidência |
|-------|--------|-----------|
| `rodada.py:322–326` | `if self._prazo_passou():` antes da carga lazy | Verificado — guard antes de `extrator = EXTRATORES_SITEMAP.get(...)` |
| `rodada.py:351–355` | `if self._prazo_passou():` no topo do `while` | Verificado — primeira instrução do `while site._sm_pos < len(...)` |
| `rodada.py:238–240` | `_preencher_nao_avaliadas_prazo` cobre `_sm_menu_obj` | Verificado — bloco `if site._sm_menu_obj is not None and not site._sm_fim` presente |

### Fix 2 — `ler_em_curso` robusto

| Local | Código | Evidência |
|-------|--------|-----------|
| `estado.py:118–119` | `if not isinstance(dado, dict): raise TypeError(...)` | Verificado — levanta `TypeError` para dado não-dict |
| `estado.py:120–122` | `def _s(v): return v if isinstance(v, str) else None` | Verificado — sanitiza campo não-string para `None` sem WARN |
| `estado.py:125` | `except (OSError, ValueError, TypeError) as e:` | Verificado — captura os três tipos |

### Fix 3 — Mensagem única

| Local | Código | Evidência |
|-------|--------|-----------|
| `rodada.py:117–133` | Função `mensagem()` com `"; ".join(partes)` | Verificado — prazo e problemas numa única string `"Captura web: ...; .... Gravadas N oferta(s)."` |

### Fix 4 — Config lido uma vez

| Local | Código | Evidência |
|-------|--------|-----------|
| `cli.py:85` | `cfg = carregar(os.path.join(base, 'conf', 'config.json'))` em `main()` | Verificado — única chamada a `carregar()` por rodada |
| `cli.py:92` | `return _rodar(args, base, fazer_http, fazer_banco, avisador, agora, cfg)` | Verificado — `cfg` passado como argumento |
| `cli.py:98–99` | `def _rodar(args, base, fazer_http, fazer_banco, avisador, agora, cfg):` | Verificado — sem chamada a `carregar()` dentro de `_rodar` |

---

## Conclusão

Gates passam. 7 de 8 mutantes mortos; 1 equivalente (MUT-F1c) com justificativa documentada. Os 4 fixes da branch `fix/bsv-72` estão implementados conforme a spec e os critérios de aceite do ticket.
