# BSV-78 — execução real na inst1 (16/12/2026)

Feita pelo arquiteto, cada passo com ordem do dono. Horários em Brasília. Redigido (regra 11): o nome do serviço do
banco virou `REDACTED`; sem URL de afiliado, IP, conta, token ou chat_id.

## Passo 1 — robô em `develop` com a BSV-78

- Clone da inst1 avançado por fast-forward para `develop` 6d0cf92 (merge da #176).
- `conf/config.json`: `600 besave:besave` antes e depois; só `besave-captura-lojas` reiniciado; os dois robôs `active`.
- Início sem WARN nem Traceback:
  ```
  [oracle] Conectado (thick) em REDACTED.
  [afiliados] 3 loja(s) com afiliado ativo: amazon, mercadolivre, shopee.
  ```

## Passo 2 — próxima oferta da Amazon com foto

```
[16/12 10:09:39] linha 79161 | loja=amazon        | status=ok | oracle=ok | produto=1910 | imgs_produto=6 | img_oferta=ok | oferta=publicada | afiliado=ok |  82.4s (...)
```
Sem `| fotos=0`. Às 10:15 `GET https://besave.com.br/img/ofertas/79161.webp` → `200 image/webp` (25 KB).
Mercado Livre (79160, `imgs_produto=5`) e Shopee pela API (79159, `imgs_produto=1`) seguiram com foto.

## Passo 3 — ofertas de 15/12

**Lista.** O `SELECT` da spec com `DS_LOJA = 'AMAZON'` devolveu 0 linhas: em `OFERTA` o valor é `Amazon`. Com
`UPPER(DS_LOJA)`: 142 ofertas da Amazon a partir de 78858 com `DT_OFERTA >= 15/12`; 107 sem imagem no site
(HEAD em `img/ofertas/<ID>.webp`), de 78858 a 79075, incluindo 78898, 78926, 78932 e 78942. Só essas 107 foram para
`destino/log/ids_bsv78.txt` (com `--ids` o script recaptura todos os ids da lista).

**Envio ao canal.** `ENVIO_TELEGRAM` tem `UNIQUE (ID_CANAL, ID_OFERTA)`: oferta republicada não volta ao canal.

**Dry-run** (robô ligado; só lê o banco):
```
103 oferta(s) alvo:
    103  amazon        sem_foto_local
```
As 4 restantes da lista estão com `ST_ATIVO = 0` (o script só pega ativas).

**Execução**, 4 lotes com `--lote 26`, robô parado durante cada lote e religado no fim, sem captcha:

| lote | início–fim | ofertas | resumo |
|---|---|---|---|
| 1 | 10:39–10:57 | 79075 … 79038 | `{'img_site=ok': 26}` |
| 2 | 11:40–11:59 | 26 | `{'img_site=ok': 26}` |
| 3 | 12:02–12:19 | 26 | `{'img_site=ok': 26}` |
| 4 | 12:21–12:40 | 25 | `{'img_site=ok': 25}` |

`config.json` em `600 besave:besave` antes e depois de cada lote; `besave-captura-lojas` e `besave-captura-whatsapp`
`active` ao fim de cada um.

Preço menor na página em 8 ofertas (gravado em `VL_PRECO_POR`, `DT_PUBLICACAO_SITE` zerada, a oferta volta ao topo):
79040, 78942, 78929, 78896 (464,00 → 322,05), 78890, 78884, 78882, 78868. Nas demais o preço ficou igual ou subiu
(o script não grava preço maior).

Exemplo de linha:
```
[16/12 11:53:08] 18/26 78942 amazon: fotos=6 | dados=ok | produto=25637 | oferta=publicada | preco 88.87 -> 88.86 BAIXOU: VL_PRECO_POR atualizado, DT_PUBLICACAO_SITE=NULL | img_site=ok | imgs_produto=6 (40s)
```

**Site** depois do ciclo do worker: `img/ofertas/{78898,78926,78932,78942,79075}.webp` → 200.

## Achado fora do escopo

`ORA-02290 CK_PRODUTO_PUBLICO` ao gravar `PRODUTO_COMUNIDADE/PRODUTO_PUBLICO` dos produtos 25641, 13719 e 25581
(ofertas 78947, 78944 e 78864). Já acontecia no robô normal (6 vezes no `main_monitorar.log`, mesmos produtos). A
oferta e a foto foram gravadas. Ticket à parte.
