# BSV-78 — validation.md

**Result:** FAIL

**Veredito:** FAIL (ciclo 0). O comportamento pedido pela spec está implementado e os 6 mutantes obrigatórios
morrem, mas 4 mutantes não equivalentes sobrevivem no mesmo ponto: a **ligação de cada loja real ao aviso**
(`avisar_sem_foto` em `AmazonStore`, `MercadoLivreStore`, `ShopeeStore` e o padrão `False` que deixa a `schemaorg`
de fora) não é coberta por nenhum teste. Desligar o aviso justamente da Amazon (a loja do incidente de 15/12)
passa na suíte. Mais 1 sobrevivente de menor risco (seletor da galeria nova alargado). A correção é só de testes
(ver §4). A promoção para `main` continua bloqueada pelo teste real na inst1 (§5).

- **Verificado por:** Verifier independente (sub-agente), autor ≠ verificador, sem alterar código de produção nem testes.
- **Faixa do diff:** `origin/develop..c744544` (um commit: `feat(tools): fotos da Amazon na galeria nova e aviso de
  captura sem foto (BSV-78)`); `git merge-base --is-ancestor origin/develop HEAD` OK.
- **Referência:** `docs/specs/BSV-78.md` no branch `origin/docs/bsv-78-galeria-amazon` (a spec, não o código).
- **Arquivos:** `tools/capture-store-pages/{core/base_store.py, core/sem_foto.py (novo), main.py, stores/amazon.py,
  stores/mercadolivre.py, stores/shopee.py, README.md}`, `tools/tests/test_bsv78_lojas.py` (novo),
  `tools/tests/fixtures/web/amazon_galeria_{nova,atual,ambas}.html` + `fixtures/web/README.md`,
  `tools/tests/test_bsv74_emenda_lojas.py` (só a assinatura do fake `lote` ganhou `sem_foto=None`, `:48`; 0 linhas
  `assert` alteradas no diff).

## 1. Critérios de aceite × evidência

Parte 1 roda a `AmazonStore` real no Chromium do Playwright (`set_content`, sem rede) com `download_image` falso
(`test_bsv78_lojas.py:37-70`); os 7 testes rodaram aqui (não pulados). Parte 2 roda `SemFotoLojas` (relógio e envio
injetados, `:151-175`) e o laço real `_processar_lote` (fixture `lote`, `:277-321`; linha de log comparada inteira por
`linha()`, `:324-326`; Telegram por `aviso5()`/`voltaram()`, `:162-168`, strings inteiras e `==` na lista).

| # | Critério (spec) | Teste (file:line) | Implementação (file:line) | Status |
|---|---|---|---|---|
| G1 | Galeria nova: 6 `img.media-block-image-tag` + 7 miniaturas em botão (1 vídeo) → 6 downloads na ordem dos slots, URLs `.../images/I/<id>.jpg`, nenhuma miniatura/vídeo | `test_bsv78_lojas.py:77-81` (lista inteira `==`); fixture `amazon_galeria_nova.html` (7 `<button>`, slots 0–5) | `stores/amazon.py:103-123` (seletor `:103`, filtro `!e.closest('button')` `:105`, `src` `:106`, ordem `:117-122`); `normalizar_url_imagem` `:139-` | PASS |
| G2 | Ordem pelo `data-mb-pv-slot-index`, não pela página | `test_bsv78_lojas.py:84-92` | `stores/amazon.py:117-123` | PASS |
| G3 | Nunca miniatura de `<button>` (mesmo com a classe da galeria) | `test_bsv78_lojas.py:95-104` | `stores/amazon.py:105` | PASS |
| G4 | Não usar `data-old-hires` | G1 (fixture tem `data-old-hires` em `/images/W/…`; a URL esperada é a do `src`) | `stores/amazon.py:106` | PASS |
| G5 | Galeria de hoje: mesmo resultado; formato novo nem consultado | `test_bsv78_lojas.py:107-114` (`_urls_galeria_nova` espionado, `consultas == []`) | `stores/amazon.py:108-110`; `core/base_store.py:318-324` (só extraiu `_baixar_urls`, laço idêntico `:326-349`) | PASS |
| G6 | Os dois formatos → o de hoje | `test_bsv78_lojas.py:117-121` (`amazon_galeria_ambas.html`) | `stores/amazon.py:109` | PASS |
| G7 | `src` inválido / `data:` / vazio / ausente / relativo → pulado | `test_bsv78_lojas.py:124-136` | `stores/amazon.py:7`, `:123` (`_URL_HTTP`); `core/base_store.py:333-335` | PASS |
| G8 | Galeria vazia nos dois formatos → 0 fotos | `test_bsv78_lojas.py:139-146` (`(0, [])`, `contar_fotos == 0`) | `stores/amazon.py:111-112`; `core/sem_foto.py:22-27` | PASS |
| L1 | Captura `ok` com 0 arquivos → linha ganha `\| fotos=0`; com foto, linha de hoje (texto inteiro) | `test_bsv78_lojas.py:329-331` | `main.py:929-933`, `:1142` | PASS |
| A1 | 4 sem foto → nada; 5ª → texto inteiro da Saída 2 (loja e id reais); 6ª → nada | unidade `test_bsv78_lojas.py:178-186`; laço `:334-341` | `core/sem_foto.py:53-60` (`== SEGUIDAS`) | PASS |
| A2 | Uma com foto → `fotos voltaram (N …)` inteiro, com N | `test_bsv78_lojas.py:187-188` (N=6), `:342-343` | `core/sem_foto.py:47-52` | PASS |
| A3 | Foto zera o contador | `test_bsv78_lojas.py:191-200` | `core/sem_foto.py:51` | PASS |
| A4 | `'9'` entre elas não conta nem zera | `test_bsv78_lojas.py:346-352` (e sem `fotos=0` na linha do erro `:350`) | `main.py:930` (`status == 'ok'`; `conferir_fotos` só depois de `get_images`, `:869`) | PASS |
| A5 | Retida não conta nem zera | `test_bsv78_lojas.py:355-360` (retida por sessão de afiliado → `sessao_afiliado_ausente`) | `main.py:890-891`, `:930` | PASS |
| A6 | Contadores por loja | unidade `test_bsv78_lojas.py:203-210`; laço `:363-369` | `core/sem_foto.py:46` (`setdefault(loja, …)`) | PASS |
| A7 | `schemaorg` nunca avisa | `test_bsv78_lojas.py:372-375` — **com loja falsa `LojaGenerica(avisar_sem_foto=False)`, não a `SchemaOrgStore` real** | `core/base_store.py:63` (padrão `False`); `stores/schemaorg.py` não sobrescreve | **GAP** (mutante e2 sobrevive) |
| A8 | Lojas com aviso: Amazon, Mercado Livre, Shopee (navegador e API) | laço usa `LojaFotos(avisar_sem_foto=True)` (`:237-240`); **nenhum teste lê o atributo das stores reais** | `stores/amazon.py:95`, `stores/mercadolivre.py:34`, `stores/shopee.py:34`; `main.py:810`, `:869` | **GAP** (mutantes s1, s2, s3 sobrevivem) |
| A9 | Shopee pela API também conta | `test_bsv78_lojas.py:378-392` | `main.py:810` | PASS |
| A10 | Lembrete a cada 6 h (fronteira 5h59 não, 6h sim, 11h não, 12h sim) | `test_bsv78_lojas.py:213-231` (texto inteiro do lembrete) | `core/sem_foto.py:61-69` (`>= LEMBRETE`, `alertado_em = agora`) | PASS |
| A11 | Estado em memória, um por execução, `lembrar()` entre lotes | — (leitura) | `main.py:1377`, `:1427`, `:1518`; lote sem monitor `:1543-1546` | PASS (leitura) |
| R1 | Título, preço, afiliado e o resto não mudam | suítes `test_navegador_lote`, `test_bsv7x_lojas`, `test_redirecionamento_lote` verdes (§3) | diff de `main.py` só acrescenta `conferir_fotos`/`sem_foto`/`marca_fotos` | PASS |
| R2 | Sem dependência nova; WhatsApp intocado | — | imports novos: `os`, `datetime` (stdlib), `core.alerta`, `core.sem_foto`; nenhum arquivo fora de `tools/capture-store-pages/` e `tools/tests/` | PASS |
| R3 | Fixtures = recorte de `#imageBlock`, sem conta/endereço/CEP/cookie/`tag=` (regra 11) | `grep -iE "tag=\|cookie\|cep\|session\|amzn\|linkCode\|@"` nos 3 fixtures: só o comentário "Sem dados da conta, cookie…" | `tools/tests/fixtures/web/amazon_galeria_*.html`, `fixtures/web/README.md:18-30` | PASS |
| R4 | Testes sem rede, Playwright sobre fixture, `download_image` falso; texto inteiro (lição 14) | `test_bsv78_lojas.py:25-70`, `:162-168`, `:324-326` | — | PASS |
| S3 | Backfill funciona com a Saída 1 | — (o script chama `store.get_images`, que despacha para o `_download_urls` novo) | `programas_ajuste/backfill_imagens_faltantes.py` (sem mudança); `core/base_store.py:234-237` | PASS (leitura; real pendente §5) |
| S4 | README: dois formatos, aviso, roteiro da Saída 3 (parar, `SELECT` idêntico ao da spec, `--dry-run`, `--ids`, religar) | — | `capture-store-pages/README.md:277-293`, `:295-309`, `:311-337` | PASS |

## 2. Sensor de discriminação

Cópia isolada: `git worktree add --detach <TEMP>/bsv78-mut c744544`, venv do worktree real com cwd em `tools/` da cópia
(`conftest.LOJAS` conferido apontando para a cópia). Base na cópia: 18 passed. Por mutante:
`python -m pytest tests/test_bsv78_lojas.py -q -p no:cacheprovider -x`, depois o arquivo restaurado; lotes de 8, 9 e 10.
Cópia removida com `git worktree remove --force`; `git status --porcelain` do worktree real vazio antes e depois.

| id | mutante | resultado | teste que matou / análise |
|---|---|---|---|
| a | **(spec)** ignorar o formato novo (`_download_urls` sempre o de hoje) | MORTO | `test_galeria_nova_baixa_as_6_fotos_na_ordem_dos_slots` |
| b | **(spec)** `data-old-hires` em vez de `src` | MORTO | `test_galeria_nova_baixa_as_6_fotos_na_ordem_dos_slots` |
| c | **(spec)** incluir as miniaturas dos botões (sem `filter(!closest('button'))`) | MORTO | `test_galeria_nova_nunca_usa_miniatura_de_botao` |
| d | **(spec)** captura não-ok (`'9'`) zera o contador da loja | MORTO | `test_laco_erro_9_no_meio_nao_conta_nem_zera` |
| e | **(spec)** contar `schemaorg` (`conferir_fotos = True` após `get_images`) | MORTO | `test_laco_schemaorg_nunca_avisa_nem_marca` |
| f | **(spec)** avisar a cada captura depois da 5ª (`==` → `>=`) | MORTO | `test_unidade_quinta_sem_foto_avisa_e_sexta_nao` |
| g | ordem só pela posição na página (slot ignorado) | MORTO | `test_galeria_nova_ordena_pelo_slot_e_nao_pela_pagina` |
| h | sem o filtro `http(s)` | MORTO | `test_src_invalido_ou_data_e_pulado` |
| i | `fotos=0` marcado também com foto | MORTO | `test_laco_linha_inteira_com_e_sem_foto` |
| j | contador global (chave única) | MORTO | `test_unidade_foto_antes_da_quinta_zera_sem_aviso` |
| k | lembrete `>=` → `>` | MORTO | `test_unidade_lembrete_a_cada_6_h` |
| l | consulta o formato novo mesmo com o de hoje presente | MORTO | `test_galeria_de_hoje_nao_muda_e_nem_consulta_o_formato_novo` |
| m | retida conta (sem `status == 'ok'`) | MORTO | `test_laco_retida_no_meio_nao_conta_nem_zera` |
| n | Shopee pela API sem `conferir_fotos` | MORTO | `test_laco_shopee_pela_api_conta_sem_foto` |
| o | `fotos voltaram` com N−1 | MORTO | `test_unidade_quinta_sem_foto_avisa_e_sexta_nao` |
| p | lembrete não renova `alertado_em` (repete a cada volta) | MORTO | `test_unidade_lembrete_a_cada_6_h` |
| q | `fotos voltaram` nunca enviado | MORTO | `test_unidade_quinta_sem_foto_avisa_e_sexta_nao` |
| r | foto não zera o estado | MORTO | `test_unidade_foto_antes_da_quinta_zera_sem_aviso` |
| t | `contar_fotos` sempre 0 | MORTO | `test_laco_linha_inteira_com_e_sem_foto` |
| u | navegador sem `conferir_fotos` após `get_images` | MORTO | `test_laco_linha_inteira_com_e_sem_foto` |
| **e2** | `BaseStore.avisar_sem_foto = True` (a `SchemaOrgStore` real passa a avisar) | **SOBREVIVEU** | Não equivalente: a `schemaorg` real (`baixar_imagens = True`) avisaria. O teste usa `LojaGenerica` com `False` explícito. **GAP** |
| **s1** | `AmazonStore.avisar_sem_foto = False` | **SOBREVIVEU** | Não equivalente: Amazon nunca avisa nem marca `fotos=0` — exatamente o incidente de 15/12. **GAP** |
| **s2** | `MercadoLivreStore.avisar_sem_foto = False` | **SOBREVIVEU** | Não equivalente. **GAP** |
| **s3** | `ShopeeStore.avisar_sem_foto = False` | **SOBREVIVEU** | Não equivalente (navegador e API). **GAP** |
| **c2** | `GALERIA_NOVA = '#imageBlock img'` (qualquer `<img>` fora de botão) | **SOBREVIVEU** | Não equivalente: outra `<img>` em `#imageBlock` (zoom, selo, sprite) entraria na galeria. Nenhum fixture tem `<img>` não-galeria fora de botão dentro de `#imageBlock`. **GAP menor** |
| m2 | sem `not retida_navegador` em `main.py:930` | SOBREVIVEU | **Equivalente**: `retida_navegador` só é verdadeiro com `quebrado` (`main.py:746`, `:897`, `:903`) ou `timeout_retida` (`:900`), e em todos esses caminhos o status é de erro (`status_pre`/`_status_erro`/`'erro: navegador: Page crashed'`), logo `status == 'ok'` já exclui. Condição defensiva. |
| v | `<img>` sem slot numérico vai **antes** dos numerados | SOBREVIVEU | Fora da spec (ela não define slot ausente/inválido); comportamento extra do autor sem teste. Não conta como GAP da spec. |

Resultado: 20 mortos, 7 sobreviventes (1 equivalente `m2`, 1 fora da spec `v`, **5 GAP**: `e2`, `s1`, `s2`, `s3`, `c2`).
Os 6 mutantes obrigatórios da spec (a–f) morrem; `e2` é a outra forma natural de "contar `schemaorg`" e sobrevive.

## 3. Gates do job `tools`

```
cd tools && python -m pytest -q -p no:cacheprovider
1489 passed, 12 skipped in 462.94s (0:07:42)

cd tools && python -m ruff check vps/ tests/ capture-web-apoio/
All checks passed!          (ruff 0.17.7)

cd tools/capture-chat-groups && python -m unittest discover -s tests
Ran 21 tests ... OK
```

`test_bsv78_lojas.py`: 18 passed, nenhum pulado neste ambiente (Playwright 1.61 + Chromium). No CI, sem Playwright,
os 7 testes da parte 1 pulam por `importorskip` (`:27`): lá só a parte 2 é exercitada.
Fora do escopo do gate: `ruff check capture-store-pages/stores/amazon.py` acusa 4 `RUF012`, todos preexistentes em
`origin/develop` (atributos de classe mutáveis antigos), nenhum no código novo.

## 4. Lacunas (ranqueadas) e correção proposta

1. **L1 — ligação das lojas reais ao aviso (s1, s2, s3, e2).** Nenhum teste prova que Amazon, Mercado Livre e Shopee
   avisam e que a `schemaorg` não. Correção só de teste: afirmar `avisar_sem_foto` nas classes reais
   (`AmazonStore`, `MercadoLivreStore`, `ShopeeStore` → `True`; `SchemaOrgStore` → `False`), ou trocar `LojaFotos`/
   `LojaGenerica` do laço por subclasses das stores reais (via `registry.get_store`). Mata s1–s3 e e2.
2. **L2 — seletor alargado (c2).** Acrescentar ao fixture `amazon_galeria_nova.html` (ou a um teste) uma `<img>` dentro
   de `#imageBlock`, fora de `<button>` e sem `media-block-image-tag` (ex.: lupa do zoom), e manter as 6 URLs esperadas.
3. **L3 — informativo (v).** Ordem de `<img>` sem slot numérico (depois dos numerados) não tem teste nem está na spec;
   o autor pode testar ou registrar no resumo da PR.
4. **L4 — informativo.** O texto do lembrete de 6 h não é definido na spec (só "padrão da BSV-55"); o teste fixa o do
   autor (`test_bsv78_lojas.py:223-224`) e o README o documenta (`README.md:303-304`). O dono confere o texto.

## 5. Bloqueia a promoção para `main` (pendente do dono)

Execução real na inst1, com ordem do dono para cada passo (critério "Real" da spec):
1. Robô reiniciado em `develop` com a BSV-78; `config.json` com permissão 600 antes e depois.
2. A próxima oferta da Amazon processada sai com `imgs_produto=N` e `img_oferta=ok`, e a página dela no site mostra a foto.
3. Roteiro da Saída 3 com as ofertas de 15/12 (`README.md:311-337`): `--dry-run`, depois `--ids`. Quatro delas (78898,
   78926, 78932, 78942) conferidas no site com foto, depois do ciclo do worker.
4. Evidência redigida (regra 11): sem nome da conta, URL de afiliado, IP, caminho com usuário, token ou chat_id.

## 6. Gate `validate_state.py`

```
python .claude/skills/tlc-spec-driven/scripts/validate_state.py BSV-78
  ERROR BSV-78: validation.md verdict is FAIL - route the ranked gaps to fix tasks, then re-verify (feature is not done)
validate_state: 1 error(s) across [BSV-78]     (rc=1, esperado com veredito FAIL)
```
