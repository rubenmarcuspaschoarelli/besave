# BSV-69 — Retry do link de número no pareamento

## Objetivo
Eliminar os 60 s extras de cada religação quando o 1.º clique no link
"Entrar com número de telefone" é ignorado pela página do WhatsApp Web
(canvas do QR acabou de ser desenhado). Lições 14, 29.

## Requisitos (EARS)

| ID | Requisito |
|----|-----------|
| CRE-01 | WHEN o 1.º clique no link não leva à tela do número em 10 s e a página continua no QR, THEN `abrir_numero` clica de novo (2/3), loga `[sessao] o link do numero nao respondeu em 10 s; clico de novo (2/3).` e aguarda mais 10 s. |
| CRE-02 | WHEN os 3 cliques consecutivos não levam à tela do número (cada um com 10 s de espera), THEN `abrir_numero` levanta `TimeoutError` com `passo = "campo do numero"` e as linhas `(2/3)` e `(3/3)` aparecem no log. |
| CRE-03 | WHEN o clique no link leva a uma tela diferente do número e do QR (logado, código, modal), THEN `abrir_numero` não clica de novo e levanta `TimeoutError` como hoje (sem retries extras). |
| CRE-04 | WHEN o 1.º clique já leva à tela do número, THEN nenhuma linha de retry é logada. |
| CRE-05 | WHEN `_pedir` captura qualquer exceção em `abrir_numero` ou nos passos seguintes, THEN a linha de log inclui `; tela: X` onde X é o `estado()` atual (qr, numero, codigo, logado ou desconhecida). |

## Regras
1. Seletores existentes (`SEL_LINK_NUMERO`, `TEXTOS_LINK_NUMERO`) — sem mudança.
2. Total de espera: 3 × 10 s = 30 s (igual a `ESPERA_ACAO_S` hoje).
3. Nenhuma outra saída muda: prazos, teto, mensagens do Telegram, `Vinculo.aguardar`.
4. Sem dependência nova.

## Fora de escopo
- `NOVA_TENTATIVA`, `ESPERA_ACAO_S`, `validade_min`, teto.
- Saída 9 da BSV-67.
