# BSV-79 — validation.md

**Result:** PASS

**Veredito:** PASS (ciclo 2; código de produção inalterado desde o ciclo 1, só o teste BSV79-05 reforçado em
`157f986`). Todos os critérios de aceite da spec do dono têm teste que afirma o valor exato da spec; gates verdes; os
15 mutantes morrem, incluindo o `pr-11` removido, que sobrevivia no ciclo 1 (lacuna L1 fechada). O teste real depois do
deploy (dono) continua pendente.

- **Verificado por:** Verifier (sub-agente independente), autor ≠ verificador; sem alterar código de produção nem testes.
- **Faixa do diff:** `origin/develop..HEAD` = `6b1b306..157f986`: `7afce24` (`feat(site): barra com WhatsApp e canais em nova aba
  (BSV-79)`) e `157f986` (`test(site): × da barra sem cobrir o texto a 360 px (BSV-79)`; `git show 157f986 --stat` = só
  `apps/site/e2e/barra-canais.spec.ts`, +12 −10, mantém a asserção do link do WhatsApp e acrescenta a do `<p>`). `git merge-base --is-ancestor origin/develop HEAD` OK.
- **Referência:** `docs/specs/BSV-79.md` no branch `origin/docs/bsv-79-barra-canais` (a spec, não o código) e
  `.specs/features/BSV-79/spec.md`.
- **Arquivos:** `apps/site/src/lib/{config.ts, config.test.ts}`,
  `apps/site/src/lib/componentes/{BarraCanal.svelte, Rodape.svelte, Topo.svelte}`,
  `apps/site/e2e/barra-canais.spec.ts` (novo), `apps/site/e2e/whatsapp.spec.ts` (1 asserção trocada, Regra 5),
  2 prints em `.specs/features/BSV-79/`.

## 1. Critérios de aceite × evidência

Os testes e2e rodam em `/` e `/elas/` (`e2e/barra-canais.spec.ts:9`) nos projetos `celular` (390) e `desktop` (1280).

| # | Critério (spec do dono) | Valor definido na spec | Teste (file:line) — asserção | Implementação | Status |
|---|---|---|---|---|---|
| BSV79-01a | Texto da barra comparado inteiro | `Receba as ofertas primeiro no nosso canal do Telegram ou no nosso canal do WhatsApp` | `apps/site/e2e/barra-canais.spec.ts:7` (FRASE literal) e `:20` — `expect(texto.replace(/\s+/g,' ').trim()).toBe(FRASE)` | `apps/site/src/lib/componentes/BarraCanal.svelte:26-30` | PASS |
| BSV79-01b | `getByRole('link',{name:'canal do Telegram'})` e `'canal do WhatsApp'` com `href` exatos de `CONFIG` | `https://t.me/besaveofertas`, `https://whatsapp.com/channel/0029VbEA9JxCnA81tf7PKY3T` | `barra-canais.spec.ts:21-24` — `toHaveAttribute('href', TELEGRAM/WHATSAPP)` | `BarraCanal.svelte:28`, `apps/site/src/lib/config.ts:35-43` | PASS |
| BSV79-01c | Nessa ordem | Telegram, depois WhatsApp | `barra-canais.spec.ts:25-28` — `expect(hrefs).toEqual([TELEGRAM, WHATSAPP])`; `apps/site/src/lib/config.test.ts:62` | `config.ts:39-42` | PASS |
| BSV79-02 | `canalWhatsapp: null` → só a frase de hoje, sem WhatsApp (componente ou função) | só `{canal do Telegram}` | `apps/site/src/lib/config.test.ts:69-72` — `toEqual(so)` para `null`, `''`, `'  '` | `config.ts:38` (mesma regra `comLink`) | PASS (ver nota N1) |
| BSV79-03a | 6 links de canal (topo, rodapé, barra) com `target="_blank"` e `rel` contendo `noopener` | 6 | `barra-canais.spec.ts:39-48` — por lugar e canal `toHaveCount(1)`, `toHaveAttribute('target','_blank')`, `toHaveAttribute('rel', /(^\|\s)noopener(\s\|$)/)`, `expect(total).toBe(6)` | `apps/site/src/lib/componentes/Topo.svelte:74`, `:93`; `apps/site/src/lib/componentes/Rodape.svelte:33`, `:37`; `BarraCanal.svelte:28` | PASS |
| BSV79-03b | Link não-canal sem `target="_blank"` (mutante "nova aba em tudo") | marca `Besave`, `Lista de desejos` | `barra-canais.spec.ts:50-54` — `not.toHaveAttribute('target', /.*/)`; `:55-65` — todos os `a[target=_blank]` da página são exatamente 3×TELEGRAM + 3×WHATSAPP | — | PASS |
| BSV79-04 | Fechar esconde a barra; chave `besave:barra-canal` | `localStorage['besave:barra-canal'] === 'fechada'` | `barra-canais.spec.ts:70-74` — `toBeHidden()`, `.toBe('fechada')` | `BarraCanal.svelte:3`, `:11-18`; `apps/site/src/app.html:11` (inalterado) | PASS |
| BSV79-05a | 360 × 800: `scrollWidth <= 360` | ≤ 360 | `barra-canais.spec.ts:81`, `:94-96` — `toBeLessThanOrEqual(360)` | `BarraCanal.svelte:22` | PASS |
| BSV79-05b | `Fechar aviso do canal` visível e sem interseção com `canal do WhatsApp`; Saída 3: sem cobrir o texto | caixas disjuntas | `barra-canais.spec.ts:84`, `:85-93` — `toBeVisible()`, `expect(cruza(b, w)).toBe(false)` (link) e `expect(cruza(b, t)).toBe(false)` (`<p>` inteiro); caixa ausente → `throw` | `BarraCanal.svelte:22` (`pr-11`), `:32-37` | PASS (L1 fechada no ciclo 2) |
| Regra 5 | Teste BSV-76 "barra sem WhatsApp" passa a exigir o link | 1 link com o `href` do canal | `apps/site/e2e/whatsapp.spec.ts:36-37` — `toHaveCount(1)` (antes `toHaveCount(0)`; comentário explica a mudança de spec) | — | PASS (mudança autorizada) |
| Prints | Barra e topo em 1280 e 360, olhados | 2 PNG | `.specs/features/BSV-79/barra-topo-desktop.png`, `barra-topo-celular.png` (olhados pelo Verifier: frase com os dois links sublinhados; no 360 quebra em 2 linhas, `×` à direita sem cobrir texto) | — | PASS |

**N1.** O caso `null` é provado na função pura `canaisBarra`; o componente apenas itera o resultado
(`BarraCanal.svelte:9`, `:27`). A spec aceita "teste do componente ou da função".

## 2. Regras da spec

| Regra | Verificação | Status |
|---|---|---|
| 1. Sem dependência nova, sem imagem nova, sem CSS ad hoc | `git diff origin/develop..HEAD --name-only` não toca `package.json` nem lockfile; nenhuma imagem no site; só classes Tailwind já existentes (nenhum `<style>`, nenhuma classe nova) | PASS |
| 2. 404, worker (`besave.css`) e links não-canal não mudam | Diff não toca `src/routes/404.html/`, `apps/worker/` nem `infra/`. O CTA do conteúdo da 404 continua sem `target` (`apps/site/src/routes/404.html/+page.svelte:29-32`); `whatsapp.spec.ts` "404: o conteúdo só tem o Telegram" verde. Redes do rodapé sem `target` (`Rodape.svelte:41`). Ver L2 sobre topo/rodapé compartilhados na 404 | PASS |
| 3. Sem rota nova / `prefixos.json` | intacto | PASS |
| 4. e2e em porta própria | rodado com `E2E_PORTA=4291` | PASS |
| 5. Nenhum outro teste enfraquecido | Único teste existente alterado: `whatsapp.spec.ts:36-37` (autorizado). `config.test.ts` só ganhou casos (`:60-73`). Vitest 169 (antes 167 + 2 novos), e2e 326 | PASS |

## 3. Gates (rodados pelo Verifier, `apps/site`)

| Gate | Resultado |
|---|---|
| `pnpm install --frozen-lockfile` | OK (lockfile atualizado, resolução pulada) |
| `pnpm lint` (prettier + eslint) | OK |
| `pnpm check` (svelte-check) | 486 arquivos, 0 erros, 0 avisos |
| `pnpm test` (Vitest) | 17 arquivos, **169 passed**, 0 failed, 0 skipped |
| `pnpm build` | OK (`Wrote site to "build"`) |
| `E2E_PORTA=4291 pnpm exec playwright test` | **326 passed**, 0 failed, 0 skipped (4,2 min; celular + desktop) |

## 4. Sensor de discriminação

Mutantes aplicados um por vez sobre o arquivo de produção, seguidos de `pnpm build` + `playwright test
e2e/barra-canais.spec.ts e2e/whatsapp.spec.ts` (24 testes) ou `vitest run src/lib/config.test.ts`, e restaurados com
`git checkout -- <arquivo>` (sem `git stash`). `git status --porcelain` vazio antes e depois; nenhum worktree temporário.

| # | Mutante | Spec | Runner | Resultado |
|---|---|---|---|---|
| M1 | Barra sem o link do WhatsApp (`{#each canais.slice(0, 1)}`) | (a) | e2e | **morto** (16 falhas) |
| M2 | Topo: Telegram sem `target` | (b) | e2e | **morto** (4) |
| M14 | Topo: WhatsApp sem `target` | (b) | e2e | **morto** (4) |
| M3 | Rodapé: WhatsApp sem `target` | (b) | e2e | **morto** (4) |
| M4 | Barra: `target` só no primeiro link (WhatsApp sem) | (b) | e2e | **morto** (4) |
| M5 | `target="_blank"` na marca `Besave` do topo | (c) | e2e | **morto** (4, `not.toHaveAttribute`) |
| M6 | `target="_blank"` em `Lista de desejos` do rodapé | (c) | e2e | **morto** (4) |
| M8 | `canaisBarra` sempre com WhatsApp (`url: whatsapp ?? ''`) | (d) | vitest | **morto** |
| M8b | `canaisBarra` sem `comLink` (`'  '` vira link) | (d) | vitest | **morto** |
| M7 | Barra com `rel="nofollow"` (sem `noopener`) | extra | e2e | **morto** (4) |
| M9 | Ordem invertida na barra | extra | e2e | **morto** (4) |
| M10 | `' ou '` → `' e '` | extra | e2e | **morto** (4) |
| M12 | Chave `besave:barra` em vez de `besave:barra-canal` | extra | e2e | **morto** (4) |
| M13 | Fechar não esconde (sem `dataset.barraFechada`) | extra | e2e | **morto** (4) |
| M11 | Barra sem `pr-11` (`pr-3.5`) | extra | e2e | ciclo 1: sobrevivente; **ciclo 2: morto** (4 falhas: o teste 360 px em `/` e `/elas/`, celular e desktop) |

Mortos: 15/15 (ciclo 2). Obrigatórios da spec (a–d): 9/9 mortos. No ciclo 2 o M11 foi reaplicado sobre `157f986`, morto,
restaurado com `git checkout --` e o build refeito; `git status --porcelain` só mostra este `validation.md`.

## 5. Qualidade

| Checagem | OK? |
|---|---|
| Nada além do pedido; só arquivos de `apps/site/` e `.specs/` | Sim |
| Abstração `canaisBarra` justificada (testar o caso `null` sem lib de teste de componente) | Sim |
| Segue padrões (`comLink`, Tailwind, runes não necessárias) | Sim |
| Testes mapeiam ACs, asserções no valor exato da spec | Sim |

## 6. Lacunas (ranqueadas)

1. **L1 — fechada no ciclo 2.** No ciclo 1 o M11 (sem `pr-11`) sobrevivia porque o teste media o `×` só contra o
   link `canal do WhatsApp`. `157f986` acrescentou a interseção com o `<p>` inteiro (`barra-canais.spec.ts:87`, `:93`); o M11
   agora morre.
2. **L2 (informativa).** Topo e rodapé são compartilhados: na 404 os ícones/itens de canal do topo e do rodapé também
   passam a abrir em nova aba. O conteúdo próprio da 404 (CTA do Telegram) não mudou. Leitura do Verifier: coerente com
   a Saída 2 ("o mesmo link se comportar igual em todo lugar"); vale citar na PR.
3. **L3 (informativa).** `barra-canais.spec.ts:53-54` não afirma `toHaveCount(1)` para `Lista de desejos` antes do
   `not.toHaveAttribute`; o M6 morto mostra que o locator acha o link hoje.
4. **Pendente do dono:** teste real em `https://besave.com.br/` (celular e desktop) depois do deploy.

## 7. Ciclo 2 (reverificação sobre `157f986`)

| Gate | Resultado |
|---|---|
| `pnpm lint` | OK |
| `pnpm check` | 486 arquivos, 0 erros, 0 avisos |
| `pnpm build` | OK |
| `E2E_PORTA=4291 pnpm exec playwright test e2e/barra-canais.spec.ts` | **16 passed**, 0 failed |
| M11 reaplicado (build + `barra-canais` + `whatsapp`) | **morto** (4 failed, 20 passed) |
| Restaurado + rebuild, `barra-canais` + `whatsapp` | **24 passed**, 0 failed |

Contagens finais: Vitest 169 passed (código e testes Vitest iguais ao ciclo 1); e2e completo 326 passed no ciclo 1 —
o ciclo 2 só mudou o corpo de um teste já contado, sem mudar o número de testes.

## 8. Gate determinístico

`python .claude/skills/tlc-spec-driven/scripts/validate_state.py BSV-79` → `validate_state: 0 error(s) across [BSV-79]`
(exit 0).
