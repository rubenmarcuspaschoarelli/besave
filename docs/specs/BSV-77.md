# BSV-77 · Robô das lojas: retida pelo túnel há mais de 24 h é descartada sozinha

**Papel:** Python · **Pasta:** `tools/capture-store-pages/` (+ `tools/tests/test_*_lojas.py`, `tools/vps/README.md`) ·
**Roda em:** inst1 (`besave-captura-lojas`) · **Depende de:** BSV-58, BSV-73, BSV-74, BSV-75 (em `main`). Lições 14, 29

## Contexto
Os links `promos.link` só resolvem pelo túnel residencial do PC (BSV-58). Com o túnel fora, as linhas ficam
retidas (`ST_CAPTURA='0'`) na pausa do redirect, e o Telegram avisa e lembra a cada 6 h (BSV-55/58).

De sexta, 11/12 às 16:30, a segunda, 14/12 às 08:27, o PC ficou suspenso: o relógio do Windows saltou esse
intervalo, e o `ssh` do túnel continuou o mesmo processo, sem cair. Quando o túnel voltou, havia **957** linhas
`promos.link` pendentes, **691** delas com mais de 24 h. Uma oferta de WhatsApp com mais de um dia já passou: o robô
gastaria horas capturando ofertas vencidas, e as novas esperariam atrás delas. O dono descartou à mão:

```sql
UPDATE BESAVE.OFERTA_FILA_CAPTURA SET ST_CAPTURA = '9', DS_CAPTURA = 'descartada_tunel_24h'
 WHERE ST_CAPTURA = '0' AND DS_TIPO_ORIGEM <> 'MANUAL' AND DS_URL_ORIGEM LIKE '%promos.link%'
   AND DT_CAPTACAO < <corte de 24 h> AND ID_OFERTA <> 47869;
```

Resultado: 596 linhas descartadas, e a fila voltou ao normal em ~3 h. Esta spec faz isso sozinha, durante a pausa.

**Decisão do dono (14/12):** descarte automático. Vigia do túnel no PC fica de fora, porque não adianta com o PC
suspenso, e o aviso por pausa já existe.

## Saídas
1. **Config** em `conf/config.json` e `conf/config.example.json` (com `_obs`):
   `redirecionamento.descartar_retidas_horas`, padrão **24**. `0` desliga. Valor inválido (não número, negativo)
   → 24 com WARN, no padrão de `monitor.atraso_alerta_min`. Relido a cada varredura, como o resto do bloco.
2. **O que é descartado.** Em cada varredura do monitor, depois da sonda da BSV-75 e antes de montar o lote, é
   descartada a linha pendente que cumpre **todas** as condições:
   - a chave da pausa calculada pela **URL de origem** (`_chave_pausa`, sem o cache id → loja da BSV-73) tem uma
     ocorrência de pausa **aberta** com motivo `REDIRECIONAMENTO` (inclui a pausa vencida cuja sonda ainda não deu
     certo, como `ocorrencia_aberta` da BSV-74);
   - `DT_CAPTACAO` existe e tem **mais de** `descartar_retidas_horas` horas, pelo relógio da inst1 (a mesma conta
     de `_idade_mais_antiga`, BSV-73);
   - `DS_TIPO_ORIGEM` não é `MANUAL`;
   - o id não está em `controle.loja_nao_implementada` (BSV-74).

   Pausa de outro motivo (`PAGINA`, `AFILIADO`, `CLOUDFLARE`, `SHOPEE_API`), linha sem pausa aberta e linha de
   loja direta (Amazon, Mercado Livre, Shopee) nunca são descartadas por esta regra, mesmo velhas.
3. **Como grava.** Pelo mesmo caminho do `'9'` de hoje (`OracleDB.marcar_erro`): `ST_CAPTURA='9'`,
   `DS_CAPTURA='descartada_tunel_<N>h'`, com `<N>` o valor de `descartar_retidas_horas` em inteiro (padrão:
   `descartada_tunel_24h`, igual ao descarte manual de 14/12). Nada em `OFERTA`. A linha descartada sai da contagem
   de retidas da ocorrência (o número do `voltou` e dos lembretes passa a ser o das que ainda vão ser processadas).
   Falha ao gravar uma linha → WARN com o id e o erro; a linha continua retida e entra de novo na varredura seguinte.
   O ciclo não para.
4. **Log**, uma linha por chave por varredura em que houve descarte, com o texto inteiro:
   `[descarte] promos.link: 12 linha(s) retida(s) ha mais de 24 h descartada(s) (ST_CAPTURA=9, DS_CAPTURA=descartada_tunel_24h); 340 seguem retidas.`
   com a chave da pausa, os números e o `<N>` reais. Nenhuma URL e nenhum valor de `proxy` na linha.
5. **Telegram.** Nenhuma mensagem nova. Quando a ocorrência já descartou alguma linha, o lembrete de 6 h e o
   `voltou` do `REDIRECIONAMENTO` ganham no fim a frase ` <D> descartada(s) por ter(em) mais de <N> h.`, com o total
   da ocorrência. Sem descarte, os textos ficam como hoje, caractere por caractere.
6. **Medida do atraso (BSV-73/74).** Não muda: as linhas descartadas saem da fila e da medida no mesmo ciclo, porque
   deixam de ser pendentes.
7. **README** (`tools/vps/README.md`, seção do túnel): o que é descartado, por quê, o padrão de 24 h, como desligar
   (`0`) e como devolver à fila:
   `UPDATE OFERTA_FILA_CAPTURA SET ST_CAPTURA='0', DS_CAPTURA=NULL WHERE ST_CAPTURA='9' AND DS_CAPTURA LIKE 'descartada_tunel_%' AND <filtro>;`

## Regras
1. Só a pausa do túnel (`REDIRECIONAMENTO`) descarta. Fila atrasada por outro motivo (robô parado, lote lento, login
   de loja) é processada como hoje.
2. `MANUAL` nunca é descartada: o dono a incluiu de propósito.
3. Sem dependência nova. O robô do WhatsApp, o `tunel_residencial.ps1` e o banco (DDL, procedures) não mudam.
4. Os textos da BSV-55/58/73/74/75 não mudam quando não há descarte (Saída 5).
5. Teste de linha compara o texto inteiro (lição 14). Testes sem rede e sem Oracle, com banco, relógio, sonda e
   `DT_CAPTACAO` falsos, exercitando o laço do monitor, não inspecionando o código.

## Fora de escopo
- Vigia do túnel no PC, impedir o PC de suspender, saída residencial sem o PC.
- Descartar linhas velhas sem pausa aberta (por exemplo, depois de um reinício com o túnel de volta).
- Reprocessar as 596 de 14/12.

## Critério de aceite
- Testes, derivados das Saídas:
  - **o caso de 14/12:** pausa `promos.link` aberta por `proxy_indisponivel`. Na varredura, das retidas: 3 com
    `DT_CAPTACAO` de 25 h, 2 com 23 h, 1 `MANUAL` com 30 h, 1 id da lista `loja_nao_implementada` com 30 h →
    exatamente as 3 de 25 h viram `marcar_erro(id, 'descartada_tunel_24h')`; a linha da Saída 4 sai inteira com
    `3` e `4 seguem retidas`; na varredura seguinte, nada é descartado de novo;
  - fronteira, com relógio fixo: exatamente `N` h não descarta; `N` h e 1 min descarta (mata o mutante `>=`);
  - **mesma idade, sem pausa:** linha `promos.link` de 25 h com o túnel no ar e sem pausa aberta → processada, não
    descartada; Amazon direta de 25 h com pausa `promos.link` aberta → não descartada;
  - pausa de outro motivo (`AFILIADO`, `CLOUDFLARE`) com linhas de 25 h → nada descartado;
  - linha `promos.link` já resolvida no cache como `amazon` (BSV-73) e com pausa `promos.link` aberta → a chave
    vem da URL de origem: é descartada se tiver mais de `N` h;
  - pausa vencida com sonda que falhou (ocorrência aberta, `em_pausa` falso) → descarta;
  - `descartar_retidas_horas` = `0` → nada descartado; = `6` → corte em 6 h e `DS_CAPTURA='descartada_tunel_6h'`;
    `-1` ou `"x"` → 24 com WARN;
  - `marcar_erro` falha para uma linha → WARN, as outras seguem, a linha volta na varredura seguinte;
  - `voltou` e lembrete: com 3 descartadas, o texto de hoje + ` 3 descartada(s) por ter(em) mais de 24 h.`, e a
    contagem de retidas já sem as 3; sem descarte, textos idênticos aos de hoje;
  - mutantes: descartar com `em_pausa` em vez de ocorrência aberta; usar o cache id → loja como chave; esquecer o
    filtro `MANUAL`; esquecer `loja_nao_implementada`; descartar em pausa de qualquer motivo; não tirar a descartada
    de `retidas`.
- Suíte inteira do job `tools` (`cd tools && python -m pytest`) e `ruff check vps/ tests/ capture-web-apoio/` verdes.
- **Real (inst1; bloqueia a promoção para `main`)**, com ordem do dono para cada passo que mexe na inst1:
  1. Robô reiniciado em `develop` com a BSV-77; `config.json` com permissão 600 antes e depois.
  2. Uma queda real do túnel (lição 29), de um destes jeitos: (a) a próxima vez que o PC ficar suspenso mais de 24 h;
     ou (b) num horário calmo, com `descartar_retidas_horas` baixado para `1` pelo dono, parar a tarefa do túnel no
     PC (`Stop-ScheduledTask besave-tunel-residencial`) por ~90 min, religar e voltar o valor para `24`.
  3. O log mostra a linha da Saída 4 com o texto inteiro; o `SELECT` das linhas do teste confere `ST_CAPTURA='9'` e
     `DS_CAPTURA='descartada_tunel_<N>h'` só em linhas `promos.link` não `MANUAL` com mais de `N` h; o `voltou` traz a
     frase da Saída 5.
  4. As descartadas no teste (b) podem voltar à fila pelo SQL do README, se o dono quiser.
  5. Evidência redigida (regra 11): sem URL de afiliado, IP, porta, caminho com usuário, token ou chat_id.

## Definition of done
PR para `develop` com código, testes, config de exemplo, README, `validation.md` do Verifier independente (sensor de
discriminação) e evidência redigida. O resumo da PR propõe para `docs/DECISOES.md`: linha retida por dependência
externa (túnel) tem prazo de validade; vencido o prazo, é descartada com motivo próprio e pode ser devolvida à fila
por SQL.
