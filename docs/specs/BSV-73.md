# BSV-73 · Robô das lojas: loja em pausa não atrasa a fila, manual na frente e aviso de fila atrasada

**Papel:** Python · **Pasta:** `tools/capture-store-pages/` (+ `tools/tests/test_*_lojas.py`) ·
**Roda em:** inst1 (`besave-captura-lojas`) · **Depende de:** BSV-55, BSV-58 (em `main`). Lições 8, 14, 29

## Contexto
Em 08/12 uma oferta incluída à mão às 14:01 (`DS_TIPO_ORIGEM = 'MANUAL'`) só foi processada às 15:13. A fila estava
~2h20 atrasada. Medido no log do robô (`main_monitorar.log`, 01–08/12) e na `OFERTA_FILA_CAPTURA`:

- **Causa principal: linha retida de loja em pausa é refeita a cada volta.** O Mercado Livre entrou em pausa
  (captcha) às ~08h de 08/12. As linhas dele chegam por encurtador (`meli.la`). `_sem_lojas_em_pausa`
  (`main.py`) só filtra pela chave da URL **original** (`_chave_pausa` devolve o domínio `meli.la`, que não está
  em pausa), então elas entram no lote. Em `_processar_lote`, cada uma resolve o redirect **pelo proxy do PC**
  (0,3–0,5 s), descobre `mercadolivre` e só então vira `loja_pausada`. O monitor relê a fila logo depois de cada
  lote, e tudo se repete:
  - 08/12, 09h: 6.689 linhas `loja_pausada` (~103 ids distintos) e **42 min** da hora gastos nelas; 37 ofertas
    processadas na hora (normal: 100–120). Varreduras a cada ~37 s com 101–103 pendentes, uma oferta nova por volta.
  - 08/12, 08h–10h: 89 min perdidos. 04/12 (pausa de ~12 h): 72.096 linhas, **9 h** perdidas, 333 ofertas no dia.
  - Efeito colateral: ~6.700 redirects por hora pelo túnel residencial, para o mesmo punhado de links.
- **Folga pequena.** Sem pausa, o robô processa 100–120 ofertas/h (mediana: Amazon 36 s, ML 29 s, Shopee pela API
  2 s). A chegada no pico é 75–110/h (WhatsApp + rodadas da captura web às 08, 12 e 17h, com 50–76 cada). Qualquer
  hora perdida vira atraso que leva a tarde para zerar.
- **Ninguém fica sabendo.** Há aviso de loja em pausa (BSV-55), mas não de fila atrasada; o dono só percebeu porque
  a oferta manual não apareceu.

## Saídas
1. **Linha retida não custa nada enquanto a pausa durar.**
   - Linha de loja em pausa (pela loja **resolvida**, não só pela URL original) sai do lote **antes** de
     `_processar_lote`: sem redirect, sem navegador, sem banco, sem linha `| linha N |` no log.
   - O destino já resolvido de uma linha fica guardado em memória (id → loja) enquanto o robô roda; linha nova de
     encurtador é resolvida **uma vez** e, se a loja estiver em pausa, fica retida sem ser resolvida de novo.
   - Pausa vencida: a regra de hoje vale (a próxima linha da loja é a sonda; ok → `voltou`; bloqueio → nova pausa).
   - Uma linha por varredura resume as retidas, com o texto inteiro:
     `[monitor] N linha(s) retida(s) de loja em pausa (Mercado Livre: N1, Shopee: N2).`
     A linha `varredura K: X oferta(s) pendente(s)` conta só as que vão ser processadas.
   - Fila só com retidas = fila vazia: o monitor dorme `monitor.intervalo_minutos`, como hoje.
2. **Manual na frente.** `ler_fila` devolve primeiro as linhas `DS_TIPO_ORIGEM = 'MANUAL'`, depois as outras; dentro
   de cada grupo, por `ID_OFERTA`. As regras de ponteiro (`trava_ponteiro`, `--desde`) não mudam; o teste prova que
   uma linha manual de id maior é processada antes de uma não manual de id menor, e que nenhuma linha é pulada.
3. **Aviso de fila atrasada.** A cada varredura, o monitor mede a idade da pendente mais antiga **fora** das retidas
   (`DT_CAPTACAO`, hora de Brasília, como no banco).
   - Passou de `monitor.atraso_alerta_min` (padrão **60**): Telegram, com o texto inteiro:
     `Robo das lojas: fila atrasada: N pendente(s), a mais antiga ha H h MM min. Ritmo da ultima hora: P processada(s). Retidas por pausa: R.`
   - Lembrete com o mesmo texto a cada `monitor.atraso_lembrete_min` (padrão **120**) enquanto continuar atrasada.
   - Voltou abaixo do limite: uma mensagem, com o texto inteiro:
     `Robo das lojas: fila em dia (ficou atrasada ~M min).`
   - Na janela noturna (`janela.py`) não avisa (fila parada de propósito); a medida recomeça ao sair dela.
   - Sem bloco `alerta` = só log, como os outros avisos.
4. **Ritmo no log (lição 8).** Uma linha por hora cheia, com o texto inteiro:
   `[ritmo] HH:00-HH:59: processadas P (ok A, erro E, duplicadas D), retidas R, pendentes F, mais antiga M min, media por loja: amazon 36s, mercadolivre 29s, shopee 2s.`
   Lojas sem oferta na hora não aparecem na média. É o dado para decidir o próximo passo (Fora de escopo).
5. **Config e README.** `monitor.atraso_alerta_min` e `monitor.atraso_lembrete_min` no `config.example.json`; valor
   inválido = padrão com WARN. README: as Saídas 1–4, os textos e o que fazer com o aviso de fila atrasada (ver o
   `[ritmo]`, as pausas e o túnel).

## Regras
1. Nenhuma linha muda de `ST_CAPTURA` por causa desta spec: retida continua `'0'`, como hoje.
2. Sem dependência nova; sem segundo navegador nem processamento em paralelo.
3. Sem URL, token, chat_id ou nome de grupo nas mensagens novas.
4. Teste de linha e de mensagem compara o texto inteiro (lição 14). Testes sem rede, sem banco e com relógio simulado.

## Fora de escopo
- Deixar a captura de cada oferta mais rápida (navegação ~14 s na mediana) ou processar em paralelo (memória da
  inst1). Decidir depois de uma semana de `[ritmo]` com esta spec no ar.
- Resolver o captcha do Mercado Livre e a duração da pausa (`bloqueio.pausa_minutos`).
- Erro `ORA-02290` (`CK_PRODUTO_PUBLICO`) visto em 08/12: ticket à parte.
- Robô do WhatsApp, captura web, worker.

## Critério de aceite
- Testes, derivados das Saídas:
  - pausa: loja `mercadolivre` em pausa e 50 linhas `meli.la` → o redirect é chamado **uma vez por linha** na primeira
    varredura e **zero** nas seguintes (contagem do falso comparada); nenhuma linha `| linha N |` delas a partir da
    segunda; linha de resumo inteira; fila só com retidas → dorme; pausa vencida → a primeira linha da loja é
    processada (sonda) e, com sucesso, as retidas voltam ao lote;
  - um lote misto (retidas + 3 novas de outra loja) processa só as 3;
  - manual: fila com ids 10 (WHATSAPP), 11 (WHATSAPP), 12 (MANUAL) → ordem 12, 10, 11; o SQL é conferido inteiro;
  - atraso: relógio simulado; 59 min → sem aviso; 60 min → aviso inteiro; 119 min depois → sem lembrete; 120 →
    lembrete; volta para 10 min → `fila em dia` inteiro; retidas não contam na idade; janela noturna → sem aviso;
  - `[ritmo]`: uma hora com ok, erro, duplicada e retidas → linha inteira; hora sem nada → `processadas 0`;
  - config: inválido → padrão com WARN;
  - mutantes: filtro só pela chave da URL original (o defeito de hoje); cache id → loja não usado; `>` no lugar de
    `>=` no limite do atraso; retidas contando na idade; ordem só por `ID_OFERTA`.
- `pytest` e `ruff check` do job `tools` verdes.
- **Real (inst1, branch da PR; bloqueia o merge)**:
  1. Robô reiniciado na branch; `[ritmo]` aparece na hora cheia seguinte.
  2. **Pausa real** (lição 29): na próxima pausa natural do Mercado Livre (aconteceram em 04, 07 e 08/12), o log
     mostra a linha de resumo por varredura, nenhuma linha `loja_pausada` repetida e o `[ritmo]` da hora com
     ≥ 90 processadas das outras lojas (ou toda a fila delas, se chegaram menos). Sem pausa em 3 dias, o dono
     decide se faz o merge só com os testes.
  3. **Manual:** o dono inclui uma linha manual com a fila ≥ 10 pendentes; ela é a próxima processada.
  4. **Atraso:** com `monitor.atraso_alerta_min: 5` por uma hora de pico, o aviso chega ao Telegram e, quando zera,
     o `fila em dia`; depois volta ao padrão.
  5. Evidência redigida (regra 11): sem URL de afiliado, IP, caminho com usuário, token ou chat_id.

## Definition of done
PR para `develop` com código, testes, README, `config.example.json`, `validation.md` do Verifier independente (sensor de
discriminação) e evidência redigida. O resumo da PR propõe uma decisão para `docs/DECISOES.md`: item retido por pausa
não consome tempo do laço, e todo robô de fila avisa atraso pela idade da pendente mais antiga.
