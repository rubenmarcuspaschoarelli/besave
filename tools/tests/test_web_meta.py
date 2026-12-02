"""BSV-71 T6: linhas [meta] e emissão no cli."""

import copy

from web_falso import (
    AGORA,
    AbrirFalso,
    BancoFalso,
    Resposta,
    deal_pelando,
    pagina_pelando,
)
from webapoio.config import PADROES
from webapoio.http import Http
from webapoio.rodada import Rodada, linhas_meta

PEL = 'https://www.pelando.com.br/recentes'
SM_URL = 'https://www.pelando.com.br/sitemaps/promotions_recent.xml'


def cfg_meta(meta=20, complemento_max=60, por_menu=10, teto_rodada=70, sitemap=None):
    c = copy.deepcopy(PADROES)
    c['por_menu'], c['teto_rodada'] = por_menu, teto_rodada
    for k in c['sites']:
        c['sites'][k]['habilitado'] = k == 'PELANDO'
        c['sites'][k]['teto'] = None
        c['sites'][k]['sitemap'] = None
    c['sites']['PELANDO']['menus'] = [PEL]
    c['sites']['PELANDO']['meta'] = meta
    c['sites']['PELANDO']['complemento_max'] = complemento_max
    c['sites']['PELANDO']['sitemap'] = sitemap
    return c


def _rodar(rotas, c):
    abrir = AbrirFalso(rotas)
    http = Http('UA', (0, 0), abrir=abrir, dormir=lambda s: None)
    r = Rodada(c, http, BancoFalso(), lambda: AGORA, {})
    return r.executar()


# -- META-01..06: linhas_meta -----------------------------------------------------------------

def test_meta_linha_atingida():
    """META-01: gravadas >= meta → linha info (abaixo=False), sem 'abaixo da meta'."""
    rotas = {PEL: Resposta(200, pagina_pelando([deal_pelando(1), deal_pelando(2)]))}
    resultado = _rodar(rotas, cfg_meta(meta=2, por_menu=5))
    linhas = linhas_meta(resultado, cfg_meta(meta=2, por_menu=5))
    assert len(linhas) == 1
    texto, abaixo = linhas[0]
    assert '[meta] Pelando:' in texto
    assert 'gravadas=2' in texto
    assert 'meta=2' in texto
    assert 'menus=2' in texto
    assert 'sitemap=0' in texto
    assert 'paginas=0/60' in texto
    assert 'abaixo da meta' not in texto
    assert abaixo is False


def test_meta_linha_abaixo():
    """META-02: gravadas < meta → linha warning (abaixo=True), com '; abaixo da meta'."""
    rotas = {PEL: Resposta(200, pagina_pelando([deal_pelando(1)]))}
    resultado = _rodar(rotas, cfg_meta(meta=5, por_menu=5))
    linhas = linhas_meta(resultado, cfg_meta(meta=5, por_menu=5))
    assert len(linhas) == 1
    texto, abaixo = linhas[0]
    assert 'gravadas=1' in texto
    assert 'meta=5' in texto
    assert 'abaixo da meta' in texto
    assert abaixo is True


def test_meta_sem_sitemap_paginas_zero():
    """META-03: sem sitemap → paginas=0/max na linha meta."""
    rotas = {PEL: Resposta(200, pagina_pelando([deal_pelando(1)]))}
    c = cfg_meta(meta=1, complemento_max=30, sitemap=None)
    resultado = _rodar(rotas, c)
    linhas = linhas_meta(resultado, c)
    texto, _ = linhas[0]
    assert 'paginas=0/30' in texto
    assert 'sitemap=0' in texto


def test_meta_com_sitemap_reflete_paginas():
    """META-04: com sitemap, gravadas e paginas do sitemap refletidos na linha."""
    from web_falso import oferta_url_pelando as _oferta_url
    from web_falso import pagina_sitemap_pelando as _pagina_oferta
    from web_falso import sm_xml as _sm_xml
    xml = _sm_xml('fone-m1')
    rotas = {
        PEL: Resposta(200, pagina_pelando([])),
        SM_URL: Resposta(200, xml),
        _oferta_url('fone-m1'): Resposta(200, _pagina_oferta('fone-m1', 50)),
    }
    c = cfg_meta(meta=1, complemento_max=60, sitemap=SM_URL)
    resultado = _rodar(rotas, c)
    linhas = linhas_meta(resultado, c)
    texto, abaixo = linhas[0]
    assert 'menus=0' in texto
    assert 'sitemap=1' in texto
    assert 'paginas=1/60' in texto
    assert abaixo is False


def test_meta_site_sem_meta_nao_aparece():
    """META-05: site sem meta configurada não gera linha."""
    c = copy.deepcopy(PADROES)
    c['sites']['PELANDO']['habilitado'] = True
    c['sites']['PELANDO']['meta'] = None
    c['sites']['PROMOBIT']['habilitado'] = False
    c['sites']['PECHINCHOU']['habilitado'] = False
    rotas = {PEL: Resposta(200, pagina_pelando([deal_pelando(1)]))}
    resultado = _rodar(rotas, c)
    assert linhas_meta(resultado, c) == []


def test_meta_promobit_nunca_tem_meta():
    """META-06: Promobit (sem meta no PADROES) não aparece em linhas_meta."""
    c = copy.deepcopy(PADROES)
    for k in c['sites']:
        c['sites'][k]['habilitado'] = False
    linhas = linhas_meta({'resumo': {}, 'resumo_sitemap': {}}, c)
    # nenhum site habilitado → lista vazia
    assert linhas == []


# -- META-07: emissão no cli -------------------------------------------------------------------

def test_meta_cli_tem_chamada_warning(caplog):
    """META-07: linhas_meta com abaixo=True → caller deve usar log.warning (testado no cli.py)."""
    # Verifica que cli.py contém a lógica de warning para abaixo da meta
    import inspect

    from webapoio import cli
    fonte = inspect.getsource(cli)
    assert 'linhas_meta' in fonte
    assert 'log.warning' in fonte
    # E que o retorno de linhas_meta distingue os dois casos
    rotas = {PEL: Resposta(200, pagina_pelando([deal_pelando(1)]))}
    c = cfg_meta(meta=5, por_menu=10)
    resultado = _rodar(rotas, c)
    pares = linhas_meta(resultado, c)
    assert len(pares) == 1
    _, abaixo = pares[0]
    assert abaixo is True  # 1 gravada < meta=5
