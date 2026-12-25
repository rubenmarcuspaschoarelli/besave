# Captura web de apoio (BSV-66)

Programa auxiliar que roda no **PC do dono** (Windows, IP residencial). Lê três sites de ofertas
(Pelando, Promobit, Pechinchou) e põe na `BESAVE.OFERTA_FILA_CAPTURA` algumas ofertas de Amazon, Mercado Livre
e Shopee, como uma linha do WhatsApp (`DS_TIPO_ORIGEM = 'CAPTURA WEB'`). O robô das lojas faz o resto: abre a
página da loja, cadastra produto e imagem, gera o **nosso** link de afiliado e aplica as regras de sempre.
Serve de complemento e de reserva quando o WhatsApp cai.

- Sem navegador: as ofertas vêm do JSON dentro do HTML da lista (`urllib`). Uma requisição por menu; no
  Promobit, mais uma por oferta escolhida (`/Redirect/to/{id}/`). Nada de `/api/*`.
- Pausa aleatória de 3–6 s entre todas as requisições; 403/429 para o site na rodada e grava pausa em `estado/pausas.json` (ver §Pausa automática após bloqueio).
- Grava só a URL **limpa** da loja (`/dp/{ASIN}`, ML sem query, `/product/{shop}/{item}`): marca de afiliado
  de terceiro (`tag=`, `matt_`, `utm_`...) nunca vai para o banco nem para o log.
- Cotas: até 10 por menu, 40 no Pelando e 30 no Pechinchou por site, e 70 por rodada, em rodízio entre os sites.
- Desconto mínimo de 15% quando o site mostra o preço "de"; reserva de leitura por área (Elas 30%, outras 5%).
  Ver §Desconto mínimo e área da captura (BSV-81).
- Meta por site (Pelando/Pechinchou): se os menus não atingirem a meta (padrão 20), o complemento baixa
  páginas individuais do sitemap do site até completar ou esgotar `complemento_max` (padrão 60) páginas.
- Pula oferta já vista: estado local de 7 dias (`estado/vistas.json`), mesma rodada, mesmo produto na fila
  (24 h) ou numa oferta ativa com preço igual ou menor, mesmo título na fila (24 h, mesma loja, preço ±1%).
  Mais barata que a publicada **entra** (a duplicidade do robô das lojas desativa a mais cara).

## Instalação (Windows)

Python 3.11 ou mais novo. Na pasta `tools\capture-web-apoio`:

```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
copy conf\config.example.json conf\config.json
```

Edite `conf\config.json` (fora do git). Bloco `db`: o Autonomous Database (AD-100) em modo **thin**, que
dispensa o Instant Client:

| chave | valor |
|---|---|
| `modo` | `"thin"` |
| `config_dir` | pasta do wallet (`tnsnames.ora`, `ewallet.pem`), a mesma que os robôs usam |
| `dsn` | `"bsvdb_tp"` (alias do `tnsnames.ora`) |
| `usuario` | `"BESAVE_WEB"` |
| `wallet_senha` | senha do wallet escolhida no download; vazio se o `ewallet.pem` não tiver senha |

Alternativa, só se o thin não conectar: `"modo": "thick"` com `instant_client_dir` apontando para um
Instant Client 19c ou mais novo (o thick lê o `cwallet.sso` da mesma `config_dir` e ignora `wallet_senha`).
O XE local não é mais usado.

Bloco `alerta` com o mesmo bot/chat do robô das lojas (vazio = só log). A senha do usuário fica de
preferência na variável `BESAVE_WEB_SENHA` (vence a do arquivo):

```powershell
[Environment]::SetEnvironmentVariable('BESAVE_WEB_SENHA', '<senha>', 'User')
```

Chave inválida no `config.json` cai no padrão com WARN no log.

### Usuário do banco

Uma vez, como ADMIN: `sql\bsv-66-usuario.sql` (pede a senha na variável `&senha`). Cria `BESAVE_WEB` com
`CREATE SESSION`, `SELECT, INSERT` na fila e `SELECT` em `OFERTA`. Reversão comentada no fim do arquivo.

## Uso

```powershell
.\.venv\Scripts\python main.py --simular   # lê, filtra e mostra o que gravaria; não grava nem muda o estado
.\.venv\Scripts\python main.py             # uma rodada agora
```

No `--simular` as consultas de "já vista" no banco rodam (só leitura); sem banco, elas são puladas com WARN.

**Atenção:** o `--simular` também chama o `/Redirect/to/{id}/` do Promobit (a cada 60 s, até `redirect_max`),
que conta no limite de IP do site — se rodar `--simular` e uma rodada real logo depois, o Promobit pode
bloquear. Não rode os dois em sequência sem esperar o intervalo de pausa (`pausa_bloqueio_horas`, padrão 12 h).
Uma rodada por vez: a segunda instância sai com código 2. Saída 1 = banco fora do ar.

### Agendamento

```powershell
powershell -ExecutionPolicy Bypass -File .\agendar.ps1            # 08:00, 10:00, 12:00, 15:00, 17:00 e 20:00
powershell -ExecutionPolicy Bypass -File .\agendar.ps1 -Horarios 09:00,18:00
powershell -ExecutionPolicy Bypass -File .\agendar.ps1 -Mostrar   # só mostra o que registraria
powershell -ExecutionPolicy Bypass -File .\agendar.ps1 --remover
```

Tarefa `besave-captura-web`: usuário atual, só quando logado, sem "executar assim que possível" (PC desligado
no horário = rodada perdida), sem repetição, limite de 30 min. Usa `.venv\Scripts\python.exe` (ou `-Python`).
Seis rodadas por dia desde a BSV-81; rodada perdida com o PC dormindo é aceita. Depois de mudar os horários,
rode `agendar.ps1` de novo (o `-Force` substitui a tarefa) e confira com `-Mostrar`.

## Pausa automática após bloqueio (BSV-70)

Em 30/11/2026 o Promobit bloqueou o IP residencial após ~30 redirects em ~10 min. Para evitar repetição,
o programa agora:

- Chama `/Redirect/to/{id}/` **no máximo `redirect_max` vezes por rodada** (padrão 6), com intervalo mínimo
  de `intervalo_redirect_s` entre as chamadas (padrão 60 s).
- Ao receber **403 ou 429** de qualquer requisição a um site, grava `estado/pausas.json` com o horário de
  fim da pausa (`pausa_bloqueio_horas`, padrão 12 h). As rodadas seguintes pulam o site até lá e mostram
  no log: `Promobit em pausa ate DD/MM HH:MM (Brasilia) por bloqueio; site pulado.`

**Para reativar antes do fim da pausa:** edite `estado/pausas.json` e apague a linha do site (ou o arquivo
todo). A próxima rodada volta a tentar.

**Teto por site (`sites.PROMOBIT.teto`):** limita quantas ofertas o Promobit pode gravar por rodada
(padrão 4). Independente do `redirect_max`: o teto conta gravações, o max conta chamadas ao redirect.

## Complemento pelo sitemap

Quando os menus de Pelando ou Pechinchou não atingem a **meta** de gravações por rodada (padrão 20
para cada), o programa baixa páginas individuais do sitemap do site até completar a meta ou
esgotar `complemento_max` páginas (padrão 60). Uma página por turno, em rodízio com os outros sites.

- Sitemap baixado apenas quando necessário (lazy): se os menus já atingirem a meta, o sitemap não é
  consultado e nenhuma requisição extra é feita.
- Slug já visto no estado local (`estado/vistas.json`) ou na mesma rodada é pulado sem fazer requisição.
- **3 páginas consecutivas sem dado** → o programa emite `estrutura mudou em sitemap` e desativa o
  complemento para aquele site naquela rodada. O que fazer: baixe uma página individual do site
  (ex.: `www.pelando.com.br/oferta/<slug>`), atualize a fixture em `tools/tests/fixtures/web/` e
  o extrator `extrair_pelando_pagina` / `extrair_pechinchou_pagina` em `webapoio/extrair.py`. Duas
  falhas não consecutivas (com uma boa no meio) não disparam o aviso — `_sm_falhas` zera.
- Página 404 no sitemap: slug marcado como permanente no estado local (não tenta de novo nos
  próximos 7 dias).
- 403/429: mesmo comportamento dos menus — pausa automática (`pausa_bloqueio_horas`, padrão 12 h).

## Desconto mínimo e área da captura (BSV-81)

**Desconto mínimo (`desconto_min_pct`, padrão 15; 0..90; `0` desliga).** Desconto = `round((1 - por/de) × 100)`
(meio para cima), a conta do CONTRATO §3, só quando o site dá o preço "de" e `de > por`. Abaixo do mínimo →
descarte `desconto_baixo`, permanente (entra no `vistas.json`). O filtro roda com os filtros de lista, antes de
qualquer requisição extra (encurtador, banco). **Oferta sem "de" passa**: o robô das lojas confere o preço real
depois. No Pelando a lista não traz o "de" (o `discountPercentage` não é usado), então o Pelando passa inteiro.
O Promobit não usa o filtro.

**Área da captura** é **de onde veio** a oferta, não a área do site: serve só para a reserva e o log, não vai
para a fila e não substitui o classificador do robô das lojas (`DS_COMUNIDADE`).

- Pelando: pelo menu, em `sites.PELANDO.areas_menu` (path do menu → área): `/c/para-elas` → `ELAS`,
  `/c/para-minha-familia` → `FAMILIA`, `/c/para-meu-lar` → `MEU_LAR`, `/c/cultura` → `CULTURA`,
  `/c/tech-lover` → `TECH`, `/c/esporte-e-vida` → `ESPORTE_VIDA`, `/c/para-eles` → `ELES`. `/recentes`,
  `/mais-baratos`, `/mais-quentes` e o sitemap ficam sem área.
- Pechinchou: pela categoria do item, em `sites.PECHINCHOU.areas_categoria` (slug → área). O slug vem de
  `subcategory.category.slug` (as listas de 23/12/2026 não trazem `category` no topo; se vier, vence). Padrão:
  `moda-beleza-e-perfumaria` → `ELAS`, `eletronicos` → `TECH`, `ar-e-ventilacao` → `MEU_LAR`. Slug sem mapa →
  sem área.
- Valores = enum `Area` do CONTRATO §2.3 (`TECH`, `PLAYERS`, `MEU_LAR`, `ELAS`, `ELES`, `CULTURA`, `FAMILIA`,
  `PETS`, `ESPORTE_VIDA`, `OUTROS`). Um valor fora do enum derruba a chave inteira para o padrão, com WARN.

**Completar `areas_categoria`:** ligue `log_debug` por um dia e veja a linha `[area] sem_mapa: slug(n), …` (os
slugs das gravadas do Pechinchou sem área, do mais frequente ao menos); acrescente os que fizerem sentido no
`conf/config.json`, mantendo os três do padrão (a chave substitui a tabela inteira).

Bloco do dono para o `conf/config.json` (em `sites.PECHINCHOU`), com as categorias das listas de 23/12/2026; o
padrão do código continua só com os três acima:

```json
"areas_categoria": {
  "moda-beleza-e-perfumaria": "ELAS",
  "eletronicos": "TECH",
  "informatica": "TECH",
  "telefonia": "TECH",
  "ar-e-ventilacao": "MEU_LAR",
  "bebidas": "MEU_LAR",
  "supermercado": "MEU_LAR",
  "eletroportateis": "MEU_LAR",
  "utilidades-domesticas": "MEU_LAR",
  "eletrodomesticos": "MEU_LAR",
  "moveis-e-decoracao": "MEU_LAR",
  "ferramentas-e-casa": "MEU_LAR",
  "cama-mesa-e-banho": "MEU_LAR",
  "esporte-e-lazer": "ESPORTE_VIDA",
  "criancas-e-bebes": "FAMILIA",
  "papelaria-e-escritorio": "CULTURA",
  "livros-e-midias": "CULTURA",
  "automotivo": "ELES",
  "outros": "OUTROS"
}
```

`saude` fica **sem área** de propósito (decisão do dono): mistura suplemento, remédio e aparelho; não é beleza.

**Reserva (`cota_area_pct`, padrão `{"ELAS": 30, "_outras": 5}`).** Reserva da área =
`ceil(pct × teto_rodada / 100)`; com `teto_rodada` 70: Elas 21, cada outra área com fonte nesta rodada (menu
mapeado do Pelando ou slug mapeado do Pechinchou) 4. `_outras` vale para toda área sem chave própria.

- **Fase A:** antes do rodízio, a rodada lê **só os menus de área do Pelando**, área a área — Elas primeiro,
  depois a ordem dos menus no config —, até a reserva encher ou o menu acabar. Nessa fase o `por_menu` vale o
  maior entre `por_menu` e a reserva (Elas cabe num menu só); o `teto` do site e o `teto_rodada` continuam
  valendo. O `teto` do Pelando é 40 (BSV-81, decisão do dono de 23/12/2026): com 30, Elas 21 + 4 por área
  fechavam o site na fase A e os menus gerais (`/recentes`, `/mais-baratos`, `/mais-quentes`) ficavam sem vaga.
  Se as sete reservas encherem (21 + 6 × 4 = 45), a fase A sozinha ainda fecha os 40; na prática os menus de
  área raramente enchem. O Pechinchou não tem fase A: as ofertas dele contam para a área quando chegam na fase B.
- **Fase B:** o rodízio de sempre, com o que sobrou do `teto` e do `teto_rodada`. Cada menu continua da
  posição em que parou na fase A (nenhuma oferta lida duas vezes), e as gravadas da fase A contam no
  `por_menu` (Elas, com 21, não volta). Toda gravada da fase B também conta para a área.
- A cota **não recusa oferta**: só muda a ordem em que os menus são lidos.

## Limites e prazo (BSV-72)

Quatro limites protegem cada rodada contra travadas:

| chave | padrão | o que limita |
|---|---|---|
| `prazo_rodada_min` | 25 min | prazo total da rodada; encerra normalmente antes do limite do agendador (30 min) |
| `http_total_s` | 60 s | prazo total de cada requisição HTTP, além do `timeout` por operação de socket |
| `db.call_timeout_s` | 30 s | timeout de cada chamada ao Oracle (`Connection.call_timeout`) |
| `db.conectar_timeout_s` | 20 s | timeout de abertura da conexão; em modo **thick** não tem efeito no código — configure via `SQLNET.OUTBOUND_CONNECT_TIMEOUT = 20` no `sqlnet.ora` do wallet |

Validação cruzada: se `prazo_rodada_min + http_total_s/60 >= 30`, ambas caem no padrão com WARN.

**Fim pelo prazo:** quando `prazo_rodada_min` é atingido, a rodada para de pedir e de gravar; resumo,
`[meta]`, `vistas.json` e `pausas.json` são gravados normalmente. As ofertas lidas e não avaliadas
entram em `nao_avaliadas`. Mensagem enviada ao Telegram (texto exato, N = gravadas na rodada):

```
Captura web: rodada parou no prazo de 25 min (último passo: http pelando /recentes). Gravadas N oferta(s).
```

**Rodada interrompida por fora:** o arquivo `estado/rodada.em_curso` é criado no início de cada rodada
(não-simular) e apagado no fim normal, inclusive no fim pelo prazo e no `BancoFora`. Se a próxima rodada
encontrar o arquivo, a anterior foi encerrada por fora (tarefa do agendador morta, queda de energia) e
envia ao Telegram:

```
Captura web: a rodada de 04/12 17:00 não terminou (último passo às 17:02:11: http pelando /recentes).
```

Arquivo ilegível → texto com `último passo desconhecido`. **Não apague `rodada.em_curso` manualmente
com uma rodada em curso:** sem ele, uma travada não mostrará o último passo.

**Descarte `banco_timeout`:** estouro do `call_timeout` em `gravar` não repete o INSERT. A oferta
sai como `banco_timeout` (não-permanente: não grava em `estado/vistas.json`). Se o COMMIT já tinha
acontecido, a próxima rodada descarta como `vista_fila` ou `vista_oferta`. Dois `banco_timeout`
seguidos → `BancoFora`.

**`log_debug: true`** em `config.json` escreve uma linha `DEBUG` antes de cada requisição e chamada
ao banco, com tipo, site e rótulo (`http pelando /recentes`, `banco pelando /recentes`). Use ao
investigar uma travada; não deixe ligado em produção.

## Como ler o log

`log\captura_web.log` (rotação diária, 14 dias). No fim de cada rodada, uma linha por site e menu:

```
[resumo] Promobit /: lidas=8 validas=5 gravadas=3 descartes: loja_fora=1, vista_local=1 ids=[41230, 41231, 41233]
[resumo] Promobit /promocoes/recentes/: lidas=12 validas=1 gravadas=0 nao_avaliadas=11 descartes: loja_fora=1 ids=[]
```

`nao_avaliadas` só aparece quando o site parou (403/429 ou `redirect_max` atingido): ofertas lidas que ficaram sem avaliação nessa rodada.

Linha de meta (uma por site com meta configurada, ao fim da rodada):

```
[meta] Pelando: gravadas=22 meta=20 (menus=18, sitemap=4; paginas=4/60)
[meta] Pechinchou: gravadas=14 meta=20 (menus=14, sitemap=0; paginas=0/60; abaixo da meta)
```

`sitemap=N` = ofertas gravadas pelo complemento do sitemap naquela rodada; `paginas=P/max` = páginas
individuais baixadas / limite máximo. A linha sai em WARN quando `gravadas < meta` ("abaixo da meta").

Linha de área (BSV-81, sempre INFO, sem Telegram):

```
[area] ELAS=21/21 (36%) TECH=5/4 MEU_LAR=4/4 FAMILIA=2/4! sem_area=26 total=58
```

`ÁREA=gravadas/reserva`, só das áreas com fonte nesta rodada, Elas primeiro; `(36%)` = Elas sobre o total
gravado; `!` = reserva não cheia **e** fonte esgotada: os menus da área foram lidos até a última oferta (para
slug do Pechinchou, os menus dele no fim e o complemento do sitemap lido até o fim; `meta` cheia é cota, não fim). Sem `!` e abaixo da reserva = a
fonte ainda tinha oferta e a rodada parou antes (`teto` do site, `teto_rodada`, prazo, bloqueio ou pausa). `sem_area` = gravadas sem área (menus gerais, sitemap do Pelando, slug sem mapa). Com `log_debug`,
`[area] sem_mapa: saude(3), bebidas(1)` lista os slugs do Pechinchou sem área.

Linha de redirect do Promobit (uma por chamada):

```
[promobit] redirect 3255118 (1/6)
```

O segundo número é `redirect_max` configurado. Quando chega a `(6/6)`, o Promobit sai do rodízio nessa rodada e as ofertas restantes entram em `nao_avaliadas`.

| descarte | significado |
|---|---|
| `status`, `tipo`, `oculta`, `tipo_preco`, `preco_texto`, `incompleta` | inválida pela tabela do site (encerrada, cupom sem produto, preço "a partir de"...) |
| `antiga` / `futura` | publicada há mais de `idade_max_horas` (24) / mais de 10 min no futuro |
| `loja_fora`, `url_invalida`, `url_longa` | não é Amazon/ML/Shopee, URL sem produto, URL limpa > 350 |
| `ml_social` | vitrine de afiliado de terceiro no Mercado Livre (`/social/<perfil>`, `/social/<perfil>/lists/<id>`): não é produto |
| `sem_url`, `encurtador_nao_resolvido` | redirect do Promobit sem link; encurtador sem `Location` em 3 saltos |
| `vista_local`, `vista_rodada`, `vista_fila`, `vista_oferta`, `mesmo_titulo` | já vista (os 4 casos) |
| `sem_preco` | preço ausente ou zero |
| `desconto_baixo` | preço "de" do site dá desconto abaixo de `desconto_min_pct` (BSV-81); permanente |
| `banco_timeout` | estouro do `call_timeout` ao gravar; não-permanente (a próxima rodada pode detectar como `vista_fila`/`vista_oferta` se o COMMIT tinha acontecido); dois seguidos → `BancoFora` |
| `erro_banco`, `erro_insert` | erro do banco que não é de conexão; a oferta é tentada na próxima rodada |

## Avisos no Telegram (uma mensagem por rodada, só com problema)

| aviso | o que fazer |
|---|---|
| `<site> estrutura mudou em <menu>` | O site mudou o HTML da lista. Baixe a página de novo, refaça o recorte em `tools/tests/fixtures/web/` (veja o README de lá) e atualize o extrator em `webapoio/extrair.py`. Até lá o site só gera esse aviso. |
| `<site> estrutura mudou em sitemap` | O site mudou o HTML da página individual. Baixe uma oferta (ex.: `pelando.com.br/oferta/<slug>`), atualize a fixture e o extrator `extrair_pelando_pagina` / `extrair_pechinchou_pagina`. O complemento do sitemap fica desativado até a próxima rodada. |
| `<site> bloqueado (HTTP 403/429)` | O site recusou o IP. O programa pausa automaticamente por `pausa_bloqueio_horas` (padrão 12 h). Para reativar antes: edite ou apague `estado/pausas.json`. Se bloquear com frequência, aumente `intervalo_redirect_s` ou reduza `redirect_max` no config (Promobit), ou desligue o site (`sites.<SITE>.habilitado: false`). |
| `<site> sem resposta` | Timeout ou erro 5xx duas vezes. Se repetir, confira a internet do PC e o site no navegador. |
| `banco fora do ar; gravadas N oferta(s) antes da falha` | Confira wallet, senha e rede. As já gravadas ficam; a próxima rodada tenta de novo. |

| `Captura web: rodada parou no prazo de N min (último passo: <passo>). Gravadas N oferta(s).` | Prazo atingido; rodada encerrada normalmente. Para investigar, ligue `log_debug: true` no `config.json`. |
| `Captura web: a rodada de <dd/mm hh:mm> não terminou (último passo às <hh:mm:ss>: <passo>).` | A rodada anterior foi encerrada por fora. Confira o log. `estado/rodada.em_curso` foi criado pela nova rodada. |

Site que leu tudo e não achou oferta válida não gera aviso (só log).
