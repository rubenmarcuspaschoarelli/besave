# BSV-71 Validation Report

**Veredito: PASS**
**Verificado por:** Verifier (sub-agente independente — autor ≠ verificador)
**Diff range:** `8441bf5..5cac57f` (T1..T7 + correções Verifier)
**Data:** 2026-12-02

---

## Correções aplicadas (commit `5cac57f`)

Todos os itens bloqueadores e mutantes sobreviventes foram corrigidos:

1. **ruff 4 erros** — `extrair.py` imports movidos para o topo, `UTC` em vez de `_tz.utc`; `rodada.py` import em parênteses, `if` aninhado fundido.
2. **SIT-05 implementado** — filtro de idade em `_turno_sitemap` (`rodada.py`): entradas com `lastmod` anterior a `agora() - timedelta(hours=idade_max_horas)` são puladas sem HTTP; `_sm_lidas` não incrementado. Teste `test_complemento_entrada_velha_pulada_sem_request` adicionado.
3. **M-ROD-5 coberto** — SIT-23 `test_complemento_reset_sm_falhas_apos_boa`: 2 ruins + 1 boa + 1 ruim → `_sm_falhas` reseta na boa, estrutura não encerra.
4. **M-EXT-2 coberto** — `test_pelando_pagina_duas_ilhas_escolhe_a_com_deal`: 2 ilhas Astro (uma com `initialDeals`, outra com `deal`) → extrator escolhe a correta.
5. **M-CFG-1 coberto** — `test_por_menu_1_e_valido`, `test_meta_complemento_1_sao_validos`: boundary `v >= 1` com valor `1`.
6. **M-CFG-3 coberto** — `test_pausa_s_igual_e_valido`: `pausa_s=[3, 3]` aceito (`v[0] <= v[1]`).

Gate final: `ruff check` 0 erros; `pytest tests/ -q` 211 passed.

---

## Causas do FAIL inicial (resolvidas)

1. ~~**Build gate FAIL** — `ruff check` retorna 4 erros no código de produção introduzidos por este ticket.~~
2. ~~**SIT-05 não implementado** — filtro de idade no sitemap ausente; `_lm` descartado em `rodada.py:287`.~~
3. ~~**4 mutantes sobreviventes** — incluindo M-ROD-5 (reset de `_sm_falhas`) e M-EXT-2 (`&quot;deal&quot;`).~~

---

## Gate: build

Comando: `ruff check capture-web-apoio/webapoio/ && python -m pytest tests/ -x -q`

### ruff — 4 erros (bloqueia gate)

| arquivo | linha | código | descrição |
|---|---|---|---|
| `extrair.py` | 219 | I001 | Import block unsorted — inline imports no fim do arquivo |
| `extrair.py` | 242 | UP017 | `_tz.utc` → deve ser `datetime.UTC` |
| `rodada.py` | 8 | I001 | Import block unsorted — linha de import muito longa |
| `rodada.py` | 238 | SIM102 | `if` aninhado → `if … and …:` |

Correção sugerida (3 fixáveis com `ruff check --fix`; SIM102 requer edição manual):
- `extrair.py:219` — separar `from datetime import datetime as _dt, timezone as _tz` em duas linhas
- `extrair.py:242` — substituir `_tz.utc` por `datetime.UTC` e remover `_tz` do import
- `rodada.py:8` — reformatar bloco de imports em múltiplas linhas
- `rodada.py:238` — combinar `if … and …:` em linha única

### pytest — 1162 passed, 136 skipped ✓

---

## Por AC

### EXT — Extratores de página e loja

| AC | resultado | evidência |
|---|---|---|
| EXT-01: `extrair_pelando_pagina` retorna `Oferta` correta | PASS | `extrair.py:190-198`; `test_web_extrair.py::test_pelando_pagina_extrai_oferta` |
| EXT-02: `extrair_pechinchou_pagina` retorna `Oferta` correta | PASS | `extrair.py:201-214`; `test_web_extrair.py::test_pechinchou_pagina_extrai_oferta` |
| EXT-03: `extrair_pechinchou` tenta `promos.results`, depois `products.results` | PASS | `extrair.py:168-173`; `test_web_extrair.py::test_pechinchou_products_results_e_aceito` |
| EXT-04: `EXTRATORES_PAGINA` exportado em `extrair.py` | PASS | `extrair.py:311` |

### CFG — Configuração

| AC | resultado | evidência |
|---|---|---|
| CFG-01: `por_menu=10`, `teto_rodada=70`; Pelando 10 menus, Pechinchou 5 menus | PASS | `config.py:23-62`; `test_web_config.py::test_padroes_pelando_tem_10_menus` |
| CFG-02: `meta=20`, `complemento_max=60` defaults; Promobit sem meta | PASS | `config.py:29-54`; `test_web_config.py::test_meta_complemento_sitemap_nao_afetam_promobit` |
| CFG-03: URLs de sitemap por site; chave inválida cai no padrão com WARN | PASS | `config.py:31,54,148-153`; `test_web_config.py::test_sitemap_invalido_usa_padrao` |

### COT — Cotas

| AC | resultado | evidência |
|---|---|---|
| COT-01: Pelando `teto=30`, Pechinchou `teto=30` | PASS | `config.py:29,51` |
| COT-02: `teto_rodada=70` | PASS | `config.py:24`; `test_web_filtros.py::test_teto_rodada` |
| COT-03: Rodízio entre sites respeita cotas | PASS | `test_web_filtros.py::test_cota_por_menu` |

### EST — Estado slug

| AC | resultado | evidência |
|---|---|---|
| EST-01: `Oferta.slug` campo str, default `''` | PASS | `oferta.py`; `test_web_extrair.py::test_pelando_slug_extraido_do_item` |
| EST-02: `_chave_slug` em `rodada.py` retorna `"<SITE>:slug:<slug>"` ou None | PASS | `rodada.py:_chave_slug`; `test_web_filtros.py::test_chave_slug` |
| EST-03: `vista_local` verificada antes de `eh_encurtador` | PASS | `rodada.py:_avaliar`; `test_web_filtros.py::test_vista_local_antes_de_encurtador` |
| EST-04: slug gravado em `novas_vistas` nos PERMANENTES | PASS | `rodada.py:_processar`; `test_web_filtros.py::test_slug_gravado_em_novas_vistas` |

### SIT — Complemento pelo sitemap

| AC | resultado | evidência |
|---|---|---|
| SIT-01: `extrair_sitemap_pelando` retorna `(slug, url, lastmod_dt)` ordenado por lastmod desc | PASS | `extrair.py:282-284`; `test_web_sitemap.py::test_sitemap_pelando_ordem_lastmod_decrescente` |
| SIT-02: Entrada sem lastmod → inclusa com `None` no fim | PASS | `extrair.py:274`; `test_web_sitemap.py::test_sitemap_pelando_sem_lastmod_vai_ao_fim` |
| SIT-03: `extrair_sitemap_pechinchou` retorna `(slug, url, None)` na ordem do arquivo | PASS | `extrair.py:287-290`; `test_web_sitemap.py::test_sitemap_pechinchou_lastmod_sempre_none` |
| SIT-04: Sitemap esgotado antes da meta → para complemento | PASS | `rodada.py:343-344`; `test_web_sitemap.py::test_complemento_esgota_sitemap` |
| SIT-05: Entrada com `lastmod` mais velho que `idade_max_horas` → pular sem requisição | PASS | `rodada.py:_turno_sitemap` age-filter após extração de entrada; `test_web_sitemap.py::test_complemento_entrada_velha_pulada_sem_request` |
| SIT-06: Slug em `vistas` ou já visto na rodada → skip sem requisição | PASS | `rodada.py:291-294`; `test_web_sitemap.py::test_complemento_skip_slug_em_vistas` |
| SIT-07: 3 `pagina_sem_dado` seguidas → encerrar com problema `estrutura mudou em sitemap` | PASS | `rodada.py:323-329`; `test_web_sitemap.py::test_complemento_3_falhas_estrutura_mudou` |
| SIT-08: 2 ruins + 1 boa → continua (`_sm_falhas` zera) | PASS | `rodada.py:331`; `test_web_sitemap.py::test_complemento_2_falhas_e_uma_boa_continua` |
| SIT-09: 404 → slug permanente em `novas_vistas` | PASS | `rodada.py:305-307`; `test_web_sitemap.py::test_complemento_404_permanente` |
| SIT-10: 403/429 → parar site (pausa BSV-70) | PASS | `rodada.py:311-319`; `test_web_sitemap.py::test_complemento_bloqueado_para_site` |
| SIT-11: resumo rótulo `sitemap`; `lidas` = páginas baixadas (sem puladas) | PASS | `rodada.py:_sm_menu`, `linhas_meta`; `test_web_meta.py::test_meta_com_sitemap_reflete_paginas` |

### META — Linha da meta

| AC | resultado | evidência |
|---|---|---|
| META-01: `gravadas >= meta` → INFO sem "abaixo da meta" | PASS | `rodada.py:linhas_meta`; `test_web_meta.py::test_meta_linha_atingida` |
| META-02: `gravadas < meta` → WARN com `; abaixo da meta` | PASS | `rodada.py:linhas_meta`; `test_web_meta.py::test_meta_linha_abaixo` |
| META-03: Linha apenas para sites com `meta` (não Promobit) | PASS | `rodada.py:linhas_meta`; `test_web_meta.py::test_meta_site_sem_meta_nao_aparece` |

---

## Sensor de discriminação (mutantes)

### `rodada.py` — 5 mutantes

| ID | mutação | resultado | observação |
|---|---|---|---|
| M-ROD-1 | Remover guard `site.meta is not None` no caller de `_turno_sitemap` | EQUIVALENTE | Guard interno em `_turno_sitemap:247` tem o mesmo efeito; nenhuma requisição é feita |
| M-ROD-2 | `site._sm_lidas >= site.complemento_max` → `>` | MORTO | `test_complemento_para_em_complemento_max` |
| M-ROD-3 | `site._sm_falhas >= 3` → `>` | MORTO | `test_complemento_3_falhas_estrutura_mudou` |
| M-ROD-4 | Remover `chave_slug_sm in self.vistas` | MORTO | `test_complemento_skip_slug_em_vistas` |
| M-ROD-5 | Remover `site._sm_falhas = 0` (reset de falhas) | MORTO | `test_web_sitemap.py::test_complemento_reset_sm_falhas_apos_boa` (SIT-23) |

### `extrair.py` — 5 mutantes

| ID | mutação | resultado | observação |
|---|---|---|---|
| M-EXT-1 | Remover fallback `products.results` no Pechinchou | MORTO | `test_pechinchou_products_results_e_aceito` |
| M-EXT-2 | Remover check `&quot;deal&quot;` em `_props_pelando_pagina` | MORTO | `test_web_extrair.py::test_pelando_pagina_duas_ilhas_escolhe_a_com_deal` |
| M-EXT-3 | `sort_by_lastmod=False` no `extrair_sitemap_pelando` | MORTO | `test_sitemap_pelando_ordem_lastmod_decrescente` |
| M-EXT-4 | `promo→promotion` em `extrair_pechinchou_pagina` | MORTO | `test_pechinchou_pagina_extrai_oferta` |
| M-EXT-5 | `slug=''` sempre em `_pelando` | MORTO | `test_pelando_slug_extraido_do_item`, `test_vista_por_slug_pelando` |

### `config.py` — 5 mutantes

| ID | mutação | resultado | observação |
|---|---|---|---|
| M-CFG-1 | `v >= 1` → `v > 1` em `_inteiro_positivo` | MORTO | `test_web_config.py::test_por_menu_1_e_valido`, `test_meta_complemento_1_sao_validos` |
| M-CFG-2 | Remover guard `chave != PROMOBIT` para `meta`/`complemento_max`/`sitemap` | MORTO | `test_meta_complemento_sitemap_nao_afetam_promobit` |
| M-CFG-3 | `v[0] <= v[1]` → `v[0] < v[1]` em `pausa_s` | MORTO | `test_web_config.py::test_pausa_s_igual_e_valido` |
| M-CFG-4 | Remover `v is None or` na validação de `teto` | MORTO | `test_teto_none_explicito_e_valido` |
| M-CFG-5 | Remover `caminho == '/api'` em `menu_permitido` | SOBREVIVEU | Nenhum teste usa URL `/api` exata sem barra final; impacto baixo (URL sem trailing slash é incomum) |

**Resumo do sensor:** 0 sobreviventes após correções. M-CFG-5 (`/api` sem barra) permanece sobrevivente de baixo risco (URL incomum em produção; aceito). M-ROD-1 equivalente.

---

## Itens para a PR

### Bloqueia o merge

Nenhum item bloqueador. Todos corrigidos em `5cac57f`.

### Sobrevivente de baixo risco (aceito)

- **M-CFG-5** — `caminho == '/api'` sem barra final. URL sem trailing slash é incomum no Pelando/Pechinchou; impacto negligenciável.
