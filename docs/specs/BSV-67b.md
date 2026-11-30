# BSV-67b · Robô do WhatsApp: acompanhar o código que o WhatsApp Web troca

**Papel:** Python (stdlib + Playwright) · **Pasta:** `tools/capture-chat-groups/` (`wa/pareamento.py`, README) +
testes em `tools/tests/` · **Depende de:** BSV-67 (em `develop`). Lições 14, 29

## Contexto
Teste real da BSV-67 em 29/11 (inst1, `develop` 9f43651), passo 3:
- 23:15:20 o robô leu o código da página e mandou ao Telegram (`vale ate 23:25`);
- o dono digitou o código exato do Telegram e o celular respondeu **"Código incorreto"**;
- print da tela do robô às 23:19: a página mostrava **outro código**. O WhatsApp Web troca o código sozinho
  enquanto espera, e o robô lê `data-link-code` **uma vez só** (`Tela.ler_codigo`, chamado só em `Vinculo._pedir`);
- o dono digitou o código da página às ~23:20 e vinculou (`[sessao] vinculado` 23:20:44).

Provável causa também do bloqueio "Muitas tentativas incorretas" das 15:35: o código digitado já não valia.
Achado menor: o **primeiro** pedido depois de cair na tela de login falhou com `TimeoutError` nas três vezes
(29/11 15:20, 15:31, 23:14); o segundo, 60 s depois, funcionou. O log só traz o tipo da exceção, não o passo.

## Saídas
1. **Reler o código em cada volta da espera.** Na espera viva (`Vinculo`), com a página na tela do código e um
   código já enviado, o robô relê `data-link-code` a cada volta (`intervalo_s` de hoje). Código válido
   (`codigo_valido`) **diferente** do último enviado →
   - log `[sessao] o WhatsApp trocou o codigo (o anterior durou N s); enviado ao Telegram.`
   - Telegram (mensagem inteira, comparada no teste):
     `WhatsApp trocou o codigo. No celular: WhatsApp > Aparelhos conectados > Conectar aparelho > Conectar com numero de telefone e digite ABCD-EFGH (mostrado as HH:MM, Brasilia; use so este, os anteriores nao valem mais).`
   - **não** conta no teto de códigos (o robô não pediu) e **não** reinicia o prazo de `validade_min` do pedido;
   - leitura que falha ou sai fora do formato → ignora nesta volta (sem log por volta); igual ao anterior → nada.
   - Mais de **6 trocas** no mesmo pedido → para de reenviar até o próximo pedido e loga uma vez
     `[sessao] codigo trocado 6 vezes neste pedido; sem novos envios ate o proximo pedido.` (protege o Telegram
     se o WhatsApp trocar a cada poucos segundos).
2. **Duração do código no log.** A linha da Saída 1 traz quanto o anterior durou (do envio à troca observada, em
   segundos). Com isso o teste real mede o ciclo do WhatsApp; `validade_min` **não muda** nesta tarefa.
3. **Passo do `TimeoutError` no log.** A falha do pedido passa a dizer onde parou:
   `[sessao] falha ao pedir o codigo para ***1234 (<passo>: TimeoutError); tento de novo em 60 s.`, com `<passo>`
   em `tela do QR`, `link do numero`, `campo do numero`, `avancar`, `tela do codigo`. Sem mudar prazos: a correção
   vem depois, com o passo medido na inst1.
4. **README:** o código do Telegram pode ser trocado pelo WhatsApp; digitar sempre a **última** mensagem.

## Regras
1. Número nunca inteiro no log nem no Telegram (`***` + 4 dígitos), como na BSV-67.
2. Teste de mensagem compara a mensagem inteira (lição 14).
3. Sem dependência nova. Sem mudança de unidade, de vigia ou de `reiniciar_whatsapp.sh`.

## Fora de escopo
- Mudar `validade_min`, prazos de espera ou o teto (só depois de medir com as Saídas 2 e 3).
- Publicador do canal do WhatsApp (inst2).

## Critério de aceite
- Testes (página simulada sobre as fixtures da BSV-67; relógio simulado):
  - código enviado; na 3ª volta a fixture troca `data-link-code` → Telegram da Saída 1 inteiro, com o código novo
    e o horário; teto com o mesmo número de pedidos de antes; prazo de `validade_min` contado do pedido;
  - mesmo código em várias voltas → nenhum envio; leitura com exceção ou fora do formato → nenhum envio, nenhum
    log por volta;
  - 7ª troca no mesmo pedido → sem envio e uma linha de log; próximo pedido → volta a enviar;
  - `TimeoutError` em cada passo da Saída 3 → linha de log inteira com o passo;
  - mutantes: não reler na espera; contar a troca no teto; reiniciar o prazo na troca; sem limite de trocas;
    log sem o passo.
- `pytest` e `ruff` do job `tools` verdes.
- **Real (dono, inst1, branch da PR; bloqueia o merge):** desvincular pelo celular, receber o código, **esperar**
  até chegar o Telegram de código trocado (anotar a duração do log), digitar o último e vincular (`Grupo aberto`);
  a linha de falha do 1º pedido, se aparecer, sai com o passo. Evidência redigida (sem número, sem código vigente).

## Definition of done
PR para `develop` com código, testes, `validation.md` do Verifier independente (sensor de discriminação) e
evidência redigida; decisão proposta para `docs/DECISOES.md` no resumo da PR.
