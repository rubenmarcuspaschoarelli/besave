# BSV-71 · Captura web: pelo menos 20 ofertas por site em cada rodada

**Papel:** Python (só stdlib) · **Pasta:** `tools/capture-web-apoio/` (+ `tools/tests/test_web_*.py`) ·
**Roda em:** PC do dono · **Depende de:** BSV-66 e BSV-70 (em `main`). Lições 14, 28

## Contexto
Meta do dono: **pelo menos 20 ofertas gravadas por site (Pelando e Pechinchou) em cada rodada**. `loja_fora`
não conta, porque só a gravada conta. Hoje cada site fica entre 3 e 13 por rodada: 18 gravadas no total às 10:47 e
às 12:03 de 01/12. O Promobit continua desligado e fora desta meta (BSV-70).

Medições de 01/12 (`urllib`, mesmo `User-Agent` do programa):
- **A lista cobre pouco tempo.** `/recentes` mostra as últimas 20: ~1 h no Pelando e ~20 min no Pechinchou. Entre
  duas rodadas (4–5 h), quase tudo passa sem ser visto.
- **Não há página 2 no HTML.** `?page=2`, `?after=<cursor>` e `?cursor=` devolvem a mesma lista no Pelando.
  No Pechinchou, `?page=2` devolve a mesma lista, `/recentes/2` dá 404 e a próxima página só existe em `/api/*`,
  que é proibido (BSV-66, regra 2).
- **Os sitemaps de ofertas recentes cobrem a janela inteira.** Os dois sites declaram esses sitemaps no
  `robots.txt`:
  - Pelando `sitemaps/promotions_recent.xml`: 253 `/d/<slug>` com `lastmod`, 180 delas das últimas 5 h;
  - Pechinchou `sitemap/last-offers.xml`: 200 `/oferta/<slug>`, sem `lastmod`.
  - A página de cada oferta traz o mesmo JSON da lista. No Pelando é a ilha Astro com a prop `deal`
    (`sourceUrl`, `price`, `createdAt`…); no Pechinchou é `__NEXT_DATA__` → `props.pageProps.promo`.
- **Listas novas que o extrator de hoje já lê:**
  - Comunidades do Pelando (`/c/<slug>`, `initialDeals`): de 5 a 20 ofertas cada, 34 candidatas novas nas 8
    comunidades, fora as dos 3 menus.
  - `/lojas/amazon` do Pechinchou: `props.pageProps.products.results`, no mesmo formato de item, com 20 ofertas da
    Amazon da última ~1 h e link direto `amazon.com.br/dp`.
  - `/lojas/mercado-livre` não serve: todos os links são `meli.la`, que levam à vitrine `/social/` (`ml_social`).
    O `ref` da vitrine não traz o produto.
- **Menus que não rendem:**
  - `/mais-pontuados` do Pechinchou gravou 0 em todas as rodadas medidas, por `antiga` e `status`.
  - No Pechinchou, ~10 descartes `ml_social` por menu: o `meli.la` é resolvido de novo a cada rodada antes da
    consulta ao estado local (uma requisição jogada fora por oferta já vista).

## Saídas
1. **Menus.** Padrões e `config.example.json`:

   | site | menus |
   |---|---|
   | Pelando | `/recentes`, `/mais-baratos`, `/mais-quentes`, `/c/para-elas`, `/c/para-minha-familia`, `/c/para-meu-lar`, `/c/cultura`, `/c/tech-lover`, `/c/esporte-e-vida`, `/c/para-eles` |
   | Pechinchou | `/recentes`, `/destaques`, `/menor-preco`, `/pechinchas`, `/lojas/amazon` (sai `/mais-pontuados`) |

   O extrator do Pechinchou aceita a lista em `props.pageProps.promos.results` (menus) **ou** em
   `props.pageProps.products.results` (página de loja), com as mesmas regras por item. As comunidades do Pelando usam
   o extrator de hoje. A fixture de cada formato novo é recortada da página real.
2. **Complemento pelo sitemap** (só Pelando e Pechinchou). Quando o site esgota os menus (todos lidos ou no
   `por_menu`) com menos gravadas que a `meta`, ele continua no rodízio pelo sitemap:
   - Sitemap baixado **uma vez** por rodada, só quando o site entra no complemento.
   - Ordem no Pelando: `lastmod` decrescente, e entrada com `lastmod` mais velho que `idade_max_horas` sai sem
     requisição. Ordem no Pechinchou: a ordem do arquivo.
   - Entrada cujo slug está no estado local (Saída 3) ou já foi lido na rodada é pulada **sem requisição**.
   - As outras: GET da página da oferta, extrator de página, os **mesmos filtros** de hoje (Saída 3 da BSV-66) e a
     gravação. Uma oferta por turno, como nos menus.
   - **Extratores de página** (fixtures reais em `tools/tests/fixtures/web/`):
     - Pelando: a ilha Astro com a prop `deal`, desembrulhada pela serialização do Astro até o objeto. Campos e
       regras iguais aos do item de `initialDeals`.
     - Pechinchou: `__NEXT_DATA__` → `props.pageProps.promo`, com campos e regras iguais aos do item da lista.
   - **Página sem o dado:** descarte `pagina_sem_dado`, não permanente. Três seguidas no mesmo site encerram o
     complemento desse site com o problema `estrutura mudou em sitemap` (Saída 7 da BSV-66).
   - **Página com 404:** descarte `sem_pagina`, permanente.
   - **Limite:** `complemento_max` (padrão **60**) páginas de oferta por site e por rodada. O complemento acaba na
     `meta`, no `complemento_max`, no `teto` do site ou no fim do sitemap, o que vier primeiro.
   - **No resumo** o complemento é um menu de rótulo `sitemap`. `lidas` = páginas baixadas, e as linhas puladas sem
     requisição não contam.
   - 403/429 numa página de oferta ou no sitemap = bloqueio do site, como num menu (para na rodada, avisa, pausa da
     BSV-70).
3. **Estado local por slug.**
   - Todo descarte permanente e toda gravada do Pelando e do Pechinchou gravam também `<SITE>:slug:<slug>` no
     `vistas.json`, venha a oferta de menu ou do sitemap, com os mesmos 7 dias.
   - Slug do Pelando: campo `slug` do próprio item ou da `deal`, não o de `store`. Slug do Pechinchou: o que já
     compõe o id.
   - Item sem slug grava só a chave de hoje.
4. **Estado local antes do encurtador.** No Pelando e no Pechinchou, a consulta `vista_local` passa a vir
   **antes** de resolver o encurtador, poupando a requisição. No Promobit nada muda: a consulta já vem antes do
   redirect.
5. **Cotas.**
   - `meta` por site (padrão **20** para Pelando e Pechinchou; ausente = sem complemento, como no Promobit).
   - `teto` do Pelando e do Pechinchou **30**, porque menus que rendem bem podem passar da meta.
   - `por_menu` **10** (era 5) e `teto_rodada` **70** (era 30).
   - O rodízio entre sites e menus não muda. Valor inválido = padrão com WARN, como as outras chaves.
6. **Linha da meta.** Ao fim da rodada, uma linha por site com `meta`:
   `[meta] Pelando: gravadas=18 meta=20 (menus=12, sitemap=6; paginas=41/60)`. Abaixo da meta, a mesma linha sai
   como WARN com `; abaixo da meta` no fim. Não manda Telegram: a mensagem da rodada continua só para problema.
7. **Tempo.** A pausa de `pausa_s` vale entre **todas** as requisições, inclusive sitemap e páginas. Estimativa:
   ~150 requisições, ou ~12 min. O limite da tarefa (30 min) não muda. O README traz o tempo medido no teste real.
8. **Config e README.**
   - `config.example.json` com os menus da Saída 1, `meta`, `teto`, `complemento_max` e `sitemap` por site (URL do
     sitemap; ausente = sem complemento), e `por_menu`/`teto_rodada` novos.
   - README: o complemento, como ler `[meta]` e o resumo `sitemap`. Também o que fazer com
     `estrutura mudou em sitemap`: atualizar a fixture da página e o extrator.

## Regras
1. Nenhuma requisição a `/api/*`, a parâmetro de paginação nem a URL fora da Saída 1 e dos dois sitemaps e das páginas
   `/d/<slug>` (Pelando) e `/oferta/<slug>` (Pechinchou) que eles listam.
2. Sem retry além do de hoje (uma repetição em timeout/5xx), sem troca de `user_agent` e sem navegador.
3. Promobit sem mudança de comportamento: sem `meta`, sem `sitemap`, teto 4 (BSV-70).
4. Sem dependência nova (XML com a stdlib). Teste de linha e de mensagem compara o texto inteiro (lição 14).
5. Testes sem rede, sem banco e com relógio simulado.

## Fora de escopo
- Promobit; horários do agendamento; `/lojas/mercado-livre` e qualquer outra forma de tirar o produto da vitrine
  `/social/`.
- Capacidade do robô das lojas (inst1): medida no teste real, ticket próprio se a fila não esvaziar.

## Critério de aceite
- Testes, derivados das Saídas:
  - extrator do Pechinchou na fixture de `/lojas/amazon` (`products.results`) e de menu (`promos.results`); extrator de
    página dos dois sites nas fixtures reais; página sem o dado → `pagina_sem_dado`;
  - complemento:
    - não roda com a meta atingida nos menus (zero requisição ao sitemap);
    - roda abaixo dela e para exatamente na meta;
    - para no `complemento_max` (60 páginas e não 61);
    - para no fim do sitemap;
    - ordem por `lastmod` no Pelando e do arquivo no Pechinchou;
    - entrada mais velha que `idade_max_horas` e slug já visto → pulados sem requisição (contagem de requisições
      comparada);
  - 3 `pagina_sem_dado` seguidas → complemento encerrado e problema `estrutura mudou em sitemap` na mensagem inteira;
    2 seguidas e uma boa → continua;
  - `vistas.json` com `<SITE>:slug:<slug>` depois de gravada e de descarte permanente; `pagina_sem_dado` não grava;
  - `vista_local` antes do encurtador: oferta já vista com `meli.la` → zero requisições ao encurtador;
  - cotas: `por_menu` 10, `teto` 30 por site, `teto_rodada` 70, ordem das gravações comparada inteira;
  - linha `[meta]` inteira, nos dois casos (atingida e abaixo da meta);
  - 429 numa página do sitemap → site parado, pausa gravada (BSV-70), `nao_avaliadas` fechando a conta;
  - mutantes: complemento sem checar a meta; `complemento_max` com `>` no lugar de `>=`; sitemap do Pelando sem
    ordenar; slug visto sem pular; `vista_local` de volta depois do encurtador; `pagina_sem_dado` contada como
    permanente; contador de falhas seguidas sem zerar na página boa.
- `pytest` e `ruff check` do job `tools` verdes.
- **Real (dono, PC, branch da PR; bloqueia o merge)**:
  1. uma rodada manual: Pelando e Pechinchou com `gravadas >= 20` na linha `[meta]`, ou com o motivo do fim do
     complemento na evidência (sitemap esgotado ou `complemento_max`); duração da rodada e total de requisições;
     nenhum 403/429;
  2. robô das lojas (inst1): a fila da rodada esvaziada antes da rodada seguinte, com a contagem por `ST_CAPTURA`
     (consulta só leitura);
  3. a rodada agendada seguinte com a branch: a linha `[meta]` dos dois sites;
  4. evidência redigida (regra 11): sem caminho com usuário, sem perfil da vitrine `/social/`.

## Definition of done
PR para `develop` com código, fixtures, testes, README, `config.example.json`, `validation.md` do Verifier independente
(sensor de discriminação) e evidência redigida. O resumo da PR propõe uma decisão para `docs/DECISOES.md`: meta de 20 por
site, complemento pelo sitemap com limite de 60 páginas, menus novos.
