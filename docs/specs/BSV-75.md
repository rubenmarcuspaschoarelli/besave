# BSV-75 · Robô das lojas: pausa do redirect termina quando o túnel volta

**Papel:** Python · **Pasta:** `tools/capture-store-pages/` (+ `tools/tests/test_*_lojas.py`, `tools/tests/test_redirecionamento*.py`) ·
**Roda em:** inst1 (`besave-captura-lojas`) · **Depende de:** BSV-55, BSV-58, BSV-74 (em `main`). Lições 14, 29

## Contexto
Os links `promos.link` (WhatsApp) só resolvem pelo proxy SOCKS do túnel residencial (BSV-58): o PC abre um
`ssh -R` para a inst1, e o `curl` do robô usa `redirecionamento.proxy` (`socks5h://127.0.0.1:<porta>`). Com o túnel
fora, o `curl` falha (`proxy_indisponivel`), a loja-chave `promos.link` entra em pausa por `bloqueio.pausa_minutos`
(60) e só volta quando a pausa vence e a sonda dá certo.

O PC dormiu duas noites seguidas. Nas duas, o túnel voltou e o robô ainda esperou a pausa vencer:

| dia | túnel voltou | robô voltou | ofertas paradas a mais |
|---|---|---|---|
| 10/12 | 09:03 | 09:49 (reinício manual; a pausa venceria ~10:02) | ~47 |
| 11/12 | 09:22 | 10:03 (`voltou`, ~240 min de pausa) | 96 retidas; 41 min perdidos |

Com o túnel fora, a porta do proxy na inst1 **não aceita conexão** (o `sshd` só escuta enquanto o `ssh -R` está de
pé); com ele de pé, aceita. Conferido em 10/12: porta escutando e `curl` pelo proxy → `204`.

## Saídas
1. **Sonda barata da porta.** A cada varredura do monitor, se a chave de alguma pausa aberta com motivo
   `REDIRECIONAMENTO` existe, o robô testa uma conexão TCP com o host e a porta de `redirecionamento.proxy` (stdlib,
   timeout 2 s, sem enviar nada). Resultado: `aberta` ou `fechada`. Sem `proxy` configurado ou sem porta legível →
   não testa (a regra de hoje vale).
2. **Fim antecipado só na virada.** O resultado é guardado por ocorrência de pausa. A primeira medida da ocorrência
   só registra o estado. Quando a medida passa de `fechada` para `aberta`, a pausa daquela chave **vence na hora**
   (como se o prazo tivesse acabado): a próxima linha dela é a sonda de sempre (BSV-55). Sucesso → `voltou`, como
   hoje. Falha → nova pausa de `pausa_minutos`, como hoje, e a sonda só antecipa de novo depois de outra virada
   `fechada` → `aberta`.
   - Porta que nunca fechou (o redirect falhou por outro motivo: `bloqueado`, PC sem internet) → nenhuma virada →
     nada muda. Isso evita sonda a cada 3 min.
3. **Log.** Na virada, uma linha com o texto inteiro:
   `[bloqueio] promos.link: tunel de volta (proxy aceita conexao); pausa encerrada antes do prazo.`
   (com a chave da pausa no lugar de `promos.link`). O valor de `proxy` nunca vai para o log (BSV-58).
4. **Janela noturna.** A sonda roda só nas varreduras; na janela noturna ela segue o ritmo da janela (sem laço novo).
5. **README:** o que a sonda faz, por que só a virada conta, e que dormir o PC continua parando o `promos.link`.

## Regras
1. Nenhuma linha muda de `ST_CAPTURA` por causa desta spec; a sonda não toca no banco nem no navegador.
2. Sem dependência nova (só `socket` e `urllib.parse` da stdlib).
3. Os textos de `em pausa`, `ainda bloqueada`, `voltou` e os da BSV-73/74 não mudam.
4. Teste de linha compara o texto inteiro (lição 14). Testes sem rede, com a conexão TCP e o relógio injetados
   (falsos), exercitando o laço do monitor, não inspecionando o código.

## Fora de escopo
- Impedir o PC de dormir ou reiniciar o túnel (é do PC; o `tunel_residencial.ps1` já reconecta quando o PC acorda).
- Aviso novo no Telegram (o `voltou` já sai).
- Outras pausas (`PAGINA`, `AFILIADO`, `CLOUDFLARE`, `SHOPEE_API`).

## Critério de aceite
- Testes, derivados das Saídas:
  - **o caso de 11/12:** `promos.link` em pausa por `proxy_indisponivel` às 06:03 com a porta `fechada`; porta
    `aberta` a partir das 09:22 → na primeira varredura depois das 09:22 a linha da Saída 3 sai inteira e a próxima
    linha `promos.link` é processada (sonda); com sucesso, `voltou` inteiro; nenhuma espera até as 10:03;
  - virada com sonda que falha → nova pausa; varreduras seguintes com a porta ainda `aberta` não antecipam de novo;
    porta `fechada` e depois `aberta` → antecipa de novo;
  - porta sempre `aberta` durante uma pausa de `bloqueado` → nenhuma antecipação (pausa dura `pausa_minutos`);
  - sem `proxy` configurado → nenhuma conexão tentada; pausa de outro motivo → nenhuma conexão tentada;
  - o valor de `proxy` não aparece em nenhuma linha de log;
  - mutantes: antecipar com a porta `aberta` sem virada (sonda a cada varredura); antecipar a pausa de outro motivo;
    não guardar o estado por ocorrência (uma pausa nova herda `fechada` da anterior); timeout da conexão ausente.
- Suíte inteira do job `tools` (`cd tools && python -m pytest`) e `ruff check vps/ tests/ capture-web-apoio/` verdes.
- **Real (inst1; bloqueia a promoção para `main`)**:
  1. Robô reiniciado em `develop` com a BSV-75.
  2. **Túnel caído de verdade** (lição 29), num destes dois jeitos: (a) a próxima vez que o PC dormir de noite e
     acordar de manhã; ou (b) por ordem do dono, num horário calmo: parar a tarefa do túnel no PC
     (`Stop-ScheduledTask besave-tunel-residencial`), esperar a pausa de `promos.link` no log (3 falhas seguidas),
     religar a tarefa e anotar o horário.
  3. O log mostra a linha da Saída 3 na primeira varredura depois de o túnel voltar (≤ 3 min fora da janela noturna,
     mais o lote em andamento) e o `voltou` logo em seguida, em vez de esperar o fim da pausa.
  4. Evidência redigida (regra 11): sem URL de afiliado, IP, porta, caminho com usuário, token ou chat_id.

## Definition of done
PR para `develop` com código, testes, README, `validation.md` do Verifier independente (sensor de discriminação) e
evidência redigida. O resumo da PR propõe para `docs/DECISOES.md`: pausa causada por dependência externa termina
quando um teste barato da dependência vira de falha para sucesso; sem virada, o prazo da pausa vale.
