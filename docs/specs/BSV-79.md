# BSV-79 · Site: WhatsApp na barra do canal e links dos canais em nova aba

**Papel:** SvelteKit · **Pasta:** `apps/site/` · **Depende de:** BSV-76 (`CONFIG.canalWhatsapp`, ícone no topo e item
no rodapé). Lições 19, 26

## Contexto
A BSV-76 pôs o WhatsApp no topo e no rodapé e deixou a barra do canal (`BarraCanal.svelte`, a faixa verde acima do
topo) só com o Telegram. O dono, conferindo no ar em 16/12, pediu duas coisas:
1. a barra falar dos dois canais;
2. os links dos canais abrirem em **outra aba**: hoje o visitante sai do site ao clicar no ícone do Telegram ou do
   WhatsApp.

## Saídas
1. **Barra do canal.** Com `CONFIG.canalWhatsapp` preenchido, o texto vira:
   `Receba as ofertas primeiro no nosso canal do Telegram ou no nosso canal do WhatsApp`
   - `canal do Telegram` é o link para `CONFIG.canal` (como hoje); `canal do WhatsApp` é o link para
     `CONFIG.canalWhatsapp`, com o mesmo estilo (negrito, sublinhado).
   - Com `canalWhatsapp` `null` ou vazio, o texto e o link ficam exatamente como hoje (só Telegram). Usar a mesma
     regra de `comLink` do topo e do rodapé.
   - O botão de fechar, a chave `besave:barra-canal` no `localStorage` e o script de `app.html` não mudam: quem já
     fechou a barra não a vê de novo.
2. **Nova aba.** Os links dos canais (Telegram e WhatsApp) no **topo**, no **rodapé** e na **barra** ganham
   `target="_blank"` e continuam com `rel="noopener"`. O dono pediu para os ícones do topo; rodapé e barra entram
   para o mesmo link se comportar igual em todo lugar.
3. **Celular.** Em 360 px a barra pode quebrar em duas ou três linhas; o `×` continua clicável e sem cobrir o texto
   (o `pr-11` atual), e a página não ganha rolagem horizontal.

## Regras
1. Sem dependência nova, sem imagem nova, sem CSS ad hoc (Tailwind).
2. 404, páginas do worker (`besave.css`) e links que não são dos canais (redes do rodapé, links internos) não mudam.
3. Sem rota nova (nada em `infra/deploy-site/prefixos.json`).
4. Teste e2e na porta própria do worktree (lição 26).
5. O teste da BSV-76 que exige "a barra não tem link de WhatsApp" muda **porque a spec mudou**: passa a exigir o
   link. Dizer isso na PR; nenhum outro teste é enfraquecido.

## Fora de escopo
- WhatsApp na 404, na página de oferta (worker) ou na página de aviso.
- Trocar os desenhos dos ícones do topo.
- Contagem de cliques nos canais.

## Critério de aceite
- Testes Playwright (home e uma página de área):
  - barra: o texto visível, comparado inteiro, é a frase da Saída 1; dentro dela, `getByRole('link', { name: 'canal do
    Telegram' })` e `getByRole('link', { name: 'canal do WhatsApp' })` com os `href` exatos de `CONFIG`, nessa ordem;
  - topo, rodapé e barra: cada link de canal tem `target="_blank"` e `rel` contendo `noopener` (6 links);
  - um link que não é de canal (ex.: a marca `Besave` no topo, ou um item interno do rodapé) **não** tem
    `target="_blank"` (pega o mutante "nova aba em tudo");
  - fechar a barra continua escondendo-a e a chave no `localStorage` continua `besave:barra-canal`;
  - em 360 × 800: `document.documentElement.scrollWidth <= 360`; o botão `Fechar aviso do canal` é visível e não
    sobrepõe o link `canal do WhatsApp` (caixas sem interseção).
- Com `canalWhatsapp: null` a barra mostra só a frase de hoje, sem link de WhatsApp (teste do componente ou da função).
- `pnpm install --frozen-lockfile && pnpm lint && pnpm check && pnpm test && pnpm build` verdes; e2e verde.
- **Prints** (lição 19), olhados pelo autor antes da PR: barra e topo no desktop (1280) e no celular (360).
- Mutantes mínimos para o Verifier: barra sem o link do WhatsApp; `target` faltando em um dos 6 links; `target` em
  link que não é de canal; frase com `canalWhatsapp: null` mostrando o WhatsApp.
- **Real (depois do deploy, dono):** em `https://besave.com.br/`, celular e desktop, a barra mostra os dois canais e
  os cliques no topo, na barra e no rodapé abrem o canal em outra aba, com o site continuando aberto.

## Definition of done
PR para `develop` com código, testes, prints e `validation.md` do Verifier independente (sensor de discriminação).
