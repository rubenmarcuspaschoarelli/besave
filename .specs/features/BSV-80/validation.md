# BSV-80 — validation.md

**Veredito: PASS** (código, SQL, testes e README), com o teste real **PENDENTE DO DONO** (bloqueia o merge).

- Verificado por: sub-agente Verifier independente (autor ≠ verificador), 22/12/2026.
- Commit verificado: `feab62c` (branch `rubenmarcus/rub-69-bsv-80`, sobre `origin/develop`; amend de `18d6f34`, que
  corrigiu os achados 1 e 2 da 1ª rodada — diff `18d6f34..feab62c`: só `classificar_produtos.py` e o teste novo).
- Escopo do diff: `tools/capture-store-pages/` (SQL, `core/produtos.py`, `programas_ajuste/classificar_produtos.py`,
  README) + `tools/tests/test_bsv80_lojas.py` + `.specs/features/BSV-80/spec.md`. Classificador e robô do WhatsApp
  sem mudança (`git diff origin/develop...HEAD -- tools/capture-chat-groups tools/capture-store-pages/core/classificador.py` vazio).

## Critérios de aceite

| # | Critério (docs/specs/BSV-80.md) | Status | Evidência |
|---|---|---|---|
| S1 | SQL do dono: `SELECT` antes (condição atual + contagem `Infantil` sem N:N) | PASS | `tools/capture-store-pages/sql/ALTER_CK_PRODUTO_PUBLICO_INFANTIL.sql:10-17` |
| S1 | `DROP CONSTRAINT` + `ADD CONSTRAINT` com os 7 valores na ordem de `PUBLICOS_VALIDOS` | PASS | `ALTER_CK_PRODUTO_PUBLICO_INFANTIL.sql:20-22`; `core/classificador.py:22`; teste `tools/tests/test_bsv80_lojas.py:41-53` (ordem exata, linha 48) |
| S1 | `SELECT` depois e rollback comentado, com o aviso "só sem linha `Infantil`" | PASS | `ALTER_CK_PRODUTO_PUBLICO_INFANTIL.sql:25-35` |
| S1 | Agente não roda o SQL | PASS | nenhum script/teste executa o arquivo; só leitura em `test_bsv80_lojas.py:42` |
| S2 | DDL de referência com 7 valores + comentário BSV-80 | PASS | `sql/CREATE_TABLE_PRODUTO_PUBLICO.sql:8-9,16-17` |
| S3 | Teste de deriva: `CHECK` do `CREATE TABLE` = `set(PUBLICOS_VALIDOS)`, sem banco | PASS | `test_bsv80_lojas.py:34-38` |
| S4 | `--sem-publico` seleciona com `NOT EXISTS (... PRODUTO_PUBLICO x WHERE x.ID_PRODUTO = p.ID_PRODUTO)` | PASS | `programas_ajuste/classificar_produtos.py:34-37,58`; teste `test_bsv80_lojas.py:176-180` |
| S4 | Recalcula com `classificar(...)` e grava N:N com comunidades recalculadas e `DS_PUBLICO` lido | PASS | `classificar_produtos.py:65,74`; teste `test_bsv80_lojas.py:174` (produto 12: recalculado `Feminino`, gravado `Infantil`) |
| S4 | Não faz `UPDATE BESAVE.PRODUTO` | PASS | `classificar_produtos.py:97-100` (retorna antes do laço com `UPDATE`); teste `test_bsv80_lojas.py:175` |
| S4 | Divergente: conta e mostra o id, sem mudar nada | PASS | `classificar_produtos.py:66-69`; teste `test_bsv80_lojas.py:181-183` |
| S4 | `--dry-run` não chama `gravar_classificacao` | PASS | `classificar_produtos.py:70-73`; teste `test_bsv80_lojas.py:186-197` |
| S4 | `--limite` aceito | PASS | `classificar_produtos.py:42-45`; teste `test_bsv80_lojas.py:200-206` |
| S4 | Modo sem opção não muda (`DS_COMUNIDADE IS NULL` + `UPDATE`) | PASS | `classificar_produtos.py:31-32,102-126`; teste `test_bsv80_lojas.py:248-259` |
| S4 | Resumo numa linha, comparado inteiro (lição 14) | PASS | `classificar_produtos.py:78-79`; testes `test_bsv80_lojas.py:182,196,218,232` |
| P1 | Premissa da spec.md: `DS_PUBLICO` nulo não grava e não entra em `D` | PASS | `classificar_produtos.py:62-64` (guarda antes do `classificar`); teste `test_bsv80_lojas.py:236-245` |
| R1 | `gravar_classificacao` numa transação, best-effort (nunca propaga) | PASS | `core/produtos.py:68-75` (só ganhou `return True/False`) |
| R3 | Sem o SQL, `G = 0` sai do resultado real (não de "chamou a função") | PASS | `core/produtos.py:72,75`; `classificar_produtos.py:74-75`; teste com gravação real e banco que recusa `Infantil` `test_bsv80_lojas.py:209-219` |
| R2 | Sem dependência nova | PASS | diff só usa `re`, `argparse`, `sys`, `pytest` (já existentes) |
| S5 | README: roteiro SQL → `--sem-publico --dry-run` → `--sem-publico` e regra "valor novo exige o `ALTER` na mesma PR" | PASS | `tools/capture-store-pages/README.md:344-366` |
| Real | Passos 1–5 (dry-run na inst1, dono roda o SQL, `G = N`, captura sem `falha ao gravar`, evidência redigida) | **PENDENTE DO DONO** | não executável aqui; bloqueia o merge |

## Gates

| comando (de `tools/`) | resultado |
|---|---|
| `python -m pytest tests/test_bsv80_lojas.py -q` | `9 passed in 0.23s` (em `feab62c`; 1ª rodada em `18d6f34`: 8 passed) |
| `python -m pytest -q` (1ª rodada, `18d6f34`; o amend só mexe em `classificar_produtos.py` e no teste da BSV-80) | `2 failed, 1439 passed, 58 skipped in 449.05s`; as 2 falhas são `tests/test_reinicio_whatsapp.py::test_perfil_em_uso_ate_o_prazo_pula_a_copia_com_pid_e_tipo[...]` por `subprocess.TimeoutExpired` sob carga. Rodado isolado: `python -m pytest tests/test_reinicio_whatsapp.py -q` → `22 passed, 2 skipped`. A branch não toca esse código (intermitente de tempo, lições 15/17). |
| `python -m ruff check vps/ tests/ capture-web-apoio/` | `All checks passed!` (nas duas rodadas) |

## Sensor de discriminação (um mutante por vez em produção/SQL; `pytest tests/test_bsv80_lojas.py -q`; revertido com `git checkout --`)

Resultados da 2ª rodada, em `feab62c` (M1–M15 reaplicados; mesmos resultados da 1ª rodada).

| id | mutante | resultado |
|---|---|---|
| M1 | `'Infantil'` fora do `CHECK` do `CREATE_TABLE_PRODUTO_PUBLICO.sql` | MORTO (1 failed) |
| M2 | `--sem-publico` grava com o público recalculado | MORTO (1 failed) |
| M3 | `--sem-publico` executa `UPDATE BESAVE.PRODUTO` antes de gravar | MORTO (1 failed) |
| M4 | `--dry-run` do `--sem-publico` sem o `continue` (grava) | MORTO (1 failed) |
| M5 | `SELECT` do `--sem-publico` sem o `NOT EXISTS` (troca por `DS_COMUNIDADE IS NULL`) | MORTO (1 failed) |
| M6 | `G` conta sem olhar o retorno de `gravar_classificacao` | MORTO (1 failed) |
| M7 | divergente não contado | MORTO (2 failed) |
| M8 | `'Infantil'` fora do `ADD CONSTRAINT` do ALTER | MORTO (1 failed) |
| M9 | modo padrão sem o `UPDATE` | MORTO (1 failed) |
| M10 | modo padrão sem o filtro `DS_COMUNIDADE IS NULL` | MORTO (1 failed) |
| M11 | `gravar_classificacao` devolve `True` no `except` | MORTO (1 failed) |
| M12 | comparação recalculado × gravado desligada | MORTO (2 failed) |
| M13 | `--limite` ignorado no `SELECT` | MORTO (1 failed) |
| M14 | `--sem-publico` ignorado (cai no modo padrão) | MORTO (6 failed) |
| M15 | `ADD CONSTRAINT` extra antes do `DROP` no ALTER | MORTO (1 failed) |
| M16 | sem o guarda de `DS_PUBLICO` nulo (`classificar_produtos.py:62-64`) | MORTO (1 failed) — sobreviveu na 1ª rodada (`18d6f34`) |
| M17 | guarda movido para depois do `classificar` e da comparação (nulo volta a contar em `D`) | MORTO (1 failed) |

17/17 mortos; todos os 5 mínimos da spec morreram. `git status` limpo ao final (exceto este arquivo).

## Pendências do dono (bloqueiam o merge)

1. `--sem-publico --dry-run` na inst1 antes do SQL: `N` = 167 (ou o número do dia).
2. Dono roda `sql/ALTER_CK_PRODUTO_PUBLICO_INFANTIL.sql`; o `SELECT` depois mostra os 7 valores.
3. `--sem-publico` na inst1: `G = N`; nova contagem de `Infantil` sem `PRODUTO_PUBLICO` = 0.
4. Próxima captura de produto `Infantil` sem `falha ao gravar PRODUTO_COMUNIDADE/PRODUTO_PUBLICO`.
5. Evidência redigida (regra 11).

## Observações

- `ruff check` fora do gate acusa `I001` em `programas_ajuste/classificar_produtos.py` (ordem de imports com
  `_raiz`); a mesma acusação existe no arquivo em `origin/develop` — pré-existente, não introduzida pela BSV-80.
- **Resolvido em `feab62c`** (achado 1 da 1ª rodada): M16 sobrevivia; agora o teste
  `test_sem_publico_com_ds_publico_nulo_nao_grava_nem_conta_divergente` mata M16 e M17.
- **Resolvido em `feab62c`** (achado 2 da 1ª rodada): produto com `DS_PUBLICO` nulo imprimia "... != gravado None
  (grava o gravado)" e entrava em `D`; o guarda agora vem antes do `classificar` (`classificar_produtos.py:62-64`).
