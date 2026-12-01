# BSV-70 — Tasks

## Gate Check Commands

- **quick**: `cd C:\Users\Ruben\orca\workspaces\besave\rub-58-bsv-70\tools && python -m pytest tests/test_web_config.py tests/test_web_rodada.py -q 2>&1`
- **full**: `cd C:\Users\Ruben\orca\workspaces\besave\rub-58-bsv-70\tools && python -m pytest tests/ -q 2>&1`

## Tasks

### T1 — Config: teto, intervalo_redirect_s, redirect_max, pausa_bloqueio_horas [x]

**Files**: `config.py`, `config.example.json`

**Approach**:
- Add `pausa_bloqueio_horas: 12` to PADROES and VALIDADORES (global)
- Add `teto: None` to PELANDO/PECHINCHOU defaults, `teto: 4` to PROMOBIT
- Add `intervalo_redirect_s: 60`, `redirect_max: 6` to PROMOBIT defaults only
- Parse and validate in `_sites`: `teto` (positive int or None), `intervalo_redirect_s`, `redirect_max` (positive int) for PROMOBIT
- Update `config.example.json` with new keys

**Tests**: `test_web_config.py`
- `test_padroes_promobit_teto_intervalo_max`: cfg sem arquivo → PROMOBIT.teto=4, intervalo=60, max=6
- `test_teto_invalido_vira_padrao_com_warn`: teto=0 / "x" → padrão + WARN
- `test_pausa_bloqueio_invalida_vira_padrao`: pausa_bloqueio_horas=-1 → 12 + WARN
- `test_sem_teto_no_pelando_e_pechinchou`: sites sem teto definido → teto=None
- `test_config_example_sem_warn_e_sem_segredo` já existente; passa se example incluir novas chaves

**Gate**: quick (só test_web_config.py)

---

### T2 — Estado: ler_pausas / gravar_pausas [x]

**Files**: `estado.py`, `test_web_rodada.py` (helper web_falso.py se necessário)

**Approach**:
- `ler_pausas(caminho, agora) → dict[str, datetime]`: lê JSON `{SITE: ISO_UTC}`, filtra expiradas, retorna só vigentes; ausente → {}; ilegível → {} + WARN
- `gravar_pausas(caminho, pausas)`: atomic write como `gravar_vistas`; pausas={} → apaga o arquivo (ou escreve {} — gravar {} mantém a semântica)

**Tests**: `test_web_rodada.py`
- `test_ler_pausas_ausente`: ausente → {}
- `test_ler_pausas_ilegivel`: ilegível → {} + WARN
- `test_ler_pausas_expirada_sai`: pausa vencida → {}
- `test_ler_pausas_vigente`: pausa futura → {SITE: datetime}
- `test_gravar_pausas_atomico`: grava e relê

**Gate**: quick

---

### T3 — Rodada: teto do site, pausa, redirect intervalo/max/log [x]

**Files**: `rodada.py`

**Approach**:
- `_Site`: add `gravadas: int = 0`, `teto: int | None = None`
- `Rodada.__init__`: add `pausas: dict` param, `_redirect_count: int = 0`, `_ultimo_redirect_inicio: datetime | None = None`; preenche `teto` de cada `_Site` a partir do config
- `_turno`: antes de processar, se site tem pausa vigente → log pause line + return False
- `_turno`: depois de gravar (return True), `site.gravadas += 1`; se `site.teto is not None and site.gravadas >= site.teto`: `site.parado = True`
- `_avaliar` (bloco PROMOBIT, antes do redirect): sleep intervalo se necessário; incrementa `_redirect_count`; loga `[promobit] redirect <id> (n/max)`; se `_redirect_count > redirect_max`: antes de incrementar → verificar; na verdade: se já atingiu `redirect_max` antes desta chamada → parar site antes de chamar; se após chamar o count atingiu max → parar depois
- On `Bloqueado` em `_turno`: armazena em `self._bloquear_pausas` para a CLI gravar; NÃO gravar aqui (Rodada não sabe o caminho)
- Formato hora Brasília: `utc + timedelta(hours=-3)`, `DD/MM HH:MM`

Mais precisamente para redirect_max e site teto:
- `redirect_max`: antes de cada chamada ao redirect, se `_redirect_count >= redirect_max`: mark site parado, registrar nao_avaliadas, return 'nao_avaliado_max' (ou algum motivo)
- Após chamada (qualquer resultado): `_redirect_count += 1`; logar

Espera — precisa refinar: o spec diz "Atingido o máximo, o Promobit sai do rodízio; as ofertas lidas e não avaliadas entram em `nao_avaliadas`". E "contando as que terminam em descarte". Então: incrementar DEPOIS de cada chamada. Se antes de chamar `_redirect_count >= redirect_max`: sair do rodízio (site.parado = True, nao_avaliadas).

**Tests**: `test_web_rodada.py`
- `test_teto_site_promobit_4`: 12 candidatas, teto=4 → 4 gravadas, outros sites seguem, Promobit sem req depois da 4ª
- `test_sem_teto_comportamento_atual`: sem teto → mesmo resultado que antes (fixture existente adaptada)
- `test_intervalo_redirect_dorme_diferenca`: 20s elapsed → dormir(40); 70s elapsed → sem dormir
- `test_redirect_max_conta_descartes`: 6 chamadas (incluindo descarte) → 6 não 7, nao_avaliadas no resumo
- `test_log_redirect_linha_inteira`: log `[promobit] redirect 300 (1/6)`
- `test_pausa_pula_site_sem_req`: pausa vigente → zero req ao site, linha de pausa no log
- `test_pausa_vencida_site_volta`: pausa vencida → processa normalmente
- `test_bloqueo_registra_pausa`: 429 → resultado.pausas_novas = {PROMOBIT: datetime} 
- `test_simular_pausa_site_pulado_arquivo_intacto`: --simular + pausa → pula, sem escrita
- `test_simular_bloqueo_sem_pausa_nova`: --simular + 429 → site para, sem nova pausa

**Gate**: quick

---

### T4 — CLI: integrar pausas.json [x]

**Files**: `cli.py`

**Approach**:
- Importar `ler_pausas`, `gravar_pausas`
- Em `_rodar`: ler `estado/pausas.json` antes de criar Rodada; passar `pausas` para Rodada
- Após rodada: se não simular e `resultado.pausas_novas`: merge em pausas e gravar; se pausa vencida (das lidas), remover antes de gravar
- Redução: a `Rodada` retorna pausas_novas em `Resultado`; a CLI faz merge e grava

**Tests**: `test_web_rodada.py`
- `test_cli_grava_pausas_apos_bloqueio`: CLI, 429 → pausas.json criado
- `test_cli_simular_nao_grava_pausas`: --simular + 429 → pausas.json intacto
- `test_cli_pausa_vencida_sai_do_arquivo`: rodada depois da pausa → entrada removida

**Gate**: full

---

### T5 — README [x]

**Files**: `README.md`

**Approach**: Documentar limite por IP no redirect do Promobit (30/11), como ler `[promobit] redirect`, o que fazer com a pausa, como reativar antes da hora, aviso de não rodar `--simular` e rodada real em sequência.

**Tests**: nenhum (doc only)

**Gate**: full (lint + todos os testes)
