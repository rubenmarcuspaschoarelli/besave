# BSV-67b — Validation

**Verdict**: PASS
**Result**: PASS (ciclo 2)

- **Verificou:** Verifier sub-agente independente (autor ≠ verificador). Não alterou código de produção nem testes.
- **Ciclo 2** (30/11/2026): diff `3607559..HEAD` (`ee9e7c9`) + working tree (não commitado): só
  `tools/tests/test_pareamento.py`. Nenhum código de produção mudou.

## Ciclo 2 — evidência

| lacuna do ciclo 1 | mudança no teste | confere? |
|---|---|---|
| L1 (M07/M08): duração da 2ª troca em diante | `test_setima_troca_nao_envia_e_o_proximo_pedido_volta_a_enviar` (`tools/tests/test_pareamento.py:531-533`): as 8 linhas de troca comparadas inteiras, todas `"[sessao] o WhatsApp trocou o codigo (o anterior durou 5 s); enviado ao Telegram."` (uma troca por volta de 5 s, contada do último envio) | sim |
| L2 (M23): `campo do numero` partindo da tela do número | parametrize de `test_timeout_em_cada_passo_sai_no_log_com_o_passo` (`test_pareamento.py:625-628`) ganhou `("campo do numero", "numero")`; linha de log inteira | sim |
| L3: passo em exceção que não é `TimeoutError` | sem mudança; registrada como **fora do critério de aceite** (a spec só exige `TimeoutError`) | aceita |

## Ciclo 2 — gates

| gate | onde | resultado |
|---|---|---|
| `python -m pytest -q -p no:cacheprovider tests/test_pareamento.py` (de `tools/`) | Windows, worktree real | **54 passed** (+1 = o caso parametrizado novo) |
| `python -m ruff check vps/ tests/` (de `tools/`) | Windows | All checks passed |

O resto do job `tools` (pytest completo, unittest, Chromium) foi verde no ciclo 1; o ciclo 2 não muda produção nem
outros arquivos de teste.

## Ciclo 2 — sensor de discriminação

Cópia isolada (worktree descartável de `ee9e7c9` + o `test_pareamento.py` do working tree; removida ao fim),
`pytest tests/test_pareamento.py` por mutante. Rodei de novo os 33 mutantes do ciclo 1: os 27 mortos continuam mortos.

| # | mutante | resultado | teste que matou |
|---|---|---|---|
| M07 | duração medida do pedido, não do último envio | **morto** | `test_setima_troca_nao_envia_e_o_proximo_pedido_volta_a_enviar` |
| M08 | `enviado_em` não atualizado na troca | **morto** | `test_setima_troca_nao_envia_e_o_proximo_pedido_volta_a_enviar` |
| M23 | `informar_numero` sem atribuir passo | **morto** | `test_timeout_em_cada_passo_sai_no_log_com_o_passo[campo do numero-numero]` (só ele falha) |

**Ciclo 2: 33 injetados, 30 mortos, 3 equivalentes (M29, M32, M33, justificados abaixo), 0 sobreviventes reais.**
Árvore real depois: só `tools/tests/test_pareamento.py` (do autor) e este `validation.md`.

**Bloqueia o merge (dono, inst1, branch da PR):** o teste real descrito na lacuna 5. Não é FAIL do Verifier.

---

# Histórico — ciclo 1 (`3607559..ee9e7c9`, veredito do ciclo: PASS com lacunas L1/L2)
- **Diff:** `3607559..ee9e7c9` (`git diff 3607559..HEAD`): `tools/capture-chat-groups/wa/pareamento.py`,
  `tools/capture-chat-groups/README.md`, `tools/tests/test_pareamento.py`, `tools/tests/test_pareamento_pagina.py`,
  `.specs/features/BSV-67b/spec.md`.
- **Data:** 30/11/2026, Windows.

## Evidência por critério de aceite (`docs/specs/BSV-67b.md`)

Mensagens do Telegram comparadas inteiras; linhas de log inteiras (lição 14), salvo onde indicado.

| critério | evidência (teste → asserção) | confere? |
|---|---|---|
| Código enviado; na 3ª volta a página troca `data-link-code` → Telegram da Saída 1 inteiro, código novo e horário (SWP-01) | `tools/tests/test_pareamento.py:473-482`: `enviados == [MSG_CODIGO_1200, msg_troca("NOVO-1234", "12:00"), MSG_VINCULADO]`, com o texto inteiro em `:456-459` (igual ao da spec); linha inteira `"[sessao] o WhatsApp trocou o codigo (o anterior durou 10 s); enviado ao Telegram."` em `:480`; uma só troca (`:481`); sem número nem código no log (`:482`). Chromium com a fixture da BSV-67: `tools/tests/test_pareamento_pagina.py:190-218` (troca via `setAttribute` antes da 3ª volta, as três mensagens inteiras, linha de log inteira, 1 Avançar). Código `wa/pareamento.py:85-89,321-322,334-352` | sim |
| Teto com o mesmo número de pedidos de antes (SWP-02) | `test_pareamento.py:478` (`["2026-11-27T15:00:00Z"]`), `:497` (dois pedidos, uma troca entre eles); `test_pareamento_pagina.py:216` | sim |
| Prazo de `validade_min` contado do pedido, não da troca (SWP-02) | `test_pareamento.py:485-498`: troca às 12:05, novo pedido às 12:10 (`pedidos_as == ["12:00", "12:10"]`, `:494`); horário "mostrado as 12:05" (`:496`, mensagem inteira) | sim |
| Mesmo código em várias voltas → nenhum envio (SWP-03) | `test_pareamento.py:501-506`: `enviados == [MSG_CODIGO_1200, MSG_VINCULADO]`, ≥ 100 releituras, 2 linhas de log (contagem, não texto; o texto das duas linhas está fixado em `:516-517`) | sim |
| Leitura com exceção ou fora do formato → nenhum envio, nenhum log por volta (SWP-03) | `test_pareamento.py:509-517`: `RuntimeError`, `"ABC"`, `None`, minúsculas, `"TESTE12!"`, `TimeoutError`; `enviados` inteiro e `linhas ==` as duas linhas inteiras | sim |
| 7ª troca → sem envio e uma linha de log; próximo pedido volta a enviar (SWP-04) | `test_pareamento.py:520-531`: trocas enviadas `A001..A006`, sem `A007`, `A008`/`A009` depois do 2º pedido (`:525-528`); `LINHA_LIMITE` (`:466`, texto da spec) exatamente 1 vez (`:530`). Código `wa/pareamento.py:47,337,345-348,371` | sim |
| `TimeoutError` em cada passo da Saída 3 → linha de log inteira com o passo (PAS-01) | `test_pareamento.py:622-629` (parametrizado nos 5 passos, `TelaWhatsApp` real sobre página falsa): `out.splitlines() == [_linha_falha(passo), "[sessao] vinculado"]` com `_linha_falha` em `:619-620` igual ao formato da spec; `:632-634` (campo que não aparece depois do clique → `campo do numero`); controle `:637-638`. Código `wa/pareamento.py:217,227,233,238,246,266,389-391` | sim |
| Mutantes da spec (não reler; troca no teto; reiniciar prazo; sem limite; log sem passo) | tabela abaixo: Ma, Mb, Mc, Md1/Md2, Me — todos mortos | sim |
| README: código pode ser trocado; digitar a última mensagem (DOC-01) | `tools/capture-chat-groups/README.md:21-23` ("**Digite sempre a última mensagem**", relê a cada 5 s = `INTERVALO_S` em `wa/pareamento.py:41`, até 6 trocas) e `:37` (mensagem igual a `msg_codigo_trocado`) | sim |
| Regra 1: número nunca inteiro | `test_pareamento.py:482` (log), linhas inteiras com `***0000` em `:516` e `:619-620` | sim |
| Regra 3: sem dependência nova, sem unidade/vigia/`reiniciar_whatsapp.sh` | diff toca só os 4 arquivos acima + spec | sim |
| `validade_min`, prazos e teto não mudaram (fora de escopo) | diff: `VALIDADE_PADRAO_MIN`, `NOVA_TENTATIVA`, `POR_HORA/POR_DIA`, `ESPERA_*` intactos | sim |

## Gates (job `tools` do `ci.yml`)

| gate | onde | resultado |
|---|---|---|
| `python -m unittest discover -s tests -v` (de `tools/capture-chat-groups`) | Windows | **21 tests OK** |
| `python -m pytest -q -p no:cacheprovider` (de `tools/`) | Windows | **964 passed, 48 skipped**, 268 s |
| `pytest tests/test_pareamento.py` | Windows | 53 passed |
| `pytest tests/test_pareamento_pagina.py` com o Playwright do venv (`PYTHONPATH=<venv>/Lib/site-packages`) | Windows, Chromium | **15 passed** (nenhum pulado) |
| `python -m ruff check vps/ tests/` (de `tools/`) | Windows | All checks passed |
| `shellcheck ../vps/*.sh` | — | não rodado localmente; nenhum `.sh` no diff |

## Sensor de discriminação

Worktree descartável de `ee9e7c9` no scratchpad (removido ao fim com `git worktree remove --force`); um mutante por
vez em `wa/pareamento.py`, `pytest -x tests/test_pareamento.py` (e `test_pareamento_pagina.py` com Chromium onde
indicado). Baseline: 53 passed.

| # | mutante | resultado | teste que matou |
|---|---|---|---|
| Ma | não reler na espera (spec) | morto | `test_codigo_trocado_na_terceira_volta_vai_ao_telegram_inteiro`; Chromium: `test_vinculo_reenvia_o_codigo_que_a_pagina_trocou` |
| Mb | troca conta no teto (spec) | morto | `test_codigo_trocado_na_terceira_volta_vai_ao_telegram_inteiro` |
| Mc | troca reinicia o prazo (`pedido_em`) (spec) | morto | `test_troca_nao_reinicia_o_prazo_nem_conta_no_teto` |
| Md1 | sem limite de trocas (constante enorme) (spec) | morto | `test_setima_troca_nao_envia_e_o_proximo_pedido_volta_a_enviar` |
| Md2 | sem limite de trocas (checagem removida) (spec) | morto | idem |
| Me | log sem o passo (spec) | morto | `test_timeout_em_cada_passo_sai_no_log_com_o_passo[tela do QR]` |
| M06 | trocas não zeram no novo pedido | morto | `test_setima_troca_…` |
| M07 | duração medida do pedido, não do último envio | **sobrevivente** | — (ver L1) |
| M08 | `enviado_em` não atualizado na troca | **sobrevivente** | — (ver L1) |
| M09 | `codigo_enviado` não atualizado na troca | morto | `test_codigo_trocado_na_terceira_volta_…` |
| M10 | log por volta em leitura com exceção | morto | `test_leitura_com_excecao_ou_fora_do_formato_nao_envia_nem_loga` |
| M11 | log por volta em leitura fora do formato/igual | morto | `test_mesmo_codigo_em_varias_voltas_nao_envia` |
| M12 | limite 5 | morto | `test_setima_troca_…` |
| M13 | limite 7 | morto | `test_setima_troca_…` |
| M14 | reenviar quando igual | morto | `test_codigo_da_fixture_vai_ao_telegram_com_a_mensagem_inteira` |
| M15 | horário "mostrado as" do pedido, não da volta | morto | `test_troca_nao_reinicia_o_prazo_nem_conta_no_teto` (no Chromium sobrevive: mesmo minuto) |
| M16 | exceção da releitura não capturada | morto | `test_leitura_com_excecao_…` |
| M17 | sem `codigo_valido` na releitura | morto | `test_codigo_da_fixture_vai_ao_telegram_…` |
| M18 | guarda `>=` no início de `_reler` (7ª troca nem é vista, sem log) | morto | `test_setima_troca_…` |
| M19 | sem guarda do limite no início de `_reler` (loga a cada troca extra) | morto | `test_setima_troca_…` |
| M20 | linha do limite com a contagem corrente (`7 vezes`) | morto | `test_setima_troca_…` |
| M21 | pedido não registra `codigo_enviado` | morto | `test_codigo_trocado_na_terceira_volta_…` |
| M22 | `informar_numero` com passo `avancar` | morto | `test_timeout_em_cada_passo_…[campo do numero-qr]` |
| M23 | `informar_numero` sem atribuir passo | **sobrevivente** | — (ver L2) |
| M24 | `avancar` com passo `campo do numero` | morto | `test_timeout_em_cada_passo_…[avancar-qr]` |
| M25 | `ler_codigo` com passo `avancar` | morto | `test_timeout_em_cada_passo_…[tela do codigo-qr]` |
| M26 | sem `campo do numero` depois do clique no link | morto | `test_campo_que_nao_aparece_depois_do_link_e_campo_do_numero` |
| M27 | sem `link do numero` | morto | `test_timeout_em_cada_passo_…[link do numero-qr]` |
| M28 | `abrir_numero` sem `tela do QR` | morto | `test_timeout_em_cada_passo_…[tela do QR-vazia]` |
| M29 | `_pedir` não zera `tela.passo` | sobrevivente, **equivalente** | `abrir_numero` atribui o passo na 1ª linha, antes de qualquer ação que falhe |
| M31 | texto da troca com "pedido as" | morto | `test_codigo_trocado_na_terceira_volta_…` |
| M32 | `codigo_atual` sem checar `count()` | sobrevivente, **equivalente** nos testes (também no Chromium) | `_reler` só roda com `estado == CODIGO`; na página real a falta do elemento viraria espera do Playwright + exceção capturada (só latência) |
| M33 | relê também fora da tela do código | sobrevivente, **equivalente** (também no Chromium) | fora de `CODIGO` o pedido tem precedência (QR/NUMERO) e `codigo_atual` devolve `None` |

**33 injetados: 27 mortos, 3 equivalentes, 3 sobreviventes reais (M07, M08, M23).** Os três foram confirmados com
testes-sonda temporários no worktree descartável (duas trocas seguidas medindo "durou 10 s" nas duas; falha do campo
partindo da tela do número): as sondas passam no código atual e matam M07, M08 e M23. O código de produção está
correto nos três pontos; falta só o teste que os fixa. Árvore real: só este `validation.md` alterado.

## Lacunas (nenhuma bloqueia o PASS; os 5 mutantes exigidos pela spec morreram)

1. **L1 (M07/M08) — duração da 2ª troca em diante não é testada.** Nenhum teste tem duas trocas no mesmo pedido
   conferindo a linha de log da segunda; medir do pedido em vez do último envio passa. A Saída 2 diz "do envio à
   troca observada", e é a medida que o teste real vai usar. Sugestão: no `test_setima_troca_…`, comparar as linhas
   inteiras das trocas (todas "durou 5 s"), ou um teste com duas trocas a 10 s.
2. **L2 (M23) — passo `campo do numero` partindo da tela do número.** Quando a página já está no campo
   (`abrir_numero` retorna cedo com `tela do QR`), só a atribuição em `informar_numero` (`wa/pareamento.py:238`)
   garante o passo certo; nenhum teste parametriza `inicio="numero"`. Sugestão: acrescentar
   `("campo do numero", "numero")` ao parametrize de `test_pareamento.py:622-626`.
3. **L3 — passo em exceção que não é `TimeoutError`** (decisão da spec.md: a mesma linha para qualquer exceção)
   não tem teste próprio (`RuntimeError` "sem o link"/"sem o botão"). Fora do critério de aceite.
4. **L4 — contagem em vez de texto** em `test_pareamento.py:505` (2 linhas) e `:481`/`:531` (`sum("trocou o codigo" …)`):
   o texto dessas linhas está fixado em outros testes; aceito.
5. **Bloqueia o merge (dono, inst1, branch da PR):** desvincular pelo celular, receber o código, esperar o Telegram
   de código trocado (anotar a duração do log), digitar o último e vincular (`Grupo aberto`); a linha de falha do
   1º pedido, se aparecer, com o passo. Evidência redigida (sem número, sem código vigente). Não é FAIL do Verifier.
