# CaptureAmazon (Besave)

Captura os dados das ofertas que chegam na fila `BESAVE.OFERTA_FILA_CAPTURA`
(Oracle, alimentada pelo AgenteCapturaWhatsapp): abre a URL de cada oferta
(Amazon, Mercado Livre, Shopee e outras), grava preço, imagens, link de afiliado,
produto, cupom e publica em `BESAVE.OFERTA`.

Histórico detalhado das decisões: `resumo.md`.

## Estrutura

```
CaptureAmazon/
├── main.py                  # CORE: captura (rodar com --monitorar em produção)
├── manutencao_arquivos.py   # CORE: rotina periódica de compactação/arquivo de destino/
├── core/                    # CORE: módulos compartilhados (banco, browser, ofertas, imagens...)
│   └── caminhos.py          #   pastas de saída (destino/log, bkp, img, arquivo)
├── stores/                  # CORE: uma classe por loja
├── programas_ajuste/        # AJUSTE: backfills, correções, dumps, logins manuais, testes
├── conf/
│   ├── config.example.json  # modelo versionado (sem senha)
│   └── config.json          # config real -- NÃO vai p/ o git (senha do banco + estado)
├── sql/                     # DDL e stored procedures (.STP)
├── Docs/                    # especificações
└── destino/                 # NÃO vai p/ o git
    ├── log/                 #   CSVs de captura, logs/TSV de backfills, dumps HTML
    ├── bkp/                 #   backups gerados antes de alterar banco/arquivos
    │                        #   + zips de manutencao_arquivos.py (log_*, bkp_*, img_*_a_*)
    └── img/<ID_OFERTA>/     #   fotos capturadas de cada oferta
```

## Regras

1. **Core x ajuste.** Só fica na raiz o que roda todo dia (`main.py`,
   `manutencao_arquivos.py`) + os pacotes `core/` e `stores/`. Qualquer
   programa de ajuste, backfill, correção pontual, diagnóstico, login manual ou
   teste vai para **`programas_ajuste/`**.
2. **Todo script em `programas_ajuste/` começa com `import _raiz`** (antes dos
   imports de `core`/`main`/`stores`). Isso coloca a raiz no `sys.path` e como
   pasta atual, então o script roda igual de qualquer lugar:
   ```
   python programas_ajuste/backfill_qt_opinioes.py --dry-run
   ```
3. **Arquivos gerados** -- usar sempre `core/caminhos.py`, nunca `'destino'` solto:
   - CSV, log, TSV, dump HTML → `em_log('nome')` → `destino/log/`
   - backup antes de alterar dados → `em_bkp('nome')` → `destino/bkp/`
   - fotos → `IMG_DIR` → `destino/img/<ID_OFERTA>/`
4. **Nunca rodar dois processos Playwright ao mesmo tempo** (o `.chrome_perfil`
   é um só para todas as lojas). Antes de um backfill com navegador, parar o
   `main.py --monitorar`.

## Rodando

```
python main.py --monitorar --intervalo 3    # produção
python main.py --help
```

No `--monitorar` o `controle.ultimo_id_processado` do `config.json` é só informativo: o monitor lê a fila
inteira (`ST_CAPTURA = '0'`) e ignora o ponteiro. Ponteiro parado por horas (linha retida ou queda de
conexão seguram o avanço até reiniciar) não perde oferta. Ele só vale para o lote sem `--monitorar`.

## Manutenção de espaço (VPS)

`manutencao_arquivos.py` compacta o que é antigo em zips em
`destino/bkp/` e apaga os originais (só depois de conferir o zip). Os `.zip`
que já estão em `destino/bkp/` nunca são compactados de novo.

| pasta          | padrão   | zip                      |
|----------------|----------|--------------------------|
| `destino/log`  | 30 dias  | `log_AAAA-MM.zip`        |
| `destino/bkp`  | 30 dias  | `bkp_AAAA-MM.zip`        |
| `destino/img`  | 60 dias  | `img_<ID_INICIAL>_a_<ID_FINAL>.zip`, lotes de 1000 pastas (`--lote-img`), sem compressão (foto já é comprimida) |

O padrão de `img` fica acima da validade das ofertas (45 dias), para não
arquivar fotos de ofertas ainda ativas que os backfills de imagem leem do disco.

```
python manutencao_arquivos.py                          # simula (padrão)
python manutencao_arquivos.py --executar               # arquiva de verdade
python manutencao_arquivos.py --executar --copiar-para F:\backup_besave
python manutencao_arquivos.py --restaurar 12345        # volta destino/img/12345/
```

Agendar 1x/semana (Agendador de Tarefas no Windows / cron na VPS) com
`--executar` e copiar os `.zip` de `destino/bkp/` para fora da máquina (`--copiar-para`
ou sync para o S3).

## Configuração

Copiar `conf/config.example.json` para `conf/config.json` e preencher
`db.senha`. `s3.raiz` é a pasta local espelhada no S3 do site (padrão
`E:\Work\besave\server\s3`; dentro dela `ofertas/img/` e `produtos/img/`) --
na VPS, apontar para o caminho de lá. Requer Oracle Instant Client 19c (`db.instant_client_dir`) e
`pip install -r requirements.txt` + `playwright install chromium`.
No Linux, `chmod 600 conf/config.json` (senha do banco e segredo de afiliado): o robô mantém o modo
que encontrar ao gravar `controle` (BSV-60).

## Shopee pela API de afiliados (BSV-59)

Com `shopee_afiliado.habilitado: true` no `conf/config.json`, a linha da Shopee não abre o navegador:
o robô resolve o link curto `s.shopee.com.br` (um pedido sem seguir redirect, até 3 saltos, só para
hosts da Shopee), consulta o produto (`productOfferV2` por `shopId`/`itemId`) e gera o link de afiliado
(`generateShortLink` da URL limpa `https://shopee.com.br/product/<shopId>/<itemId>`, nunca a URL do
grupo, que traz o `utm_source`/afiliado de terceiro). Amazon e Mercado Livre não mudam.

| chave da captura | campo da API |
|---|---|
| `produto_titulo` | `productName` |
| `preco_1` (`VR_PRECO_1`) | `price`, em `Decimal` com 2 casas |
| `avaliacao_nota` | `ratingStar` |
| `quantidade_vendida` | `sales` |
| `url_afiliado` (`DS_URL_AFILIADO`) | `shortLink` |
| `taxa_comissao_afiliado` | `commissionRate` (`"0.13"` → `13%`) |
| `id_produto_afiliado` (`DS_ID_PRODUTO_AFILIADO`) | `<shopId>.<itemId>` |
| foto `img_1.jpg` | `imageUrl` (uma foto) |

**O que se perdeu** em relação à página: descrição, detalhes técnicos, país de origem, quantidade de
avaliações e a galeria com várias fotos. `priceMin`/`priceMax` (faixa de variantes) e `shopName` não são
gravados. O preço final continua vindo da mensagem do grupo (`core/precos.py`).

**Ligar e desligar:** `habilitado: true` liga; `false` ou o bloco ausente volta ao navegador no próximo
lote, sem reiniciar nada além do robô. O código do navegador da Shopee continua no lugar.

**Timeout:** `timeout_segundos` vale por chamada (padrão 20). Acima de 60 vira 60, e abaixo de 1 ou
inválido vira 20, sempre com `[WARN]` no log. Uma linha faz até 5 chamadas e precisa caber nos 10 min do
batimento (BSV-57).

**Credencial:** `app_id` e `app_secret` só no `conf/config.json` da máquina (fora do git; o
`config.example.json` traz valores fictícios). Nunca aparecem em log, CSV, Telegram nem evidência; o log
diz só `shopee api: ok item=<itemId>` ou o motivo. O relógio da máquina precisa seguir o NTP: a assinatura
leva o horário e a API recusa pedido velho (`Request Expired`).

**Motivos** (`DS_CAPTURA`):

| motivo | o que é | linha |
|---|---|---|
| `api_indisponivel` | timeout, rede, HTTP ≠ 200, JSON ilegível, código de erro desconhecido ou exceção inesperada no caminho da API (log com tipo e mensagem redigidos) | retida (`shopee_api_indisponivel`, `'0'`) |
| `api_credencial` | erro `10020`: `Invalid Signature` (conferir `app_id`/`app_secret`) ou `Request Expired` (relógio) | retida |
| `api_limite` | erro `10030`: passou de 8.000 chamadas por hora | retida |
| `fora_do_programa` | o produto não tem oferta de afiliado (ou não existe; a API não distingue) | `'9'` |
| `item_divergente` | a API devolveu outro item, mais de um, ou sem preço | `'9'` |
| `url_nao_reconhecida` | o link não levou a uma URL de produto da Shopee | `'9'` |

A API responde HTTP 200 também nos erros; o robô decide pelo array `errors`. Linha retida trava o ponteiro
e conta para a pausa da Shopee (BSV-55): 3 falhas seguidas pausam só a Shopee por `bloqueio.pausa_minutos`,
com aviso no Telegram (motivo e mensagem da API; em `api_credencial`, "conferir app_id/app_secret"),
lembrete a cada 6 h e "voltou" quando a API responde de novo.

Retidas antigas da Shopee (preço velho) são descartadas antes de ligar:
`sql/BSV-59_retidas_shopee.sql`.

## Navegador quebrado (BSV-65)

Em 18–23/11 e em 24/11 o Chromium morreu com o processo Python vivo: toda navegação dava `Page crashed`,
milhares de linhas foram para `'9'` e nada avisou. Agora o robô reconhece o navegador quebrado, não queima a
linha, se recupera sozinho e avisa.

**Sinais** (uma função só, `core/navegador.sinal`; mensagem da exceção em minúsculas): `page crashed`,
`target crashed`, `has been closed`, `target closed`, `target page, context or browser`. O evento `crash` da
aba também conta (vale para as fases que engolem exceção, como imagens).

**A linha:** navegador quebrado em qualquer fase (`goto`, `prepare`, captura, imagens, link de afiliado, página
ponte) deixa a linha em `'0'` (`oracle=retida(0)` no log, com o erro em `status=`), sem gravar `DS_CAPTURA`, e o
ponteiro para antes dela. O lote para ali: as linhas seguintes não são tentadas na aba quebrada. A linha não
renova o batimento.

**Timeouts:** `TimeoutError` no `goto` de loja por navegador também retém a linha. **3 seguidos** (qualquer loja,
sem uma linha `ok` no meio) disparam a recuperação. A mesma linha com **3 timeouts** na execução vai para `'9'`
com o motivo de sempre (`erro: TimeoutError: …`): link morto não trava o ponteiro para sempre.

**Recuperação**, antes da próxima linha:

1. fecha a aba e abre outra no mesmo contexto;
2. se abrir a aba falhar, ou se quebrar de novo sem nenhuma linha `ok` desde a recuperação anterior (inclusive
   na primeira navegação da aba nova), fecha o contexto e relança o navegador com o mesmo perfil
   (`.chrome_perfil`), refazendo a permissão de área de transferência do link de afiliado;
3. se o relançamento falhar, ou se seria o **3º relançamento em 60 min**, sai com **código 3**, sem gravar
   batimento. O `Restart=on-failure` da unidade sobe o robô de novo em 30 s; se não subir, o vigia reinicia
   pelo prazo do batimento (BSV-57).

| código de saída | quando |
|---|---|
| 0 | fim normal (lote) ou Ctrl+C |
| 1 | sem Oracle, CSV ausente, Chrome não abriu no arranque, opções incompatíveis |
| 2 | `--sem-perguntas` com navegador aberto no arranque (BSV-55) |
| 3 | navegador não reabriu, ou 3 relançamentos em 60 min (BSV-65) |

**Telegram** (bloco `alerta`, como a pausa por loja; uma mensagem por ocorrência, sem URL nem caminho):

- `Robo das lojas: navegador quebrou (Page crashed); aba nova. 1 linha(s) retida(s).` — o sinal pode ser
  `3 timeouts seguidos`; a ação, `navegador relancado`;
- `Robo das lojas: navegador nao reabriu; saindo (codigo 3) para o vigia reiniciar.`;
- `Robo das lojas: navegador voltou (N linha(s) retida(s) voltam a ser processadas).` — na primeira linha `ok`
  de loja por navegador depois da ocorrência (a Shopee pela API não conta).

**Vigia:** o batimento leva `ultimo_ok_navegador` (última linha `ok` por navegador; antes da primeira, a partida
do processo) e `tentativas_navegador` (linhas por navegador sem `ok` desde então; Shopee pela API e loja em pausa
não contam). Com `tentativas_navegador ≥ 10` e o último `ok` há mais de 60 min, o vigia avisa (sem reiniciar),
lembra a cada 2 h e diz "voltou" quando o campo anda.

**Diagnóstico** (a causa ainda não se sabe): em cada recuperação, no relançamento preventivo e no evento
`crash`, o log ganha

```
[navegador] diagnostico: mem_disponivel=4300 MB | chromium=12 | rss_chromium=1500 MB | maior=600 MB | desde_lancamento=95 min | navegacoes=210
```

`MemAvailable` do `/proc/meminfo`; quantidade, soma e maior RSS dos Chromium descendentes do robô (de `/proc`,
sem `ps` nem root); minutos e navegações desde o último lançamento. Leitura que falha vira `?`; fora do Linux
só os dois últimos. Não vai ao Telegram. `grep 'diagnostico:' destino/log/main_monitorar.log`.

**Relançamento preventivo:** `monitor.relancar_navegador_horas` (opcional; padrão `6`; `0` desliga; inválido
vira `6` com `[WARN]`). Entre lotes, nunca no meio de uma linha (na janela noturna, na rodada), o robô loga o
diagnóstico, fecha o contexto e relança pelo mesmo caminho da recuperação. Não manda Telegram e não conta para os
3 em 60 min; se falhar, sai com código 3 como acima.

**Reprocessar por motivo** (SQL do dono, depois de corrigir a causa; só ofertas de até 24 h):

```sql
UPDATE OFERTA_FILA_CAPTURA SET ST_CAPTURA = '0'
 WHERE ST_CAPTURA = '9'
   AND (DS_CAPTURA LIKE '%Page crashed%' OR DS_CAPTURA LIKE '%has been closed%'
        OR DS_CAPTURA LIKE '%Target closed%' OR DS_CAPTURA LIKE '%Timeout 60000ms exceeded%')
   AND DT_OFERTA >= SYSDATE - 1;
```

## Loja não implementada fora do aviso de atraso (BSV-74)

A linha que termina em `loja_nao_implementada` (hoje, Magazine Luiza) fica `ST_CAPTURA = '0'` de propósito
e é tentada uma vez por execução. Ela não é atraso: não entra no aviso de fila atrasada nem no `[ritmo]`.

- **Lista persistida:** `conf/config.json` → `controle.loja_nao_implementada` (ids em ordem crescente, sem
  repetição), gravada junto do resto do `controle` (mesma permissão, BSV-60), só quando muda. O monitor a
  carrega ao ligar e imprime `[monitor] N linha(s) de loja nao implementada fora do aviso de atraso: [ids]`.
- **O que ela tira:** a idade da mais antiga e o `N pendente(s)` do aviso, `pendentes` e `mais antiga` do
  `[ritmo]`, e o tempo da tentativa da `media por loja` do `[ritmo]`. A fila não muda: o id continua sendo
  lido e tentado, e continua `'0'`.
- **Entra** quando a tentativa termina em `loja_nao_implementada`. **Sai** quando o id é processado com qualquer
  outro resultado, e quando, na primeira leitura da execução sem `--limite`, não veio entre as pendentes
  (resolvida à mão ou apagada).
- **Limpar:** com o robô parado, apagar a chave `controle.loja_nao_implementada` do `config.json`. Na primeira
  execução seguinte o par de avisos falso ainda pode sair, uma vez.

### Pausa e ritmo no aviso de atraso (emenda de 10/12)

- **Ocorrência de pausa aberta fica fora da medida.** A linha de loja em pausa, ou com a pausa vencida e sem um
  sucesso que a feche (`registrar_sucesso`), não conta na idade, no `N pendente(s)` nem em `pendentes`/`mais
  antiga` do `[ritmo]`; conta em `Retidas por pausa` (e na linha `[monitor] N linha(s) retida(s) de loja em pausa`).
  A loja é a do cache id → loja ou, sem ele, a chave da URL original (`promos.link`). A sonda não mudou. Quando a
  loja volta, as linhas passam a contar no ato: um `fila atrasada` logo depois do `voltou` é verdadeiro.
- **`Ritmo da ultima hora`** = processadas (ok + erro + duplicadas) nos últimos 60 min corridos antes do aviso, não
  o acumulador da hora cheia (que zera na virada). O `[ritmo]` por hora não mudou, nem os textos dos avisos.

## Pausa do redirect termina quando o túnel volta (BSV-75)

Os links `promos.link` só resolvem pelo proxy SOCKS do túnel residencial (BSV-58). Com o túnel fora, o redirect
falha (`proxy_indisponivel`) e a chave `promos.link` pausa por `bloqueio.pausa_minutos`. Antes, a pausa só acabava
no prazo, mesmo com o túnel de volta (10 e 11/12: 40–60 min perdidos depois de o PC acordar).

- **Sonda da porta.** A cada varredura do monitor, se há ocorrência de pausa aberta com motivo `redirecionamento`, o
  robô abre uma conexão TCP com o host e a porta de `redirecionamento.proxy` (timeout 2 s, nada é enviado) e fecha.
  Com o túnel fora o `sshd` da inst1 não escuta na porta (`fechada`); com ele de pé, aceita (`aberta`). Sem `proxy`
  ou sem porta legível, não testa: vale o prazo. Pausa de outro motivo (`pagina`, `afiliado`, `cloudflare`,
  `shopee_api`) não testa nada.
- **Só a virada conta.** A medida é guardada por ocorrência de pausa; a primeira só registra. Quando passa de
  `fechada` para `aberta`, a pausa vence na hora e o log mostra
  `[bloqueio] promos.link: tunel de volta (proxy aceita conexao); pausa encerrada antes do prazo.`
  A próxima linha da chave é a sonda de sempre (BSV-55): sucesso → `voltou`; falha → nova pausa, e só outra virada
  `fechada` → `aberta` antecipa de novo. Porta sempre aberta (o redirect falhou por `bloqueado` ou o PC está sem
  internet) não tem virada: a pausa dura o prazo, sem sonda a cada 3 min.
- **Janela noturna:** a sonda roda só nas varreduras, no ritmo da janela.
- Não toca no banco nem no navegador; o valor de `proxy` nunca vai para o log.
- **Dormir o PC continua parando o `promos.link`** enquanto ele dorme: a sonda só encurta a espera depois que o
  `tunel_residencial.ps1` reconecta.

## Fotos da Amazon: dois formatos de galeria (BSV-78)

Em 15/12/2026, das 12:02 em diante, todas as ofertas da Amazon saíram `ok` sem foto (o site mostrava o placeholder
da área). Logada, a Amazon serve uma galeria nova (teste A/B, `AIweblab` nas URLs) sem `data-a-dynamic-image`. Sair
da conta não serve: o link de afiliado (SiteStripe) precisa da sessão. A `AmazonStore` aceita os dois formatos,
nesta ordem:

1. **de antes**: `#imageBlock [data-a-dynamic-image]`, a maior resolução do JSON (sem mudança);
2. **galeria nova**, só se o primeiro não achar nenhum elemento: `#imageBlock img.media-block-image-tag`, em ordem
   de `data-mb-pv-slot-index`, com a URL do `src` (só `http(s)`; `data:`, vazio e relativo saem).
   `normalizar_url_imagem` tira o recorte (`.../I/61ZAwjio00L._AC_AIweblab…_PQ60_.jpg` → `.../I/61ZAwjio00L.jpg`).
   Nunca entram as miniaturas dos `<button>` (foto de 40 px e o vídeo) nem o `data-old-hires` (caminho
   `/images/W/…`, pode vir AVIF).

Download, deduplicação, marca d'água e publicação são os de sempre (`core/base_store._baixar_urls`). A Amazon pode
virar o A/B para qualquer lado: os dois formatos ficam. Recortes dos dois em
`tools/tests/fixtures/web/amazon_galeria_*.html`.

### Aviso de captura sem foto

Vale para as lojas que baixam fotos (Amazon, Mercado Livre, Shopee pelo navegador ou pela API;
`avisar_sem_foto = True` na store). A `schemaorg` fica de fora porque é genérica.

- Captura `ok` que termina com **0 arquivos** em `destino/img/<captura>/` → a linha de log ganha `| fotos=0`
  (ex.: `... | status=ok | oracle=ok | produto=901 | fotos=0 |  12.3s`). Com foto, a linha fica como antes.
- **5 capturas `ok` seguidas** da mesma loja sem foto → Telegram (bloco `alerta`):
  `Robo das lojas: amazon: 5 capturas ok seguidas sem nenhuma foto (ultima: oferta 78942). O site mostra o placeholder; seletor da galeria mudou?`
- Um aviso por ocorrência; lembrete a cada 6 h enquanto continuar
  (`Robo das lojas: amazon: continua sem foto ha 6 h (12 captura(s) ok sem foto nesta ocorrencia, ultima: oferta 79010).`);
  na primeira captura `ok` com foto: `Robo das lojas: amazon: fotos voltaram (N captura(s) sem foto nesta ocorrencia).`
- Uma captura com foto zera a contagem. Erro (`'9'`) e linha retida não contam nem zeram. Cada loja tem o seu
  contador.
- Estado em memória (`core/sem_foto.py`), como a pausa: reiniciar o robô zera; o próximo bloco de 5 avisa de novo.

### Recuperar ofertas sem foto (roteiro de 15/12)

`programas_ajuste/backfill_imagens_faltantes.py --ids <arquivo>` reabre a página de cada id, baixa a galeria para
`destino/img/<ID>/` e publica a 1ª foto no site (só onde o site ainda não tem imagem, salvo grupos
`usa_imagem_loja`). Na inst1:

1. Gerar a lista (um id por linha) com o `SELECT` abaixo. Em `OFERTA`, `DS_LOJA` vem como `Amazon`: sem o
   `UPPER` a consulta não acha nada. Deixar na lista só os ids sem imagem no site
   (`https://besave.com.br/img/ofertas/<ID>.webp` diferente de 200): com `--ids` o script recaptura todos.
   ```sql
   SELECT O.ID_OFERTA FROM BESAVE.OFERTA O
    WHERE UPPER(O.DS_LOJA) = 'AMAZON' AND O.ID_OFERTA >= 78858
      AND O.DT_OFERTA >= TO_DATE('2026-12-15','YYYY-MM-DD') ORDER BY 1;
   ```
   e gravar em `destino/log/ids_bsv78.txt`.
2. `--dry-run`, de `tools/capture-store-pages/`: só lê o banco e conta os alvos (não abre o navegador), então roda
   com o robô ligado:
   `.venv/bin/python programas_ajuste/backfill_imagens_faltantes.py --ids destino/log/ids_bsv78.txt --dry-run`
3. Em lotes, cada um com o robô parado (o script usa o mesmo perfil do navegador), na tela do VNC `:1` (o navegador
   abre com janela e o script pode pedir para resolver um captcha). Os ids feitos ficam em
   `conf/backfill_imagens_faltantes_feitas.json`, então cada lote segue de onde o anterior parou:
   ```sh
   systemctl --user stop besave-captura-lojas
   DISPLAY=:1 .venv/bin/python programas_ajuste/backfill_imagens_faltantes.py --ids destino/log/ids_bsv78.txt --lote 26
   systemctl --user start besave-captura-lojas
   ```
   Em 16/12, 26 ofertas da Amazon levaram cerca de 18 min.

Com `--ids` o script **recaptura os dados** de todos os ids da lista (mesmo os que já têm foto no site) e, se o
preço da página ficou menor que `OFERTA.VL_PRECO_POR`, grava o preço novo e zera `DT_PUBLICACAO_SITE` (ver o
cabeçalho do script). A foto só é publicada onde falta. Ofertas já recapturadas ficam em
`conf/backfill_imagens_faltantes_feitas.json` e não repetem (`--refazer` para repetir).

## Público novo exige o `CHECK` do banco (BSV-80)

`core/classificador.PUBLICOS_VALIDOS` e o `CK_PRODUTO_PUBLICO` de `BESAVE.PRODUTO_PUBLICO` andam juntos: **valor
novo em `PUBLICOS_VALIDOS` exige o `ALTER` da constraint na mesma PR** (e `sql/CREATE_TABLE_PRODUTO_PUBLICO.sql`
atualizado). Sem ele, `gravar_classificacao` falha com `ORA-02290`, a transação volta inteira (some
`PRODUTO_COMUNIDADE` também) e o log mostra `[produtos] falha ao gravar PRODUTO_COMUNIDADE/PRODUTO_PUBLICO (<id>)`.
O teste `tools/tests/test_bsv80_lojas.py` compara o `CHECK` do `CREATE TABLE` com `PUBLICOS_VALIDOS`.

### Recuperar os produtos sem `PRODUTO_PUBLICO` (roteiro de 22/12, `Infantil`)

Nessa ordem; sem o passo 2 o passo 3 falha nos mesmos produtos (resumo com `0 gravado(s)`).

1. Conferir, de `tools/capture-store-pages/` (só lê; roda com o robô ligado):
   `.venv/bin/python programas_ajuste/classificar_produtos.py --sem-publico --dry-run`
2. O **dono** roda `sql/ALTER_CK_PRODUTO_PUBLICO_INFANTIL.sql` (`SELECT` antes, troca do `CHECK`, `SELECT`
   depois com os 7 valores; rollback comentado no fim).
3. `.venv/bin/python programas_ajuste/classificar_produtos.py --sem-publico` (aceita `--limite N`).

`--sem-publico` pega os produtos sem nenhuma linha em `PRODUTO_PUBLICO`, recalcula as comunidades e grava só as N:N
com o `PRODUTO.DS_PUBLICO` já gravado; não faz `UPDATE` em `PRODUTO`. Público recalculado diferente do gravado é só
mostrado (id) e contado. A última linha é o resumo:
`N produto(s) sem PRODUTO_PUBLICO; G gravado(s); D com publico recalculado diferente do gravado.` Depois do SQL,
`G` tem de ser igual a `N`.
