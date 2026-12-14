# BSV-76 · Site: link do canal do WhatsApp no topo e no rodapé

**Papel:** SvelteKit · **Pasta:** `apps/site/` · **Depende de:** BSV-63 (canal do WhatsApp no ar), AD-077 (links do
site em `lib/config.ts`). Lições 19, 26

## Contexto
A Besave publica as ofertas também no canal do WhatsApp (BSV-62, BSV-63), mas o site só aponta para o Telegram
(`CONFIG.canal`): ícone no topo, item no rodapé, barra azul e página 404. O dono quer o WhatsApp **no topo, junto
ao ícone do Telegram, e no rodapé**. A barra azul e a 404 continuam só com o Telegram.

Link público do canal (vai no código, como o `t.me/besaveofertas`):
`https://whatsapp.com/channel/0029VbEA9JxCnA81tf7PKY3T`

## Saídas
1. **Config.** `lib/config.ts` ganha `canalWhatsapp: string | null` com o link acima. `null` ou vazio = nada aparece
   (mesma regra das redes, AD-077). `CONFIG.canal` (Telegram) não muda.
2. **Topo.** Em `Topo.svelte`, logo depois do ícone do Telegram, um link com ícone do WhatsApp:
   - mesmas classes e tamanho dos outros ícones (`size-9`, ícone 20 px, `currentColor`), SVG inline, sem arquivo novo;
   - `href` = `CONFIG.canalWhatsapp`, `rel="noopener"`, `aria-label` e `title` = `Canal do WhatsApp`;
   - o desenho é o balão com telefone, reconhecível como WhatsApp, no traço dos outros ícones (stroke 2).
3. **Rodapé.** Em `Rodape.svelte`, na lista "Siga-nos", o item `Canal do WhatsApp` logo depois de
   `Canal do Telegram`, com o mesmo estilo.
4. **Celular.** Em 360 px de largura o topo continua numa linha de ícones (marca à esquerda, ícones à direita, busca
   embaixo), sem rolagem horizontal e sem quebrar a marca.

## Regras
1. Sem dependência nova; sem imagem nova; sem CSS ad hoc (Tailwind).
2. Barra azul (`BarraCanal.svelte`), 404 e páginas do worker não mudam. `besave.css` não muda de classes usadas pelo
   template do worker.
3. Sem rota nova (nada em `infra/deploy-site/prefixos.json`).
4. Teste e2e na porta própria do worktree (lição 26).

## Fora de escopo
- WhatsApp na barra azul, na 404, na página de oferta (worker) ou na página de aviso.
- Contagem de cliques no link do canal.

## Critério de aceite
- Testes:
  - Vitest (`config.test.ts`): `CONFIG.canalWhatsapp` é o link acima; o teste `padrão` continua conferindo o Telegram.
  - Playwright (home e uma página de área):
    - no topo, `getByRole('link', { name: 'Canal do WhatsApp' })` com o `href` exato, `rel="noopener"`, visível e
      **depois** do link `Canal do Telegram` na ordem do DOM;
    - no rodapé, o link `Canal do WhatsApp` com o `href` exato, depois de `Canal do Telegram`;
    - a barra azul e a 404 não têm link de WhatsApp;
    - em 360 × 800: os ícones do topo cabem na mesma linha da marca (mesmo `y` aproximado) e
      `document.documentElement.scrollWidth <= 360`;
    - o ícone tem altura e largura ≥ 36 px (lição 19: medida, não só presença).
  - Com `canalWhatsapp: null` o topo e o rodapé não mostram o link (teste do componente ou da função de config).
- `pnpm install --frozen-lockfile && pnpm lint && pnpm check && pnpm test && pnpm build` verdes; e2e verde.
- **Prints** (lição 19), olhados pelo autor antes da PR: topo no desktop (1280) e no celular (360), rodapé.
- **Real (bloqueia a promoção para `main`):** depois do deploy do site (dono), em `https://besave.com.br/` o ícone
  aparece ao lado do Telegram e o clique abre o canal no WhatsApp (celular e desktop).

## Definition of done
PR para `develop` com código, testes, prints e `validation.md` do Verifier independente (sensor de discriminação).
