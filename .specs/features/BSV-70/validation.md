# BSV-70 — Validation Report

**Verdict: PASS**

Verifier: independent subagent (author ≠ verifier)
Date: 2026-11-30
Diff range: commits 135e44c..current (includes corrections 1 and 2 from architect review)

---

## Spec-Anchored Outcome Check

| AC | Description | Test | File:line | Match |
|----|-------------|------|-----------|-------|
| AC-1 | teto=4 → 4 gravadas, outros seguem, nenhuma req depois da 4ª | `test_teto_site_promobit_4_gravadas_outros_seguem` | test_web_rodada.py:442 | ✓ |
| AC-2 | teto=None → sem cap, comportamento atual | `test_sem_teto_promobit_sem_cap` | test_web_rodada.py:466 | ✓ |
| AC-3 | 20 s elapsed → dormir(40); 70 s → sem dormir | `test_intervalo_redirect_dorme_diferenca` | test_web_rodada.py:481 | ✓ |
| AC-4 | redirect_max=6 com descartes → 6 chamadas, nao_avaliadas fecha conta | `test_redirect_max_6_conta_descartes` | test_web_rodada.py:522 | ✓ |
| AC-5 | Linha `[promobit] redirect <id> (n/6)` inteira | `test_log_redirect_linha_inteira` | test_web_rodada.py:550 | ✓ |
| AC-6 | 429 → pausas_novas com até = agora + 12 h | `test_bloqueio_429_registra_pausa_nova` | test_web_rodada.py:564 | ✓ |
| AC-7 | Pausa vigente → zero req, linha de pausa inteira no log, exatamente 1 vez | `test_pausa_vigente_pula_site_sem_req` + `test_pausa_linha_completa_no_log` + `test_pausa_linha_aparece_exatamente_uma_vez` | test_web_rodada.py:576, 600, 589 | ✓ |
| AC-8 | Rodada depois da pausa → site volta; entrada some do arquivo | `test_pausa_vencida_site_volta` + `test_cli_pausa_vencida_sai_do_arquivo` | test_web_rodada.py:601, 693 | ✓ |
| AC-9 | Arquivo ilegível → {} + WARN | `test_ler_pausas_ilegivel` | test_web_rodada.py:348 | ✓ |
| AC-10 | --simular com pausa vigente → site pulado, arquivo intacto; + 429 → sem pausa_nova | `test_simular_com_pausa_pula_sem_gravar` + `test_simular_bloqueio_sem_pausa_nova` + `test_cli_simular_nao_grava_pausas` | test_web_rodada.py:613, 623, 684 | ✓ |
| AC-11 | Pelando e Pechinchou sem teto do Promobit nem intervalo/max | `test_pelando_pechinchou_sem_teto_promobit` + `test_intervalo_e_max_so_afetam_promobit` | test_web_rodada.py:632, test_web_config.py:206 | ✓ |

Additional coverage:
- R10 (ausente → sem pausa): `test_ler_pausas_ausente` — test_web_rodada.py:344
- R14 (inválido → padrão + WARN): `test_campo_promobit_invalido_vira_padrao_com_warn` + `test_pausa_bloqueio_horas_invalida_vira_padrao_com_warn` — test_web_config.py:180, 199
- CLI gravar pausas após bloqueio: `test_cli_grava_pausas_apos_bloqueio` — test_web_rodada.py:671
- R8 "uma linha" (correção 1): `test_pausa_linha_aparece_exatamente_uma_vez` — test_web_rodada.py:589

---

## Discrimination Sensor

All 9 mutants killed. Baseline: 81 passed, 0 failed.

| ID | Description | File:line mutated | Killed by |
|----|-------------|-------------------|-----------|
| M1 | Remove `_redirect_max_atingido(site)` call in `_turno` | rodada.py:182 | `test_redirect_max_6_conta_descartes` |
| M2 | Remove teto check (`if site.teto is not None …`) after `site.gravadas += 1` | rodada.py:188 | `test_teto_site_promobit_4_gravadas_outros_seguem` |
| M3 | Remove pausa check (`pausa_ate > self.agora()`) in `_turno` (replace with `if False`) | rodada.py:166 | `test_pausa_vigente_pula_site_sem_req` |
| M4 | Remove `self.r.pausas_novas[site.chave] = …` on Bloqueado | rodada.py:199-201 | `test_bloqueio_429_registra_pausa_nova` |
| M5 | Change `if not self.simular:` to `if True:` for pausas_novas write | rodada.py:199 | `test_simular_bloqueio_sem_pausa_nova` |
| M6 | Remove interval sleep block (`self.http.dormir(falta)`) | rodada.py:264-268 | `test_intervalo_redirect_dorme_diferenca` |
| M7 | Remove `self._redirect_count += 1` | rodada.py:270 | `test_redirect_max_6_conta_descartes` |
| M8 | Remove expiry filter `dt > agora` in `ler_pausas` | estado.py:65 | `test_ler_pausas_expirada_sai` |
| M9 | Remove `site.parado = True` from pause check block (correction 1) | rodada.py:169 | `test_pausa_linha_aparece_exatamente_uma_vez` |

---

## Gaps / Notes

None. All ACs covered by tests with spec-precise assertions. All 9 mutants killed.

No surviving mutants, no fix tasks required.
