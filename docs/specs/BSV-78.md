# BSV-78 · Robô das lojas: fotos da Amazon na galeria nova e aviso de captura sem foto

**Papel:** Python · **Pasta:** `tools/capture-store-pages/` (+ `tools/tests/`, `tools/tests/fixtures/`) ·
**Roda em:** inst1 (`besave-captura-lojas`) · **Depende de:** BSV-55 (aviso), BSV-77 (em `develop`). Lições 14, 29

## Contexto
Em 15/12, das 12:02 em diante, **todas** as ofertas da Amazon saíram sem foto: 65 até as 17:17, todas com `status=ok`
e o site mostrando o placeholder da área (ex.: ofertas 78898, 78926, 78932, 78942). Mercado Livre e Shopee estavam
normais. A última foto da Amazon foi às 09:01; entre 09h e 12h a fila esteve vazia.

Diagnóstico na inst1, na mesma página (`/dp/B07Y5MWJPK`, oferta 78942):

| navegador | `#imageBlock [data-a-dynamic-image]` |
|---|---|
| novo, sem login | 6 |
| cópia do perfil do robô, logado na Amazon | **0** |

Logada, a Amazon serve uma galeria nova (teste A/B dela, `AIweblab` nas URLs). `#imageBlock` existe e tem `<img>`, mas
nenhum elemento traz `data-a-dynamic-image`. Hoje o robô (`stores/amazon.py`, `img_urls_selector`) só conhece esse
atributo: a pasta `destino/img/<ID>/` é criada e fica vazia, e nada é registrado no log. Sair da conta não serve, porque
o link de afiliado (SiteStripe) precisa da sessão.

Estrutura observada na galeria nova (resumida, sem dados da conta):

```html
<div id="imageBlock">
  <!-- miniaturas: botões, com foto pequena e o vídeo; NÃO são a galeria -->
  <button class="a-button-text"><img alt="Product Image" src="https://m.media-amazon.com/images/W/<...>/images/I/41xxxx._SS40_.jpg"></button>
  <button class="a-button-text"><img alt="Product Video" src="..."></button>
  <!-- galeria: uma <img> por foto, em ordem -->
  <img class="a-amazon-image media-block-image-tag a-stretch-horizontal" data-mb-pv-slot-index="0" loading="eager"
       src="https://m.media-amazon.com/images/I/61ZAwjio00L._AC_AIweblab1392912,T4_SF1358,1360_PQ60_.jpg"
       srcset="..." data-old-hires="https://m.media-amazon.com/images/W/<...>/images/I/61ZAwjio00L._AC_SL1500_.jpg">
  <img class="a-amazon-image media-block-image-tag" data-mb-pv-slot-index="1" loading="lazy" src="...61ca2wuUVIL._AC_...jpg" ...>
  <!-- ... até data-mb-pv-slot-index="5" -->
</div>
```

Não existe hoje nada que confira as fotos: a captura é `ok` com título e preço, e a foto é "best-effort". Uma troca de
layout desse tipo passa em silêncio até alguém olhar o site.

## Saídas
1. **Amazon, galeria nova.** A loja Amazon aceita os dois formatos, nesta ordem:
   1. o de hoje, `#imageBlock [data-a-dynamic-image]` (maior resolução do JSON), sem mudança;
   2. se ele não achar nenhum elemento, `#imageBlock img.media-block-image-tag`, em ordem de `data-mb-pv-slot-index`,
      com a URL tirada do `src`. Passa por `normalizar_url_imagem`, que já transforma
      `.../I/61ZAwjio00L._AC_AIweblab1392912,T4_SF1358,1360_PQ60_.jpg` em `.../I/61ZAwjio00L.jpg`.
      Nunca usar as miniaturas dos botões (foto de 40 px e vídeo). Não usar `data-old-hires` (caminho
      `/images/W/...`, pode vir AVIF).
   O download, a deduplicação, a marca d'água e a publicação continuam os de hoje (`_download_urls`, `download_image`).
   A Amazon pode virar o A/B para qualquer lado: os dois formatos ficam.
2. **Aviso de captura sem foto**, para as lojas com `baixar_imagens` (Amazon, Mercado Livre, Shopee pelo navegador ou
   pela API). `schemaorg` fica de fora porque é genérica.
   - Captura `ok` que termina com **0 arquivos** em `pasta_imagens` → a linha de log da oferta ganha `| fotos=0`. Com
     foto, a linha fica como hoje.
   - **5 capturas `ok` seguidas** da mesma loja com `fotos=0` → um aviso no Telegram, com o texto inteiro:
     `Robo das lojas: amazon: 5 capturas ok seguidas sem nenhuma foto (ultima: oferta 78942). O site mostra o placeholder; seletor da galeria mudou?`
     (com a loja e o id reais).
   - Um aviso por ocorrência. Lembrete a cada 6 h enquanto continuar, no padrão da BSV-55. Quando uma captura `ok`
     dessa loja vier com foto: `Robo das lojas: amazon: fotos voltaram (N captura(s) sem foto nesta ocorrencia).`
   - O contador zera com uma captura com foto. Captura com erro (`'9'`) ou retida não conta nem zera.
   - Estado em memória, como a pausa. Reiniciar zera a contagem, o que é aceitável: o próximo bloco de 5 avisa de novo.
3. **Recuperar as ofertas de 15/12.** `programas_ajuste/backfill_imagens_faltantes.py --ids <arquivo>` já reabre a
   página, baixa a galeria e publica a foto. Depois da Saída 1, ele tem de funcionar na inst1 (Linux, `.venv/bin/python`).
   Se precisar de ajuste para rodar lá, entra nesta PR. O README de `capture-store-pages` ganha o roteiro:
   1. parar `besave-captura-lojas` (o script usa o mesmo perfil do navegador);
   2. gerar a lista com o `SELECT` abaixo;
   3. rodar `--dry-run`, depois `--ids` e religar o robô.
   ```sql
   SELECT O.ID_OFERTA FROM BESAVE.OFERTA O
    WHERE UPPER(O.DS_LOJA) = 'AMAZON' AND O.ID_OFERTA >= 78858
      AND O.DT_OFERTA >= TO_DATE('2026-12-15','YYYY-MM-DD') ORDER BY 1;
   ```
   Correção (16/12): `DS_LOJA` vem como `Amazon`, daí o `UPPER`. Com `--ids` o script **não** pula a oferta que tem
   imagem no site: recaptura os dados de todas (preço menor na página vira `VL_PRECO_POR` e zera
   `DT_PUBLICACAO_SITE`) e só a foto respeita a que já existe. A lista leva só os ids sem imagem no site.
4. **README** (`tools/capture-store-pages/README.md`): os dois formatos da galeria da Amazon, o aviso de captura sem foto
   e o roteiro da Saída 3.

## Regras
1. A captura de título, preço, afiliado e o resto não muda; só a coleta de fotos da Amazon e a contagem.
2. Sem dependência nova. O robô do WhatsApp não muda.
3. Fixture de HTML (`tools/tests/fixtures/web/amazon_galeria_*.html`) é um **recorte** de `#imageBlock` dos dois
   formatos, montado a partir da estrutura acima. Sem nome da conta, endereço, CEP, cookie, `tag=` de afiliado
   (regra 11).
4. Teste de linha e de aviso compara o texto inteiro (lição 14). Testes sem rede, com Playwright sobre o HTML do
   fixture (`set_content`, como nos testes do WhatsApp) e `download_image` falso.

## Fora de escopo
- Detectar mudança de layout de título e preço (já viram `'9'` ou campo vazio).
- Vigia externo das imagens publicadas no S3/site.
- Ofertas sem foto de antes de 15/12 (o script cobre, mas a lista desta spec é só a de 15/12 em diante).

## Critério de aceite
- Testes, derivados das Saídas:
  - **galeria nova** (fixture): 6 `img.media-block-image-tag` mais 7 miniaturas em botões (uma de vídeo) → 6 downloads,
    na ordem dos slots, com as URLs `.../images/I/<id>.jpg` normalizadas; nenhuma URL de miniatura ou de vídeo;
  - **galeria de hoje** (fixture com `data-a-dynamic-image`): mesmo resultado de hoje; o formato novo nem é consultado;
  - fixture com os dois formatos → usa o de hoje (ordem da Saída 1);
  - `src` inválido ou `data:` → pulado; galeria vazia nos dois formatos → 0 fotos e `| fotos=0`;
  - **aviso**: 4 capturas `ok` sem foto → nada; a 5ª → o texto inteiro da Saída 2; a 6ª → nada; uma com foto → o
    `fotos voltaram` inteiro, com o N; captura `'9'` entre elas não zera nem conta; contadores por loja (Amazon sem
    foto não mexe no do Mercado Livre); `schemaorg` nunca avisa;
  - mutantes: ignorar o formato novo; usar `data-old-hires`; incluir as miniaturas dos botões; zerar o contador com
    `'9'`; contar `schemaorg`; avisar a cada captura depois da 5ª.
- Suíte inteira do job `tools` (`cd tools && python -m pytest`) e `ruff check vps/ tests/ capture-web-apoio/` verdes.
- **Real (inst1; bloqueia a promoção para `main`)**, com ordem do dono para cada passo:
  1. Robô reiniciado em `develop` com a BSV-78; `config.json` com permissão 600 antes e depois.
  2. A próxima oferta da Amazon processada sai com `imgs_produto=N` e `img_oferta=ok`, e a página dela no site mostra a
     foto.
  3. Roteiro da Saída 3 com as ofertas de 15/12: `--dry-run`, depois `--ids`. Quatro delas (78898, 78926, 78932,
     78942) conferidas no site com foto, depois do ciclo do worker.
  4. Evidência redigida (regra 11): sem nome da conta, URL de afiliado, IP, caminho com usuário, token ou chat_id.

## Definition of done
PR para `develop` com código, fixtures, testes, README, `validation.md` do Verifier independente (sensor de
discriminação) e evidência redigida. O resumo da PR propõe para `docs/DECISOES.md`: captura `ok` sem nenhuma foto, em
loja que baixa fotos, é sinal de layout trocado e avisa depois de 5 seguidas; loja com teste A/B conhecido mantém os
dois seletores.
