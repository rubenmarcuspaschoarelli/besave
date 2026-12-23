# BSV-80 — Público `Infantil` aceito em `PRODUTO_PUBLICO`

Fonte: `docs/specs/BSV-80.md`. Escopo: `tools/capture-store-pages/` (+ teste em `tools/tests/`).

## Problem Statement

`PUBLICOS_VALIDOS` tem `Infantil` desde 14/10; `CK_PRODUTO_PUBLICO` não. O INSERT em `PRODUTO_PUBLICO`
falha (`ORA-02290`), a transação de `gravar_classificacao` volta inteira, e 167 produtos ficaram sem N:N.

## Goals

- [ ] SQL do dono (`ALTER_CK_PRODUTO_PUBLICO_INFANTIL.sql`) e DDL de referência com os 7 valores.
- [ ] Teste de deriva DDL × `PUBLICOS_VALIDOS`.
- [ ] `classificar_produtos.py --sem-publico` recupera os produtos sem `PRODUTO_PUBLICO`.

## Out of Scope

| Feature | Reason |
| ------- | ------ |
| `Infantil` no site | Contrato já mapeia (§2.2) |
| `CHECK` → tabela de domínio | Fora da spec |
| Transações separadas comunidade/público | Fora da spec |

## Assumptions & Open Questions

| Assumption / decision | Chosen default | Rationale | Confirmed? |
| --------------------- | -------------- | --------- | ---------- |
| Como contar `G` (gravados) | `gravar_classificacao` devolve `True`/`False` (continua sem propagar exceção) | Sem o SQL, `G = 0` tem de sair do resultado real, não de "chamou a função" (regra 3, lição 29) | y |
| Produto sem `PRODUTO_PUBLICO` e com `DS_PUBLICO` nulo | Não grava; mostra o id e indica o modo sem opção | O valor a gravar é o `DS_PUBLICO` lido; nulo não grava público nenhum | y |

## User Stories

### P1: Dono recupera os produtos `Infantil` ⭐ MVP

**Acceptance Criteria** (each line is one EARS pattern):

1. BSV80-01: The DDL `sql/CREATE_TABLE_PRODUTO_PUBLICO.sql` SHALL list in `CK_PRODUTO_PUBLICO` exactly the set `PUBLICOS_VALIDOS`.
2. BSV80-02: The `ADD CONSTRAINT` of `sql/ALTER_CK_PRODUTO_PUBLICO_INFANTIL.sql` SHALL list exactly the set `PUBLICOS_VALIDOS`, with `SELECT` before/after and a commented rollback.
3. BSV80-03: WHEN `--sem-publico` runs THEN the script SHALL select products with `NOT EXISTS` in `PRODUTO_PUBLICO` and call `gravar_classificacao` with the recalculated communities and the stored `DS_PUBLICO`.
4. BSV80-04: WHILE `--sem-publico` runs the script SHALL NOT execute `UPDATE BESAVE.PRODUTO`.
5. BSV80-05: WHEN the recalculated público differs from the stored one THEN the script SHALL print the id and count it in `D`.
6. BSV80-06: WHEN `--sem-publico` ends THEN the script SHALL print `N produto(s) sem PRODUTO_PUBLICO; G gravado(s); D com publico recalculado diferente do gravado.`
7. BSV80-07: WHEN `--sem-publico --dry-run` runs THEN the script SHALL NOT call `gravar_classificacao`.
8. BSV80-08: WHEN run without `--sem-publico` THEN the script SHALL keep reading `DS_COMUNIDADE IS NULL` and doing the `UPDATE`.
9. BSV80-09: README SHALL describe SQL → `--sem-publico --dry-run` → `--sem-publico` and the rule "valor novo em `PUBLICOS_VALIDOS` exige o `ALTER` na mesma PR".
