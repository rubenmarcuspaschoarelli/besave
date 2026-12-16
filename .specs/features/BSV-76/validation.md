# BSV-76 — validation.md

**Veredito: PASS**
**Verificador:** Verifier independente (sub-agente, autor != verificador), sobre o commit f01108b.

## Critérios de aceite x evidência

| # | Critério | Evidência | Resultado |
|---|---|---|---|
| 1 | `CONFIG.canalWhatsapp: string \| null` com o link; `CONFIG.canal` intacto | apps/site/src/lib/config.ts:11, :19 (canal :18 inalterado) | OK |
| 2 | Topo: depois do Telegram, `size-9`, SVG 20 px `currentColor` stroke 2, `href`, `rel="noopener"`, `aria-label`/`title` | apps/site/src/lib/componentes/Topo.svelte:20 (const), :88-111 (bloco; fica depois do link do Telegram) | OK |
| 3 | Rodapé: item depois de "Canal do Telegram", mesmo estilo | apps/site/src/lib/componentes/Rodape.svelte:13, :33-35 | OK |
| 4 | 360 px: mesma linha da marca, sem rolagem horizontal | apps/site/e2e/whatsapp.spec.ts:36-51; print topo-celular.png | OK |
| 5 | `null`/vazio não mostra nada | `{#if whatsapp}` em Topo.svelte:88 e Rodape.svelte:33; apps/site/src/lib/config.test.ts:28-33 | OK (ver nota 1) |
| 6 | Barra azul e 404 sem WhatsApp | apps/site/e2e/whatsapp.spec.ts:33, :53-56; BarraCanal.svelte não alterado no diff | OK |
| 7 | Regras: sem dependência, imagem, CSS ad hoc, rota nova | diff só toca Topo, Rodape, config, testes e prints; prefixos.json intocado | OK |
| 8 | e2e na porta própria | `E2E_PORTA=4293` | OK |

## Gates executados

- `pnpm install --frozen-lockfile && pnpm lint && pnpm check && pnpm test && pnpm build`: exit 0; Vitest 17 arquivos / 167 testes verdes.
- `E2E_PORTA=4293 npx playwright test`: 310 passed (celular + desktop), 0 falhas.

## Prints (olhados pelo Verifier)

`.specs/features/BSV-76/topo-desktop.png`, `topo-celular.png`, `rodape-desktop.png`, `rodape-celular.png`: o ícone do
WhatsApp aparece à direita do Telegram no topo (1280 e 360, mesma linha da marca, busca embaixo no celular); o rodapé
lista "Canal do Telegram" e logo abaixo "Canal do WhatsApp". Sem sobreposição nem corte.

## Sensor de discriminação (mutantes; e2e reconstruído com `pnpm build` a cada mutante, projeto desktop)

| Mutante | Vitest | e2e | Resultado |
|---|---|---|---|
| M1 href do topo errado | passa | FALHA | morto |
| M2 link errado em config.ts | FALHA | FALHA | morto |
| M3 item do rodapé removido (`{#if false}`) | passa | FALHA | morto |
| M4 topo sempre renderiza + `canalWhatsapp: null` | FALHA | FALHA | morto |
| M5 `canalWhatsapp: ''` | FALHA | FALHA | morto |
| M6 ícone antes do Telegram (topo) | passa | FALHA | morto |
| M7 item antes do Telegram (rodapé) | passa | FALHA | morto |
| M8 `size-9` -> `size-6` no ícone | passa | FALHA | morto |
| M9 `rel` removido no topo | passa | FALHA | morto |
| M10 `rel` removido no rodapé | passa | passa | **sobreviveu** |
| M11 `aria-label` trocado | passa | FALHA | morto |
| M12 WhatsApp na BarraCanal | passa | FALHA | morto |

(Uma primeira rodada rodou o e2e sem rebuild e foi descartada: o preview serve `build/`.)

Sobrevivente M10: a spec só exige `rel="noopener"` no topo; no rodapé exige `href`. Não é falha do ticket. Sugestão
opcional: o e2e conferir `rel` também no rodapé.

## Notas

1. O caso `canalWhatsapp: null` é coberto pela função `comLink` (permitido pela spec: "componente ou função de
   config"); nenhum teste monta o componente com `null`. M4 mostra que a proteção contra link vazio é pega pelo
   teste de config, não por teste do componente.
2. Nenhum arquivo de produção ou de teste definitivo foi alterado; mutantes revertidos com `git checkout` (árvore limpa).

## Pendência real (bloqueia a promoção para `main`)

Depois do deploy do site pelo dono: em `https://besave.com.br/` conferir que o ícone aparece ao lado do Telegram e que o
clique abre o canal no WhatsApp, no celular e no desktop. Não executável aqui.
