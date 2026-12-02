# BSV-71 Tasks

## Gate Check Commands

| Level | Command |
|---|---|
| quick | `cd tools && python -m pytest tests/test_web_extrair.py tests/test_web_filtros.py tests/test_web_rodada.py -x -q 2>&1` |
| full | `cd tools && python -m pytest tests/test_web_extrair.py tests/test_web_filtros.py tests/test_web_rodada.py tests/test_web_sitemap.py tests/test_web_meta.py tests/test_web_estado.py -x -q 2>&1` |
| build | `cd tools && ruff check capture-web-apoio/webapoio/ && python -m pytest tests/ -x -q 2>&1` |

## Test Coverage Matrix

| Layer | Coverage expectation |
|---|---|
| `webapoio/extrair.py` | Extratores: um teste por extrator novo + erro de estrutura |
| `webapoio/config.py` | Validação de `meta`, `complemento_max`, `sitemap`; padrões novos |
| `webapoio/rodada.py` | Slug state, vista_local antes de encurtador, sitemap complement, cotas |
| `webapoio/cli.py` | Linhas `[meta]` no log |

---

## Execution Plan

### T1 — Slug no Oferta e extratores de página/loja

**Files**: `webapoio/oferta.py`, `webapoio/extrair.py`, `tools/tests/fixtures/web/` (3 fixtures novas)

**Done when**:
- `Oferta.slug` existe (str, default ''); `_pelando` popula de `item.get('slug', '')`
- `extrair_pechinchou` tenta `promos.results`, depois `products.results`; fixture `pechinchou_loja_amazon.html` passa
- `extrair_pelando_pagina(pagina)` retorna Oferta correta da fixture `pelando_pagina.html`
- `extrair_pechinchou_pagina(pagina)` retorna Oferta correta da fixture `pechinchou_pagina.html`
- Página sem dado → `Extracao(erro=…)` em ambos os extratores de página
- `EXTRATORES_PAGINA` exportado em `extrair.py`

**Tests**: `test_web_extrair.py` (adicionar casos)
**Gate**: quick

**Status**: [x] done

---

### T2 — Config: padrões novos + menus + meta/complemento_max/sitemap

**Files**: `webapoio/config.py`, `tools/capture-web-apoio/conf/config.example.json`

**Done when**:
- `por_menu` default 10, `teto_rodada` default 70
- `teto` Pelando 30, `teto` Pechinchou 30
- Pelando: 10 menus (3 existentes + 7 comunidades)
- Pechinchou: 5 menus (sem `/mais-pontuados`, com `/lojas/amazon`)
- `meta` default: `{PELANDO: 20, PECHINCHOU: 20}` por site; Promobit ausente
- `complemento_max` default 60 por site (Pelando/Pechinchou)
- `sitemap` por site: URL do sitemap (Pelando: `.../sitemaps/promotions_recent.xml`; Pechinchou: `.../sitemap/last-offers.xml`; Promobit: ausente)
- Chave inválida cai no padrão com WARN
- `config.example.json` atualizado

**Tests**: `test_web_config.py` (adicionar casos para campos novos)
**Gate**: quick

**Status**: [ ] pending

---

### T3 — Estado: slug em novas_vistas + vista_local antes do encurtador

**Files**: `webapoio/rodada.py`

**Done when**:
- Função `_chave_slug(site_chave, oferta)` retorna `"<SITE>:slug:<slug>"` ou `None`
- Em `_processar`, quando motivo em `PERMANENTES`, também grava `chave_slug` em `novas_vistas`
- Em `_avaliar` para não-Promobit: `chave_local in vistas` verificado **antes** de `eh_encurtador`
- Oferta com `meli.la` e `chave_local` em vistas → `vista_local` sem chamada ao `location`

**Tests**: `test_web_estado.py` (novo arquivo) ou adicionar em `test_web_filtros.py`
**Gate**: quick

**Status**: [ ] pending

---

### T4 — Sitemap: parsing XML

**Files**: `webapoio/extrair.py` (adicionar `extrair_sitemap_pelando`, `extrair_sitemap_pechinchou`), `tools/tests/fixtures/web/pelando_sitemap.xml`, `tools/tests/fixtures/web/pechinchou_sitemap.xml`

**Done when**:
- `extrair_sitemap_pelando(xml)` retorna lista de `(slug, url, lastmod_dt)` ordenada por `lastmod` decrescente
- `extrair_sitemap_pechinchou(xml)` retorna lista de `(slug, url, None)` na ordem do arquivo
- Entrada sem `<lastmod>` no Pelando → incluída com `lastmod=None` no fim
- Entrada sem slug válido (URL sem path final) → excluída
- XML inválido / namespace diferente → retorna lista vazia sem levantar exceção

**Tests**: `test_web_sitemap.py` (novo arquivo)
**Gate**: quick

**Status**: [ ] pending

---

### T5 — Rodada: complemento pelo sitemap

**Files**: `webapoio/rodada.py`

**Done when**:
- `_Site` tem campos: `meta`, `sitemap_cfg`, `_sm_entradas`, `_sm_pos`, `_sm_lidas`, `_sm_gravadas`, `_sm_paginas`, `_sm_falhas`, `_sm_fim`, `_slugs_rodada` e resumo do sitemap em `r.resumo`
- `_turno`: após todos os menus prontos, chama `_turno_sitemap` se meta não atingida
- `_turno_sitemap`: 1 request por chamada; skip por slug sem request; para em meta/complemento_max/teto/fim
- 3 `pagina_sem_dado` seguidas → `problema('estrutura mudou em sitemap')`, `_sm_fim=True`
- 2 seguidas e uma boa → continua (`_sm_falhas` zera)
- `sem_pagina` (404) → permanente (grava slug em novas_vistas)
- 403/429 → `Bloqueado` → site para (pausa BSV-70)
- `nao_avaliadas` correto quando site para (incluindo sitemap)
- Sitemap só baixado quando o complemento começa (lazy)

**Tests**: `test_web_sitemap.py` (adicionar casos de complemento)
**Gate**: full

**Status**: [ ] pending

---

### T6 — Linha da meta

**Files**: `webapoio/rodada.py` (função `linhas_meta`), `webapoio/cli.py` (emitir a linha)

**Done when**:
- `linhas_meta(resultado, cfg)` retorna linhas `[meta] <Site>: gravadas=N meta=M (menus=X, sitemap=Y; paginas=P/max)`
- Abaixo da meta: mesma linha com `; abaixo da meta`
- Apenas sites com `meta` configurada
- `cli._rodar` emite as linhas via `log.info` / `log.warning`

**Tests**: `test_web_meta.py` (novo arquivo)
**Gate**: full

**Status**: [ ] pending

---

### T7 — README atualizado

**Files**: `tools/capture-web-apoio/README.md`

**Done when**:
- Seção sobre complemento pelo sitemap
- Como ler a linha `[meta]`
- O que fazer com `estrutura mudou em sitemap`

**Tests**: nenhum (docs)
**Gate**: build

**Status**: [ ] pending

---

## Dependency Graph

```
T1 (extratores) → T4 (sitemap parsing) → T5 (complemento)
T2 (config)     → T3 (estado)          → T5
T5              → T6 (meta)
T1,T2,T5,T6     → T7 (README)
```
