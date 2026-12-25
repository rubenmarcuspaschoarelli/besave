# BSV-81 Tasks

## Execution Protocol (MANDATORY -- do not skip)

Implement these tasks with the `tlc-spec-driven` skill: **activate it by name and follow its Execute flow and Critical Rules.**

**Status**: Done

---

## Test Coverage Matrix

| Camada | Arquivo | Expectativa |
| ------ | ------- | ----------- |
| agendador (PowerShell) | `tests/test_web_config.py` | saída de `-Mostrar` comparada inteira |
| config | `tests/test_web_config.py` | padrão + WARN por chave inválida |
| rodada (domínio) | `tests/test_web_area.py`, `tests/test_web_filtros.py` | 1:1 com os critérios; ordem das gravações comparada inteira |
| CLI (linha `[area]`) | `tests/test_web_area.py` | linha inteira (lição 14) |

## Gate Check Commands

- quick: `cd tools && python -m pytest tests/test_web_config.py tests/test_web_filtros.py tests/test_web_area.py tests/test_web_rodada.py tests/test_web_meta.py tests/test_web_sitemap.py tests/test_web_extrair.py -q`
- build: `cd tools && python -m pytest -q tests/test_web_*.py && ruff check vps/ tests/ capture-web-apoio/`

---

## Execution Plan

### Phase 1: Agendador

```
T1
```

### Phase 2: Config e rodada

```
T2 → T3 → T4 → T5 → T6
```

### Phase 3: Documentação

```
T7
```

### Phase 4: Ajustes do dono (23/12)

```
T8 → T9
```

---

## Task Breakdown

### T1: Seis horários no agendador

**What**: padrão do `agendar.ps1` = 08:00, 10:00, 12:00, 15:00, 17:00, 20:00.
**Where**: `tools/capture-web-apoio/agendar.ps1`, `tools/tests/test_web_config.py`
**Depends on**: None
**Requirement**: BSV81-01
**Tests**: unit
**Gate**: quick
**Done when**:

- [x] `-Mostrar` imprime os 6 horários na ordem (texto inteiro comparado)

### T2: Chaves novas de config

**What**: `desconto_min_pct`, `cota_area_pct`, `areas_menu` (Pelando), `areas_categoria` (Pechinchou), com padrão + WARN.
**Where**: `webapoio/config.py`, `conf/config.example.json`, `tests/test_web_config.py`
**Depends on**: None
**Requirement**: BSV81-06, BSV81-10
**Tests**: unit
**Gate**: build
**Done when**:

- [x] padrões da spec; inválido/fora do enum → padrão da chave + WARN; exemplo carrega sem WARN

### T3: Filtro de desconto mínimo

**What**: descarte `desconto_baixo` (permanente) antes do encurtador e da consulta ao banco.
**Where**: `webapoio/rodada.py`, `tests/test_web_filtros.py`
**Depends on**: T2
**Requirement**: BSV81-02, BSV81-03, BSV81-04, BSV81-05, BSV81-07
**Tests**: unit
**Gate**: quick
**Done when**:

- [x] 15% passa, 14% descarta, sem `de` passa, `de <= por` passa, 0 desliga, `vistas`, sem requisição ao encurtador

### T4: Área da captura

**What**: categoria do Pechinchou no extrator; área por menu/slug; contagem por área nas gravadas.
**Where**: `webapoio/oferta.py`, `webapoio/extrair.py`, `webapoio/rodada.py`, `tests/test_web_area.py`
**Depends on**: T3
**Requirement**: BSV81-08, BSV81-09, BSV81-11
**Tests**: unit
**Gate**: quick
**Done when**:

- [x] `/c/para-elas` → ELAS, `/recentes` → sem área, slug mapeado → área, sem mapa → sem área, linha gravada sem área

### T5: Reserva e fases A/B

**What**: reserva `ceil`, fase A só nos menus de área do Pelando (Elas primeiro), fase B = rodízio de hoje.
**Where**: `webapoio/rodada.py`, `tests/test_web_area.py`
**Depends on**: T4
**Requirement**: BSV81-12, BSV81-13, BSV81-14, BSV81-15, BSV81-16
**Tests**: unit
**Gate**: quick
**Done when**:

- [x] reservas com teto 70 e 40; ordem 21 Elas + 4 Tech; retomada na `pos`; tetos valem; sem menus de área = hoje

### T6: Linha `[area]` e `sem_mapa`

**What**: `linhas_area(resultado)` e o log no CLI.
**Where**: `webapoio/rodada.py`, `webapoio/cli.py`, `tests/test_web_area.py`
**Depends on**: T5
**Requirement**: BSV81-17, BSV81-18
**Tests**: unit
**Gate**: build
**Done when**:

- [x] linha inteira com e sem `!`; `sem_mapa` em DEBUG; CLI loga a linha

### T7: README e exemplo

**What**: README com as 6 rodadas, desconto, área, fases e `[area]`.
**Where**: `tools/capture-web-apoio/README.md`
**Depends on**: None
**Requirement**: BSV81-19
**Tests**: none
**Gate**: build
**Done when**:

- [x] README cobre os itens da Saída 6

### T8: Teto 40 do Pelando

**What**: padrão de `sites.PELANDO.teto` de 30 para 40 (código, exemplo, README); teste com a config padrão real.
**Where**: `tools/capture-web-apoio/webapoio/config.py`, `conf/config.example.json`, `README.md`, `tools/tests/test_web_area.py`, `tools/tests/test_web_config.py`
**Depends on**: None
**Requirement**: BSV81-20
**Tests**: unit
**Gate**: build
**Done when**:

- [x] Reservas cheias no Pelando e a fase B ainda grava 10 dos menus gerais até 40 (ordem inteira)
- [x] Mutante teto padrão 30 mata o teste

### T9: Bloco completo de `areas_categoria` no README

**What**: README documenta o bloco que o dono põe no `config.json` (`saude` sem área); padrão do código inalterado.
**Where**: `tools/capture-web-apoio/README.md`
**Depends on**: T8
**Requirement**: BSV81-21
**Tests**: none
**Gate**: build
**Done when**:

- [x] Bloco JSON com os 19 slugs mapeados e nota sobre `saude`
