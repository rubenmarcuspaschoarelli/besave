"""Extração das ofertas do HTML da lista de cada site (BSV-66, Saída 2).

Cada extrator devolve `Extracao(ofertas, erro)`: `ofertas` tem todos os itens lidos, com `invalida`
preenchido nos que a tabela do site descarta; `erro` (texto) = estrutura mudou. Nunca levanta exceção.
"""

import html
import json
import re
import xml.etree.ElementTree as _ET
from dataclasses import dataclass, field
from datetime import UTC
from datetime import datetime as _dt
from urllib.parse import urlsplit as _urlsplit

from .oferta import PECHINCHOU, PELANDO, PROMOBIT, Oferta, data_iso, reais

PROMOBIT_STATUS = ('RECENTS', 'APPROVED', 'TOP_OFFER')
PRECO_FALSO = reais('0.01')


@dataclass
class Extracao:
    ofertas: list = field(default_factory=list)
    erro: str | None = None


def _texto(v):
    return v.strip() if isinstance(v, str) else ''


def _faltando(item, campos):
    return any(item.get(c) in (None, '') for c in campos)


def _montar(itens, campos, fazer):
    """Aplica `fazer` aos itens; item sem campo obrigatório vira `incompleta`. Todos incompletos = erro."""
    if not isinstance(itens, list):
        return Extracao(erro='lista ausente')
    ofertas, incompletas = [], 0
    for item in itens:
        if not isinstance(item, dict) or _faltando(item, campos):
            incompletas += 1
            ofertas.append(Oferta('', '', '', None, None, None, invalida='incompleta'))
            continue
        ofertas.append(fazer(item))
    if itens and incompletas == len(itens):
        return Extracao(ofertas=ofertas, erro='itens sem campo obrigatório')
    return Extracao(ofertas=ofertas)


# -- Pelando (Astro) ---------------------------------------------------------------------------------

_ILHA = re.compile(r'<astro-island\b[^>]*>', re.DOTALL)
_PROPS = re.compile(r'\bprops="([^"]*)"')


def _astro(v):
    """Serialização do Astro: `[0, valor]` (objeto: campos de novo `[tipo, valor]`), `[1, lista]`."""
    if not (isinstance(v, list) and len(v) == 2 and isinstance(v[0], int) and not isinstance(v[0], bool)):
        return v
    tipo, valor = v
    if tipo == 0:
        return {k: _astro(w) for k, w in valor.items()} if isinstance(valor, dict) else valor
    if tipo == 1:
        return [_astro(i) for i in valor] if isinstance(valor, list) else valor
    return valor


def _props_pelando(pagina):
    for tag in _ILHA.findall(pagina):
        m = _PROPS.search(tag)
        if m and 'initialDeals' in m.group(1):
            try:
                return json.loads(html.unescape(m.group(1)))
            except ValueError:
                return None
    return None


def _pelando(item):
    store = item.get('store') if isinstance(item.get('store'), dict) else {}
    of = Oferta(PELANDO, str(item['id']), _texto(item['title']), reais(item.get('price')), None,
                data_iso(item['createdAt']), url=_texto(item['sourceUrl']),
                loja_origem=_texto(store.get('name')), slug=_texto(item.get('slug', '')))
    if item.get('status') != 'active':
        of.invalida = 'status'
    elif item.get('kind') != 'promotion':
        of.invalida = 'tipo'
    elif item.get('hideInFeed'):
        of.invalida = 'oculta'
    return of


def extrair_pelando(pagina):
    props = _props_pelando(pagina or '')
    if not isinstance(props, dict):
        return Extracao(erro='sem a ilha com initialDeals')
    deals = _astro(props.get('initialDeals'))
    if not isinstance(deals, list):
        return Extracao(erro='sem initialDeals')
    return _montar(deals, ('id', 'title', 'sourceUrl', 'createdAt', 'status', 'kind'), _pelando)


# -- Next.js (Promobit e Pechinchou) ------------------------------------------------------------------

_NEXT = re.compile(r'<script\b[^>]*\bid="__NEXT_DATA__"[^>]*>(.*?)</script>', re.DOTALL)


def _next_data(pagina, caminho):
    m = _NEXT.search(pagina or '')
    if not m:
        return None, 'sem __NEXT_DATA__'
    try:
        dado = json.loads(m.group(1))
    except ValueError:
        return None, '__NEXT_DATA__ inválido'
    for chave in caminho:
        if not isinstance(dado, dict) or chave not in dado:
            return None, 'sem ' + '.'.join(caminho)
        dado = dado[chave]
    if not isinstance(dado, list):
        return None, 'sem ' + '.'.join(caminho)
    return dado, None


def _preco_de(de, por):
    if de is None or de <= PRECO_FALSO or (por is not None and de <= por):
        return None
    return de


def _promobit(item):
    tipo = item.get('offerPriceType')
    por = reais(item.get('offerPrice')) if tipo == 'NORMAL' else None
    cupom = _texto(item.get('offerCoupon'))
    of = Oferta(PROMOBIT, str(item['offerId']), _texto(item['offerTitle']), por,
                _preco_de(reais(item.get('offerOldPrice')), por), data_iso(item['offerPublished']),
                url=None, loja_origem=_texto(item['storeDomain']).lower(),
                cupons=[cupom] if cupom else [])
    if item.get('offerStatusName') not in PROMOBIT_STATUS:
        of.invalida = 'status'
    elif tipo != 'NORMAL':
        of.invalida = 'tipo_preco'
    return of


def extrair_promobit(pagina):
    itens, erro = _next_data(pagina, ('props', 'pageProps', 'serverOffers', 'offers'))
    if erro:
        return Extracao(erro=erro)
    return _montar(itens, ('offerId', 'offerTitle', 'offerPublished', 'offerStatusName', 'storeDomain'),
                   _promobit)


def _categoria_pechinchou(item):
    """`category.slug` do item; nas listas reais (23/12/2026) só existe `subcategory.category.slug`."""
    sub = item.get('subcategory')
    for c in (item.get('category'), sub.get('category') if isinstance(sub, dict) else None):
        if isinstance(c, dict) and _texto(c.get('slug')):
            return _texto(c.get('slug'))
    return ''


def _pechinchou(item):
    por = reais(item.get('price'))
    store = item.get('store') if isinstance(item.get('store'), dict) else {}
    cupons = item.get('coupons') if isinstance(item.get('coupons'), list) else []
    of = Oferta(PECHINCHOU, f"{item['id']}:{item['slug']}", _texto(item['title']), por,
                _preco_de(reais(item.get('old_price')), por), data_iso(item['created_at']),
                url=_texto(item['long_url']), loja_origem=_texto(store.get('slug_url')),
                cupons=[c for c in cupons if isinstance(c, str)], categoria=_categoria_pechinchou(item))
    if item.get('status') != 'ACTIVE':
        of.invalida = 'status'
    elif item.get('is_any_text_price'):
        of.invalida = 'preco_texto'
    return of


def extrair_pechinchou(pagina):
    itens, erro = _next_data(pagina, ('props', 'pageProps', 'promos', 'results'))
    if erro:
        # página de loja usa products.results (ex.: /lojas/amazon)
        itens, erro2 = _next_data(pagina, ('props', 'pageProps', 'products', 'results'))
        if erro2:
            return Extracao(erro=erro)
    return _montar(itens, ('id', 'slug', 'title', 'created_at', 'status', 'long_url'), _pechinchou)


def _props_pelando_pagina(pagina):
    """Encontra a ilha Astro com prop `deal` (página individual)."""
    for tag in _ILHA.findall(pagina):
        m = _PROPS.search(tag)
        # props é HTML-escaped: "deal" vira &quot;deal&quot;
        if m and '&quot;deal&quot;' in m.group(1):
            try:
                return json.loads(html.unescape(m.group(1)))
            except ValueError:
                return None
    return None


def extrair_pelando_pagina(pagina):
    """Extrai oferta da página individual do Pelando (ilha Astro com prop `deal`)."""
    props = _props_pelando_pagina(pagina or '')
    if not isinstance(props, dict):
        return Extracao(erro='sem a ilha com deal')
    deal = _astro(props.get('deal'))
    if not isinstance(deal, dict):
        return Extracao(erro='sem deal')
    return _montar([deal], ('id', 'title', 'sourceUrl', 'createdAt', 'status', 'kind'), _pelando)


def extrair_pechinchou_pagina(pagina):
    """Extrai oferta da página individual do Pechinchou (__NEXT_DATA__.props.pageProps.promo)."""
    m = _NEXT.search(pagina or '')
    if not m:
        return Extracao(erro='sem __NEXT_DATA__')
    try:
        dado = json.loads(m.group(1))
    except ValueError:
        return Extracao(erro='__NEXT_DATA__ inválido')
    pageprops = dado.get('props', {}).get('pageProps', {}) if isinstance(dado, dict) else {}
    promo = pageprops.get('promo') if isinstance(pageprops, dict) else None
    if not isinstance(promo, dict):
        return Extracao(erro='sem props.pageProps.promo')
    return _montar([promo], ('id', 'slug', 'title', 'created_at', 'status', 'long_url'), _pechinchou)



# -- Sitemap XML ---------------------------------------------------------------------------------------

def _slug_de_url(url):
    """Extrai o último segmento do path como slug; None se ausente ou vazio."""
    if not isinstance(url, str):
        return None
    path = _urlsplit(url).path.rstrip('/')
    seg = path.rsplit('/', 1)[-1]
    return seg if seg else None


def _lastmod_dt(texto):
    """Parseia ISO 8601 / date para datetime UTC aware; None em caso de erro."""
    if not isinstance(texto, str):
        return None
    s = texto.strip()
    for fmt in ('%Y-%m-%dT%H:%M:%S%z', '%Y-%m-%dT%H:%M:%S.%f%z', '%Y-%m-%d'):
        try:
            d = _dt.strptime(s, fmt)
            if d.tzinfo is None:
                d = d.replace(tzinfo=UTC)
            return d
        except ValueError:
            pass
    return None


def _parse_sitemap(xml_texto, ns_url, lastmod_key, sort_by_lastmod):
    """Parseia sitemap; ns_url=None aceita qualquer namespace."""
    if not isinstance(xml_texto, str) or not xml_texto.strip():
        return []
    try:
        root = _ET.fromstring(xml_texto)
    except _ET.ParseError:
        return []
    ns = ''
    tag = root.tag
    if tag.startswith('{'):
        ns_atual = tag[1:tag.index('}')]
        if ns_url is not None and ns_atual != ns_url:
            return []
        ns = f'{{{ns_atual}}}'
    entradas = []
    for url_el in root.iterfind(f'{ns}url'):
        loc_el = url_el.find(f'{ns}loc')
        if loc_el is None or not (loc_el.text or '').strip():
            continue
        url = loc_el.text.strip()
        slug = _slug_de_url(url)
        if not slug:
            continue
        lm_el = url_el.find(f'{ns}{lastmod_key}')
        lm = _lastmod_dt(lm_el.text) if lm_el is not None else None
        entradas.append((slug, url, lm))
    if sort_by_lastmod:
        # None vai para o fim; demais ordem decrescente
        entradas.sort(key=lambda e: (e[2] is None, -(e[2].timestamp() if e[2] else 0)))
    return entradas


def extrair_sitemap_pelando(xml_texto):
    """Lista de (slug, url, lastmod_dt) ordenada por lastmod decrescente; sem lastmod → fim."""
    return _parse_sitemap(xml_texto, 'http://www.sitemaps.org/schemas/sitemap/0.9', 'lastmod', True)


def extrair_sitemap_pechinchou(xml_texto):
    """Lista de (slug, url, None) na ordem do arquivo."""
    entradas = _parse_sitemap(xml_texto, None, 'lastmod', False)
    return [(s, u, None) for s, u, _ in entradas]


# -- Redirect do Promobit -----------------------------------------------------------------------------

_L_SCRIPT = re.compile(r"\bl\s*=\s*'([^']+)'")
_P_HREF = re.compile(r'<p\b[^>]*>.*?<a\b[^>]*?\bhref="([^"#][^"]*)"', re.DOTALL)


def url_redirect_promobit(pagina):
    """URL da loja na página `/Redirect/to/{id}/`: `l = '<url>'` do script, senão o `<a href>` do `<p>`."""
    for regex in (_L_SCRIPT, _P_HREF):
        m = regex.search(pagina or '')
        if m:
            url = html.unescape(m.group(1)).strip()
            if url.lower().startswith(('http://', 'https://')):
                return url
    return None


EXTRATORES = {PELANDO: extrair_pelando, PROMOBIT: extrair_promobit, PECHINCHOU: extrair_pechinchou}
EXTRATORES_PAGINA = {PELANDO: extrair_pelando_pagina, PECHINCHOU: extrair_pechinchou_pagina}
EXTRATORES_SITEMAP = {PELANDO: extrair_sitemap_pelando, PECHINCHOU: extrair_sitemap_pechinchou}
