# BSV-74 — validation.md

Verificador: sub-agente independente (autor != verificador), com sensor de discriminação.
Diff verificado: working tree não commitado (`tools/capture-store-pages/{main.py,core/estado.py,README.md}`,
`tools/tests/conftest.py`, `tools/tests/test_bsv74_lojas.py`).

**Veredito: PASS** (um achado de cobertura, não bloqueante: mutante M8, ver Achados).

## Critérios

| # | Critério | Resultado | Evidência |
|---|---|---|---|
| S1 | Lista persistida em `controle.loja_nao_implementada`, ordenada, sem repetição, via `_gravar_controle`, só grava quando muda | PASS | `core/estado.py:230-241` (`sorted({int..})`, `_gravar_controle`); `main.py:1277-1282` (`if atual != nao_impl_gravada`); entra em `main.py:1057-1058`; testes `test_estado_ordena_sem_repetir_e_preserva_o_resto`, `test_lista_vazia_aprende...` (gravada uma vez) |
| S1 | Preserva resto do arquivo e permissão (BSV-60) | PASS | `test_estado_ordena...` (outras chaves); `test_estado_preserva_a_permissao` (0600/0640; pulado no Windows, já passou no WSL segundo o autor) |
| S2 | Carrega ao ligar; ids da lista fora de idade, N do aviso, `pendentes`/`mais antiga` | PASS | `main.py:1270`; `medida` em `main.py:1334-1337`; gate/N em `main.py:1350-1355`; `test_partida_com_lista...`, `test_linha_nao_listada_avisa_inteiro_com_n_sem_a_lista`, `test_ritmo_pendentes_e_mais_antiga...` (fraco para `pendentes`, ver M8) |
| S2b | Tentativa `loja_nao_implementada` fora da `media por loja` | PASS | `main.py:1084-1088`; `test_lote_nao_soma_tempo...`, `test_ritmo_media_por_loja_sem_loja_nao_implementada` (linha inteira) |
| S3 | Fila inalterada: id lido e tentado 1x por execução, segue `'0'` | PASS | `rows` não é filtrada (`main.py:1334` só cria `medida`); `tentativas[47869] == 1` no teste de partida; nenhuma escrita nova no banco no diff |
| S4a | Outro resultado tira o id da lista | PASS | `main.py:1085-1086`; testes sucesso, pausado e `entra_e_sai` |
| S4b | Poda na 1ª leitura sem `--limite`; com `--limite` fica | PASS | `main.py:1323-1328`; `test_poda_id_ausente...`, `test_poda_nao_roda_com_limite`, `test_poda_so_na_primeira_leitura` |
| S5 | Log da partida com texto inteiro, só se lista não vazia | PASS | `main.py:1273-1275`; comparado inteiro com `\n` no teste de partida; `test_sem_lista_nao_loga_a_linha` |
| S6 | README | PASS | `capture-store-pages/README.md` seção "Loja não implementada fora do aviso de atraso (BSV-74)" (lista, efeito, como limpar) |
| R1-R3 | Sem mudança de `ST_CAPTURA`, sem dependência/arquivo novo, textos BSV-73 intactos | PASS | diff: textos do aviso/ritmo inalterados; só `len(rows)` -> `len(medida)` |
| R4 | Testes comparam texto inteiro, sem rede/banco, relógio simulado | PASS | `test_bsv74_lojas.py` (`_monitor` com `Rel` e fakes) |
| CI | `pytest` inteiro e `ruff` | PASS | `python -m pytest -q` em `tools/`: 1371 passed, 50 skipped (4m30s, sem outra carga); `ruff check vps/ tests/ capture-web-apoio/`: All checks passed |
| Real | Execução em inst1 | NÃO VERIFICÁVEL aqui | bloqueia a promoção para `main` (dono) |

## Sensor de discriminação (um mutante por vez; arquivo restaurado a cada rodada, `diff` com o backup vazio)

Comando: `python -m pytest tests/test_bsv74_lojas.py -q -x` em `tools/`.

| Mutante | Resultado | Teste que matou |
|---|---|---|
| M1 lista não carregada na partida | KILLED | `test_partida_com_lista_nao_avisa_e_tenta_uma_vez` |
| M2a lista não gravada (monitor, `pass` no lugar da gravação) | KILLED | `test_lista_vazia_aprende_e_proxima_execucao_nao_avisa` |
| M2b lista não gravada (`gravar_loja_nao_implementada` vazio) | KILLED | `test_estado_ordena_sem_repetir_e_preserva_o_resto` |
| M3 id da lista tirado da fila | KILLED | `test_partida_com_lista_nao_avisa_e_tenta_uma_vez` |
| M4 id não sai após sucesso | KILLED | `test_lote_lista_entra_e_sai_conforme_o_resultado` |
| M5 poda com `--limite` | KILLED | `test_poda_nao_roda_com_limite` |
| M6 tempo de `loja_nao_implementada` somado na média | KILLED | `test_lote_nao_soma_tempo_de_loja_nao_implementada_no_ritmo` |
| M7 idade medida sobre `rows` | KILLED | `test_partida_com_lista_...` |
| M9 N do aviso com `len(rows)` | KILLED | `test_linha_nao_listada_avisa_inteiro_com_n_sem_a_lista` |
| M10 poda nunca | KILLED | `test_poda_id_ausente_da_primeira_leitura_sai` |
| M11 grava sempre | KILLED | `test_lista_vazia_aprende_e_proxima_execucao_nao_avisa` |
| M12 poda a cada leitura | KILLED | `test_lista_vazia_aprende_...` |
| M14 id nunca entra na lista | KILLED | `test_lista_vazia_aprende_...` |
| M13 gate `if rows` em vez de `if medida` | SURVIVED, equivalente | `_idade_mais_antiga([])` devolve 0.0 (`main.py:1176`), menor que `alerta_min` > 0 |
| M8 `pendentes_snapshot = len(rows)` | **SURVIVED** | ver achado 1 |

## Achados

1. **(cobertura, não bloqueante) M8 sobrevive.** `test_ritmo_pendentes_e_mais_antiga_sem_o_id_da_lista`
   não prova `pendentes` do `[ritmo]` sem o id da lista: o `ler` simulado tira os `adiados`, então a última
   passada antes da virada de hora já não traz 47869 e `len(rows) == len(medida)`. O código está correto
   (`main.py:1337`); falta o teste. Sugestão: nesse teste, usar um `ler` que não filtre `adiados`
   (a linha segue na fila) e exigir `vistos[0]["pendentes_snapshot"] == 1` com `fila` de 2 linhas, sendo uma
   da lista.
2. (nota) `[ritmo]`/`mais antiga` são cobertos indiretamente por M7/M9 (mesma variável `medida`).
3. Testes de permissão POSIX pulam no Windows (2 skipped); só valem no WSL (autor reporta que passaram).

## Pós-verificação: M8
O autor reescreveu `test_ritmo_pendentes_e_mais_antiga_sem_o_id_da_lista` (leitura sem filtro de `adiados`, `pendentes_snapshot == 1`). Reexecutado o mutante M8 (`len(rows)`): o teste falha; restaurado, 15 passed. Veredito do Verifier mantido: PASS.
