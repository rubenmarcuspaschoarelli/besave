# BSV-71 Specification: Captura web ≥20 ofertas por site por rodada

## Problem Statement

O robô de captura web grava entre 3 e 13 ofertas por site por rodada (18 total em 01/12). A meta
do dono é 20 por site. Os menus existentes cobrem apenas ~1 h de histórico; o sitemap de cada site
cobre 5 h (Pelando) ou todas as publicadas (Pechinchou), permitindo complementar pelo sitemap.

## Goals

- [ ] Pelando e Pechinchou gravam ≥ 20 ofertas por rodada (ou relatam o motivo do fim do complemento).
- [ ] Pechinchou aceita `/lojas/amazon` (`products.results`) além de `promos.results`.
- [ ] Estado local registra slug, evitando requisição ao encurtador em ofertas já vistas.

## Out of Scope

| Feature | Reason |
|---|---|
| Promobit | Regra 3 da spec; sem meta, sem sitemap |
| `/lojas/mercado-livre` | links `meli.la` → vitrine `/social/`; sem produto |
| Horários do agendamento | Fora de escopo explícito |
| Capacidade do robô das lojas (inst1) | Ticket próprio se necessário |

---

## Assumptions & Open Questions

| Assumption / decision | Chosen default | Rationale | Confirmed? |
|---|---|---|---|
| Sitemap carregado uma vez por rodada por site | Sim, quando o complemento começa | Economia de requisições | y |
| `pagina_sem_dado` conta para `lidas` apenas se a requisição foi feita | Não: lidas = páginas baixadas | Consistente com spec §Saída 2 | y |
| Slug sem slugs → só chave hoje | Usar `chave_local` sem chave_slug extra | Spec §Saída 3 | y |
| Sitemap 403/429 = bloqueio (mesmo que menu) | Sim, pausa BSV-70 | Spec §Saída 7 / Regra 1 | y |

**Open questions:** nenhuma — todas resolvidas na spec do ticket.

---

## User Stories

### P1: Extratores ampliados ⭐ MVP

**User Story**: Como robô, quero ler `/lojas/amazon` do Pechinchou e as páginas individuais dos dois sites para ter mais candidatas.

**Acceptance Criteria**:

1. WHEN `extrair_pechinchou` recebe HTML com `products.results` THEN SHALL retornar as ofertas sem erro.
2. WHEN `extrair_pelando_pagina` recebe HTML com ilha Astro `deal` THEN SHALL retornar exatamente 1 oferta com campos corretos.
3. WHEN `extrair_pechinchou_pagina` recebe HTML com `__NEXT_DATA__.props.pageProps.promo` THEN SHALL retornar exatamente 1 oferta com campos corretos.
4. IF página Pelando ou Pechinchou não tem o dado esperado THEN SHALL retornar `Extracao(erro=…)` sem levantar exceção.

IDs: **EXT-01, EXT-02, EXT-03, EXT-04**

---

### P1: Menus atualizados ⭐ MVP

**User Story**: Como robô, quero menus novos para ter mais candidatas por rodada.

**Acceptance Criteria**:

1. The config SHALL ter menus Pelando: `/recentes`, `/mais-baratos`, `/mais-quentes` + 7 comunidades (`/c/para-elas`, `/c/para-minha-familia`, `/c/para-meu-lar`, `/c/cultura`, `/c/tech-lover`, `/c/esporte-e-vida`, `/c/para-eles`).
2. The config SHALL ter menus Pechinchou: `/recentes`, `/destaques`, `/menor-preco`, `/pechinchas`, `/lojas/amazon` (sem `/mais-pontuados`).
3. The config SHALL ter `por_menu=10`, `teto_rodada=70`, `teto=30` para Pelando e Pechinchou.

IDs: **CFG-01, CFG-02, CFG-03**

---

### P1: Cotas atualizadas ⭐ MVP

**User Story**: Como robô, quero cotas corrigidas para suportar mais menus.

**Acceptance Criteria**:

1. The rodada SHALL respeitar `por_menu=10` (anterior: 5).
2. The rodada SHALL respeitar `teto=30` por site Pelando/Pechinchou.
3. The rodada SHALL respeitar `teto_rodada=70`.

IDs: **COT-01, COT-02, COT-03** (já testados pelo suite de cotas existente com novos padrões)

---

### P1: Estado local por slug ⭐ MVP

**User Story**: Como robô, quero registrar slug e verificar `vista_local` antes do encurtador para poupar requisições.

**Acceptance Criteria**:

1. WHEN oferta Pelando/Pechinchou é gravada ou descartada permanentemente THEN SHALL gravar também `<SITE>:slug:<slug>` em `novas_vistas`.
2. WHEN `vista_local` é checada para Pelando/Pechinchou THEN SHALL vir **antes** de resolver o encurtador.
3. WHEN oferta com `meli.la` tem `chave_local` em `vistas` THEN SHALL retornar `vista_local` sem nenhuma requisição ao encurtador.
4. IF item Pelando não tem campo `slug` THEN SHALL gravar só a chave normal (sem `chave_slug`).

IDs: **EST-01, EST-02, EST-03, EST-04**

---

### P1: Complemento pelo sitemap ⭐ MVP

**User Story**: Como robô, quero complementar com o sitemap quando os menus ficam abaixo da meta.

**Acceptance Criteria**:

1. WHILE `site.gravadas >= meta` the rodada SHALL não fazer nenhuma requisição ao sitemap.
2. WHEN complemento ativo e `site.gravadas < meta` THEN SHALL fazer GET da página, aplicar mesmos filtros e gravar.
3. WHEN complemento atinge `complemento_max` páginas (60) THEN SHALL parar (não buscar a 61ª).
4. WHEN sitemap esgota antes da meta THEN SHALL parar o complemento.
5. WHEN sitemap Pelando: entradas ordenadas por `lastmod` desc; entrada com `lastmod` mais velho que `idade_max_horas` THEN SHALL pular sem requisição.
6. WHEN slug da entrada está em `vistas` ou já visto na rodada THEN SHALL pular sem requisição.
7. WHEN `pagina_sem_dado` 3 seguidas THEN SHALL encerrar complemento com problema `estrutura mudou em sitemap`.
8. WHEN `pagina_sem_dado` 2 seguidas e página seguinte ok THEN SHALL continuar.
9. WHEN página com 404 THEN SHALL registrar como `sem_pagina` (permanente); entrará em `novas_vistas`.
10. WHEN 403/429 em página do sitemap ou no GET do sitemap THEN SHALL parar o site (pausa BSV-70).
11. The resumo do complemento SHALL ter rótulo `sitemap`; `lidas` = páginas baixadas (sem contar puladas).

IDs: **SIT-01..SIT-11**

---

### P1: Linha da meta ⭐ MVP

**User Story**: Como operador, quero ver uma linha `[meta]` por site para saber se a meta foi atingida.

**Acceptance Criteria**:

1. WHEN rodada encerra com `gravadas >= meta` THEN SHALL emitir `[meta] <Site>: gravadas=N meta=M (menus=X, sitemap=Y; paginas=P/60)` como INFO.
2. WHEN rodada encerra com `gravadas < meta` THEN SHALL emitir a mesma linha com `; abaixo da meta` como WARN.
3. The linha da meta SHALL ser emitida apenas para sites com `meta` configurada (não Promobit).

IDs: **META-01, META-02, META-03**

---

## Edge Cases

- IF sitemap XML inválido THEN SHALL tratar como erro de estrutura (problema no log) sem levantar exceção.
- IF sitemap retorna 404 THEN SHALL tratar como erro de estrutura.
- IF `complemento_max` = 0 ou ausente THEN SHALL usar padrão 60.
- IF `meta` ausente ou inválida THEN SHALL usar padrão 20 para Pelando/Pechinchou.
- IF entrada sem slug no sitemap THEN SHALL pular a entrada.

---

## Requirement Traceability

| Requirement ID | Story | Phase | Status |
|---|---|---|---|
| EXT-01 | P1: Extratores | Execute | Pending |
| EXT-02 | P1: Extratores | Execute | Pending |
| EXT-03 | P1: Extratores | Execute | Pending |
| EXT-04 | P1: Extratores | Execute | Pending |
| CFG-01 | P1: Menus | Execute | Pending |
| CFG-02 | P1: Menus | Execute | Pending |
| CFG-03 | P1: Menus | Execute | Pending |
| COT-01 | P1: Cotas | Execute | Pending |
| COT-02 | P1: Cotas | Execute | Pending |
| COT-03 | P1: Cotas | Execute | Pending |
| EST-01 | P1: Estado slug | Execute | Pending |
| EST-02 | P1: Estado slug | Execute | Pending |
| EST-03 | P1: Estado slug | Execute | Pending |
| EST-04 | P1: Estado slug | Execute | Pending |
| SIT-01..11 | P1: Sitemap | Execute | Pending |
| META-01 | P1: Meta | Execute | Pending |
| META-02 | P1: Meta | Execute | Pending |
| META-03 | P1: Meta | Execute | Pending |

## Success Criteria

- [ ] `pytest` e `ruff check` do job `tools` verdes
- [ ] Teste real: `gravadas >= 20` para Pelando e Pechinchou na linha `[meta]`, ou motivo do fim do complemento
- [ ] Nenhum 403/429 durante o teste real
