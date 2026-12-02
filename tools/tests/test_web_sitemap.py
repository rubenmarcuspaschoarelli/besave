"""BSV-71 T4/T5: parsing XML do sitemap e complemento pelo sitemap."""

from datetime import datetime, timezone
from pathlib import Path

import pytest
from web_falso import FIXTURES
from webapoio.extrair import EXTRATORES_SITEMAP, extrair_sitemap_pechinchou, extrair_sitemap_pelando

UTC = timezone.utc


def _dt(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00'))


# -- SIT-01..06: parsing do sitemap do Pelando -----------------------------------------------------------

def test_sitemap_pelando_fixture():
    """SIT-01: fixture parseia 4 URLs; 3 com lastmod, 1 sem."""
    xml = (FIXTURES / 'pelando_sitemap.xml').read_text(encoding='utf-8')
    entradas = extrair_sitemap_pelando(xml)
    assert len(entradas) == 4
    slugs = [s for s, _, _ in entradas]
    assert 'teclado-mecanico-rgb-200' in slugs
    assert 'fone-bluetooth-anc-100' in slugs
    assert 'cadeira-gamer-preta-300' in slugs
    assert 'mouse-sem-fio-400' in slugs


def test_sitemap_pelando_ordem_lastmod_decrescente():
    """SIT-02: ordenação por lastmod decrescente; sem lastmod vai ao fim."""
    xml = (FIXTURES / 'pelando_sitemap.xml').read_text(encoding='utf-8')
    entradas = extrair_sitemap_pelando(xml)
    slugs = [s for s, _, _ in entradas]
    # 22:30 > 20:00 > 10:00 > None
    assert slugs == ['teclado-mecanico-rgb-200', 'fone-bluetooth-anc-100',
                     'cadeira-gamer-preta-300', 'mouse-sem-fio-400']
    # lastmod dt correto
    assert entradas[0][2] == _dt('2026-11-25T22:30:00Z')
    assert entradas[3][2] is None


def test_sitemap_pelando_url_sem_path_excluida():
    """SIT-03: entrada sem segmento de path (URL sem slug) é excluída."""
    xml = '''<?xml version="1.0"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url><loc>https://www.pelando.com.br/</loc><lastmod>2026-01-01</lastmod></url>
  <url><loc>https://www.pelando.com.br/oferta/fone-99</loc><lastmod>2026-01-01</lastmod></url>
</urlset>'''
    entradas = extrair_sitemap_pelando(xml)
    assert len(entradas) == 1
    assert entradas[0][0] == 'fone-99'


def test_sitemap_pelando_xml_invalido_retorna_vazio():
    """SIT-04: XML inválido retorna lista vazia sem levantar exceção."""
    assert extrair_sitemap_pelando('<quebrado') == []
    assert extrair_sitemap_pelando('') == []
    assert extrair_sitemap_pelando(None) == []


def test_sitemap_pelando_namespace_diferente_retorna_vazio():
    """SIT-04b: namespace diferente do padrão sitemap.org retorna vazio."""
    xml = '''<?xml version="1.0"?>
<urlset xmlns="http://outrosite.com/schema">
  <url><loc>https://www.pelando.com.br/oferta/fone-99</loc></url>
</urlset>'''
    assert extrair_sitemap_pelando(xml) == []


# -- SIT-07..11: parsing do sitemap do Pechinchou --------------------------------------------------------

def test_sitemap_pechinchou_fixture():
    """SIT-07: fixture parseia 3 URLs na ordem do arquivo, todas com lastmod None."""
    xml = (FIXTURES / 'pechinchou_sitemap.xml').read_text(encoding='utf-8')
    entradas = extrair_sitemap_pechinchou(xml)
    assert len(entradas) == 3
    slugs = [s for s, _, _ in entradas]
    assert slugs == ['lampada-led-rgb-100', 'carregador-rapido-usb-c-200', 'fone-intra-auricular-300']


def test_sitemap_pechinchou_lastmod_sempre_none():
    """SIT-08: Pechinchou ignora lastmod, todas as entradas com lastmod=None."""
    xml = (FIXTURES / 'pechinchou_sitemap.xml').read_text(encoding='utf-8')
    entradas = extrair_sitemap_pechinchou(xml)
    assert all(lm is None for _, _, lm in entradas)


def test_sitemap_pechinchou_ordem_preservada():
    """SIT-09: ordem do arquivo preservada (não ordena por lastmod)."""
    xml = '''<?xml version="1.0"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url><loc>https://pechinchou.com.br/oferta/b-200</loc><lastmod>2026-11-25</lastmod></url>
  <url><loc>https://pechinchou.com.br/oferta/a-100</loc><lastmod>2026-11-26</lastmod></url>
</urlset>'''
    entradas = extrair_sitemap_pechinchou(xml)
    # ordem do arquivo: b-200 antes de a-100, mesmo a-100 tendo lastmod mais recente
    assert [s for s, _, _ in entradas] == ['b-200', 'a-100']


def test_sitemap_pechinchou_xml_invalido_retorna_vazio():
    """SIT-10: XML inválido retorna lista vazia sem levantar exceção."""
    assert extrair_sitemap_pechinchou('<quebrado') == []
    assert extrair_sitemap_pechinchou('') == []


def test_sitemap_pechinchou_aceita_qualquer_namespace():
    """SIT-11: Pechinchou aceita qualquer namespace (None = sem restrição)."""
    xml = '''<?xml version="1.0"?>
<urlset xmlns="http://outrosite.com/schema">
  <url><loc>https://pechinchou.com.br/oferta/fone-99</loc></url>
</urlset>'''
    entradas = extrair_sitemap_pechinchou(xml)
    assert len(entradas) == 1 and entradas[0][0] == 'fone-99'


def test_extratores_sitemap_dict():
    """SIT-12: EXTRATORES_SITEMAP exportado com chaves PELANDO e PECHINCHOU."""
    from webapoio.oferta import PECHINCHOU, PELANDO
    assert set(EXTRATORES_SITEMAP) == {PELANDO, PECHINCHOU}
    assert EXTRATORES_SITEMAP[PELANDO] is extrair_sitemap_pelando
    assert EXTRATORES_SITEMAP[PECHINCHOU] is extrair_sitemap_pechinchou
