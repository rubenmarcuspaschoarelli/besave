# BSV-78 — validation.md

**Result:** PASS

**Veredito:** PASS (ciclo de correção 1; código de produção inalterado, só testes). As lacunas L1 e L2 do ciclo 0 foram
fechadas em `a8cc7af`; os 5 mutantes não equivalentes que sobreviviam (`s1`, `s2`, `s3`, `e2`, `c2`) agora morrem, e os
6 mutantes obrigatórios da spec (a–f) continuam mortos. A promoção para `main` continua bloqueada pelo teste real na
inst1 (§5).

- **Verificado por:** Verifier independente (sub-agente), autor ≠ verificador, sem alterar código de produção nem testes.
- **Faixa do diff:** `origin/develop..a8cc7af`: `c744544` (`feat(tools): fotos da Amazon na galeria nova e aviso de
  captura sem foto (BSV-78)`) e `a8cc7af` (`test(tools): lojas reais ligadas ao aviso e img fora da galeria (BSV-78)`;
  `git diff c744544 a8cc7af --stat` = só `tools/tests/test_bsv78_lojas.py` (+43) e este `validation.md` do ciclo 0).
  `git merge-base --is-ancestor origin/develop HEAD` OK.
- **Referência:** `docs/specs/BSV-78.md` no branch `origin/docs/bsv-78-galeria-amazon` (a spec, não o código).
- **Arquivos:** `tools/capture-store-pages/{core/base_store.py, core/sem_foto.py (novo), main.py, stores/amazon.py,
  stores/mercadolivre.py, stores/shopee.py, README.md}`, `tools/tests/test_bsv78_lojas.py` (novo),
  `tools/tests/fixtures/web/amazon_galeria_{nova,atual,ambas}.html` + `fixtures/web/README.md`,
  `tools/tests/test_bsv74_emenda_lojas.py` (só a assinatura do fake `lote` ganhou `sem_foto=None`, `:48`; 0 linhas
  `assert` alteradas no diff).

## 1. Critérios de aceite × evidência

Parte 1 roda a `AmazonStore` real no Chromium do Playwright (`set_content`, sem rede) com `download_image` falso
(`test_bsv78_lojas.py:37-70`); os 8 testes rodaram aqui (não pulados). Parte 2 roda `SemFotoLojas` (relógio e envio
injetados, `test_bsv78_lojas.py:163-187`) e o laço real `_processar_lote` (fixture `lote`, `test_bsv78_lojas.py:289-333`;
linha de log comparada inteira por `linha()`, `test_bsv78_lojas.py:336-338`; Telegram por `aviso5()`/`voltaram()`,
`test_bsv78_lojas.py:174-180`, strings inteiras e `==` na lista).

| # | Critério (spec) | Teste (file:line) | Implementação (file:line) | Status |
|---|---|---|---|---|
| G1 | Galeria nova: 6 `img.media-block-image-tag` + 7 miniaturas em botão (1 vídeo) → 6 downloads na ordem dos slots, URLs `.../images/I/<id>.jpg`, nenhuma miniatura/vídeo | `test_bsv78_lojas.py:77-81` (lista inteira `==`); fixture `amazon_galeria_nova.html` (7 `<button>`, slots 0–5) | `stores/amazon.py:103-123` (seletor `:103`, filtro `!e.closest('button')` `:105`, `src` `:106`, ordem `:117-122`); `normalizar_url_imagem` `stores/amazon.py:139` | PASS |
| G2 | Ordem pelo `data-mb-pv-slot-index`, não pela página | `test_bsv78_lojas.py:84-92` | `stores/amazon.py:117-123` | PASS |
| G3 | Nunca miniatura de `<button>` (mesmo com a classe da galeria) | `test_bsv78_lojas.py:95-104` | `stores/amazon.py:105` | PASS |
| G3b | Só `img.media-block-image-tag`: outra `<img>` em `#imageBlock` (lupa, "carregando") fica de fora | `test_bsv78_lojas.py:107-116` (ciclo 1) | `stores/amazon.py:103` | PASS (L2 fechada) |
| G4 | Não usar `data-old-hires` | G1 (fixture tem `data-old-hires` em `/images/W/…`; a URL esperada é a do `src`) | `stores/amazon.py:106` | PASS |
| G5 | Galeria de hoje: mesmo resultado; formato novo nem consultado | `test_bsv78_lojas.py:119-126` (`_urls_galeria_nova` espionado, `consultas == []`) | `stores/amazon.py:108-110`; `core/base_store.py:318-324` (só extraiu `_baixar_urls`, laço idêntico `core/base_store.py:326-349`) | PASS |
| G6 | Os dois formatos → o de hoje | `test_bsv78_lojas.py:129-133` (`amazon_galeria_ambas.html`) | `stores/amazon.py:109` | PASS |
| G7 | `src` inválido / `data:` / vazio / ausente / relativo → pulado | `test_bsv78_lojas.py:136-148` | `stores/amazon.py:7`, `stores/amazon.py:123` (`_URL_HTTP`); `core/base_store.py:333-335` | PASS |
| G8 | Galeria vazia nos dois formatos → 0 fotos | `test_bsv78_lojas.py:151-158` (`(0, [])`, `contar_fotos == 0`) | `stores/amazon.py:111-112`; `core/sem_foto.py:22-27` | PASS |
| L1 | Captura `ok` com 0 arquivos → linha ganha `\| fotos=0`; com foto, linha de hoje (texto inteiro) | `test_bsv78_lojas.py:341-343` | `main.py:929-933`, `main.py:1142` | PASS |
| A1 | 4 sem foto → nada; 5ª → texto inteiro da Saída 2 (loja e id reais); 6ª → nada | unidade `test_bsv78_lojas.py:190-198`; laço `test_bsv78_lojas.py:346-353` | `core/sem_foto.py:53-60` (`== SEGUIDAS`) | PASS |
| A2 | Uma com foto → `fotos voltaram (N …)` inteiro, com N | `test_bsv78_lojas.py:199-200` (N=6), `test_bsv78_lojas.py:354-355` | `core/sem_foto.py:47-52` | PASS |
| A3 | Foto zera o contador | `test_bsv78_lojas.py:203-212` | `core/sem_foto.py:51` | PASS |
| A4 | `'9'` entre elas não conta nem zera | `test_bsv78_lojas.py:358-364` (e sem `fotos=0` na linha do erro, `test_bsv78_lojas.py:362`) | `main.py:930` (`status == 'ok'`; `conferir_fotos` só depois de `get_images`, `main.py:869`) | PASS |
| A5 | Retida não conta nem zera | `test_bsv78_lojas.py:367-372` (retida por sessão de afiliado → `sessao_afiliado_ausente`) | `main.py:890-891`, `main.py:930` | PASS |
| A6 | Contadores por loja | unidade `test_bsv78_lojas.py:215-222`; laço `test_bsv78_lojas.py:375-381` | `core/sem_foto.py:46` (`setdefault(loja, …)`) | PASS |
| A7 | `schemaorg` nunca avisa | `test_bsv78_lojas.py:384-387` (loja falsa) e `test_bsv78_lojas.py:407-435` com a `SchemaOrgStore` **real** (ciclo 1) | `core/base_store.py:63` (padrão `False`); `stores/schemaorg.py` não sobrescreve | PASS (L1 fechada) |
| A8 | Lojas com aviso: Amazon, Mercado Livre, Shopee (navegador e API) | `test_bsv78_lojas.py:407-435` com `AmazonStore`, `MercadoLivreStore`, `ShopeeStore` **reais** (só hooks de página neutralizados; 5ª → `aviso5` inteiro, `test_bsv78_lojas.py:435`) (ciclo 1); API: `test_bsv78_lojas.py:390-404` | `stores/amazon.py:95`, `stores/mercadolivre.py:34`, `stores/shopee.py:34`; `main.py:810`, `main.py:869` | PASS (L1 fechada) |
| A9 | Shopee pela API também conta | `test_bsv78_lojas.py:390-404` | `main.py:810` | PASS |
| A10 | Lembrete a cada 6 h (5h59 não, 6h sim, 11h não, 12h sim) | `test_bsv78_lojas.py:225-243` (texto inteiro do lembrete) | `core/sem_foto.py:61-69` (`>= LEMBRETE`, `alertado_em = agora`) | PASS |
| A11 | Estado em memória, um por execução, `lembrar()` entre lotes | — (leitura) | `main.py:1377`, `main.py:1427`, `main.py:1518`; lote sem monitor `main.py:1543-1546` | PASS (leitura) |
| R1 | Título, preço, afiliado e o resto não mudam | suítes `test_navegador_lote`, `test_bsv7x_lojas`, `test_redirecionamento_lote` verdes (§3) | diff de `main.py` só acrescenta `conferir_fotos`/`sem_foto`/`marca_fotos` | PASS |
| R2 | Sem dependência nova; WhatsApp intocado | — | imports novos: `os`, `datetime`, `importlib` (stdlib), `core.alerta`, `core.sem_foto`; nenhum arquivo fora de `tools/capture-store-pages/`, `tools/tests/` e `.specs/` | PASS |
| R3 | Fixtures = recorte de `#imageBlock`, sem conta/endereço/CEP/cookie/`tag=` (regra 11) | `grep -iE "tag=\|cookie\|cep\|session\|amzn\|linkCode\|@"` nos 3 fixtures: só o comentário "Sem dados da conta, cookie…" | `tools/tests/fixtures/web/amazon_galeria_*.html`, `tools/tests/fixtures/web/README.md:18-30` | PASS |
| R4 | Testes sem rede, Playwright sobre fixture, `download_image` falso; texto inteiro (lição 14) | `test_bsv78_lojas.py:25-70`, `test_bsv78_lojas.py:174-180`, `test_bsv78_lojas.py:336-338` | — | PASS |
| S3 | Backfill funciona com a Saída 1 | — (o script chama `store.get_images`, que despacha para o `_download_urls` novo) | `programas_ajuste/backfill_imagens_faltantes.py` (sem mudança); `core/base_store.py:234-237` | PASS (leitura; real pendente §5) |
| S4 | README: dois formatos, aviso, roteiro da Saída 3 (parar, `SELECT` idêntico ao da spec, `--dry-run`, `--ids`, religar) | — | `tools/capture-store-pages/README.md:277-293`, `README.md:295-309`, `README.md:311-337` | PASS |

## 2. Sensor de discriminação

Cópia isolada por ciclo (`git worktree add --detach <TEMP>/bsv78-mut… <commit>`, venv do worktree real com cwd em
`tools/` da cópia; `conftest.LOJAS` conferido apontando para a cópia), removida ao fim com `git worktree remove --force`;
`git status --porcelain` do worktree real vazio antes e depois, nos dois ciclos. Por mutante:
`python -m pytest tests/test_bsv78_lojas.py -q -p no:cacheprovider -x`, depois o arquivo restaurado.
Ciclo 0 em `c744544` (base 18 passed; lotes de 8, 9 e 10). Ciclo 1 em `a8cc7af` (base 23 passed; lotes de 5 — os
sobreviventes — e 10 — amostra dos mortos com os 6 obrigatórios).

| id | mutante | ciclo 0 (`c744544`) | ciclo 1 (`a8cc7af`) | teste que matou (último ciclo) |
|---|---|---|---|---|
| a | **(spec)** ignorar o formato novo | MORTO | MORTO | `test_galeria_nova_baixa_as_6_fotos_na_ordem_dos_slots` |
| b | **(spec)** `data-old-hires` em vez de `src` | MORTO | MORTO | `test_galeria_nova_baixa_as_6_fotos_na_ordem_dos_slots` |
| c | **(spec)** incluir as miniaturas dos botões | MORTO | MORTO | `test_galeria_nova_nunca_usa_miniatura_de_botao` |
| d | **(spec)** captura não-ok (`'9'`) zera o contador | MORTO | MORTO | `test_laco_erro_9_no_meio_nao_conta_nem_zera` |
| e | **(spec)** contar `schemaorg` (`conferir_fotos = True`) | MORTO | MORTO | `test_laco_schemaorg_nunca_avisa_nem_marca` |
| f | **(spec)** avisar a cada captura depois da 5ª (`==` → `>=`) | MORTO | MORTO | `test_unidade_quinta_sem_foto_avisa_e_sexta_nao` |
| g | ordem só pela posição na página | MORTO | MORTO | `test_galeria_nova_ordena_pelo_slot_e_nao_pela_pagina` |
| h | sem o filtro `http(s)` | MORTO | — | `test_src_invalido_ou_data_e_pulado` |
| i | `fotos=0` marcado também com foto | MORTO | — | `test_laco_linha_inteira_com_e_sem_foto` |
| j | contador global (chave única) | MORTO | — | `test_unidade_foto_antes_da_quinta_zera_sem_aviso` |
| k | lembrete `>=` → `>` | MORTO | MORTO | `test_unidade_lembrete_a_cada_6_h` |
| l | consulta o formato novo mesmo com o de hoje presente | MORTO | — | `test_galeria_de_hoje_nao_muda_e_nem_consulta_o_formato_novo` |
| m | retida conta (sem `status == 'ok'`) | MORTO | MORTO | `test_laco_retida_no_meio_nao_conta_nem_zera` |
| n | Shopee pela API sem `conferir_fotos` | MORTO | MORTO | `test_laco_shopee_pela_api_conta_sem_foto` |
| o | `fotos voltaram` com N−1 | MORTO | — | `test_unidade_quinta_sem_foto_avisa_e_sexta_nao` |
| p | lembrete não renova `alertado_em` | MORTO | — | `test_unidade_lembrete_a_cada_6_h` |
| q | `fotos voltaram` nunca enviado | MORTO | — | `test_unidade_quinta_sem_foto_avisa_e_sexta_nao` |
| r | foto não zera o estado | MORTO | — | `test_unidade_foto_antes_da_quinta_zera_sem_aviso` |
| t | `contar_fotos` sempre 0 | MORTO | — | `test_laco_linha_inteira_com_e_sem_foto` |
| u | navegador sem `conferir_fotos` após `get_images` | MORTO | — | `test_laco_linha_inteira_com_e_sem_foto` |
| e2 | `BaseStore.avisar_sem_foto = True` (`SchemaOrgStore` real avisa) | SOBREVIVEU | **MORTO** | `test_laco_lojas_reais_ligadas_ao_aviso[schemaorg-…-SchemaOrgStore-False]` |
| s1 | `AmazonStore.avisar_sem_foto = False` | SOBREVIVEU | **MORTO** | `test_laco_lojas_reais_ligadas_ao_aviso[amazon-…-AmazonStore-True]` |
| s2 | `MercadoLivreStore.avisar_sem_foto = False` | SOBREVIVEU | **MORTO** | `test_laco_lojas_reais_ligadas_ao_aviso[mercadolivre-…-MercadoLivreStore-True]` |
| s3 | `ShopeeStore.avisar_sem_foto = False` | SOBREVIVEU | **MORTO** | `test_laco_lojas_reais_ligadas_ao_aviso[shopee-…-ShopeeStore-True]` |
| c2 | `GALERIA_NOVA = '#imageBlock img'` | SOBREVIVEU | **MORTO** | `test_galeria_nova_ignora_img_de_fora_da_galeria` |
| m2 | sem `not retida_navegador` em `main.py:930` | SOBREVIVEU (equivalente) | — | **Equivalente**: `retida_navegador` só é verdadeiro com `quebrado` (`main.py:746`, `main.py:897`, `main.py:903`) ou `timeout_retida` (`main.py:900`), e em todos esses caminhos o status é de erro; `status == 'ok'` já exclui. Condição defensiva. |
| v | `<img>` sem slot numérico vai antes dos numerados | SOBREVIVEU (fora da spec) | — | A spec não define slot ausente/inválido; informativa (L3). |

Resultado: 25/25 não equivalentes mortos (os 6 obrigatórios a–f mortos nos dois ciclos); `m2` equivalente; `v` fora da
spec. "—" = não reaplicado no ciclo 1; o código de produção não mudou entre os ciclos e os testes que os mataram continuam.

## 3. Gates do job `tools`

```
cd tools && python -m pytest -q -p no:cacheprovider
ciclo 0 (c744544): 1489 passed, 12 skipped in 462.94s (0:07:42)
ciclo 1 (a8cc7af): 1494 passed, 12 skipped in 455.65s (0:07:35)

cd tools && python -m ruff check vps/ tests/ capture-web-apoio/
All checks passed!          (ruff 0.17.7; ciclos 0 e 1)

cd tools/capture-chat-groups && python -m unittest discover -s tests
Ran 21 tests ... OK          (ciclos 0 e 1)
```

`test_bsv78_lojas.py`: 23 passed no ciclo 1, nenhum pulado neste ambiente (Playwright 1.61 + Chromium). No CI, sem
Playwright, os 8 testes da parte 1 pulam por `importorskip` (`test_bsv78_lojas.py:27`); a ligação das lojas reais
(L1) roda na parte 2, também no CI.
Fora do escopo do gate: `ruff check capture-store-pages/stores/amazon.py` acusa 4 `RUF012`, todos preexistentes em
`origin/develop`, nenhum no código novo.

## 4. Ciclo de correção 1 e lacunas

**Ciclo 0 (`c744544`): FAIL** por 5 mutantes não equivalentes sobreviventes (`s1`, `s2`, `s3`, `e2`, `c2`).
**Ciclo 1 (`a8cc7af`): PASS.**

Fechadas no ciclo 1 (só testes, sem mudar produção):
- **L1 — lojas reais ligadas ao aviso:** `test_bsv78_lojas.py:407-435`, parametrizado com `AmazonStore`,
  `MercadoLivreStore`, `ShopeeStore` (5ª sem foto → `aviso5` inteiro) e `SchemaOrgStore` (nunca); mata `s1`–`s3` e `e2`.
- **L2 — `<img>` de fora da galeria:** `test_bsv78_lojas.py:107-116` (inline, o recorte do fixture fica fiel); mata `c2`.

Informativas, levadas ao resumo da PR (não estão na spec; não bloqueiam):
- **L3 — ordem de `<img>` sem slot numérico** (depois dos numerados, `stores/amazon.py:117-122`) sem teste.
- **L4 — texto do lembrete de 6 h:** a spec só diz "padrão da BSV-55"; o teste fixa o texto do autor
  (`test_bsv78_lojas.py:235-236`) e o README o documenta (`tools/capture-store-pages/README.md:303-304`). O dono confere.

## 5. Bloqueia a promoção para `main` (pendente do dono)

Execução real na inst1, com ordem do dono para cada passo (critério "Real" da spec):
1. Robô reiniciado em `develop` com a BSV-78; `config.json` com permissão 600 antes e depois.
2. A próxima oferta da Amazon processada sai com `imgs_produto=N` e `img_oferta=ok`, e a página dela no site mostra a foto.
3. Roteiro da Saída 3 com as ofertas de 15/12 (`tools/capture-store-pages/README.md:311-337`): `--dry-run`, depois
   `--ids`. Quatro delas (78898, 78926, 78932, 78942) conferidas no site com foto, depois do ciclo do worker.
4. Evidência redigida (regra 11): sem nome da conta, URL de afiliado, IP, caminho com usuário, token ou chat_id.

## 6. Gate `validate_state.py`

```
python .claude/skills/tlc-spec-driven/scripts/validate_state.py BSV-78
validate_state: 0 error(s) across [BSV-78]
rc=0
```
