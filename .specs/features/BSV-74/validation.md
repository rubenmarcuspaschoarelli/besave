# BSV-74 — validation.md (original + emenda de 10/12)

Verificador: sub-agente independente (autor != verificador), com sensor de discriminação.
Diff verificado: HEAD `3e85c94` (commits `04f700e` e `3e85c94`), árvore limpa antes e depois (`git diff` vazio ao fim).
Escopo: `tools/capture-store-pages/{main.py,core/estado.py,core/bloqueio.py,README.md}`,
`tools/tests/{conftest.py,test_bsv74_lojas.py,test_bsv74_emenda_lojas.py}`.

**Veredito: FAIL (cobertura de testes), código conforme à spec.** Todos os mutantes obrigatórios da spec foram mortos e
a suíte inteira passa; mas 4 mutantes reais sobrevivem (M13, M19, M37, M17) e 2 de fronteira (M12, M34). Pelo critério
"sobrevivente real = FAIL", a entrega precisa dos testes sugeridos abaixo (sem mudar código de produção). Nada no
código contradiz uma Saída.

## Critérios (código x spec)

| # | Critério | Resultado | Evidência |
|---|---|---|---|
| S1 | Lista em `controle.loja_nao_implementada`, ordenada, sem repetição, via `_gravar_controle`, só grava quando muda | PASS | `core/estado.py:240-241`; `main.py:1310-1315` (`atual != nao_impl_gravada`); entra em `main.py:1070-1071`; `test_estado_ordena_sem_repetir_e_preserva_o_resto`, `test_lista_vazia_aprende_e_proxima_execucao_nao_avisa` |
| S1 | Preserva outras chaves e permissão (BSV-60) | PASS | `test_estado_ordena...`; `test_estado_preserva_a_permissao` (WSL: 35 passed, 0 skipped) |
| S2 | Carregada ao ligar; ids fora da idade, do `N`, de `pendentes`/`mais antiga` | PASS | `main.py:1303`, `1371-1374`, gate/N `main.py:1385+`; `test_partida_com_lista...`, `test_linha_nao_listada_avisa_inteiro...`, `test_ritmo_pendentes_e_mais_antiga...` |
| S2b | `loja_nao_implementada` fora da `media por loja`; `processadas` inalterado | PASS | `main.py:1098-1102`; `test_ritmo_media_por_loja_sem_loja_nao_implementada` (linha inteira, `amazon 37s`, `processadas 2`), `test_lote_nao_soma_tempo...` |
| S3 | Fila inalterada: id lido, tentado 1x, segue `'0'` | PASS | `rows` não filtrada por `nao_impl` (`main.py:1371` só monta `medida`); `tentativas[47869] == 1` no teste de partida |
| S4 | Qualquer outro resultado tira da lista; poda só na 1ª leitura sem `--limite` | PASS | `main.py:1099-1100`, `1357-1362`; `test_lote_lista_entra_e_sai...`, `test_poda_*` (3 testes) |
| S5 | Log de partida, texto inteiro, só se lista não vazia | PASS | `main.py:1306-1308`; testes comparam a linha inteira / ausência |
| S6 | README | PASS | `capture-store-pages/README.md:228` (seção BSV-74, lista, efeito, como limpar; a emenda acrescenta 10 linhas) |
| S7 | Ocorrência de pausa aberta (em pausa ou vencida sem sucesso) fora da medida, conta em `Retidas por pausa`; loja = cache ou chave da URL | PASS | `core/bloqueio.py:73-77`; `main.py:1231-1242` (`_loja_da_linha`/`_sem_ocorrencia_de_pausa`), `1366-1382`; sonda inalterada (lote recebe `rows`, não `rows_medida`, `main.py:1427`); `test_caso_de_10_12...` (aviso inteiro, `N=1`, `Retidas por pausa: 42`), `test_sonda_com_sucesso...` (`voltou` conta no ato; `fila em dia` inteiro) |
| S8 | Ritmo = 60 min corridos (ok+erro+duplicadas), sem zerar na virada; `[ritmo]` por hora inalterado | PASS | `main.py:626-635`, marcas em `927` (ok/duplicada, que é `gravadas`) e `1079` (erro); `main.py:1391`; `test_ritmo_na_virada...` (24), `test_ritmo_60_min_corridos_15` (15), `..._descarta_as_de_mais_de_uma_hora`, `test_ritmo_conta_duplicadas_com_o_lote_real` (lote real) |
| S9 | Textos da BSV-73 inalterados | PASS | diff dos dois commits só toca números (`len(medida)`, `P_hora`, `R_hora`); a linha `[monitor] N linha(s) retida(s)...` mantém o texto e passa a somar as abertas |
| R4 | Testes comparam texto inteiro, sem rede/banco, relógio simulado, exercitam o laço `_monitorar` | PASS | `_monitor` em `test_bsv74_lojas.py:48-90` (Rel simulado, fakes de leitura/lote/pausa); emenda usa `PausaLojas` real |
| CI | Suíte inteira + ruff | PASS | `cd tools && python -m pytest`: **1380 passed, 50 skipped** (4m40s, sem outra carga); `ruff check vps/ tests/ capture-web-apoio/`: All checks passed |
| WSL | Testes POSIX | PASS | cópia em `/tmp` no WSL (removida depois): `test_bsv74_lojas.py`, `test_bsv74_emenda_lojas.py`, `test_config_permissao.py` = 35 passed, 0 skipped |
| Real | inst1 | NÃO VERIFICÁVEL aqui | bloqueia a promoção para `main` (dono) |

## Sensor de discriminação

Comando por mutante: `cd tools && python -m pytest tests/test_bsv74_lojas.py tests/test_bsv74_emenda_lojas.py -q -x`
(base: 24 passed, 2 skipped). Um mutante por vez; arquivo restaurado a cada rodada e `git diff` vazio ao fim.

| Mutante | Resultado | Teste que matou / nota |
|---|---|---|
| M1 lista não carregada na partida | KILLED | `test_partida_com_lista_nao_avisa_e_tenta_uma_vez` |
| M2 lista não gravada | KILLED | `test_lista_vazia_aprende_e_proxima_execucao_nao_avisa` |
| M3 id da lista tirado da fila | KILLED | `test_partida_com_lista_...` |
| M4 id não sai após sucesso | KILLED | `test_lote_lista_entra_e_sai_conforme_o_resultado` |
| M5 poda com `--limite` | KILLED | `test_poda_nao_roda_com_limite` |
| M6 tempo de `loja_nao_implementada` somado na média | KILLED | `test_lote_nao_soma_tempo...` |
| M7 pausa vencida volta a contar (`em_pausa` no lugar de `ocorrencia_aberta`) | KILLED | `test_caso_de_10_12...` |
| M8 ritmo pelo acumulador da hora | KILLED | `test_sonda_com_sucesso...` |
| M9 retidas só `em_pausa` (sem abertas) | KILLED | `test_caso_de_10_12...` |
| M10 duplicadas/ok sem marca (marca removida do ramo ok) | KILLED | `test_ritmo_conta_duplicadas_com_o_lote_real` |
| M27 duplicada desmarcada (`marcas.pop()` no ramo de duplicada) | KILLED | `test_ritmo_conta_duplicadas_com_o_lote_real` |
| M11 `pendentes_snapshot = len(rows)` | KILLED | `test_ritmo_pendentes_e_mais_antiga_sem_o_id_da_lista` |
| M14 marca dobrada | KILLED | `test_ritmo_conta_duplicadas_com_o_lote_real` |
| M15 `R_hora` sem as abertas | KILLED | `test_caso_de_10_12...` |
| M16 abertas fora do resumo `[monitor]` | KILLED | `test_retidas_por_pausa_conta_a_ocorrencia_aberta_no_resumo` |
| M18 `ocorrencia_aberta` sempre False | KILLED | `test_caso_de_10_12...` |
| M20 corte de 30 min | KILLED | `test_ritmo_apos_a_virada_nao_zera` |
| M22 `gravar` não ordena | KILLED | `test_estado_ordena_sem_repetir...` |
| M23 lote recebe `rows_medida` (sonda sumiria) | KILLED | `test_caso_de_10_12...` |
| M24 idade sobre `rows` em vez de `rows_medida` | KILLED | `test_caso_de_10_12...` |
| M28 `nao_impl.add` removido | KILLED | `test_lista_vazia_aprende...` |
| M29 poda `|=` | KILLED | `test_lista_vazia_aprende...` |
| M30 texto do log de partida alterado | KILLED | `test_partida_com_lista...` |
| M31 log de partida mesmo com lista vazia | KILLED | `test_sem_lista_nao_loga_a_linha` |
| M32 loja da linha sem a chave da URL | KILLED | `test_caso_de_10_12...` |
| M36 `discard` removido | KILLED | `test_lote_lista_entra_e_sai...` |
| M38 marca duplicada em `_marcar_processada` | KILLED | `test_sonda_com_sucesso...` |
| **M13 erro sem marca (`erro` não entra no ritmo de 60 min)** | **SURVIVED (real)** | nenhum teste do aviso tem processada com erro; Saída 8 manda contar ok + erro + duplicadas |
| **M19 `marcas` zeradas na virada (`'marcas': []` no dict novo)** | **SURVIVED (real)** | os "5 depois das 09:00" são marcados antes da virada ser detectada (o relógio simulado só avança dentro de `ler`, depois do teste da virada), então nenhuma marca é gravada num acumulador pós-virada |
| **M37 `total_retidas` só com as abertas (descarta as de `em_pausa`)** | **SURVIVED (real)** | `_monitor` troca `_sem_lojas_em_pausa` por `lambda: (rows, {})` (`test_bsv74_lojas.py:80`); nenhum teste do laço conta linha retida por pausa ativa (o caso de 10/12 passa só por `ocorrencia_aberta`) |
| **M17 `_loja_da_linha` ignora o cache id → loja** | **SURVIVED (real)** | Saída 7 diz "loja resolvida (cache) ou chave da URL"; nenhum teste do laço tem linha cuja loja resolvida difere da chave da URL |
| M12 corte `m > corte` em vez de `>=` | SURVIVED (fronteira) | sem marca exatamente a 60:00 do aviso; baixo risco, mas a fronteira inclusiva escolhida não está travada |
| M34 gate `idade > alerta` em vez de `>=` | SURVIVED (fronteira, linha da BSV-73) | sem linha exatamente no limite |
| M21 poda sem `salvar_nao_impl()` imediato | SURVIVED (quase equivalente) | o `salvar_nao_impl()` depois do lote (`main.py:1430`) grava o mesmo; só difere quando a 1ª leitura vem vazia (`rows == []`, `continue` antes do lote): a poda fica só em memória e o `config.json` mantém ids velhos até a próxima gravação |
| M25 contagem `m < agora` em vez de `<=` | SURVIVED, equivalente | marca nunca é posterior a `agora`, e igualdade ao microssegundo não ocorre em produção |
| M26 `ler_loja_nao_implementada` sem `sorted`/dedupe | SURVIVED (baixo) | `gravar` já normaliza; a leitura só normaliza arquivo editado à mão |

## Achados e testes sugeridos (todos de teste; produção está correta)

1. **M13 (FAIL)** — teste de laço: um lote com uma linha que termina em erro (`marcar_erro`) e uma ok, depois aviso com
   fila velha; exigir `Ritmo da ultima hora: 2 processada(s)` (hoje só ok/duplicada são exercitadas).
2. **M19 (FAIL)** — teste com 3 passos: (09:05, fila vazia ou velha), (09:10, lote de 5 amazon), (09:30, fila velha de 61 min),
   mais 10 processadas às 08:45; o 1º passo das 09:05 já vira a hora, então os 5 do passo 09:10 caem no acumulador novo
   e o aviso das 09:30 tem de dizer `15`.
3. **M37 (FAIL)** — teste do laço com o `_sem_lojas_em_pausa` real (sem o `monkeypatch`): pausa ativa (`em_pausa`), 3 linhas
   `promos.link` e 1 aberta de outra loja vencida; exigir `Retidas por pausa: 4` e a linha `[monitor] 4 linha(s) retida(s)...`
   inteira (cobre também que retida em pausa ativa não conta em dobro).
4. **M17 (FAIL)** — teste com `cache_lojas` populado (`id → "amazon"` para linha de URL `promos.link`) e pausa aberta em
   `amazon`: a linha sai da medida; e o inverso (cache aponta loja livre, URL aponta loja em pausa: conta).
5. (baixo) M12/M34: uma marca/linha exatamente no limite de 60 min; M21: primeira leitura vazia com lista `[47869]` →
   `config.json` fica `[]`.
6. Nota de processo: o ritmo acumula `marcas` compartilhada entre horas (`main.py:1322`) e só é podada em
   `_processadas_60min`; só roda quando há aviso, então em fila em dia a lista cresce sem poda até o próximo aviso
   (ordem de milhares de `datetime` por semana, sem impacto prático). Considerar podar em `_marcar_processada`.
7. Real (inst1) continua bloqueando a promoção para `main` (spec): reinício duplo com 47869 e pausa natural > 1 h.
