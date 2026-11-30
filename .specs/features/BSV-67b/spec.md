# BSV-67b Robô do WhatsApp acompanha o código que o WhatsApp Web troca — Specification

Fonte: `docs/specs/BSV-67b.md`. Pasta: `tools/capture-chat-groups/` (`wa/pareamento.py`, README) + `tools/tests/`.

## Problem Statement

Teste real da BSV-67 (29/11): o robô leu o código uma vez só, o WhatsApp Web trocou o código enquanto esperava e o
dono digitou um código que já não valia ("Código incorreto"). O primeiro pedido depois da tela de login falhou com
`TimeoutError` três vezes, sem dizer em que passo.

## Goals

- [ ] O Telegram sempre tem o código que está na página.
- [ ] O log mede quanto o código dura e onde o pedido parou.

## Out of Scope

| Feature | Reason |
| ------- | ------ |
| Mudar `validade_min`, prazos de espera ou o teto | só depois de medir com SWP-02/PAS-01 |
| Publicador do canal do WhatsApp (inst2) | ticket próprio |
| Unidade, vigia, `reiniciar_whatsapp.sh` | regra 3 da spec |

---

## Assumptions & Open Questions

| Assumption / decision | Chosen default | Rationale | Confirmed? |
| --------------------- | -------------- | --------- | ---------- |
| Quando reler | a cada volta da espera em que não houve pedido, com a página na tela do código e um código enviado neste pedido | Saída 1 | n |
| Leitura sem esperar | `TelaWhatsApp.codigo_atual()`: `data-link-code` da tela do código agora, `None` fora dela | reler não pode gastar os 30 s de `ler_codigo` por volta | n |
| Horário "mostrado as" | instante da volta em que a troca foi vista (Brasília) | o robô não sabe quando a página trocou | n |
| Duração "o anterior durou N s" | segundos inteiros (truncados) do envio do anterior (pedido ou troca) à troca vista | Saída 2 | n |
| 7ª troca | não envia, loga a linha fixa uma vez; nenhuma releitura até o próximo pedido | Saída 1 | n |
| Passos | `tela do QR` (recarregar e esperar QR), `link do numero` (achar e clicar o link), `campo do numero` (esperar o campo depois do clique e digitar), `avancar` (botão), `tela do codigo` (esperar o código) | Saída 3; a tela guarda o passo em curso (`TelaWhatsApp.passo`) | n |
| Passo em outras exceções | a mesma linha leva o passo para qualquer exceção do pedido, não só `TimeoutError` | uma linha só; formato da Saída 3 | n |
| Open questions: nenhuma | — | — | — |

---

## User Stories

### P1: Reenviar o código trocado ⭐ MVP

**Acceptance Criteria**:

1. WHEN a espera viva está na tela do código com um código enviado AND a releitura da volta dá um código válido diferente do último enviado THEN o robô SHALL logar `[sessao] o WhatsApp trocou o codigo (o anterior durou N s); enviado ao Telegram.` e mandar `WhatsApp trocou o codigo. No celular: WhatsApp > Aparelhos conectados > Conectar aparelho > Conectar com numero de telefone e digite ABCD-EFGH (mostrado as HH:MM, Brasilia; use so este, os anteriores nao valem mais).` (SWP-01)
2. WHEN o código é trocado THEN o robô SHALL NOT registrar pedido no teto AND SHALL NOT reiniciar o prazo de `validade_min`, que segue contado do pedido. (SWP-02)
3. WHEN a releitura levanta exceção, sai fora do formato ou repete o último enviado THEN o robô SHALL NOT enviar nem logar nada nesta volta. (SWP-03)
4. WHEN a troca observada é a 7ª do mesmo pedido THEN o robô SHALL NOT enviar, SHALL logar uma vez `[sessao] codigo trocado 6 vezes neste pedido; sem novos envios ate o proximo pedido.` AND o próximo pedido SHALL voltar a enviar trocas. (SWP-04)

**Independent Test**: Vinculo com página falsa e relógio simulado; Chromium com o simulador da BSV-67.

### P1: Passo da falha no log

1. WHEN o pedido do código falha THEN o robô SHALL logar `[sessao] falha ao pedir o codigo para ***1234 (<passo>: <Excecao>); tento de novo em 60 s.` com `<passo>` em `tela do QR`, `link do numero`, `campo do numero`, `avancar`, `tela do codigo`. (PAS-01)

### P2: README

1. WHEN o dono lê o README THEN ele SHALL saber que o código pode ser trocado e que vale a última mensagem. (DOC-01)

---

## Requirement Traceability

| Requirement ID | Story | Phase | Status |
| -------------- | ----- | ----- | ------ |
| SWP-01 | Reenviar código trocado | Execute | Done |
| SWP-02 | Reenviar código trocado | Execute | Done |
| SWP-03 | Reenviar código trocado | Execute | Done |
| SWP-04 | Reenviar código trocado | Execute | Done |
| PAS-01 | Passo da falha | Execute | Done |
| DOC-01 | README | Execute | Done |

---

## Success Criteria

- [ ] `pytest` e `ruff` do job `tools` verdes.
- [ ] Teste real do dono na inst1 (bloqueia o merge).
