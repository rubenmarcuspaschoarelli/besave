# BSV-81 · Captura web: 6 rodadas por dia, desconto mínimo e cota por área (Elas primeiro)

**Papel:** Python (só stdlib) · **Pasta:** `tools/capture-web-apoio/` (+ `tools/tests/test_web_*.py` e
`tools/tests/fixtures/web/`) · **Roda em:** PC do dono · **Depende de:** BSV-66, 70, 71 e 72 (em `main`).
CONTRATO §2.3 (áreas); lições 14, 22, 28

## Contexto
A captura web (BSV-66) roda no PC do dono às 08:00, 12:00 e 17:00 e grava ~50 ofertas por rodada na
`BESAVE.OFERTA_FILA_CAPTURA`, só do Pelando e do Pechinchou. O Promobit está desligado no `config.json` desde o
bloqueio de IP de 30/11 (BSV-70). Medido em 21–23/12: rodadas com 48–54 gravadas e 33–171 requisições; Pelando
fecha o `teto` (30) só com os menus, Pechinchou chega à `meta` (20) com ajuda do sitemap.

Decisões do dono em 23/12/2026:
- **Sites:** só Pelando e Pechinchou; o Promobit continua desligado e fora deste ticket.
- **Onde:** continua no PC (IP residencial). Rodada perdida com o PC dormindo é aceita, como no túnel.
- **Horários:** 6 rodadas fixas: **08:00, 10:00, 12:00, 15:00, 17:00 e 20:00**.
- **Desconto mínimo:** **15%** quando o site mostra o preço "de"; oferta **sem** preço "de" **passa** (o robô das
  lojas confere o preço real depois). No Pelando a lista não traz o preço "de", então o Pelando passa inteiro.
- **Cota por área:** **Elas 30%**, cada uma das outras áreas com categoria no site **5%**; o resto é livre.

Hoje a área só é conhecida depois, no robô das lojas (`DS_COMUNIDADE`, classificador). A captura não tem área; o
que ela tem é **de onde veio** a oferta: o menu de categoria do Pelando (`/c/para-elas` …) e a categoria do item no
Pechinchou (`props.pageProps.promos.results[].subcategory.category.slug`, já presente na fixture
`pechinchou_lista.html`; `category.slug` no topo do item é aceito e vence, se existir).
Essa é a **área da captura**: serve só para a cota e o log. Não vai para o banco e não substitui o classificador.

## Saídas
1. **Horários.** `agendar.ps1` passa a ter como padrão `08:00, 10:00, 12:00, 15:00, 17:00, 20:00`. O limite de
   30 min da tarefa e o `prazo_rodada_min` (25) não mudam. README e `-Mostrar` com os horários novos.
2. **Desconto mínimo.**
   - Chave `desconto_min_pct` (padrão **15**; inteiro 0..90; `0` desliga). Valor inválido = padrão com WARN, como as
     outras chaves.
   - Desconto = `round((1 - por/de) * 100)` sobre os `Decimal` da oferta (reais), a mesma conta do CONTRATO §3. Só existe quando o site
     dá `de` e `de > por` (a regra `_preco_de` de hoje já zera o `de` inválido).
   - Desconto abaixo do mínimo → descarte **`desconto_baixo`**, permanente (entra no `vistas.json` como os outros
     descartes permanentes, BSV-71 Saída 3).
   - Sem `de` → passa, sem descarte. Pelando: sempre sem `de` (o `discountPercentage` do item **não** é usado; não
     está confirmado o que ele mede).
   - O filtro roda **antes** de qualquer requisição extra da oferta (encurtador, página), junto dos filtros de lista.
3. **Área da captura.**
   - Pelando: a área vem do **menu** de onde a oferta saiu, por esta tabela (padrão do código e do
     `config.example.json`, chave `areas_menu` por site):

     | menu | área |
     |---|---|
     | `/c/para-elas` | `ELAS` |
     | `/c/para-minha-familia` | `FAMILIA` |
     | `/c/para-meu-lar` | `MEU_LAR` |
     | `/c/cultura` | `CULTURA` |
     | `/c/tech-lover` | `TECH` |
     | `/c/esporte-e-vida` | `ESPORTE_VIDA` |
     | `/c/para-eles` | `ELES` |

     Menus gerais (`/recentes`, `/mais-baratos`, `/mais-quentes`) e o sitemap → sem área.
   - Pechinchou: a área vem do `subcategory.category.slug` do item (ou do `category.slug`, que vence se existir),
     pela chave `areas_categoria`. Padrão inicial:
     `moda-beleza-e-perfumaria → ELAS`, `eletronicos → TECH`, `ar-e-ventilacao → MEU_LAR`. Slug sem mapeamento
     → sem área. **O agente não inventa o resto da tabela:** baixa uma vez as 5 listas do Pechinchou (com a pausa de
     `pausa_s`), lista os `subcategory.category.slug` e `name` que aparecem e põe a lista no resumo da PR com a área que propõe;
     só os três acima entram no padrão. O dono completa no `config.json`.
   - Valores de área = enum `Area` do CONTRATO §2.3. Valor fora do enum no config → chave inteira cai no padrão com
     WARN.
   - **Teto do Pelando: 40** (`sites.PELANDO.teto`; decisão do dono de 23/12/2026). Com 30, as reservas de área
     da fase A (Elas 21 + 4 por área) fechavam o site antes da fase B, e os menus gerais (`/recentes`,
     `/mais-baratos`, `/mais-quentes`, ~9,5 gravadas por rodada) ficavam sem vaga. O `teto_rodada` continua 70.
4. **Cota por área** (chave `cota_area_pct`, padrão `{"ELAS": 30, "_outras": 5}`).
   - **Reserva** de cada área = `ceil(pct × teto_rodada / 100)`. Com `teto_rodada` 70: Elas **21**; cada outra área
     que tiver fonte nesta rodada (menu de categoria ou slug mapeado) **4**. `_outras` vale para toda área do
     `areas_menu`/`areas_categoria` que não tem chave própria.
   - **Fase A (reserva):** antes do rodízio de hoje, a rodada percorre em rodízio **só os menus de categoria** do
     Pelando, na ordem Elas primeiro e depois a ordem do config, até cada área ter a reserva cheia ou a fonte
     esgotada. No Pechinchou, que não tem menu por área no config (menu de categoria do site fica fora deste ticket), a fase A não existe: as ofertas dele contam para a área do
     item quando chegam na fase B. Menu de área com reserva cheia sai da fase A **sem perder a posição** (`pos`) e
     continua na fase B de onde parou.
   - Na fase A, `por_menu` vale **o maior entre `por_menu` e a reserva da área** (para Elas caber em um menu só, 21
     > 10). O `teto` do site e o `teto_rodada` continuam valendo.
   - **Fase B:** o rodízio de hoje (BSV-66/71), sem mudança, com o que sobrou do `teto` do site e do
     `teto_rodada`. Toda gravada da fase B também conta para a área da captura, se tiver.
   - A cota não descarta oferta: nenhuma oferta é recusada por "área cheia". Ela só muda **a ordem** em que os menus
     são lidos.
5. **Linha da área.** Ao fim da rodada, uma linha INFO:
   `[area] ELAS=21/21 (36%) TECH=5/4 MEU_LAR=4/4 … sem_area=17 total=58` — gravadas/reserva por área, o percentual
   de Elas sobre o total gravado, `sem_area` e o total. Área com reserva não cheia e fonte esgotada sai como
   `FAMILIA=2/4!`. Não manda Telegram (a mensagem da rodada continua só para problema). Slugs do Pechinchou sem
   mapeamento numa linha DEBUG `[area] sem_mapa: slug(n), …`.
6. **Config e README.** `config.example.json` com `desconto_min_pct`, `cota_area_pct`, `areas_menu` (Pelando) e
   `areas_categoria` (Pechinchou). README: as 6 rodadas, o desconto mínimo (o que passa sem `de`), a área da captura
   (não é a área do site), as fases A/B, como ler `[area]`, como completar `areas_categoria`.

## Regras
1. Nenhuma URL nova: os menus, sitemaps e páginas da BSV-71 continuam sendo as únicas URLs; a única exceção é a
   leitura única do Pechinchou da Saída 3, feita pelo agente durante o desenvolvimento, não pelo programa.
2. Nada muda no que é gravado na fila (colunas e valores da BSV-66): a área da captura não vai para o banco.
3. Promobit sem mudança de comportamento (continua com o código de hoje; desligado no config do dono).
4. Sem dependência nova. Testes sem rede, sem banco e com relógio simulado; linha `[area]` comparada inteira
   (lição 14).
5. Limite relativo (30%, 5%) testado com **dois** valores de `teto_rodada` (lição 22).

## Fora de escopo
- Promobit; sites novos; rodar fora do PC.
- Usar `discountPercentage` do Pelando ou baixar a página da oferta só para achar o preço "de".
- Gravar a área da captura no banco ou comparar com `DS_COMUNIDADE` no programa (o teste real compara uma vez, à mão).
- Capacidade do robô das lojas com 6 rodadas: medida no teste real; ticket próprio se a fila não esvaziar.

## Critério de aceite
- Testes, derivados das Saídas:
  - `agendar.ps1 -Mostrar` com os 6 horários, na ordem (comparação do texto inteiro);
  - desconto: `de=100.00, por=85.00` (15%) passa; `de=100.00, por=86.00` (14%) → `desconto_baixo`; sem `de` passa;
    `de <= por` passa (vira sem `de`); `desconto_min_pct: 0` deixa tudo passar; valor inválido → padrão + WARN;
    `desconto_baixo` grava em `vistas.json` e a oferta não gera requisição ao encurtador (contagem comparada);
  - área: menu `/c/para-elas` → `ELAS`; `/recentes` → sem área; Pechinchou `moda-beleza-e-perfumaria` → `ELAS`,
    slug sem mapa → sem área; área fora do enum no config → padrão + WARN;
  - reserva: `teto_rodada` 70 → Elas 21, outras 4; `teto_rodada` 40 → Elas 12, outras 2 (lição 22);
  - fase A: com Elas e Tech disponíveis, as primeiras 21 gravadas do Pelando são de `/c/para-elas` e as 4 seguintes
    de `/c/tech-lover` (ordem das gravações comparada inteira); menu com reserva cheia volta na fase B da posição
    em que parou (nenhuma oferta lida duas vezes, nenhuma pulada);
  - fonte esgotada: `/c/para-elas` com só 8 válidas → `ELAS=8/21!` e a rodada segue para as outras áreas;
  - `teto` do site e `teto_rodada` continuam valendo na fase A;
  - linha `[area]` inteira, com e sem `!`;
  - nada recusado por área: com as reservas cheias, a fase B grava o que a fase B de hoje gravaria (mesma lista
    numa fixture sem menus de categoria).
- Mutantes mínimos (o Verifier acrescenta os seus): desconto com `>` no lugar de `>=`; desconto calculado sobre
  `por` em vez de `de`; sem `de` descartado; reserva com `floor` em vez de `ceil`; reserva sobre o total gravado em
  vez de `teto_rodada`; fase A sem Elas primeiro; menu da fase A voltando do início na fase B; `por_menu` da fase A
  sem o máximo com a reserva.
- `pytest` e `ruff check` do job `tools` verdes.
- **Real (dono, PC, branch da PR; bloqueia o merge)**:
  1. `main.py --simular`: linha `[area]` e a contagem de `desconto_baixo` no resumo;
  2. uma rodada manual: `[area]` e `[meta]`, duração e requisições; nenhum 403/429;
  3. `agendar.ps1` com os horários padrão e `-Mostrar` na evidência; um dia inteiro com as 6 rodadas no log (as que o
     PC dormiu aparecem como perdidas, sem erro);
  4. robô das lojas (inst1), consulta só leitura: a fila de cada rodada esvaziada antes da rodada seguinte; e, para as
     gravadas com área da captura `ELAS`, quantas o classificador pôs em `Elas` (`DS_COMUNIDADE`) — só registro, sem
     meta;
  5. evidência redigida (regra 11): sem caminho com usuário, sem token nem chat_id, sem nome do serviço do banco.

## Definition of done
PR para `develop` com código, `agendar.ps1`, testes, README, `config.example.json`, `validation.md` do Verifier
independente (sensor de discriminação) e evidência redigida. O resumo da PR traz a lista de `subcategory.category.slug` do
Pechinchou com a área proposta (Saída 3) e propõe uma decisão para `docs/DECISOES.md`: 6 rodadas, desconto mínimo de
15% com "sem de passa", cota Elas 30% / outras 5% pela ordem dos menus, sem recusar oferta.
