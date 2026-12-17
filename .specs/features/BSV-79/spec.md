# BSV-79 — WhatsApp na barra do canal e links dos canais em nova aba

Fonte: `docs/specs/BSV-79.md` (branch `docs/bsv-79-barra-canais`). Escopo: `apps/site/`.

## Problem Statement

A barra do canal fala só do Telegram, e os links dos canais (topo, rodapé, barra) abrem na mesma aba:
o visitante sai do site.

## Goals

- [ ] Barra cita os dois canais quando `CONFIG.canalWhatsapp` existe.
- [ ] Os 6 links de canal abrem em outra aba; nenhum outro link muda.

## Out of Scope

| Feature | Reason |
| ------- | ------ |
| WhatsApp na 404, oferta (worker) e aviso | Fora da spec |
| Trocar desenho dos ícones do topo | Fora da spec |
| Contagem de cliques nos canais | Fora da spec |

## Assumptions & Open Questions

| Assumption / decision | Chosen default | Rationale | Confirmed? |
| --------------------- | -------------- | --------- | ---------- |
| Teste da BSV-76 "barra sem WhatsApp" | Passa a exigir o link | Regra 5 da spec: a spec mudou | y |
| Onde testar o caso `canalWhatsapp: null` | Função pura `canaisBarra` em `config.ts` + Vitest | Spec aceita "teste do componente ou da função"; sem lib de teste de componente no repo | y |

## User Stories

### P1: Visitante vê os dois canais e não perde o site ⭐ MVP

**Acceptance Criteria** (each line is one EARS pattern):

1. BSV79-01: WHERE `CONFIG.canalWhatsapp` is filled the bar SHALL read `Receba as ofertas primeiro no nosso canal do Telegram ou no nosso canal do WhatsApp`, with links `canal do Telegram` → `CONFIG.canal` and `canal do WhatsApp` → `CONFIG.canalWhatsapp`, in that order.
2. BSV79-02: IF `CONFIG.canalWhatsapp` is `null` or blank THEN the bar SHALL show only the current Telegram sentence and link (same `comLink` rule).
3. BSV79-03: The site SHALL give each channel link in header, footer and bar `target="_blank"` and `rel` containing `noopener`, and SHALL NOT give `target="_blank"` to non-channel links.
4. BSV79-04: WHEN the visitor closes the bar THEN the site SHALL hide it and keep the `localStorage` key `besave:barra-canal`.
5. BSV79-05: WHILE the viewport is 360 × 800 the page SHALL keep `scrollWidth ≤ 360` and the close button visible without overlapping the `canal do WhatsApp` link.

## Requirement Traceability

| Requirement ID | Story | Phase | Status |
| -------------- | ----- | ----- | ------ |
| BSV79-01 | P1 | Execute | Pending |
| BSV79-02 | P1 | Execute | Pending |
| BSV79-03 | P1 | Execute | Pending |
| BSV79-04 | P1 | Execute | Pending |
| BSV79-05 | P1 | Execute | Pending |

## Success Criteria

- [ ] e2e (`/`, `/elas/`) e Vitest verdes; `pnpm lint && pnpm check && pnpm test && pnpm build` verdes.
- [ ] Prints 1280 e 360 da barra e do topo olhados antes da PR.
