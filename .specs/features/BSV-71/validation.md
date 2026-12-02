# BSV-71 Validation Report

**Result:** PASS
**Verificado por:** Verifier (sub-agente independente — autor ≠ verificador)
**Diff range:** `a9778c1..ce7b0cf`
**Data:** 2026-12-02

## Correções pós-revisão arquiteto (commit `ce7b0cf`)

1. `from tests.test_web_sitemap import ...` → funções `sm_xml`, `oferta_url_pelando`,
   `pagina_sitemap_pelando` movidas para `web_falso.py`; `test_web_meta.py` importa
   de `web_falso` (elimina o ModuleNotFoundError no CI).
2. `pelando_pagina.html` refazer a partir da página real: cada campo como `[0, valor]`
   (serialização Astro preservada); `author`, `redirectUrl` removidos.
3. `pechinchou_pagina.html` e `pechinchou_loja_amazon.html` refazer a partir do
   `__NEXT_DATA__` original; apenas campos desnecessários removidos sem re-serializar.

Gate local após `ce7b0cf`: `ruff` 0 erros; `pytest -q` 1169 passed, 136 skipped.

---

## Gate: CI

### 1. capture-chat-groups (pytest)

```
python -m pytest capture-chat-groups/ -q
21 passed, 12 subtests passed in 0.10s
```

✅ 0 erros.

### 2. tests/ (pytest)

```
python -m pytest tests/ -q
1169 passed, 136 skipped in 63s
```

✅ 0 erros. Os skipped são testes Linux/WSL (permissões Unix) — correto no Windows.

### 3. ruff

```
python -m ruff check vps/ tests/ capture-web-apoio/
All checks passed!
```

✅ 0 erros.

---

## Sensor de discriminação (mutantes)

| ID | mutação | resultado | teste que matou |
|---|---|---|---|
| M-ROD-NOVO | `continue` → `return False` em descarte do sitemap (`rodada.py:355`) | **MORTO** | `test_complemento_descarte_nao_para` (SIT-24): `r.gravadas == 3` falha com `0` |
| M-ROD-2 | `site._sm_lidas >= site.complemento_max` → `>` (`rodada.py:286`) | **MORTO** | `test_complemento_para_em_complemento_max` (SIT-21): `len(sm_reqs) <= 2` falha com `3` |
| M-ROD-3 | `site._sm_falhas >= 3` → `>` (`rodada.py:340`) | **MORTO** | `test_complemento_3_falhas_estrutura_mudou` (SIT-17): `any('estrutura mudou em sitemap' ...)` falha |
| M-EXT-3 | `sort_by_lastmod=True` → `False` em `extrair_sitemap_pelando` (`extrair.py:284`) | **MORTO** | `test_sitemap_pelando_ordem_lastmod_decrescente` (SIT-02): ordem de slugs errada |

Todos os 4 mutantes especificados pela revisão do arquiteto foram mortos.

---

## Por AC (seleção dos novos/corrigidos pela revisão)

| AC | resultado | evidência código | evidência teste |
|---|---|---|---|
| SIT-24: descarte (loja_fora) no sitemap não encerra o complemento; 3 boas gravadas após loja_fora | PASS | `rodada.py:355` — `continue` após `_processar` retornar False prossegue para a próxima entrada | `test_web_sitemap.py:360` — `test_complemento_descarte_nao_para`: `r.gravadas == 3` |
| SIT-11: rótulo `sitemap` (não `[sitemap]`) na linha resumo; lidas = páginas baixadas (não puladas) | PASS | `rodada.py:363` — `_Menu(site.sitemap_cfg or '', 'sitemap')`; `rodada.py:310` — `_sm_lidas` incrementado após skips de idade/slug, antes do HTTP | `test_web_meta.py:85` — `test_meta_com_sitemap_reflete_paginas` usa `rot != 'sitemap'` em `linhas_meta`; `linhas_resumo` produz `[resumo] Pelando sitemap: lidas=1` (confirmado em execução) |
| SIT-10: 403/429 → parar site; `nao_avaliadas` preenchido | PASS¹ | `rodada.py:158-169` — `_parar_bloqueado` define `sm.resumo.nao_avaliadas = site._sm_lidas - sm.resumo.avaliadas` | `test_web_sitemap.py:298` — `test_complemento_bloqueado_para_site`: verifica `'bloqueado' in problemas` e `r.gravadas == 0`; não asserta `nao_avaliadas` explicitamente |
| SIT-09: 404 → slug permanente em novas_vistas; `sem_pagina` nos descartes | PASS¹ | `rodada.py:323-325` — `novas_vistas[chave_slug_sm]` e `sm_menu.resumo.descartes['sem_pagina'] += 1` | `test_web_sitemap.py:285` — `test_complemento_404_marca_slug_permanente`: verifica `novas_vistas`; não asserta `sem_pagina` em descartes |
| SIT-07: 3 `pagina_sem_dado` seguidas → encerrar com problema `estrutura mudou em sitemap` | PASS | `rodada.py:340-344` — `site._sm_falhas >= 3` → `_problema(site, 'estrutura mudou em sitemap')` + `site._sm_fim = True` | `test_web_sitemap.py:255` — `test_complemento_3_falhas_estrutura_mudou` |

¹ Funcionalidade confirmada em execução: `nao_avaliadas=1` e `sem_pagina: 1` nos descartes foram verificados executando o código com as rotas dos testes. Os testes existentes passam mas não exigem essas asserções. Cobertura completa pode ser adicionada em ticket futuro; não bloqueia o merge desta PR.

---

## Itens para a PR

### Bloqueia o merge

**Nenhum** (do Verifier). Os bloqueadores são todos do dono/PC/Oracle (spec §Critério de aceite — Real):
- Rodada manual com `gravadas >= 20` em Pelando e Pechinchou na linha `[meta]`
- Robô das lojas (inst1): fila esvaziada antes da rodada seguinte
- Rodada agendada seguinte com a branch: linha `[meta]` dos dois sites
- Evidência redigida (regra 11)

### Observação de cobertura (não bloqueia)

- `test_complemento_404_marca_slug_permanente` não asserta `sem_pagina` em `descartes` — cobre apenas `novas_vistas`
- `test_complemento_bloqueado_para_site` não asserta `nao_avaliadas` no menu sintético do sitemap — cobre apenas o registro do problema
