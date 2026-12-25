# BSV-81 — validation.md

**Veredito (ciclo 4): PASS** para os três ajustes do dono de 23/12/2026 (teto 40 do Pelando, spec com
`subcategory.category.slug`, bloco de `areas_categoria` no README), sobre o PASS do ciclo 3. Todos os mutantes não
equivalentes morreram; 1 sobrevivente aceito (M7, ver abaixo). O teste real fica **PENDENTE DO DONO** e bloqueia o merge.

**Result**: PASS

## Ciclo 4 (ajustes do dono, 23/12/2026)

- Verificado por: sub-agente Verifier independente (autor ≠ verificador), 23/12/2026.
- Commits verificados: `92b4986`, `b8b4b73`, `6c17170` (diff `c22d6e9..6c17170`).

### Critérios e evidência

| req | critério | evidência | status |
|---|---|---|---|
| BSV81-20 | padrão `sites.PELANDO.teto` = 40 no código e no exemplo; `teto_rodada` segue 70; Pechinchou segue 30 | `tools/capture-web-apoio/webapoio/config.py:30` (70), `:40` (40), `:72` (Pechinchou 30); `tools/capture-web-apoio/conf/config.example.json:33` (40), `:73` (30) | PASS |
| BSV81-20 | com reservas de área no Pelando, a fase B ainda grava dos menus gerais até 40, ordem inteira | `tools/tests/test_web_area.py:365-386`: config padrão real (`PADROES`), fase A = Elas 21 + Família 4 + Meu Lar 4 + Cultura 1; fase B = rodízio `/recentes`, `/mais-baratos`, `/mais-quentes` (4+3+3); `_urls(banco) == fase_a + fase_b` (`:385`) e `gravadas == 40` (`:386`) | PASS |
| BSV81-20 | README | `tools/capture-web-apoio/README.md:14` (cotas 40/30/70), `:188-191` (teto 40 na fase A, decisão do dono, ressalva das 7 reservas) | PASS |
| BSV81-21 | README com o bloco completo do dono; `saude` sem área | `tools/capture-web-apoio/README.md:156-176` (19 slugs), `:179` (`saude` sem área); conferido item a item contra a lista do dono: TECH (eletronicos, informatica, telefonia), ELAS (moda-beleza-e-perfumaria), MEU_LAR (ar-e-ventilacao, bebidas, supermercado, eletroportateis, utilidades-domesticas, eletrodomesticos, moveis-e-decoracao, ferramentas-e-casa, cama-mesa-e-banho), ESPORTE_VIDA (esporte-e-lazer), FAMILIA (criancas-e-bebes), CULTURA (papelaria-e-escritorio, livros-e-midias), ELES (automotivo), OUTROS (outros): **19/19 iguais** | PASS |
| BSV81-21 | padrão do código só com os 3 slugs da spec | `tools/capture-web-apoio/webapoio/config.py:82`; teste `tools/tests/test_web_config.py:484-485` | PASS |
| BSV81-21 | bloco do README carrega sem WARN | `tools/tests/test_web_config.py:473-485` (extrai o bloco do README, `caplog` vazio, `len(mapa) == 19`, `'saude' not in mapa`) | PASS |
| spec | `subcategory.category.slug`, com `category.slug` aceito e vencendo | `docs/specs/BSV-81.md:23-24`, `:55-56`, `:59`, `:139`; código `tools/capture-web-apoio/webapoio/extrair.py:156-162` (laço testa `item['category']` antes de `subcategory.category`); testes `tools/tests/test_web_area.py:64` (fixture real) e `:69` (topo vence) | PASS |
| spec | Saída 3 registra o teto 40 como decisão do dono de 23/12; `teto_rodada` 70 | `docs/specs/BSV-81.md:63-65` | PASS |

**O teste deriva do critério, não espelha a implementação:** usa o `PADROES` real (não um config montado com o
teto), e a ordem esperada sai da regra escrita (fase A área a área na ordem dos menus; fase B rodízio dos menus
gerais, Elas com 21 ≥ `por_menu` fora, menus de área esgotados), não de chamadas internas. Mata M1, M2 e o
mutante de fase B (M4b).

**Asserções antigas de teto 30:** em `test_web_config.py` só as duas do Pelando mudaram para 40 (`:28` em
`test_padroes_da_spec` e `:320` em `test_padroes_bsv71_menus_e_teto`, com a docstring citando a decisão do dono);
continuam igualdade exata, e as do Pechinchou ficaram em 30 (`:53`, `:325`). É troca de valor esperado pela
decisão do dono, não enfraquecimento.

### Sensor (ciclo 4): um mutante por vez, `pytest -q` nos 6 arquivos `test_web_*` (415 testes), revertido com `git checkout --`

| id | mutante | resultado |
|---|---|---|
| M1 | `config.py`: teto padrão do Pelando volta a 30 | MORTO (`test_teto_padrao_do_pelando_deixa_vaga_aos_menus_gerais_depois_das_reservas`, além de `test_padroes_da_spec`, `test_padroes_bsv71_menus_e_teto`, `test_config_example_sem_warn_e_sem_segredo`) |
| M2 | `config.py`: teto padrão do Pelando vira 50 | MORTO (mesmos 4 testes) |
| M3 | `config.example.json`: Pelando volta a 30 | MORTO (`test_config_example_sem_warn_e_sem_segredo`, que compara o exemplo com `PADROES`) |
| M4 | `_turno`: o Pelando pula os menus sem área (sempre) | MORTO (55 testes, inclusive o novo) |
| M4b | `_turno`: o Pelando pula os menus sem área só quando há reservas (fase B ignora os gerais) | MORTO (17 testes, inclusive o novo) |
| M5 | `_fase_a`: sem `pel.parado` no laço (teto do site não vale na fase A) | MORTO (`test_teto_do_site_vale_na_fase_a`) |
| M6 | README: `"saude": "OUTROS"` no bloco | MORTO (`test_bloco_areas_categoria_do_readme_...`) |
| M8 | README: `"automotivo": "CARROS"` (fora do enum) | MORTO (`test_bloco_areas_categoria_do_readme_...`) |
| M7 | README: `"automotivo": "TECH"` (troca entre valores válidos do enum) | SOBREVIVENTE — aceito: o teste prova carga sem WARN, 19 chaves e `saude` fora, não fixa o conteúdo esperado. A conferência do conteúdo foi feita à mão (19/19 acima). Se o dono quiser travar o bloco, o teste compara o dicionário inteiro. |

`git status --porcelain` vazio depois do sensor.

### Gates (ciclo 4)

| comando | resultado |
|---|---|
| `cd tools && python -m pytest -q tests` | `1508 passed, 58 skipped in 264.40s` |
| `cd tools && python -m ruff check vps/ tests/ capture-web-apoio/` | `All checks passed!` |
| `cd tools/capture-chat-groups && python -m unittest discover -s tests` | `Ran 21 tests ... OK` |
| `python .claude/skills/tlc-spec-driven/scripts/validate_spec.py .specs/features/BSV-81/spec.md` | `0 error(s), 0 warning(s)` |
| `python .claude/skills/tlc-spec-driven/scripts/validate_tasks.py .specs/features/BSV-81/tasks.md` | `0 error(s), 9 warning(s)` (granularidade de `Where` e `Tests: none` em T7/T9; informativos) |

### Lacunas (informativas; o dono decide)

1. **"Reservas cheias" no teste é parcial.** O teste enche Elas (21), Família (4) e Meu Lar (4); Cultura tem só 1 e
   Tech, Esporte e Eles vêm vazios: a fase A soma 30. Com as 7 reservas cheias (21 + 6 × 4 = 45 > 40), a fase A
   sozinha fecha os 40 e a fase B não grava nada dos menus gerais. O texto do BSV81-20 (`spec.md`: "WHEN the
   Pelando area reserves fill in phase A THEN phase B SHALL still record from the general menus up to 40") lido ao
   pé da letra não vale nesse caso; o README (`README.md:190-191`) já registra a ressalva ("na prática os menus de
   área raramente enchem"). O teste cobre o caso realista descrito pelo dono, não o pior caso. Sugestão para a PR:
   reescrever o BSV81-20 como "WHEN phase A records fewer than 40 (e.g. 30) THEN phase B fills up to 40 from the
   general menus" ou decidir se o pior caso precisa de vaga garantida aos gerais (seria regra nova).
2. `tasks.md` T9 diz `Tests: none`, mas há teste (`test_web_config.py:473`). Só registro; não muda o veredito.
3. M7 sobrevive (acima): o conteúdo do bloco do README não é travado por teste.

### Pendências do dono (bloqueiam o merge)

Os 5 passos do "Real (dono)" da spec, listados no ciclo 1, agora com o teto 40 do Pelando.

---

# Ciclo 3 (histórico)

## Ciclo 3 (commit verificado `ace12f5`; diff `419abc9..ace12f5`)

- Verificado por: sub-agente Verifier independente (autor ≠ verificador), 23/12/2026.
- Mudança: o complemento do Pechinchou só conta como esgotado com o sitemap lido até o fim
  (`tools/capture-web-apoio/webapoio/rodada.py:313`, `not pec._sm_fim`); `meta` cheia é cota, não fim (decisão do
  dono no gap 2 do ciclo 2). Testes novos: `tools/tests/test_web_area.py:347-352` (sitemap com 2 páginas 404, menu no
  fim: `abrir.urls` inteiro e linha `'[area] ELAS=0/21! (0%) TECH=0/4! MEU_LAR=0/4! sem_area=2 total=2'`) e
  `:355-360` (`meta` 2 cheia: `abrir.urls == [PEC]` e a mesma linha sem `!`). README (`README.md:235-237`) e premissa
  (`spec.md:37`) dizem a mesma regra; ela é coerente com a Saída 5 ("fonte esgotada") e com o ciclo 2 ("parar por
  cota ou teto não conta").

### Sensor (ciclo 3): um mutante por vez, `pytest -q -x` nos 6 arquivos `test_web_*`, revertido com `git checkout --`; porcelain vazio antes e depois

| id | mutante | resultado |
|---|---|---|
| N8 | complemento sem `not pec._sm_fim` (sitemap acabado nunca dá `!`) | MORTO (`test_area_do_pechinchou_com_exclamacao_quando_o_complemento_acaba`) |
| N9 | volta `and pec.gravadas < pec.meta` (`meta` cheia conta como fim) | MORTO (`test_area_do_pechinchou_sem_exclamacao_com_meta_cheia`) |
| N6 | sem a checagem do complemento (texto novo da linha 313) | MORTO (`test_area_do_pechinchou_sem_exclamacao_com_complemento_pendente`) |
| M1–M8 | os 8 mínimos da spec | todos MORTOS |
| M10, M24, N3, N4, M33, N7 | regra do `!` e pausa na fase A (ciclos 1 e 2) | todos MORTOS |

### Gates (ciclo 3)

| comando | resultado |
|---|---|
| `cd tools/capture-chat-groups && python -m unittest discover -s tests` | `Ran 21 tests ... OK` |
| `cd tools && python -m ruff check vps/ tests/ capture-web-apoio/` | `All checks passed!` |
| `cd tools && python -m pytest -q` (suíte inteira, por último) | `1506 passed, 58 skipped in 263.78s` |
| `shellcheck` | não instalado (Windows nem WSL); a branch não toca `tools/vps/*.sh` |

### Gaps restantes (informativos, não bloqueiam)

1. A spec diz `results[].category.slug`; o real é `subcategory.category.slug` (fixture e 5 listas reais). O código
   lê os dois (`extrair.py:156-162`). A PR deve registrar isso e propor a correção da spec.
2. Com `por_menu` menor que a reserva de Elas, `/c/para-elas` não volta na fase B (leitura de "o rodízio de hoje, sem
   mudança"). Vale citar no resumo da PR.
3. Equivalentes: M15 e M27 (justificativa no ciclo 1).

### Gate de estado (ciclo 3)

`python .claude/skills/tlc-spec-driven/scripts/validate_state.py BSV-81` → `validate_state: 0 error(s) across [BSV-81]` (exit 0).

### Pendências do dono (bloqueiam o merge)

Os 5 passos do "Real (dono)" da spec, listados no ciclo 1.

---

# Ciclo 2 (histórico)

Resultado do ciclo 2: **FAIL**. Os 5 sobreviventes do ciclo 1 morreram, e também todos os mutantes da regra nova do `!`,
com uma exceção: o lado positivo do complemento do Pechinchou ("sitemap acabou abaixo da `meta`" → `!`) não tem teste,
e o mutante N8 sobreviveu. Os gates passaram. O teste real fica **PENDENTE DO DONO** e bloqueia o merge.

## Ciclo 2 (commit verificado `b5be012`; diff `a8d9940..b5be012`)

- Verificado por: sub-agente Verifier independente (autor ≠ verificador), 23/12/2026.
- Mudança: `_fonte_esgotada` (`tools/capture-web-apoio/webapoio/rodada.py:303-316`) passa a exigir `m.fim` nos menus
  do Pelando da área (site parado não conta) e não olha mais `pec.parado`. Testes novos ou reforçados em
  `tools/tests/test_web_area.py:157,168` (`res.esgotadas == set()`), `:292-306` (pausa, `abrir.urls == [PEC]`),
  `:309-316` e `:319-332` (linhas `[area]` inteiras sem `!`). README em `README.md:234-238` e premissa em `spec.md:37`.
- **README e premissa contra a spec:** batem com a decisão do dono para o gap 3 ("mudar"). A Saída 5 diz "reserva não
  cheia e fonte esgotada"; a leitura nova ("leu tudo o que tinha; teto, bloqueio, pausa e prazo não contam") é mais
  fiel ao texto que a do ciclo 1. O README explica os dois lados (com `!` e sem `!` abaixo da reserva).

### Sensor (ciclo 2): um mutante por vez, `pytest -q -x` nos 6 arquivos `test_web_*`, revertido com `git checkout --`; porcelain vazio antes, entre um mutante e outro e no fim

| id | mutante | resultado |
|---|---|---|
| M10 | `!` sempre que a reserva não enche (sem `_fonte_esgotada`) | MORTO (`test_teto_do_site_vale_na_fase_a`) |
| M24 | sem a checagem "menus do Pechinchou no fim" | MORTO (`test_area_so_do_pechinchou_sem_exclamacao_se_o_menu_nao_acabou`) |
| N3 (M25 adaptado) | volta a aceitar `pel.parado` como esgotada (`not (m.fim or pel.parado)`) | MORTO (`test_teto_do_site_vale_na_fase_a`) |
| N4 (M26 adaptado) | ignora o Pechinchou inteiro (`if False:`) | MORTO (`test_area_so_do_pechinchou_sem_exclamacao...`) |
| M33 | fase A ignora a pausa do Pelando | MORTO (`test_fase_a_respeita_a_pausa_do_pelando`) |
| N6 | sem a checagem do complemento pendente do Pechinchou | MORTO (`test_area_do_pechinchou_sem_exclamacao_com_complemento_pendente`) |
| N7 | volta a aceitar `pec.parado` como esgotada | MORTO (`test_area_so_do_pechinchou_sem_exclamacao...`) |
| **N8** | complemento pendente sem `not pec._sm_fim` (sitemap acabado abaixo da `meta` nunca dá `!`) | **SOBREVIVEU** |
| N9 | complemento pendente sem `pec.gravadas < pec.meta` (`meta` cheia e sitemap com o que ler → sem `!`) | SOBREVIVEU: fora da regra; ver gap 2 (informativo) |
| N10 | laço dos menus do Pelando sem corpo | inválido (erro de sintaxe); trocado por N11 |
| N11 | menus do Pelando nunca bloqueiam o `!` (`... and not m.fim and False`) | MORTO (`test_teto_do_site_vale_na_fase_a`) |

Regressão: M1–M9, M11–M14, M16–M23, M28–M32 e M34 do ciclo 1, reaplicados em `b5be012`: **todos MORTOS** (os 8
mínimos da spec incluídos). M15 e M27 continuam equivalentes.

### Gates (ciclo 2)

| comando | resultado |
|---|---|
| `cd tools/capture-chat-groups && python -m unittest discover -s tests` | `Ran 21 tests ... OK` |
| `cd tools && python -m ruff check vps/ tests/ capture-web-apoio/` | `All checks passed!` |
| `cd tools && python -m pytest -q` (suíte inteira, por último) | `1504 passed, 58 skipped in 267.69s` |
| testes relevantes (`test_web_*`, 6 arquivos) | `264 passed` |
| `shellcheck` | não instalado (Windows nem WSL); a branch não toca `tools/vps/*.sh` |

### Gaps (ciclo 2)

1. **O lado positivo do complemento não tem teste** (N8; `rodada.py:313`). Falta uma rodada só com o Pechinchou em que
   o menu acabe e o sitemap também acabe (ou falhe, `_sm_fim`) com `gravadas < meta` e uma área de slug abaixo da
   reserva, com a linha `[area]` comparada inteira e o `!` nessa área. Hoje só o caso "complemento pendente → sem `!`"
   está coberto (`test_web_area.py:319-332`).
2. (Informativo; decisão do dono, não bloqueia) Com a `meta` do Pechinchou cheia e o sitemap ainda com ofertas, a
   área de slug sai com `!` (`pec.gravadas < pec.meta` faz o complemento contar como acabado). Pela regra nova
   ("parar por teto não conta"), a `meta` cheia é parar por cota, não fonte esgotada; N9 tiraria esse `!`. Se o dono
   concordar, a regra vira `not pec._sm_fim` e entra um teste; senão, uma linha no README ("`meta` cheia conta como
   complemento acabado").
3. (Informativo, do ciclo 1) A spec diz `results[].category.slug`; o real é `subcategory.category.slug`. Registrar
   na PR.

### Gate de estado (ciclo 2)

`validate_state.py BSV-81` → `ERROR BSV-81: validation.md verdict is FAIL - route the ranked gaps to fix tasks, then
re-verify (feature is not done)` (exit 1), o esperado com FAIL.

---

# Ciclo 1 (histórico)

**Veredito (ciclo 1): FAIL**. Os 8 mutantes mínimos da spec morreram, e os gates (`pytest`, `ruff`, `unittest`) passaram.
Sobreviveram 5 mutantes de comportamento não equivalentes: 4 na regra do `!` (Saída 5) e 1 na pausa por bloqueio
durante a fase A. Com eles vivos, os testes não provam o lado "sem `!`" da linha `[area]` numa rodada real nem que a
fase A respeita a pausa. O teste real fica **PENDENTE DO DONO** e bloqueia o merge.

- Verificado por: sub-agente Verifier independente (autor ≠ verificador), 23/12/2026.
- Commit verificado: `56223fd` (branch `rubenmarcus/rub-70-bsv-81`). Diff `11fa44e..HEAD`: 7 commits, `tools/capture-web-apoio/`
  (`agendar.ps1`, `conf/config.example.json`, `webapoio/{cli,config,extrair,oferta,rodada}.py`, README) +
  `tools/tests/test_web_{area,config,filtros}.py` + `.specs/features/BSV-81/{spec,tasks}.md`. Nada fora do escopo da spec.
- Tarefas T1–T7 de `tasks.md`: todas `[x]`.

## Premissas do autor (`.specs/features/BSV-81/spec.md`)

| premissa | julgamento |
|---|---|
| Categoria do Pechinchou em `subcategory.category.slug`; o `category.slug` do topo vence quando existe | **Defensável e confirmada.** Na fixture `tools/tests/fixtures/web/pechinchou_lista.html` nenhum dos 5 `results[]` tem `category` no topo. O slug aparece em `subcategory.category.slug` (`eletronicos`, `ar-e-ventilacao`, `moda-beleza-e-perfumaria`, `eletrodomesticos`); no 4º item `subcategory` é o inteiro `126` (sem categoria, tratado em `extrair.py:156-162`). A spec está errada no caminho: precisa de correção na PR. |
| Desconto não aplicado ao Promobit | Defensável (Regra 3 vence a Saída 2, que fala dos sites ativos). `rodada.py:609`. Coberto indiretamente: o mutante M22 morre em `test_web_rodada.py::test_fixtures_reais_ponta_a_ponta`. |
| `ROUND_HALF_UP` | Defensável: o `round()` do Python arredonda meio-para-par; o `Math.round` do cliente (CONTRATO §3) arredonda meio para cima. `rodada.py:61`; teste em `test_web_filtros.py:329` (14,5% → 15). |
| Fase A sequencial por área; gravadas da fase A contam no `por_menu` da fase B; ponteiro do site não muda | Defensável: é a leitura do critério "21 de Elas, depois 4 de Tech". Consequência: com `por_menu` 10, o menu de Elas (21) **não volta** na fase B. Lê-se "continua na fase B de onde parou" como "se for lido, retoma da `pos`", o que só se vê no Tech (`test_web_area.py:128`). Vale citar na PR. |
| "Fonte esgotada" inclui o Pelando **parado** (teto do site ou bloqueio) | **Discutível.** Com o `teto` do Pelando cheio e o menu de Elas ainda com ofertas, sai `ELAS=15/21!`, embora a fonte não tenha acabado (foi o teto que parou). A spec não define o caso. É defensável ("nada mais a ler nesta rodada"), mas não tem teste (M25). Cabe uma linha no README ou a decisão do dono. |
| `sem_mapa` conta as gravadas; `areas_*` só no site certo; `cota_area_pct` sem `_outras` dá 0% | Defensáveis. |

## Critérios de aceite (docs/specs/BSV-81.md)

| # | Critério | Código | Teste (assert) | Status |
|---|---|---|---|---|
| S1 | `-Mostrar` com os 6 horários, na ordem, texto inteiro | `agendar.ps1:18` | `test_web_config.py:231-241` (`rodar() == [... 'horarios=08:00,10:00,12:00,15:00,17:00,20:00', ... 'limite=PT30M' ...]`, lista inteira) | PASS |
| S2 | `de=100, por=85` (15%) passa | `rodada.py:57-61,609-612` | `test_web_filtros.py:324,334-335` (`_descartes(res) == {}`, 1 gravada) | PASS |
| S2 | `de=100, por=86` (14%) → `desconto_baixo` | idem | `test_web_filtros.py:325` (`== {'desconto_baixo': 1}`, 0 gravadas) | PASS |
| S2 | sem `de` passa; `de <= por` passa | `rodada.py:59`; `extrair.py:127-130` | `test_web_filtros.py:326-328`; Pelando: `:363-366` | PASS |
| S2 | desconto calculado sobre `de` | `rodada.py:61` | `test_web_filtros.py:338-344` (87/100 com mínimo 14 → `desconto_baixo`) | PASS |
| S2 | `desconto_min_pct: 0` deixa tudo passar | `rodada.py:611` | `test_web_filtros.py:347-352` | PASS |
| S2 | inválido → padrão 15 + WARN | `config.py:36,113` | `test_web_config.py:431-436` (`[-1, 91, 15.5, '15', True, None]`; mensagem comparada inteira) | PASS |
| S2 | `desconto_baixo` em `vistas.json`, sem requisição ao encurtador (contagem comparada) | `rodada.py:44,609-612` | `test_web_filtros.py:369-379` (`abrir.urls == [PEC, 'https://meli.la/def']`, `len(banco.consultas) == 1`, `novas_vistas` comparado); `:382-394` (volta como `vista_local`) | PASS |
| S3 | `/c/para-elas` → ELAS; `/recentes` → sem área | `config.py:55-63`; `rodada.py:589-592` | `test_web_area.py:38-43` (`dict(res.areas) == {'ELAS': 2}` com 4 gravadas) | PASS |
| S3 | Pechinchou `moda-beleza-e-perfumaria` → ELAS; slug sem mapa → sem área | `extrair.py:156-172`; `rodada.py:593-594` | `test_web_area.py:46-52`, `:55-61`; fixture real `:64-66` | PASS |
| S3 | área fora do enum no config → padrão + WARN (chave inteira) | `config.py:19,140-148,203-210` | `test_web_config.py:458-470`; enum = contrato `:420-424` | PASS |
| S3/R2 | área não vai para a fila | `rodada.py:671-680` (linha sem área) | `test_web_area.py:76-81` (conjunto de colunas comparado) | PASS |
| S4 | reserva `teto_rodada` 70 → 21/4; 40 → 12/2 (lição 22) | `rodada.py:52-54,200-216` | `test_web_area.py:95-102` (dicionários inteiros) | PASS |
| S4 | fase A: 21 de `/c/para-elas`, depois 4 de `/c/tech-lover`, ordem comparada inteira; retomada na `pos` | `rodada.py:238,275-301` | `test_web_area.py:122-131` (`_urls(banco) == ...` lista inteira; Tech `avaliadas=10, gravadas=10, descartes={}`) | PASS |
| S4 | `por_menu` da fase A = máximo com a reserva | `rodada.py:284` | `test_web_area.py:128` (21 seguidas de Elas com `por_menu` 10) | PASS |
| S4 | fonte esgotada: Elas com só 8 válidas → `ELAS=8/21!` e a rodada segue | `rodada.py:263-264,298-301` | `test_web_area.py:141-146`, `:239-245` (linha inteira `'[area] ELAS=8/21! (40%) TECH=10/4 sem_area=2 total=20'`) | PASS |
| S4 | `teto` do site e `teto_rodada` valem na fase A | `rodada.py:287` | `test_web_area.py:149-155`, `:158-164` | PASS |
| S4 | nada recusado por área; sem menus de área = rodízio de hoje | `rodada.py:578-582` (só contagem) | `test_web_area.py:177-190` (mesma lista de URLs), `:193-200` | PASS |
| S5 | linha `[area]` inteira, com e sem `!` | `rodada.py:735-752`; `cli.py:141-144` | `test_web_area.py:213-245` (formatação, linhas inteiras); CLI `:282-283` | **GAP**: só o formato está provado. Nenhum teste numa rodada real tem área com reserva não cheia e fonte **não** esgotada; o sensor mostra que a regra do `!` não está protegida (M10, M24, M26). |
| S5 | `sem_mapa` em DEBUG | `rodada.py:581-582,748-750` | `test_web_area.py:232-236`, `:282-283` (`('DEBUG', '[area] sem_mapa: saude(1)')`) | PASS |
| S6 | `config.example.json` com as 4 chaves; README | `conf/config.example.json:28-29,49-57,84-88`; `README.md:79,87,125-161,228-238,257` | `test_web_config.py:117-130` (exemplo carrega sem WARN e igual aos padrões) | PASS |
| R1 | nenhuma URL nova | diff sem URL nova no código | — (leitura do diff) | PASS |
| R3 | Promobit sem mudança | `rodada.py:609` | M22 morto por `test_web_rodada.py::test_fixtures_reais_ponta_a_ponta` | PASS |
| R4 | sem dependência nova; sem rede/banco | só `decimal` (stdlib) | — | PASS |
| Real | passos 1–5 (simular, rodada manual, agendador com 6 rodadas, fila do inst1, evidência redigida) | — | — | **PENDENTE DO DONO** (bloqueia o merge) |

## Gates (job `tools` do CI)

| comando | resultado |
|---|---|
| `cd tools/capture-chat-groups && python -m unittest discover -s tests` | `Ran 21 tests ... OK` |
| `cd tools && python -m pytest -q` (suíte inteira, sem carga) | `1501 passed, 58 skipped in 275.95s` |
| `cd tools && python -m ruff check vps/ tests/ capture-web-apoio/` | `All checks passed!` |
| `shellcheck ../vps/*.sh` | não executado: o shellcheck não está instalado no Windows nem no WSL. A branch não toca `tools/vps/*.sh`. |
| testes relevantes (`test_web_{area,filtros,config,rodada,meta,sitemap}.py`) | `261 passed in 3.98s` |

## Sensor de discriminação

Um mutante por vez no código de produção. Para cada um: `pytest -q -x` nos 6 arquivos acima, depois
`git checkout -- <arquivo>`. `git status --porcelain` estava vazio antes, depois de cada mutante e no fim.

| id | mutante | resultado |
|---|---|---|
| M1* | desconto `<=` no lugar de `<` (15% descartado) | MORTO (`test_desconto_minimo_pechinchou[100.00-85.00-None]`) |
| M2* | desconto sobre `por` (`de/por - 1`) | MORTO (`[100.00-86.00-desconto_baixo]`) |
| M3* | sem `de` descartado (`pct is None or ...`) | MORTO (`test_area_pelando_vem_do_menu...`) |
| M4* | reserva com `floor` | MORTO (`test_reserva_com_teto_70`) |
| M5* | reserva sobre o total gravado (`self.r.gravadas`) | MORTO (`test_reserva_com_teto_70`) |
| M6* | fase A sem Elas primeiro (`append` no lugar de `insert(0)`) | MORTO (`test_fase_a_elas_primeiro...`) |
| M7* | menus do Pelando voltam a `pos = 0` depois da fase A | MORTO (`test_fase_a_elas_primeiro...`) |
| M8* | `por_menu` da fase A sem o `max` com a reserva | MORTO (`test_fase_a_elas_primeiro...`) |
| M9 | `!` nunca | MORTO (`test_linha_area_inteira_com_e_sem_exclamacao`) |
| M10 | `!` sempre que a reserva não enche (sem `_fonte_esgotada`) | **SOBREVIVEU** |
| M11 | `desconto_baixo` fora de `PERMANENTES` | MORTO (`test_desconto_baixo_grava_vistas...`) |
| M12 | filtro de desconto depois do encurtador e do banco | MORTO (`test_desconto_baixo_grava_vistas...`) |
| M13 | fase A sem checar `teto_rodada` | MORTO (`test_teto_rodada_vale_na_fase_a`) |
| M14 | fase A sem checar o `teto` do site (`pel.parado`) | MORTO (`test_teto_do_site_vale_na_fase_a`) |
| M15 | sitemap do Pelando passa por `areas_menu` | EQUIVALENTE: o rótulo é `'sitemap'` e o validador (`config.py:146`) exige chave começando com `/`, então a busca dá `None` de todo jeito |
| M16 | `subcategory.category` ignorada | MORTO (`test_area_pechinchou_vem_do_slug_da_categoria`) |
| M17 | validação de enum frouxa em `areas_*` | MORTO (`test_area_fora_do_enum...[PELANDO-areas_menu-valor0]`) |
| M18 | percentual com `round` (meio-para-par) | MORTO (`[100.00-85.50-None]`) |
| M19 | horário `20:00` → `21:00` no `agendar.ps1` | MORTO (`test_agendar_mostra_a_tarefa`) |
| M20 | `(nn%)` de Elas com `round` (meio-para-par) | MORTO (`test_linha_area_elas_esgotada_e_percentual_meio_para_cima`) |
| M21 | reserva ignora a cota própria da área (só `_outras`) | MORTO (`test_reserva_com_teto_70`) |
| M22 | desconto aplicado também ao Promobit | MORTO (`test_web_rodada.py::test_fixtures_reais_ponta_a_ponta`) |
| M23 | `desconto_min_pct` aceito até 100 | MORTO (`test_desconto_min_pct_invalido...[91]`) |
| M24 | `_fonte_esgotada` sem a checagem de "menus do Pechinchou no fim" | **SOBREVIVEU** |
| M25 | `_fonte_esgotada` sem `pel.parado` (Pelando parado não esgota) | **SOBREVIVEU** |
| M26 | `_fonte_esgotada` ignora o Pechinchou inteiro | **SOBREVIVEU** |
| M27 | fase A sem `menu.gravadas >= limite` | EQUIVALENTE: a fase A roda antes de qualquer outra leitura, então `menu.gravadas <= areas[area] < res <= limite` enquanto o laço gira |
| M28 | rodízio entre menus da mesma área sem avançar (`k = k`) | MORTO (`test_rodizio_entre_menus_da_mesma_area_na_fase_a`) |
| M29 | `sem_mapa` não conta | MORTO (`test_area_pechinchou_vem_do_slug_da_categoria`) |
| M30 | áreas do Pechinchou com fonte mesmo com o site desligado | MORTO (`test_fonte_esgotada_segue_para_as_outras_areas`) |
| M31 | áreas dos menus do Pelando fora da ordem das reservas | MORTO (`test_reserva_com_teto_70`) |
| M32 | `areas_menu` aceita chave sem `/` | MORTO (`test_area_fora_do_enum...[PELANDO-areas_menu-valor1]`) |
| M33 | fase A ignora a pausa por bloqueio do Pelando (`_em_pausa`) | **SOBREVIVEU** |
| M34 | `sem_area = total` | MORTO (`test_linha_area_inteira_com_e_sem_exclamacao`) |

(*) = mínimo exigido pela spec: 8 de 8 mortos. Total: 34 mutantes, 27 mortos, 2 equivalentes, 5 sobreviventes.

## Gaps (ranqueados, viram tarefas de correção; o Verifier não corrigiu nada)

1. **A regra do `!` não tem teste negativo numa rodada real** (Saída 5; M10, M24, M26). `rodada.py:263-264,303-316`.
   Falta pelo menos: (a) uma rodada que para no `teto_rodada` (ou no prazo) com a reserva de Elas não cheia e o menu
   ainda com ofertas → sem `!` (por exemplo, `assert res.esgotadas == set()` em `test_teto_rodada_vale_na_fase_a`,
   `test_web_area.py:158-164`); (b) uma área cuja fonte é o Pechinchou, com menu dele ainda não lido até o fim (ou
   sitemap pendente abaixo da `meta`) → sem `!`. Os testes atuais só cobrem o lado positivo (`:146`, `:200`, `:245`,
   `:282`) e o formato (`:213-229`).
2. **Fase A sem teste de pausa por bloqueio** (M33). `rodada.py:279`. Com o Pelando em pausa (`pausas`), a fase A não
   pode fazer nenhuma requisição ao Pelando. Falta um teste com `pausas={'PELANDO': futuro}` e menus de área que
   compare `abrir.urls` inteiro. Isso protege a BSV-70 (pausa depois de 403/429).
3. **Pelando parado conta como "fonte esgotada"** (M25; premissa discutível). `rodada.py:308`. Com o `teto` do Pelando
   cheio, a linha mostra `ELAS=15/21!` mesmo com ofertas no menu. Duas saídas: (a) o dono confirma a leitura, o README
   passa a dizer "`!` = nada mais a ler nesta rodada (menu no fim, teto do site ou bloqueio)", e entra um teste
   (por exemplo, `res.esgotadas` em `test_teto_do_site_vale_na_fase_a`); ou (b) a regra passa a exigir `m.fim`.
4. (Informativo; não bloqueia) A spec diz `results[].category.slug` para o Pechinchou, mas o dado real está em
   `subcategory.category.slug`. A PR precisa registrar isso e propor a correção da spec. O código lê os dois
   (`extrair.py:156-162`), e o teste da fixture real está em `test_web_area.py:64-66`.
5. (Informativo) Com `por_menu` menor que a reserva de Elas, o menu `/c/para-elas` não volta na fase B. É a leitura
   do autor de "o rodízio de hoje, sem mudança" e é defensável, mas vale citar no resumo da PR.

## Pendências do dono (bloqueiam o merge)

1. `main.py --simular`: linha `[area]` e contagem de `desconto_baixo` no resumo.
2. Rodada manual: `[area]`, `[meta]`, duração, requisições; nenhum 403/429.
3. `agendar.ps1` com os horários padrão e o `-Mostrar` na evidência; um dia com as 6 rodadas no log.
4. inst1, consulta só leitura: a fila de cada rodada esvaziada antes da seguinte; das gravadas com área da captura
   `ELAS`, quantas o classificador pôs em `Elas`.
5. Evidência redigida (regra 11).

## Gate de estado (ciclo 1)

`python .claude/skills/tlc-spec-driven/scripts/validate_state.py BSV-81` → `ERROR BSV-81: validation.md verdict is FAIL -
route the ranked gaps to fix tasks, then re-verify (feature is not done)` (exit 1). É o esperado com o veredito FAIL.
