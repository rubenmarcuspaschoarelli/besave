# BSV-81 — execução real (23–24/12/2026)

Executada pelo arquiteto, com ordem do dono a cada passo. Instalação da captura web no PC do dono, código da
branch da PR #186 (commit `19fa61a`); robô das lojas na inst1 em `main`. Consultas ao Oracle só de leitura
(script temporário, apagado depois). Redigido pela regra 11: nome do serviço do banco → `REDACTED`; caminhos
locais, IPs e URLs de afiliado fora.

## Passos

| # | passo | resultado |
|---|---|---|
| 1 | bloco completo de `areas_categoria` (19 slugs, `saude` sem área) no `config.json` do PC (fora do git) | carregado sem WARN pelo código da branch (teto Pelando 40, 19 áreas, `desconto_min_pct` 15); o código anterior ignora a chave. Backup do arquivo original guardado ao lado, a apagar depois do merge |
| 2 | `--simular` (23→24/12, 00:04) | 60 gravariam em 52 requisições, 4min25s; `desconto_baixo` 11; estado local (`vistas.json`, `pausas.json`) igual antes e depois |
| 3 | rodada manual (24/12, 00:12) | 60 gravadas, 87 requisições, 7min27s; nenhum WARN, ERROR, 403 ou 429 |
| 4 | instalação trocada para a branch; `agendar.ps1` pelo dono | tarefa `besave-captura-web` com 08, 10, 12, 15, 17 e 20 h; último resultado 0 |
| 5 | inst1, só leitura | as 193 ofertas do dia processadas (`ST_CAPTURA = '1'`), nenhuma descartada; 0 pendentes de `CAPTURA WEB` às 20:43 |

## Rodadas de 24/12

As das 08 e 10 h não rodaram: o PC estava suspenso e voltou às 11:01 (evento do Windows). A suspensão é proposital
(decisão do dono), e o `agendar.ps1` registra a tarefa com `StartWhenAvailable` desligado, então horário perdido
não é recuperado depois.

| rodada | início–fim | duração | Pelando | Pechinchou | gravadas | requisições | `desconto_baixo` | avisos |
|---|---|---|---|---|---|---|---|---|
| 0 (manual) | 00:12:39–00:20:06 | 7min27s | 40 | 20 | 60 | 87 | 11 | — |
| 12 h | 12:00:00–12:07:49 | 7min49s | 29 | 20 | 49 | 93 | 3 | — |
| 15 h | 15:00:00–15:16:42 | 16min42s | 20 | 10 | 30 | 208 | 3 | Pechinchou abaixo da meta (60/60 páginas do complemento) |
| 17 h | 17:00:00–17:12:12 | 12min12s | 13 | 20 | 33 | 148 | 1 | Pelando abaixo da meta (60/60) |
| 20 h | 20:00:00–20:12:21 | 12min21s | 3 | 18 | 21 | 153 | 7 | os dois abaixo da meta |
| **total** | | | **105** | **88** | **193** | **689** | **25** | nenhum ERROR, 403 ou 429 |

Linhas `[area]`:

```
00:20 [area] ELAS=7/21 (12%) FAMILIA=5/4 MEU_LAR=17/4 CULTURA=3/4 TECH=8/4 ESPORTE_VIDA=4/4 ELES=2/4 OUTROS=1/4 sem_area=13 total=60
12:07 [area] ELAS=4/21 (8%) FAMILIA=3/4 MEU_LAR=19/4 CULTURA=4/4 TECH=5/4 ESPORTE_VIDA=4/4 ELES=2/4 OUTROS=0/4 sem_area=8 total=49
15:16 [area] ELAS=6/21! (20%) FAMILIA=3/4! MEU_LAR=9/4 CULTURA=0/4! TECH=6/4 ESPORTE_VIDA=1/4! ELES=0/4! OUTROS=0/4! sem_area=5 total=30
17:12 [area] ELAS=2/21 (6%) FAMILIA=0/4 MEU_LAR=10/4 CULTURA=2/4 TECH=2/4 ESPORTE_VIDA=1/4 ELES=1/4 OUTROS=2/4 sem_area=13 total=33
20:12 [area] ELAS=5/21! (24%) FAMILIA=0/4! MEU_LAR=10/4 CULTURA=0/4! TECH=0/4! ESPORTE_VIDA=0/4! ELES=0/4! OUTROS=0/4! sem_area=6 total=21
```

O `!` sai só quando as fontes acabaram (15 h e 20 h: complemento em 60/60 páginas). Às 17 h o Pechinchou bateu a
meta, então a fonte de Elas no Pechinchou não estava esgotada e o `!` não sai (Saída 5 da spec).

## Área da captura comparada com o classificador (`OFERTA.DS_COMUNIDADE`)

Menus de área do Pelando, ids das linhas `[resumo]`:

| menu | gravadas no dia | mesma área no site |
|---|---|---|
| `/c/para-elas` | 16 | 12 (3 em Eles, 1 em Família) |
| `/c/para-minha-familia` | 7 | 4 (3 em Pets) |
| `/c/para-meu-lar` | 25 | 18 |
| `/c/cultura` | 7 | 3 |
| `/c/tech-lover` | 12 | 9 |
| `/c/esporte-e-vida` | 6 | 5 |
| `/c/para-eles` | 4 | 4 |
| **total** | **77** | **55 (71%)** |

**Elas no site:** 19 de 193 (9,8%). Foram 12 do menu Elas do Pelando e 7 do Pechinchou: 3 de `/lojas/amazon`
às 17 h, e as outras de `/menor-preco`, `/recentes`, `/lojas/amazon` e do complemento.

## Conclusões

1. **Teto 40 do Pelando:** só foi o limite na rodada 0, a primeira depois de 12 h sem rodada. Nela os menus
   gerais ainda gravaram 8. Nas outras rodadas, o Pelando parou por falta de oferta nova (`vista_local` domina os
   descartes), não pelo teto. O pior caso (7 reservas cheias = 45) não aconteceu; não é preciso baixar `_outras`
   para 3%.
2. **Desconto mínimo:** 25 descartes `desconto_baixo` no dia, todos do Pechinchou (o Pelando não mostra "de").
3. **Reserva de Elas nunca encheu** (no máximo 7 de 21). A fonte é o limite, não a cota: o menu Elas do Pelando
   tem uma página de 20 ofertas, a maioria já vista, e o Pechinchou não tem menu de beleza no config. Elas fica
   em ~10% do que vai ao site, contra os 30% pedidos.
4. **Sem bloqueio:** 689 requisições no dia, nenhum 403 ou 429; `pausas.json` vazio.
5. **Fila:** nas duas consultas (03:40 e 20:43), toda oferta da captura web já estava processada e nenhuma estava
   pendente.

## Proposta (ticket novo, fora desta PR)

Mais fonte para Elas: ler a 2ª página de `/c/para-elas` do Pelando quando a 1ª não encher a reserva e acrescentar
um menu de beleza do Pechinchou (`moda-beleza-e-perfumaria`) na fase A. Medir com a mesma linha `[area]`.
