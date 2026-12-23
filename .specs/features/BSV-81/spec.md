# BSV-81 — Captura web: 6 rodadas, desconto mínimo e cota por área

Fonte: `docs/specs/BSV-81.md`. Escopo: `tools/capture-web-apoio/` (+ `tools/tests/test_web_*.py`).

## Problem Statement

A captura web roda 3 vezes por dia, sem filtro de desconto e sem preferência de área: Elas (público inicial)
não tem prioridade. O dono decidiu 6 rodadas, desconto mínimo de 15% quando há preço "de" e uma reserva de
leitura por área (Elas 30%, outras 5%) que só muda a ordem dos menus, sem recusar oferta.

## Goals

- [ ] `agendar.ps1` com 08:00, 10:00, 12:00, 15:00, 17:00, 20:00.
- [ ] Descarte `desconto_baixo` (permanente) antes de qualquer requisição extra.
- [ ] Área da captura (menu do Pelando, categoria do Pechinchou), reserva por área, fases A/B e linha `[area]`.

## Out of Scope

| Feature | Reason |
| ------- | ------ |
| Promobit | Desligado; regra 3 da spec (sem mudança de comportamento) |
| `discountPercentage` do Pelando, página só para achar o "de" | Fora de escopo da spec |
| Área da captura no banco ou comparada com `DS_COMUNIDADE` | Regra 2; comparação é do teste real |
| Fase A no Pechinchou (menus de categoria do site) | Fora de escopo da spec |

## Assumptions & Open Questions

| Assumption / decision | Chosen default | Rationale | Confirmed? |
| --------------------- | -------------- | --------- | ---------- |
| Campo da categoria no Pechinchou | `subcategory.category.slug`; `category.slug` no topo, se existir, vence | A spec diz `category.slug`, mas a fixture e as 5 listas reais de 23/12 só têm `subcategory.category` (0 de 100 itens com `category` no topo) | n (relatar na PR) |
| Desconto no Promobit | Não aplicado | Regra 3: Promobit sem mudança de comportamento | y |
| Arredondamento do desconto | `ROUND_HALF_UP` sobre `Decimal` | `round()` do Python é bancário; 14,5% vira 15 como no `Math.round` do cliente | y |
| Gravadas da fase A contam no `por_menu` da fase B | Sim (mesmo `menu.gravadas`) | "o rodízio de hoje, sem mudança"; Elas com 21 > 10 não volta na fase B | y |
| Fase A sequencial por área | Elas até a reserva ou a fonte acabar, depois a próxima área; rodízio só entre menus da mesma área | Critério de aceite: as 21 primeiras do Pelando de `/c/para-elas`, as 4 seguintes de `/c/tech-lover` | y |
| Ordem das áreas | Elas; depois a ordem dos menus do Pelando no config; depois a dos valores de `areas_categoria` | "Elas primeiro e depois a ordem do config" | y |
| Área com fonte | Pelando habilitado com menu mapeado na lista de menus, ou Pechinchou habilitado com slug mapeado | "cada outra área que tiver fonte nesta rodada" | y |
| Fonte esgotada (`!`) | Todo menu do Pelando da área lido até o fim (`fim`) e, se a área tem slug no Pechinchou, os menus dele no fim e o sitemap lido até o fim (ou sem meta/sitemap; `meta` cheia é cota, não fim — ciclo 2). Site parado por teto, bloqueio ou pausa **não** conta (ciclo 1 do Verifier) | "fonte esgotada" = a área leu tudo o que tinha; parar por teto não é falta de oferta | y |
| `sem_mapa` (DEBUG) | Conta slugs das **gravadas** do Pechinchou sem mapeamento | Decompõe o `sem_area` da mesma linha | y |
| `cota_area_pct` sem `_outras` | Outras áreas com 0% | Chave opcional | y |
| `areas_menu` só no Pelando, `areas_categoria` só no Pechinchou | Chave no site errado é ignorada | Spec define uma chave por site | y |
| Percentual de Elas | `round_half_up(100 × ELAS / total)`; total 0 → 0% | Exemplo `(36%)` = 21/58 | y |

Open questions: none (o campo da categoria do Pechinchou, 1ª linha, segue como premissa e vai para a PR).

## User Stories

### P1: Seis rodadas por dia ⭐ MVP

1. BSV81-01: The `agendar.ps1 -Mostrar` SHALL print `horarios=08:00,10:00,12:00,15:00,17:00,20:00` by default, with limit `PT30M` unchanged.

### P1: Desconto mínimo ⭐ MVP

2. BSV81-02: WHEN an offer has `de > por` and `round_half_up((1 - por/de) × 100) < desconto_min_pct` THEN the round SHALL discard it as `desconto_baixo`.
3. BSV81-03: WHEN the discount equals `desconto_min_pct` THEN the round SHALL keep evaluating the offer.
4. BSV81-04: WHEN an offer has no `de` (or `de <= por`) THEN the round SHALL NOT discard it for discount.
5. BSV81-05: WHERE `desconto_min_pct` is 0 the round SHALL NOT discard any offer for discount.
6. BSV81-06: IF `desconto_min_pct` is not an integer in 0..90 THEN config SHALL use 15 and log a WARN.
7. BSV81-07: WHEN an offer is discarded as `desconto_baixo` THEN the round SHALL record it in `vistas.json` and SHALL NOT request the shortener for it.

### P1: Área da captura ⭐ MVP

8. BSV81-08: WHEN a Pelando offer comes from a menu in `areas_menu` THEN its capture area SHALL be the mapped value; general menus and the sitemap SHALL have no area.
9. BSV81-09: WHEN a Pechinchou offer has a category slug in `areas_categoria` THEN its capture area SHALL be the mapped value; an unmapped slug SHALL have no area.
10. BSV81-10: IF `areas_menu`, `areas_categoria` or `cota_area_pct` has a value outside the `Area` enum (or is malformed) THEN config SHALL use that key's default and log a WARN.
11. BSV81-11: The round SHALL NOT write the capture area to the queue (rows unchanged).

### P1: Reserva e fases ⭐ MVP

12. BSV81-12: The reserve of an area SHALL be `ceil(pct × teto_rodada / 100)` (70 → ELAS 21, others 4; 40 → ELAS 12, others 2).
13. BSV81-13: WHEN the round starts THEN phase A SHALL read only Pelando area menus, ELAS first and then config order, until each area's reserve is full or its source is exhausted, with `por_menu` = `max(por_menu, reserva)`.
14. BSV81-14: WHILE in phase A the round SHALL respect the site `teto` and `teto_rodada`.
15. BSV81-15: WHEN phase A ends THEN phase B SHALL be today's rotation, resuming each menu at its `pos` (no offer read twice or skipped).
16. BSV81-16: WHERE no area menu exists the round SHALL record the same rows as today's rotation.

### P1: Linha `[area]` ⭐ MVP

17. BSV81-17: WHEN the round ends THEN the CLI SHALL log INFO `[area] ELAS=g/r (p%) A=g/r … sem_area=n total=t`, with `!` after `g/r` when the reserve is not full and the source is exhausted.
18. BSV81-18: WHEN Pechinchou recorded offers with unmapped slugs THEN the CLI SHALL log DEBUG `[area] sem_mapa: slug(n), …`.

### P2: Documentação

19. BSV81-19: `config.example.json` SHALL carry `desconto_min_pct`, `cota_area_pct`, `areas_menu` (Pelando) and `areas_categoria` (Pechinchou); the README SHALL describe 6 rounds, discount rule, capture area, phases A/B, `[area]` and how to complete `areas_categoria`.

### P3: Ajustes do dono (revisão de 23/12/2026)

20. BSV81-20: The default `sites.PELANDO.teto` SHALL be 40 (code and `config.example.json`); WHEN the Pelando area reserves fill in phase A THEN phase B SHALL still record from the general menus up to 40.
21. BSV81-21: The README SHALL document the full `areas_categoria` block proposed by the owner for `config.json`, with `saude` unmapped; the code default SHALL keep only the three slugs of the spec.

## Requirement Traceability

| ID | Task | Status |
| -- | ---- | ------ |
| BSV81-01 | T1 | done |
| BSV81-02 | T3 | done |
| BSV81-03 | T3 | done |
| BSV81-04 | T3 | done |
| BSV81-05 | T3 | done |
| BSV81-06 | T2 | done |
| BSV81-07 | T3 | done |
| BSV81-08 | T4 | done |
| BSV81-09 | T4 | done |
| BSV81-10 | T2 | done |
| BSV81-11 | T4 | done |
| BSV81-12 | T5 | done |
| BSV81-13 | T5 | done |
| BSV81-14 | T5 | done |
| BSV81-15 | T5 | done |
| BSV81-16 | T5 | done |
| BSV81-17 | T6 | done |
| BSV81-18 | T6 | done |
| BSV81-19 | T7 | done |
| BSV81-20 | T8 | done |
| BSV81-21 | T9 | done |
