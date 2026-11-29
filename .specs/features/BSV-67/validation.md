# BSV-67 — Validation

**Verdict**: PASS
**Result**: PASS (ciclo 8)

- **Verificou:** Verifier sub-agente independente (autor ≠ verificador). Não alterou código nem testes.
- **Ciclo 8** (29/11/2026): delta `75edf97..437af49` (T15). Só testes e `tasks.md`: a opção `codigo_sob_modal` na
  `TelaFalsa` e o teste `test_modal_depois_de_um_codigo_lido_nao_manda_o_codigo`
  (`tools/tests/test_pareamento.py:427-432`). Fecha a L1 do ciclo 7 (M68b). Nenhum código de produção mudou.
- **Histórico:** ciclo 7 reprovado (M68b); ciclo 6 aprovado; ciclo 5 reprovado (D1); ciclo 4 aprovado; ciclo 3
  reprovado (M45); ciclo 2 aprovado; ciclo 1 reprovado (M19).

## Ciclo 8 — evidência

| critério | evidência | confere? |
|---|---|---|
| Modal conferido **depois** de um pedido que devolveu código (Saída 3, BLQ-01) | `test_pareamento.py:427-432`: ações `["abrir_numero","informar_numero","avancar","ler_codigo","ok"]`, `enviados == [MSG_BLOQUEIO_1300, "WhatsApp: vinculado de novo; captura retomada."]` (a mensagem de bloqueio inteira está em `:346-347`), nenhum código, teto vazio. Código `wa/pareamento.py:343` | sim |

## Ciclo 8 — gates

| gate | onde | resultado |
|---|---|---|
| `python -m pytest -q -p no:cacheprovider` (de `tools/`) | Windows | **952 passed, 48 skipped**, 257 s (+1 = o teste novo) |
| `pytest tests/test_pareamento.py` | Windows | 41 passed |
| `pytest -rs tests/test_pareamento.py` (`--basetemp=/tmp/bsv67-ver8`) | WSL | 41 passed |
| `python -m ruff check vps/ tests/` | Windows | All checks passed |

## Ciclo 8 — sensor de discriminação

Worktree descartável do `437af49` (removido ao fim); `tests/test_pareamento.py` inteiro por mutante, com teto de
300 s por execução.

| # | mutante | resultado | teste que matou |
|---|---|---|---|
| M68b | sem checar o modal depois de um pedido que devolveu código | **morto** | `test_modal_depois_de_um_codigo_lido_nao_manda_o_codigo` |
| M59 | não clicar OK | morto | `test_modal_depois_do_pedido_clica_ok_e_para_de_pedir_por_60_min` |
| M66 | teto conta o pedido com modal/timeout | morto | `test_pedido_com_modal_nao_conta_no_teto` |
| M68a | sem checar o modal no erro do pedido | morto | `test_modal_depois_do_pedido_clica_ok_e_para_de_pedir_por_60_min` |

**Ciclo 8: 4 injetados, 4 mortos, 0 sobreviventes.** O M69 do ciclo 7 continua aceito (fora do comportamento
exigido). Árvore real: só este `validation.md` alterado, antes e depois.

## Lacunas restantes (nenhuma bloqueia)

1. Risco do ciclo 7: `fechar_bloqueio` clica no primeiro `OK` da página inteira; o DOM do modal está a confirmar
   e não há texto en. Conferir no passo 3 real e, se houver `role="dialog"`, restringir a busca ao diálogo.
2. L2 (`TimeoutStartSec=300`) e L5 seguem como antes.
3. **Bloqueia o merge (dono, inst1, branch da PR):** o passo 3 real refeito com esta versão.

---

# Histórico — ciclo 7 (`7b0c13c..75edf97`, veredito do ciclo: reprovado)

## Ciclo 7 — evidência por critério (lista nova da spec do dono)

Mensagens comparadas inteiras (lição 14) salvo onde indicado.

| critério | evidência (teste → asserção) | confere? |
|---|---|---|
| Modal → clica `OK`, nenhum pedido por 60 min (relógio simulado), mensagem inteira uma vez; 61 min → pede | `tools/tests/test_pareamento.py:349-360`: `enviados[0] == "WhatsApp bloqueou novos codigos (muitas tentativas incorretas); proximo pedido as 13:00 (Brasilia). Para voltar ja: ler o QR pela tela VNC :2."`, `count == 1`, ações `[…, "ler_codigo", "ok"]`, único pedido às 13:00, batidas a cada volta, sem `TimeoutError` no log. Código `wa/pareamento.py:307-321,325,338` | sim. O pedido sai em exatamente 60 min (`agora < bloqueado_ate`), o que cumpre "nenhum por 60 min; 61 → pede" |
| Modal já na tela antes do pedido | `test_pareamento.py:363-368` (ações `["ok"]`, nada no teto) | sim |
| Modal **depois** de um pedido que devolveu código | código `pareamento.py:343`; **sem teste** (M68b sobrevive) | **não (L1)** |
| `bloqueio_min` do config; novo bloqueio avisa de novo | `test_pareamento.py:371-384`, `:294` (`bloqueio_min` 30; 0 → 60) | sim |
| QR durante o bloqueio → `[sessao] vinculado` | `test_pareamento.py:386-391`; `:413-423` parametrizado `[sem número, com bloqueio]`: última linha do log `[sessao] vinculado`, última mensagem `WhatsApp: vinculado de novo; captura retomada.`, uma vez, sem pedido | sim |
| Mensagem do código com "vale ate" e "use so este", inteira | `test_pareamento.py:125-138` (`…digite TEST-E123 (pedido as 12:00, Brasilia; vale ate 12:10; use so este, os anteriores nao valem mais).`); com Chromium `tools/tests/test_pareamento_pagina.py:110-124` | sim (`pareamento.py:76-81`) |
| Vínculo pelo QR → mensagem neutra | `test_pareamento.py:280-286` (VNC sem número) e `:413-423` | sim |
| Pedido que falha (timeout, modal) não conta no teto | `test_pareamento.py:398-411`: teto gravado só com o pedido que mostrou código; 4 timeouts, 4 × "tento de novo em 60 s" | sim. "Código fora do formato conta" (`pareamento.py:345-347`) é decisão do autor; a spec não lista esse caso entre as falhas, e a premissa do spec.md desde o ciclo 1 diz que conta. Aceito |
| Modal com o Chromium (fixture reconstruída do print) | `test_pareamento_pagina.py:147-176`: título detectado, OK clicado (`__oks == 1`), 1 avanço só, mensagens inteiras | sim. DOM a confirmar (fixture marcada) |
| Rodízio: 1º grupo abre, no 2º a página vira a tela do QR → fluxo de sessão sem esperar o batimento | `tools/tests/test_relogin_rodizio.py:117-127`: `["abrir:g1@p1","abrir:g2@p1","reentrar@p1"]`, rodízio segue na página nova, `cfg` repassado, fase `pareamento` e depois `resgate`, log `[sessao] tela de login durante o rodizio`. Código `wa/monitor.py:1030-1038,1345-1362` | sim |
| Timeout de `#side` sem tela de login → próximo grupo | `test_relogin_rodizio.py:130-135` | sim |
| Mesmos seletores da Saída 1 no rodízio | `test_pareamento_pagina.py:179-184` (`tela_de_login` falso na página logada, verdadeiro na tela do QR real) | sim |
| `estado.salvar` com `pareamento` gravado por fora depois do `carregar` → sobrevive; `grupos`/`controle` da memória | `tools/tests/test_estado_config.py:35-54`. Código `wa/estado.py:81-111` | sim |
| Disco ilegível → grava como hoje e loga (Saída 10) | `test_estado_config.py:57-64`: log inteiro `[estado] config.json ilegivel no disco (JSONDecodeError); gravo o estado em memoria.` | sim |
| Gravação atômica, mantendo modo e dono | `test_estado_config.py:67-87` (um `replace`, sem sobra, falha não estraga); `:90-96` modo 600 e uid, só Linux (rodou no WSL) | sim |
| README e `config.example.json` com `bloqueio_min`; editar com o robô parado | `capture-chat-groups/README.md:22-23,35,47,59`; `conf/config.example.json:34-35` | sim |
| Mutantes da spec (8) | abaixo | mortos |

## Ciclo 7 — gates

| gate | onde | resultado |
|---|---|---|
| `python -m pytest -q -p no:cacheprovider` (de `tools/`) | Windows | **951 passed, 48 skipped**, 265 s |
| `python -m ruff check vps/ tests/` | Windows | All checks passed |
| `shellcheck vps/*.sh` | Windows | rc 0 |
| `python -m unittest discover -s tests` (de `tools/capture-chat-groups`) | Windows | OK |
| `pytest tests/test_pareamento_pagina.py`, Playwright 1.61.0 + Chromium real | Windows (venv de teste) | **14 passed** |
| `pytest -rs` vigia, vigia_robos, reinício, sessão, pareamento, relogin, estado (`--basetemp=/tmp/bsv67-ver7`) | WSL | **152 passed, 0 skipped** |

## Ciclo 7 — sensor de discriminação

Worktree descartável do `75edf97` (removido ao fim). Cada execução de pytest com teto de 300 s (`subprocess`,
`timeout`) e o lote inteiro sob `timeout`. O mutante de permissão rodou no WSL com `--basetemp` em `/tmp`
(lição 32). Nenhum mutante travou: a trava de 30 chamadas do teste do rodízio fez o M62 falhar em 0,4 s.

| # | mutante | resultado | teste que matou |
|---|---|---|---|
| M01 | **tirar o teto de códigos** | morto | `test_quarto_pedido_na_mesma_hora_nao_sai_e_virou_a_hora_sai` |
| M04 | **`>` → `>=` no RSS** | morto | `test_rss_no_limite_ou_abaixo_nao_dispara[2500]` |
| M05 | **copiar sem `Grupo aberto`** | morto | `test_sem_grupo_aberto_na_partida_parada_nao_copia` |
| M59 | **não clicar OK** | morto | `test_modal_depois_do_pedido_clica_ok_e_para_de_pedir_por_60_min` |
| M60 | **bloqueio de 0 min** | morto | idem |
| M61 | **mensagem antiga do código** | morto | `test_codigo_da_fixture_vai_ao_telegram_com_a_mensagem_inteira` |
| M62 | **não checar login no timeout de `#side`** | morto | `test_tela_do_qr_no_meio_do_rodizio_entra_no_fluxo_na_hora` |
| M63 | **`salvar` sem reler o disco** | morto (Windows e WSL) | `test_chave_escrita_por_fora_sobrevive_ao_salvar` |
| M64 | aviso de bloqueio repetido a cada volta | morto | `test_modal_depois_do_pedido_clica_ok_e_para_de_pedir_por_60_min` |
| M65 | vínculo pelo QR sem mensagem | morto | `test_campo_com_ddi_duplicado_nao_avanca_e_manda_o_vnc` |
| M66 | teto conta o pedido com modal/timeout | morto | `test_pedido_com_modal_nao_conta_no_teto` |
| M67 | sem `chmod` no temporário | morto (WSL) | `test_permissao_do_config_e_mantida` |
| M68a | sem checar o modal no erro do pedido (espera pelo código estoura) | morto | `test_modal_depois_do_pedido_clica_ok_e_para_de_pedir_por_60_min` |
| M68b | **sem checar o modal depois de um pedido que devolveu código** (`pareamento.py:343`) | **SOBREVIVEU** (40 passed) | — |
| M68c | sem checar o modal antes do pedido | morto | `test_modal_ja_na_tela_antes_do_pedido_nao_pede` |
| M69 | consultar a tela de login em qualquer erro, não só no `#side` (anotado pelo autor) | sobreviveu: **aceito, fora do exigido** | — |
| M71 | segue o rodízio (g3) antes de reentrar | morto | `test_tela_do_qr_no_meio_do_rodizio_entra_no_fluxo_na_hora` |
| M72 | `grupos`/`controle` vêm do disco | morto | `test_chave_escrita_por_fora_sobrevive_ao_salvar` |
| M73 | sem resgate depois de reentrar | morto | `test_tela_do_qr_no_meio_do_rodizio_entra_no_fluxo_na_hora` |
| M74 | `bloqueio_min` do config ignorado | morto | `test_ler_config[cfg2-esperado2]` |
| M75 | não clicar OK, com o Chromium | morto | `test_vinculo_com_o_modal_na_pagina_nao_pede_de_novo` |
| M28 | aviso de teto a cada volta (regressão) | morto | `test_quarto_pedido_na_mesma_hora_nao_sai_e_virou_a_hora_sai` |

**Ciclo 7: 22 injetados, 20 mortos, 2 sobreviventes (M68b reprova; M69 aceito).** Árvore real: `git status
--porcelain` limpo antes e depois do sensor; só este `validation.md` muda ao fim.

- **M68b não é equivalente.** Se a página devolver o código com o modal por cima, o código atual fecha o modal,
  bloqueia e não manda código nem conta no teto. Com o mutante, o código vai ao Telegram, conta no teto, o
  `pedido_em` segura novos pedidos por `validade_min` e o bloqueio só é visto no pedido seguinte (10 min depois,
  com o aviso atrasado). No teste real de 29/11 o modal veio no lugar do código, o caminho do erro (M68a, morto).
  O cenário do M68b não foi observado, mas a spec manda conferir depois de cada pedido, e o código implementa a
  checagem sem teste.
- **M69 aceito.** A Saída 9 define o gatilho mínimo ("quando falha por timeout de `#side`, confere a tela de
  login; não é → segue como hoje"). Ela não proíbe conferir em outros erros. Com o mutante, um erro de outro tipo
  com a tela de login à vista também leva ao fluxo de sessão, o que é o resultado desejado. Sem a tela de login,
  segue igual. O custo é contar 4 seletores numa página já com erro, protegido por `try`. Não vejo efeito que a
  spec vete. Registro como sobrevivente fora do comportamento exigido, não como lacuna.

## Ciclo 7 — lacunas

1. **L1 (motivo do FAIL):** `tools/tests/test_pareamento.py`: falta um caso em que o `Avançar` abre o modal **e**
   `ler_codigo` devolve um código (modal por cima da tela do código). Esperado: ações com `"ok"`, só a mensagem de
   bloqueio (inteira), nenhuma mensagem de código, teto vazio. Mata o M68b. No `TelaFalsa`, por exemplo, uma
   opção que deixa `ler_codigo` devolver o código mesmo com `modal=True`.
2. **Risco (não bloqueia):** `fechar_bloqueio` procura `OK` na página inteira (`get_by_text("OK", exact=True)`,
   o primeiro). No DOM real outro `OK` pode vir antes do botão do modal. A fixture é reconstruída do print (DOM a
   confirmar) e o texto en não existe: modal em inglês não é detectado (a spec aceita "a confirmar"). Conferir no
   passo 3 real e, se o DOM tiver `role="dialog"`, restringir a busca ao diálogo.
3. L2 (`TimeoutStartSec=300`) e L5 seguem como no ciclo 6.
4. **Bloqueia o merge (dono, inst1, branch da PR):** o passo 3 real refeito com esta versão (logout no rodízio
   detectado em até 1 volta; modal, se aparecer, vale como prova da Saída 3).

## Lições propostas (ciclo 7)

- Checagem em vários pontos ("antes e depois") precisa de um teste por ponto; um simulador que só produz o
  caminho observado (modal no lugar do código) deixa os outros pontos sem prova.

---

# Histórico — ciclo 6 (`ce24c45..7b0c13c`, veredito do ciclo: aprovado)

## Ciclo 6 — prova com o `ps` real (WSL, sem Chromium; mesma extração da função do HEAD do ciclo 5)

```
gawk leitura 1: []
gawk leitura 2: []
gawk leitura 3: []
mawk leitura 1: []          <- mawk 1.3.4 20260129
mawk leitura 2: []
mawk leitura 3: []
mawk com isca 501: [501 renderer]     <- exec -a "chromium-falso <perfil> --type=renderer" sleep 30
gawk com isca 501: [501 renderer]
passo 2 sem chromium: maior_kb=0      <- antes contava o RSS do proprio awk
```

Sem Chromium a lista fica vazia nos dois `awk`; com o processo-isca, sai o pid dele e o tipo certo, igual em gawk
e mawk. O D1 está corrigido.

## Ciclo 6 — evidência por critério

| critério | evidência | confere? |
|---|---|---|
| Com o `ps` real e sem Chromium, a cópia acontece (o `awk` não conta a si mesmo) | `test_reinicio_whatsapp.py:409-419` (`test_ps_real_sem_chromium_copia`): sem "pulada", `copiada_em` existe, nenhum `sleep` | sim |
| Com o `ps` real e um processo com o perfil exato, pula com o pid dele | `test_reinicio_whatsapp.py:422-439`: processo `exec -a "chromium-falso <perfil>" sleep 60`, sem cópia, uma linha que termina com a mensagem inteira `copia da sessao: pulada (perfil ainda em uso apos 2 s: <pid> principal)` | sim |
| Critérios do ciclo 5 (espera, prazo, pid e tipo, só o perfil exato) | testes do ciclo 5 inalterados (`:327-395`), verdes | sim |

## Ciclo 6 — gates

| gate | onde | resultado |
|---|---|---|
| `python -m pytest -q -p no:cacheprovider` (de `tools/`) | Windows | **934 passed, 47 skipped**, 453 s (+2 skips = os dois testes só-Linux) |
| `pytest tests/test_reinicio_whatsapp.py` | Windows | 22 passed, 2 skipped (os de `ps` real) |
| `pytest -rs tests/test_reinicio_whatsapp.py` (`--basetemp=/tmp/bsv67-ver6`) | WSL | **24 passed, 0 skipped** |
| `python -m ruff check vps/ tests/` | Windows | All checks passed |
| `shellcheck vps/*.sh` | Windows | rc 0 |
| `processos_do_perfil` com `ps` real em gawk e mawk | WSL | vazia sem Chromium; pid e tipo com a isca |

## Ciclo 6 — sensor de discriminação

Worktree descartável do `7b0c13c` (removido ao fim). Mutantes rodados **no WSL**, para os testes de `ps` real
contarem (no Windows eles são pulados, lição 32). `tests/test_reinicio_whatsapp.py` inteiro por mutante.

| # | mutante | resultado | teste que matou |
|---|---|---|---|
| M56 | `-v p="$PERFIL"` de volta em `processos_do_perfil` (o defeito do ciclo 5) | morto | `test_ps_real_sem_chromium_copia` |
| M57 | perfil no ambiente mas lido errado (`ENVIRON["X"]`, p vazio) | morto | `test_outros_perfis_no_ps_nao_seguram_a_copia` |
| M48 | sem espera: pula na 1ª leitura | morto | `test_filho_que_termina_depois_do_stop_espera_e_copia` |
| M50 | tipo sempre `principal` | morto | `test_perfil_em_uso_ate_o_prazo_pula_a_copia_com_pid_e_tipo[…renderer]` |
| M53 | checagem por prefixo | morto | `test_outros_perfis_no_ps_nao_seguram_a_copia` |
| M58 | `-v p=` de volta só no `awk` do passo 2 (RSS) | sobreviveu: **fora do comportamento exigido** | — |

**Ciclo 6: 6 injetados, 5 mortos, 1 sobrevivente fora da spec (M58).** O passo 2 só escreve no log "RSS do maior
processo do perfil antes de parar". Com o mutante, sem Chromium, o número vira o RSS do próprio `awk` (alguns
MB, que dão 0–1 MB depois da divisão por 1024). Com Chromium rodando, o maior continua sendo o Chromium. Nenhuma
decisão do script nem do vigia lê esse valor, e a spec não pede nada além da linha de log. Por isso não reprova. Árvore real: só este `validation.md` alterado, antes e depois.

## Ciclo 6 — lacunas (nenhuma bloqueia)

1. M58: o `awk` do passo 2 não tem teste com `ps` real. Se quiserem travar a correção também ali, basta
   `test_ps_real_sem_chromium_copia` conferir `RSS do maior processo do perfil antes de parar: 0 MB`. Opcional.
2. L2: o `TimeoutStartSec=300` agora soma stop (≤45 s), espera do perfil (≤20 s), cópia, start e espera de até
   180 s. Cabe no caso normal; medir no passo 1 real.
3. L5 (espera desde o `start`, por construção) continua.
4. **Bloqueia o merge (dono, inst1, branch da PR):** os 5 passos reais, com o passo 1 refeito com este binário.

---

# Histórico — ciclo 5 (`10fe81c..ce24c45`, veredito do ciclo: reprovado)

## Ciclo 5 — D1: prova com o `ps` real (WSL, sem nenhum Chromium aberto)

A função foi extraída do script do HEAD (`sed` de `processos_do_perfil() {` até `}`) e rodou com o `ps` real,
`RAIZ=/tmp/bsv67-auto` (perfil inexistente):

```
leitura 1: [441 [^]
leitura 2: [444 [^]
leitura 3: [447 [^]
leitura 4: [450 [^]
leitura 5: [453 [^]
awk usado: /usr/bin/gawk
mawk: [481 [^]                       <- mesma função com mawk 1.3.4 20260129
contagem T7 sem chromium: 1          <- awk do ciclo 3/4 (o que rodou às 11:18 na inst1)
```

- O pid muda a cada leitura (é o `awk` daquela leitura); o tipo é `[^`. Nenhum Chromium existe.
- **O código do ciclo 3/4 tinha o mesmo defeito**: contava 1 processo sem Chromium nenhum. É uma explicação mais
  provável para o passo 1 de 28/11 11:18 ("cópia pulada sem órfão nenhum") do que o filho que saiu 1 s depois. Vale
  conferir no log: o T7 mostrava só "por 1 processo(s)", sem pid.
- Os testes não pegam porque o `ps` é simulado (arquivo fixo) e não lista o próprio `awk`.
- **mawk:** o programa roda igual no mawk 1.3.4 (`match`, `RSTART`, `RLENGTH`, `substr`, ternário, `printf`).
  Com `ps` simulado o mawk devolve `3282277 principal, 3282301 renderer`, idêntico ao gawk. O problema não é de
  dialeto do awk.
- Sugestão de correção (decisão do autor): tirar o perfil do argv do `awk`, por exemplo
  `P="$PERFIL" awk 'BEGIN { p = ENVIRON["P"] } …'`, ou descartar a linha do próprio pipeline. E um teste que
  rode `processos_do_perfil` com o `ps` **real** só em Linux (WSL e CI ubuntu; pulado no Windows, lição 32),
  esperando vazio sem Chromium e o pid de um processo-isca com `--user-data-dir=<tmp>/user_data` nos argumentos
  (ex.: `sleep` sob `exec -a`). O `awk` do passo 2 (RSS, `:58`) também casa a si mesmo, mas só soma alguns KB ao
  log.

## Ciclo 5 — evidência por critério (com `ps` simulado)

| critério | evidência | confere? |
|---|---|---|
| Filho que sai depois do stop: espera e copia quando a lista fica vazia (some na 3ª leitura) | `tools/tests/test_reinicio_whatsapp.py:327-341`: cópia feita, `ps.log` inteiro `["-eo rss=,args=", "-eo pid=,args=" ×3]`, `sleep.log == ["1","1"]`, sem aviso | sim |
| Nunca some → pula depois de `BESAVE_ESPERA_PERFIL` (20) com a linha inteira e o aviso inteiro | `test_reinicio_whatsapp.py:344-366`: 21 leituras (t = 0..20 s), 20 `sleep 1`, `re.fullmatch` da linha `copia da sessao: pulada (perfil ainda em uso apos 20 s: <pid tipo, …>)`, aviso inteiro, `start` depois; parametrizado com `principal` e `principal, renderer` (perfil no fim da linha e `--type=` antes do perfil) | sim |
| Prazo vem do ambiente | `test_reinicio_whatsapp.py:369-377` (3 → 3 sleeps e a linha com "apos 3 s") | sim |
| Só o perfil exato conta, sem espera à toa | `test_reinicio_whatsapp.py:380-395` (`user_data.copia` e outro perfil: copia, 1 leitura, `sleep.log` vazio) | sim |
| Funciona com o `ps` real | prova acima | **não (D1)** |

## Ciclo 5 — gates

| gate | onde | resultado |
|---|---|---|
| `python -m pytest -q -p no:cacheprovider` (de `tools/`) | Windows | **934 passed, 45 skipped**, 306 s (inclui os testes da BSV-68 que vieram no merge) |
| `pytest tests/test_reinicio_whatsapp.py` | Windows | 22 passed (dentro do pytest completo) |
| `pytest tests/test_reinicio_whatsapp.py` (`--basetemp=/tmp/bsv67-ver5`) | WSL | 22 passed |
| `python -m ruff check vps/ tests/` | Windows | All checks passed |
| `shellcheck vps/*.sh` | Windows | rc 0 |
| `processos_do_perfil` com `ps` real, gawk e mawk | WSL | **falha (D1)** |

## Ciclo 5 — sensor de discriminação

Worktree descartável do `ce24c45` (removido ao fim); `tests/test_reinicio_whatsapp.py` inteiro por mutante.

| # | mutante | resultado | teste que matou |
|---|---|---|---|
| M48 | sem espera: pula na 1ª leitura | morto | `test_filho_que_termina_depois_do_stop_espera_e_copia` |
| M49 | limite ignorado (espera até ficar livre) | morto | `test_perfil_em_uso_ate_o_prazo_pula_a_copia_com_pid_e_tipo[…principal]` |
| M50 | tipo sempre `principal` | morto | `…[…principal, 3282301 renderer]` |
| M51 | separador `; ` na lista | morto | idem |
| M52 | `-ge` → `-gt` no prazo | morto | `…[…principal]` |
| M53 | checagem por prefixo `index($0, p)` | morto | `test_outros_perfis_no_ps_nao_seguram_a_copia` |
| M54 | prazo fixo 20 (ignora `BESAVE_ESPERA_PERFIL`) | morto | `test_prazo_do_perfil_vem_do_ambiente` |
| M55 | lista sem o pid | morto | `test_perfil_em_uso_ate_o_prazo_pula_a_copia_com_pid_e_tipo[…principal]` |

**Ciclo 5: 8 injetados, 8 mortos, 0 sobreviventes.** Árvore real: só este `validation.md` alterado, antes e depois. O sensor só mede o que o `ps` simulado mostra. O D1 é um defeito que nenhum mutante revela: o
simulador não contém a linha do próprio `awk`.

## Ciclo 5 — lacunas

1. **D1 (bloqueia):** `tools/vps/reiniciar_whatsapp.sh:82-90`: o `awk` de `processos_do_perfil` se conta; em
   produção a cópia nunca acontece. Falta também, em `tools/tests/test_reinicio_whatsapp.py`, um teste com o `ps`
   real só em Linux (acima).
2. **L2 (piora):** a espera do perfil soma até 20 s à unidade oneshot (`TimeoutStartSec=300`): stop até 45 s, mais
   perfil até 20 s, mais cópia, mais start, mais espera de até 180 s. No caso normal ainda cabe, mas a folga
   diminuiu; medir no teste real.
3. L5 e a observação do RSS do passo 2 continuam (não bloqueiam).
4. **Bloqueia o merge (dono, inst1, branch da PR):** os 5 passos reais. O passo 1 deve ser refeito depois da
   correção do D1.

## Lições propostas (ciclo 5)

- Filtro de `ps` com `awk`/`grep` que recebe o padrão por argumento casa a si mesmo. Teste de detecção de
  processo precisa de uma execução com o `ps` real (Linux), não só com `ps` simulado.
- Antes de atribuir uma falha real a uma corrida ("o filho saiu 1 s depois"), reproduzir a detecção sem o alvo
  e conferir que ela dá vazio.

---

# Histórico — ciclo 4 (`67ad979..400940e`, veredito do ciclo: aprovado)

## Ciclo 4 — gates

| gate | onde | resultado |
|---|---|---|
| `python -m pytest -q -p no:cacheprovider` (de `tools/`) | Windows | **922 passed, 45 skipped**, 281 s (+1 = a variante "fim de linha") |
| `pytest tests/test_reinicio_whatsapp.py` | Windows | 20 passed |
| `pytest tests/test_reinicio_whatsapp.py` (`--basetemp=/tmp/bsv67-ver4`) | WSL | 20 passed |
| `python -m ruff check vps/ tests/` | Windows | All checks passed |
| `shellcheck vps/*.sh` | Windows | rc 0 |

## Ciclo 4 — sensor de discriminação

Worktree descartável do `400940e` (removido ao fim); `tests/test_reinicio_whatsapp.py` inteiro por mutante.

| # | mutante | resultado | teste que matou |
|---|---|---|---|
| M45 | sem o caso "fim de linha" (só `index($0, p " ")`) | **morto** | `test_perfil_ainda_em_uso_pula_a_copia_e_avisa[]` |
| M41 | sem a checagem de perfil em uso | morto | `test_perfil_ainda_em_uso_pula_a_copia_e_avisa[ --no-first-run]` |
| M42 | casa por prefixo `index($0, p)` (pegaria `user_data.copia`) | morto | `test_outros_perfis_no_ps_nao_seguram_a_copia` |
| M44 | `-gt 0` → `-gt 1` | morto | `test_perfil_ainda_em_uso_pula_a_copia_e_avisa[ --no-first-run]` |

**Ciclo 4: 4 injetados, 4 mortos, 0 sobreviventes.** Árvore real: só este `validation.md` alterado, antes e
depois do sensor.

## Lacunas restantes (nenhuma bloqueia)

1. L2: `TimeoutStartSec=300` só aperta no pior caso; medir o tempo total no passo 1 do teste real.
2. L5: a espera por `Grupo aberto` conta a partir do `start` por construção; não tem teste próprio.
3. Fora do delta: o `awk` do RSS do passo 2 (`reiniciar_whatsapp.sh:56`) casa por prefixo; afeta só o número no log.
4. **Bloqueia o merge (dono, inst1, branch da PR):** os 5 passos reais da spec.

---

# Histórico — ciclo 3 (`be75a8b..67ad979`, veredito do ciclo: reprovado)

## Ciclo 3 — evidência por critério

| critério (spec.md revisado) | evidência | confere? |
|---|---|---|
| COP-03: processo ainda com o perfil nos argumentos → pula a cópia, avisa, parte mesmo assim | código `tools/vps/reiniciar_whatsapp.sh:86-94`; teste `tools/tests/test_reinicio_whatsapp.py:315-329`: sem `user_data.copia`, `ps` chamado 2 vezes com o comando inteiro `-eo rss=,args=` (passo 2 e antes da cópia), linha de log inteira por regex ancorada `copia da sessao: pulada (perfil ainda em uso por 1 processo(s))`, aviso inteiro `Reinicio diario do robo do WhatsApp: a copia da sessao falhou (perfil ainda em uso por 1 processo(s); a anterior continua valendo); a captura parte mesmo assim.`, `start` depois | sim |
| COP-02: só o perfil exato conta (`user_data.copia` e outros perfis não seguram a cópia) | `test_reinicio_whatsapp.py:332-346`: `ps` com `…/user_data.copia` e `--user-data-dir=/outro/perfil` → cópia feita, sem aviso | sim |
| Perfil exato no **fim** da linha também conta | `reiniciar_whatsapp.sh:89` (`substr(...) == p`) | **sem teste** (M45 sobrevive, L7) |
| PAR-02: número recusado → `WhatsApp desconectado: o campo nao aceitou o numero do config (***1234); ler o QR pela tela VNC :2.` | código `tools/capture-chat-groups/wa/pareamento.py:76-78,279`; testes `tools/tests/test_pareamento.py:142-151` (lista inteira com `***0000`, sem número no log, não avança, não conta no teto) e `tools/tests/test_pareamento_pagina.py:134-136` (Chromium, `__avancos == 0`) | sim |
| DOC | `tools/capture-chat-groups/README.md` (linha nova da mensagem; a do VNC deixou de citar a máscara) e `tools/vps/README.md` (checagem do perfil em uso) | sim |

## Ciclo 3 — gates

| gate | onde | resultado |
|---|---|---|
| `python -m pytest -q -p no:cacheprovider` (de `tools/`) | Windows | **921 passed, 45 skipped**, 281 s (+2 = os dois testes novos do perfil) |
| `python -m ruff check vps/ tests/` | Windows | All checks passed |
| `shellcheck vps/*.sh` | Windows | rc 0 |
| `python -m unittest discover -s tests` (de `tools/capture-chat-groups`) | Windows | OK |
| `pytest tests/test_pareamento_pagina.py`, Playwright 1.61.0 + Chromium real | Windows (venv de teste) | **11 passed** |
| `pytest test_vigia_pareamento test_vigia_robos test_reinicio_whatsapp test_sessao_whatsapp test_pareamento` (`--basetemp=/tmp/bsv67-ver3`) | WSL | **129 passed, 0 skipped** |

## Ciclo 3 — sensor de discriminação

Worktree descartável do `67ad979` (removido ao fim); arquivo de teste inteiro por mutante; mutantes de bash no Git
Bash pelo próprio teste.

| # | mutante | resultado | teste que matou |
|---|---|---|---|
| M41 | sem a checagem de perfil em uso (`if false`) | morto | `test_perfil_ainda_em_uso_pula_a_copia_e_avisa` |
| M42 | casa por prefixo `index($0, p)` (pegaria `user_data.copia`) | morto | `test_outros_perfis_no_ps_nao_seguram_a_copia` |
| M43 | número recusado volta à mensagem do VNC | morto | `test_campo_com_ddi_duplicado_nao_avanca_e_manda_o_vnc` |
| M43b | mensagem do número recusado sem a máscara (número inteiro) | morto | idem |
| M44 | `-gt 0` → `-gt 1` | morto | `test_perfil_ainda_em_uso_pula_a_copia_e_avisa` |
| M45 | **sem o caso "fim de linha"** (só `index($0, p " ")`) | **SOBREVIVEU** (19 passed) | — |
| M46 | perfil em uso pula sem avisar | morto | `test_perfil_ainda_em_uso_pula_a_copia_e_avisa` |
| M47 | perfil em uso avisa mas copia mesmo assim (sem `return 1`) | morto | idem |

**Ciclo 3: 8 injetados, 7 mortos, 1 sobrevivente (M45).** Não é equivalente: um processo cujo último argumento é
`--user-data-dir=<raiz>/user_data` deixa de ser contado e a cópia lê um perfil em uso (regra 2 da spec do dono:
"a cópia nunca é lida enquanto o Chromium usa o perfil"). O risco real é baixo, porque o Chromium do Playwright
costuma ter argumentos depois do perfil. Mesmo assim, o código implementa esse caso e o arquiteto o pediu ("espaço
ou fim de linha"), e nenhum teste o prova. Árvore real: `git status --porcelain` vazio antes e depois.

## Ciclo 3 — lacunas

1. **L7 (motivo do FAIL)**: `tools/tests/test_reinicio_whatsapp.py`: falta um caso com o perfil exato no fim da
   linha do `ps`. Por exemplo, parametrizar `test_perfil_ainda_em_uso_pula_a_copia_e_avisa` com
   `f"3400000 /usr/lib/chromium/chromium --type=browser {perfil}"` (sem argumento depois). Mata o M45.
2. L2 e L5 dos ciclos anteriores continuam abertas e não bloqueiam (ver ciclo 2).
3. Observação, fora do delta: o `awk` do passo 2 (RSS, `reiniciar_whatsapp.sh:56`) continua casando por prefixo
   (`index($0, p)`). Ali só soma memória para o log, então um `user_data.copia` aberto à mão inflaria o número sem
   efeito no comportamento. Não bloqueia.
4. **Bloqueia o merge (dono, inst1, branch da PR):** os 5 passos reais da spec.

---

# Histórico — ciclo 2 (`b39d155..be75a8b`, veredito do ciclo: aprovado)

## Ciclo 2 — gates

| gate | onde | resultado |
|---|---|---|
| `python -m pytest -q -p no:cacheprovider` (de `tools/`) | Windows | **919 passed, 45 skipped**, 282 s (+2 = teste novo do teto diário e a variante `numero`) |
| `python -m ruff check vps/ tests/` | Windows | All checks passed |
| `shellcheck vps/*.sh` | Windows | rc 0 |
| `python -m unittest discover -s tests` (de `tools/capture-chat-groups`) | Windows | 15 tests OK |
| `pytest tests/test_pareamento_pagina.py`, Playwright 1.61.0 + Chromium real | Windows (venv de teste) | **11 passed** |
| `pytest test_vigia_pareamento test_vigia_robos test_reinicio_whatsapp test_sessao_whatsapp test_pareamento` (`--basetemp=/tmp/bsv67-ver2`) | WSL | **127 passed, 0 skipped** |

## Ciclo 2 — lacunas do ciclo 1

| lacuna | estado | evidência |
|---|---|---|
| L1 (M19): voltou ao campo do número antes da validade → pede outro | **fechada** | `tools/tests/test_pareamento.py:188-201`, parametrizado `[qr, numero]`, pedidos às 12:00 e 12:02 |
| L3: 13º pedido no dia pelo `Vinculo`, mensagem inteira | **fechada** | `test_pareamento.py:234-244`: 1ª mensagem `WhatsApp desconectado: limite de codigos atingido; proximo pedido as 00:00 (Brasilia).`, um pedido só às 00:00, lista inteira `[teto, codigo, vinculado]` |
| L4: avisos de cópia falha e de stop falho comparados inteiros | **fechada** | `tools/tests/test_reinicio_whatsapp.py:291-292` e `:304-305` (`amb.avisos == [...]` com o texto inteiro) |
| L5: espera contada a partir do `start` | aberta (aceita) | por construção (`reiniciar_whatsapp.sh:137`, depois do `start` em `:116`); sem teste dedicado |
| L6: continuação de linha | **fechada** | `vigia_robos.py:574-575` |
| L2: `TimeoutStartSec=300` | aberta, **não bloqueia** | ver abaixo |

**L2 (o coordenador pediu uma opinião).** O comentário foi corrigido. Conta no pior caso: `stop` até 45 s
(`TimeoutStopSec=45` em `besave-captura-whatsapp.service:32`), mais a cópia (segundos para ~260 MB), mais o `start`
(o `ExecStartPre` só espera o X2 se ele não existir, até 60 s), mais até 180 s de espera e um intervalo de 5 s.
No caso normal dá ~190–235 s e cabe em 300 s. Só estoura se tudo for lento ao mesmo tempo (stop de 45 s + X2
ausente + cópia lenta + 180 s sem `Grupo aberto`). Nesse caso o systemd mata o script durante a espera e o aviso
"nao confirmei a retomada" não sai; a captura não é afetada (a unidade já partiu) e a cópia em `.nova` nunca
vira válida. Não vejo necessidade de mudar a unidade agora (regra 4). Recomendo conferir o tempo total no passo 1
do teste real: o log já traz o horário do `stop`, a linha da cópia e o `OK`.

## Ciclo 2 — sensor de discriminação

Worktree descartável do `be75a8b` (removido ao fim), lotes de 5 a 8, só o arquivo de teste relevante (ou o teste
novo, nos mutantes "b").

| # | mutante | resultado | teste que matou |
|---|---|---|---|
| M19 | expira só ao voltar ao QR (`estado in (QR,)`) | **morto** | `test_pagina_voltou_ao_qr_ou_ao_numero_pede_outro_antes_da_validade[numero]` |
| M19b | expira só ao voltar ao número (`estado in (NUMERO,)`) | morto | `…[qr]` |
| M01 | sem teto de códigos | morto | `test_quarto_pedido_na_mesma_hora_nao_sai_e_virou_a_hora_sai` |
| M02 | teto 4/h | morto | idem |
| M03 | teto do dia `>` no lugar de `>=` | morto | `test_teto_por_hora_e_por_dia` |
| M28 | aviso de teto a cada volta | morto | `test_quarto_pedido_na_mesma_hora_nao_sai_e_virou_a_hora_sai` |
| M37 | teto do dia libera na hora seguinte | morto | `test_teto_por_hora_e_por_dia` |
| M37b | idem, só o teste novo do `Vinculo` | morto | `test_decimo_terceiro_no_dia_nao_sai_e_avisa_a_meia_noite` |
| M40 | teto diário ignorado | morto | `test_teto_por_hora_e_por_dia` |
| M40b | idem, só o teste novo do `Vinculo` | morto | `test_decimo_terceiro_no_dia_nao_sai_e_avisa_a_meia_noite` |
| M04 | RSS `>=` no lugar de `>` (depois da quebra de linha nova) | morto | `test_rss_no_limite_ou_abaixo_nao_dispara[2500]` |
| M27 | memória dispara fora do `rodizio` (mesma condição reformatada) | morto | `test_rss_alto_fora_do_rodizio_nao_dispara[dormindo]` |
| M08 | exceção do QR em `pareamento` vencido | morto | `test_pareamento_vencido_reinicia_como_hoje` |
| M09 | aviso de memória no 1º disparo | morto | `test_rss_acima_do_limite_dispara_o_reinicio_programado` |
| M10 | `pareamento` em dia tratado como normal | morto | `test_pareamento_em_dia_sem_reinicio_sem_laco_sem_aviso` |
| M18 | janela de memória 40 min | morto | `test_um_por_60_min_e_aviso_so_no_segundo_em_6_h` |
| M05 | cópia sem checar `Grupo aberto` | morto | `test_sem_grupo_aberto_na_partida_parada_nao_copia` |
| M24 | `stop` falho ainda copia | morto | `test_stop_que_falha_nao_copia_e_parte` |
| M38 | aviso de cópia falha sem "a anterior continua valendo" | morto | `test_copia_que_falha_avisa_e_parte_mesmo_assim` |
| M39 | aviso de stop falho sem o estado | morto | `test_stop_que_falha_nao_copia_e_parte` |

**Ciclo 2: 20 injetados, 20 mortos, 0 sobreviventes.** Árvore real: `git status --porcelain` só com este
`validation.md` antes e depois.

## Ciclo 2 — lacunas restantes (nenhuma bloqueia)

1. L2: `TimeoutStartSec=300` aperta só no pior caso; medir no passo 1 do teste real.
2. L5: espera desde o `start` sem teste dedicado (por construção).
3. Os desvios aceitos do ciclo 1 continuam valendo (abaixo).
4. **Bloqueia o merge (dono, inst1, branch da PR):** os 5 passos reais da spec; nenhum foi executado aqui.

---

# Histórico — ciclo 1 (`b39d155..a8902a5`, veredito do ciclo: reprovado)

## Gates (job `tools` do CI + Chromium + WSL)

| gate | onde | resultado |
|---|---|---|
| `python -m pytest -q -p no:cacheprovider` (de `tools/`) | Windows | **917 passed, 45 skipped**, 291 s |
| `python -m ruff check vps/ tests/` | Windows | All checks passed |
| `shellcheck vps/*.sh` | Windows (shellcheck do venv) | rc 0, sem achados |
| `python -m unittest discover -s tests` (de `tools/capture-chat-groups`) | Windows | 15 tests OK |
| `pytest tests/test_pareamento_pagina.py` com Playwright 1.61.0 + Chromium real | Windows (venv de teste) | **11 passed** (no pytest do sistema esse arquivo é 1 skip: sem Playwright, como no CI) |
| `pytest test_vigia_pareamento test_vigia_robos test_reinicio_whatsapp test_sessao_whatsapp test_pareamento` (`--basetemp=/tmp/bsv67-ver`) | WSL (lição 32) | **125 passed, 0 skipped** |

Nos arquivos da BSV-67 o Windows pula só `test_pareamento_pagina.py` (sem Playwright no Python do sistema):
65 passed, 1 skipped; o arquivo roda inteiro no venv com Chromium.

## Checagem ancorada na spec (critério de aceite de `docs/specs/BSV-67.md`)

| critério | evidência (teste `arquivo:linha` → asserção) | valor confere com a spec? |
|---|---|---|
| Login com cópia não tentada → restaura uma vez e marca `restaurada_em` | `tools/tests/test_sessao_whatsapp.py:96` `eventos == ["lancar:perdida","close","lancar:boa"]`; `:102` `restaurada_em == "2026-11-27T15:00:00Z"`; `:105-107` log `[sessao] tela de login; restaurando a copia de 2026-11-27T08:30:12Z`, `[sessao] copia restaurada; sessao ok` e aviso inteiro `WhatsApp: sessao perdida e restaurada da copia de 27/11 05:30 (sem acao).` | sim (código `capture-chat-groups/wa/sessao.py:46-57,71-88`) |
| Cópia já tentada → código | `test_sessao_whatsapp.py:115-118` eventos `["lancar:perdida","vinculo"]`, número do config, `user_data` intocado; `:138-140` partida seguinte não repete | sim |
| `user_data/` movido para `user_data.qr/`, nunca apagado | `test_sessao_whatsapp.py:100` `user_data.qr/.../sessao.txt == "perdida"` (substitui a `antiga`), `:141` | sim (`sessao.py:51-54`, `os.replace`) |
| Código da fixture → mensagem inteira com `***`+4 e sem o número | `tools/tests/test_pareamento.py:108-112` lista inteira de mensagens (`…digite TEST-E123 (pedido as 12:00, Brasilia).`, `WhatsApp: vinculado de novo pelo codigo; captura retomada.`); `:115-119` log com `***0000`, sem número nem código | sim (`pareamento.py:70-73,267,289`) |
| 4º pedido na mesma hora não sai; virou a hora → sai | `test_pareamento.py:214-219` pedidos 12:00/12:10/12:20/13:00 e aviso de teto inteiro `…proximo pedido as 13:00 (Brasilia).` uma vez, entre o 3º e o 4º | sim |
| 13º no dia não sai | `test_pareamento.py:222-234` (`Teto.proximo` → 00:00 de Brasília = 03:00 UTC) | sim, só no nível de `Teto` (lacuna L3) |
| Sem `pareamento.numero` → VNC, sem clicar, sem sair | `test_pareamento.py:246-251` mensagem inteira, `acoes == []`, 3 h de batidas (voltou de `aguardar` sem exceção) | sim |
| Batimento `fase:"pareamento"` a cada volta | `test_pareamento.py:160-178` uma batida por volta de 5 s, `fase == "pareamento"` e `prazo - em == 15 min`; fiação no monitor `test_sessao_whatsapp.py:193-195` (`prazo == em + 15 min`, `cfg is estado`) | sim |
| Vigia: `pareamento` em dia → sem reinício e sem aviso de laço | `tools/tests/test_vigia_pareamento.py:41-48` (com laço de 3 partidas montado: sem restart, sem start, sem mensagem); controle `:51-55` | sim |
| Vigia: `pareamento` vencido → reinício como hoje | `test_vigia_pareamento.py:74-80` comando inteiro `["systemctl","--user","restart",…]`, log com o banner do QR (pede_qr seria verdadeiro) | sim |
| Lembrete só depois de 6 h | `test_vigia_pareamento.py:58-68` nada às 5h55; mensagens inteiras `…ha 6 h.` e `…ha 12 h.` | sim |
| Reinício: sem `Grupo aberto` → não copia | `tools/tests/test_reinicio_whatsapp.py:265-274` | sim |
| Com `Grupo aberto` → copia sem os caches, troca por `mv` | `test_reinicio_whatsapp.py:244-262` lista exata de arquivos da cópia (`FICAM + copiada_em`, sem caches, sem `restaurada_em`), `.nova`/`.velha` ausentes, linha `copia da sessao: N MB em S s` | sim |
| Cópia falhando → aviso e `start` mesmo assim | `test_reinicio_whatsapp.py:277-293` | sim; aviso conferido por trecho (lacuna L4) |
| Ordem `stop`, cópia, `start` (comando inteiro) | `test_reinicio_whatsapp.py:250-253` `eventos[0] == "--user stop besave-captura-whatsapp.service"`, cópia ausente no stop e presente no start, `len == 4` | sim |
| Vigia RSS 2501 saudável → dispara; 2499 → não | `test_vigia_pareamento.py:91-98` (`START_REINICIO` inteiro, log, `reinicios == []`); `:101-105` (2499 **e** 2500) | sim |
| 2501 com batimento vencido → regra de parado | `test_vigia_pareamento.py:108-113` | sim |
| 2º disparo em 50 min → não; aviso só no 2º em 6 h | `test_vigia_pareamento.py:124-149` (mensagem inteira com `2700 MB`; 3º sem aviso; 2º depois de 6 h sem aviso) | sim |
| Mutantes da spec (teto, `>=` no RSS, cópia sem `Grupo aberto`) | M01, M04, M05 abaixo | mortos |

### Requisitos EARS sem linha própria acima

| req | evidência |
|---|---|
| TEL-01 | `test_pareamento.py:281-295` (5 seletores → tela); `test_pareamento_pagina.py:69-75` com Chromium nas fixtures pt e en; `:91-100` link por texto sem o testid |
| TEL-02 | `test_pareamento.py:298-304` `TimeoutError` com o relógio em 300 s |
| PAR-01 | `test_pareamento_pagina.py:78-88` (pt e en: valor `+55 11 98765-0000`, código `TESTE123`, 1 avanço); `:109-121`; `test_pareamento.py:122-136` (código inválido não vai ao Telegram, novo pedido) |
| PAR-02 | `test_pareamento.py:146-154`; com a página `test_pareamento_pagina.py:123-135` (`__avancos == 0`) |
| PAR-04 | `test_pareamento.py:184-204` (validade e volta ao **QR**); volta ao **número** sem teste (M19, L1) |
| PAR-07 | `test_pareamento.py:115-119,139-140,153` |
| FIX-01 | `test_pareamento.py:97-102` (código `T,E,S,T,E,1,2,3`, sem `<script`, `kpm`, `class=`, nem sequência de 8+ dígitos) |
| VIG-01/02, MEM-01/02 | acima; limite do ambiente `test_vigia_pareamento.py:152-155` |
| COP-01..03 | acima; stop falho → sem cópia e parte `test_reinicio_whatsapp.py:296-305` |
| DOC-01 | revisão: `tools/capture-chat-groups/README.md:6-67` (todas as mensagens novas, chave `pareamento`, VNC, `user_data.copia/`/`user_data.qr/`, restauração à mão); `conf/config.example.json` com `pareamento {numero:"", validade_min:10, _obs}`; `.gitignore` com as pastas novas e `pareamento_pedidos.json` |

## Sensor de discriminação

Worktree descartável do HEAD (`git worktree add --detach`, removido ao fim); cada mutante rodou só o arquivo de
teste relevante, em lotes de 10 (lição 13). Mutantes de bash rodaram no Git Bash pelo próprio teste.

| # | mutante | arquivo | resultado | teste que matou |
|---|---|---|---|---|
| M01 | **sem teto de códigos** (`proximo = None`) | pareamento.py | morto | `test_quarto_pedido_na_mesma_hora_nao_sai_e_virou_a_hora_sai` |
| M02 | teto 4/h | pareamento.py | morto | idem |
| M03 | teto do dia `>` no lugar de `>=` | pareamento.py | morto | `test_teto_por_hora_e_por_dia` |
| M04 | **RSS `>=` no lugar de `>`** | vigia_robos.py | morto | `test_rss_no_limite_ou_abaixo_nao_dispara[2500]` |
| M05 | **cópia sem checar `Grupo aberto`** | reiniciar_whatsapp.sh | morto | `test_sem_grupo_aberto_na_partida_parada_nao_copia` |
| M06 | não marca `restaurada_em` | sessao.py | morto | `test_login_com_copia_nao_tentada_restaura_uma_vez` |
| M07 | apaga `user_data` em vez de mover | sessao.py | morto | idem |
| M08 | exceção do QR vale em `pareamento` vencido | vigia_robos.py | morto | `test_pareamento_vencido_reinicia_como_hoje` |
| M09 | aviso de memória no 1º disparo | vigia_robos.py | morto | `test_rss_acima_do_limite_dispara_o_reinicio_programado` |
| M10 | vigia trata `pareamento` em dia como normal | vigia_robos.py | morto | `test_pareamento_em_dia_sem_reinicio_sem_laco_sem_aviso` |
| M11 | número inteiro no log | pareamento.py | morto | `test_codigo_da_fixture_vai_ao_telegram_com_a_mensagem_inteira` |
| M12 | cópia depois do `start` (ordem trocada) | reiniciar_whatsapp.sh | morto | `test_copia_sem_os_caches_entre_stop_e_start` |
| M13 | não exclui `Default/Code Cache` | reiniciar_whatsapp.sh | morto | idem |
| M14 | espera viva sai do processo (VNC) | pareamento.py | morto | `test_sem_numero_manda_o_vnc_uma_vez_sem_clicar_e_espera_viva` |
| M15 | sem batimento na espera | pareamento.py | morto | `test_espera_viva_bate_a_cada_volta_com_fase_pareamento` |
| M16 | não confere os dígitos do campo | pareamento.py | morto | `test_campo_com_ddi_duplicado_nao_avanca_e_manda_o_vnc` |
| M17 | lembrete a cada 5 h | vigia_robos.py | morto | `test_lembrete_so_depois_de_6_h_e_a_cada_6_h` |
| M18 | janela de memória 40 min | vigia_robos.py | morto | `test_um_por_60_min_e_aviso_so_no_segundo_em_6_h` |
| M19 | **expira só ao voltar ao QR, não ao campo do número** (`estado in (QR,)`) | pareamento.py:261 | **SOBREVIVEU** (28 passed) | — |
| M20 | troca por `cp -r` em vez de `mv` | reiniciar_whatsapp.sh | morto | `test_copia_sem_os_caches_entre_stop_e_start` |
| M21 | marcas da cópia vão para `user_data/` | sessao.py | morto | `test_login_com_copia_nao_tentada_restaura_uma_vez` |
| M22 | hora do código em UTC | pareamento.py | morto | `test_codigo_da_fixture_vai_ao_telegram_com_a_mensagem_inteira` |
| M23 | `restart` em vez de `start --no-block` do reinício | vigia_robos.py | morto | `test_rss_acima_do_limite_dispara_o_reinicio_programado` |
| M24 | `stop` falho ainda copia | reiniciar_whatsapp.sh | morto | `test_stop_que_falha_nao_copia_e_parte` |
| M25 | ignora `restaurada_em` (restaura em laço) | sessao.py | morto | `test_copia_ja_tentada_vai_direto_ao_codigo` |
| M26 | disparo por memória entra na conta dos reinícios de parado | vigia_robos.py | morto | `test_rss_acima_do_limite_dispara_o_reinicio_programado` |
| M27 | memória dispara fora do `rodizio` | vigia_robos.py | morto | `test_rss_alto_fora_do_rodizio_nao_dispara[dormindo]` |
| M28 | aviso de teto a cada volta | pareamento.py | morto | `test_quarto_pedido_na_mesma_hora_nao_sai_e_virou_a_hora_sai` |
| M29 | `user_data.qr` anterior não substituída | sessao.py | morto | `test_login_com_copia_nao_tentada_restaura_uma_vez` |
| M30 | não avisa "vinculado" | pareamento.py | morto | `test_codigo_da_fixture_vai_ao_telegram_com_a_mensagem_inteira` |
| M31 | sem o texto `Next` (en) | pareamento.py | morto (Chromium) | `test_do_qr_ao_codigo_pelos_seletores_reais[en]` |
| M32 | não limpa o campo (`fill("")`) | pareamento.py | morto (Chromium) | `test_do_qr_ao_codigo_pelos_seletores_reais[pt]` |
| M33 | limite padrão 3500 | vigia_robos.py | morto | `test_limite_vem_do_ambiente` |
| M34 | horas do lembrete contadas do último aviso | vigia_robos.py | morto | `test_lembrete_so_depois_de_6_h_e_a_cada_6_h` |
| M35 | sem `copiada_em` | reiniciar_whatsapp.sh | morto | `test_copia_sem_os_caches_entre_stop_e_start` |
| M36 | sem o texto do link en (reserva por texto) | pareamento.py | morto (Chromium) | `test_link_por_texto_quando_o_testid_some` |

**Total: 36 injetados, 35 mortos, 1 sobrevivente (M19).** M19 não é equivalente: com o mutante, a página que
volta ao campo do número só gera pedido novo depois de `validade_min` (12:10 em vez de 12:02 no cenário do teste
da volta ao QR). Árvore real: `git status --porcelain` vazio antes e depois do sensor.

## Lacunas (ordenadas)

1. **L1 — PAR-04 / Saída 3, "voltou ao campo do número" sem teste (M19, motivo do FAIL).**
   `tools/tests/test_pareamento.py`: falta um caso como `test_pagina_voltou_ao_qr_pede_outro_antes_da_validade`
   (`:192-204`) em que a página vai para `p.NUMERO` (não `p.QR`) antes da validade e o 2º pedido sai às 12:02.
2. **L2 — risco de tempo da unidade oneshot.** `tools/vps/systemd/besave-reinicio-whatsapp.service` mantém
   `TimeoutStartSec=300` (comentário ainda fala em "restart"); agora cabem nele `stop` + cópia (~260 MB) + `start`
   + espera de até 180 s. Com disco lento a cópia pode empurrar o script além de 300 s (o systemd mata a espera; a
   cópia em `.nova` nunca vira válida, então não corrompe). Medir no passo 1 do teste real; a regra 4 só permite
   mexer na unidade se o `stop`+`start` exigir.
3. **L3 — teto diário só no nível de `Teto`.** `test_pareamento.py:222-234` prova `proximo` às 00:00 de Brasília,
   mas não há cenário de `Vinculo` com 12 pedidos no dia mandando
   `WhatsApp desconectado: limite de codigos atingido; proximo pedido as 00:00 (Brasilia).` (mensagem inteira).
4. **L4 — aviso da cópia falha comparado por trecho.** `test_reinicio_whatsapp.py:290-291` usa `in`. A spec não
   fixa o texto (só "aviso no Telegram"), mas a regra 3 / lição 14 pedem mensagem inteira; o mesmo vale para o
   aviso de `stop` falho (`:304`).
5. **L5 — "espera por `Grupo aberto` conta a partir do `start`"** sem teste dedicado; vale por construção
   (`decorrido=0` em `reiniciar_whatsapp.sh:137`, depois do `start` em `:116`).
6. **L6 — estilo:** `tools/vps/vigia_robos.py:574` tem uma condição com ~17 espaços no meio da linha (barra de
   continuação perdida). Funciona e o ruff passa; só legibilidade.

## Desvios e lacunas de precisão da spec

- **`start --no-block`** no lugar do `start` da Saída 6 (`vigia_robos.py:600`): justificado; a unidade é
  oneshot de até 300 s e o vigia espera cada `systemctl` até 150 s (`TIMEOUT_SYSTEMCTL_S`, `vigia_robos.py:53`).
  O vigia não age enquanto a unidade do reinício está `activating/active` (`:512`). Aceito.
- **Máscara divergente:** além de não avançar, o robô passa ao modo VNC e não pede de novo nessa partida
  (`pareamento.py:271-275`). A spec diz "divergente → não avança, log sem o número e mensagem do VNC"; a premissa
  do spec.md registra a escolha. Aceito.
- **Teto por hora cheia e dia de calendário de Brasília** (`pareamento.py:116-126`): a spec diz "3 por hora e
  12 por dia… espera a próxima hora cheia" sem fixar janela deslizante ou calendário; a escolha é coerente com
  "virou a hora → sai". Persistido em `conf/pareamento_pedidos.json` (fora do git).
- **Aviso de teto "uma vez":** uma vez por próximo horário e por partida (estado em memória do `Vinculo`); um
  reinício do processo pode repetir a mensagem. A spec não define além de "uma vez".
- **`<data Brasilia>` da Saída 2** sai como `DD/MM HH:MM`; a spec não fixa formato.
- **Código que não aparece ou é inválido conta no teto** (registrado antes de avançar, `pareamento.py:276`):
  coerente com a regra 5 (o WhatsApp registrou o pedido).
- **FIX-01 do spec.md** fala em tela do código "em pt e en"; só há `codigo_pt.html` (a spec do dono só traz o
  pt e o agente não pediu código, como manda a Saída 7). Fixture do código a conferir no passo 3 do teste real.
- **Lembrete do vigia:** o 1º sai 6 h depois de o vigia **ver** a fase `pareamento` (não do início da espera do
  robô); N = horas desde que viu. Diferença de no máximo um ciclo do vigia.
- **Bloqueia o merge (dono, inst1, branch da PR):** os 5 passos reais da spec; nenhum foi executado aqui.

## Lições propostas

- Mutante de "OU" na condição de saída (`estado in (A, B)`) exige um teste por alternativa: o teste de uma só
  deixa a outra viva (M19).
- Quando um ticket aumenta o trabalho de uma unidade oneshot, a spec deve pedir revisão do `TimeoutStartSec`
  com a soma medida das fases (L2).

## Nota do autor depois do ciclo 6

M58 (o `-v p=` de volta só no `awk` do passo 2) agora morre: `test_ps_real_sem_chromium_copia` confere `RSS do maior processo do perfil antes de parar: 0 MB` com o `ps` real (WSL: 24 passed; com o mutante, 1 failed). Conferido pelo autor, não pelo Verifier.
