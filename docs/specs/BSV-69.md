# BSV-69 · Robô do WhatsApp: o 1º pedido de código não perde 60 s no link do número

**Papel:** Python (Playwright) · **Pasta:** `tools/capture-chat-groups/wa/pareamento.py` + testes em
`tools/tests/` · **Depende de:** BSV-67b (em `main`). Lições 14, 29

## Contexto
Nas quatro partidas medidas com a tela de login (29/11 15:20, 15:31, 23:14; 30/11 00:34), o **1º** pedido de
código falhou e o 2º, 60 s depois (`NOVA_TENTATIVA`), funcionou. Com o passo no log (BSV-67b), em 30/11:
`falha ao pedir o codigo para ***XXXX (campo do numero: TimeoutError)`. Ou seja, em `TelaWhatsApp.abrir_numero`
o clique no link "Entrar com número de telefone" acontece logo depois da tela do QR e a página não vai para o
campo do número em `ESPERA_ACAO_S` (30 s). No 2º pedido, com a página já assentada, o mesmo clique funciona.
O docstring já registra que "o link só responde depois do QR desenhado (medido em 27/11)": a espera pela tela
do QR casa com o `canvas` presente, o que não garante que o link já responde.

Custo: 60 s a mais em toda religação pelo código, e uma linha de falha que parece defeito.

## Saídas
1. **Clicar de novo no link, dentro do mesmo pedido.** Em `abrir_numero`, depois do clique, espera a tela do
   número por **10 s**; não veio e a página continua na tela do QR → clica de novo; até **3 cliques** (o total
   continua 30 s, como `ESPERA_ACAO_S` hoje). Cada clique repetido loga
   `[sessao] o link do numero nao respondeu em 10 s; clico de novo (2/3).` (e `(3/3)`). Página que saiu da tela
   do QR para outra que não é a do número (logado, código, modal) → não clica de novo e segue o fluxo de hoje
   (quem chamou trata). Esgotados os 3 → `TimeoutError` como hoje (passo `campo do numero`).
2. **Estado da tela na falha.** A linha de falha do pedido ganha o estado visto no momento:
   `[sessao] falha ao pedir o codigo para ***1234 (campo do numero: TimeoutError; tela: qr); tento de novo em 60 s.`
   com `tela:` em `qr`, `numero`, `codigo`, `logado` ou `desconhecida` (o mesmo `estado()` de hoje). Serve para
   a próxima investigação se os 3 cliques não bastarem.
3. Nenhuma outra mudança: prazos, teto, mensagens do Telegram e o fluxo da BSV-67/67b ficam como estão.

## Regras
1. Seletores os de hoje (`SEL_LINK_NUMERO`, `TEXTOS_LINK_NUMERO`); nada de classe ofuscada.
2. Teste de mensagem compara a linha inteira (lição 14).
3. Sem dependência nova; sem mudança de unidade, vigia ou script.

## Fora de escopo
- Mudar `NOVA_TENTATIVA`, `ESPERA_ACAO_S`, `validade_min` ou o teto.
- Saída 9 da BSV-67 (logout no rodízio): prova real à parte.

## Critério de aceite
- Testes (página simulada sobre as fixtures da BSV-67; relógio simulado):
  - 1º clique ignorado, 2º leva à tela do número → código pedido no **mesmo** pedido, uma linha `(2/3)`, nenhuma
    linha de falha, nenhuma espera de `NOVA_TENTATIVA`;
  - 3 cliques ignorados → `TimeoutError` com a linha inteira da Saída 2 (`tela: qr`) e nova tentativa em 60 s;
  - clique que leva a outra tela (ex.: modal de bloqueio) → sem 2º clique;
  - clique que funciona de primeira → nenhuma linha de clique repetido (o caso de hoje não muda);
  - mutantes: sem repetir o clique; repetir sem conferir que ainda está no QR; mais de 3 cliques; linha de falha
    sem `tela:`.
- `pytest` e `ruff` do job `tools` verdes; os testes com Chromium (`test_pareamento_pagina.py`) rodados com o
  Playwright do venv do robô.
- **Real (dono, inst1, branch da PR; bloqueia o merge):** desvincular pelo celular e reiniciar o robô; o 1º
  pedido sai sem a linha de falha (com ou sem `clico de novo`); digitar o último código e vincular. Se ainda
  falhar, a evidência traz a linha com `tela:` e o caso volta para investigação. Evidência redigida (sem número,
  sem código vigente). Pode ser feito junto com a prova da Saída 9 da BSV-67.

## Definition of done
PR para `develop` com código, testes, `validation.md` do Verifier independente (sensor de discriminação) e
evidência redigida; decisão proposta para `docs/DECISOES.md` no resumo da PR.
