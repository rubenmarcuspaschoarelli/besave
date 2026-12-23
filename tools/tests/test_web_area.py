"""BSV-81 Saídas 3, 4 e 5: área da captura, reserva por área (fases A/B) e linha `[area]`."""

import json

from test_web_filtros import PEC, PEL, cfg, rodar
from web_falso import (
    Resposta,
    deal_pelando,
    fixture,
    pagina_pechinchou,
    pagina_pelando,
    promo_pechinchou,
)
from webapoio.extrair import extrair_pechinchou

ELAS = 'https://www.pelando.com.br/c/para-elas'
TECH = 'https://www.pelando.com.br/c/tech-lover'
LAR = 'https://www.pelando.com.br/c/para-meu-lar'
FAM = 'https://www.pelando.com.br/c/para-minha-familia'


def _pelando(base, n):
    return Resposta(200, pagina_pelando([deal_pelando(base + i) for i in range(n)]))


def _promo(n, slug):
    p = promo_pechinchou(n)
    p['subcategory'] = {'slug': 'sub', 'category': {'slug': slug, 'name': slug}} if slug else None
    return p


def _urls(banco):
    return [g['url'].rsplit('/', 1)[-1] for g in banco.gravadas]


# -- Saída 3: área da captura -----------------------------------------------------------------------------

def test_area_pelando_vem_do_menu_e_menu_geral_nao_tem_area():
    rotas = {ELAS: _pelando(100, 2), PEL: _pelando(200, 2)}
    c = cfg(('PELANDO',), por_menu=10, teto=70, menus={'PELANDO': [PEL, ELAS]})
    res, *_ = rodar(rotas, c)
    assert res.gravadas == 4
    assert dict(res.areas) == {'ELAS': 2}


def test_area_pechinchou_vem_do_slug_da_categoria():
    promos = [_promo(1, 'moda-beleza-e-perfumaria'), _promo(2, 'saude'), _promo(3, None), _promo(4, 'eletronicos')]
    rotas = {PEC: Resposta(200, pagina_pechinchou(promos))}
    res, *_ = rodar(rotas, cfg(('PECHINCHOU',)))
    assert res.gravadas == 4
    assert dict(res.areas) == {'ELAS': 1, 'TECH': 1}
    assert dict(res.sem_mapa) == {'saude': 1, '-': 1}


def test_area_pechinchou_segue_areas_categoria_do_config():
    rotas = {PEC: Resposta(200, pagina_pechinchou([_promo(1, 'saude'), _promo(2, 'moda-beleza-e-perfumaria')]))}
    c = cfg(('PECHINCHOU',))
    c['sites']['PECHINCHOU']['areas_categoria'] = {'saude': 'ELAS'}
    res, *_ = rodar(rotas, c)
    assert dict(res.areas) == {'ELAS': 1}
    assert dict(res.sem_mapa) == {'moda-beleza-e-perfumaria': 1}


def test_categoria_lida_da_fixture_real_do_pechinchou():
    extr = extrair_pechinchou(fixture('pechinchou_lista.html'))
    assert [o.categoria for o in extr.ofertas][:2] == ['eletronicos', 'ar-e-ventilacao']


def test_category_no_topo_vence_a_subcategoria():
    p = _promo(1, 'saude')
    p['category'] = {'slug': 'moda-beleza-e-perfumaria'}
    extr = extrair_pechinchou(pagina_pechinchou([p]))
    assert extr.ofertas[0].categoria == 'moda-beleza-e-perfumaria'


def test_area_nao_vai_para_a_linha_gravada():
    rotas = {ELAS: _pelando(100, 1)}
    _res, _, _, banco = rodar(rotas, cfg(('PELANDO',), menus={'PELANDO': [ELAS]}))
    assert set(banco.gravadas[0]) == {'origem', 'titulo', 'preco_de', 'preco_por', 'url', 'loja', 'cupom',
                                      'cupom_loja'}
    assert 'ELAS' not in json.dumps(banco.gravadas, default=str)
