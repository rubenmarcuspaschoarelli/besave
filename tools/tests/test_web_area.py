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


# -- Saída 4: reserva e fases A/B -------------------------------------------------------------------------

def _rodada_padrao(teto):
    from web_falso import AGORA
    from webapoio.config import PADROES
    from webapoio.rodada import Rodada
    c = cfg(('PELANDO', 'PECHINCHOU'), teto=teto,
            menus={k: PADROES['sites'][k]['menus'] for k in ('PELANDO', 'PECHINCHOU')})
    return Rodada(c, None, None, lambda: AGORA, {})


def test_reserva_com_teto_70():
    assert _rodada_padrao(70).r.reservas == {
        'ELAS': 21, 'FAMILIA': 4, 'MEU_LAR': 4, 'CULTURA': 4, 'TECH': 4, 'ESPORTE_VIDA': 4, 'ELES': 4}


def test_reserva_com_teto_40():
    assert _rodada_padrao(40).r.reservas == {
        'ELAS': 12, 'FAMILIA': 2, 'MEU_LAR': 2, 'CULTURA': 2, 'TECH': 2, 'ESPORTE_VIDA': 2, 'ELES': 2}


def test_reserva_so_de_area_com_fonte_e_cota_propria():
    c = cfg(('PECHINCHOU',), teto=70)
    c['cota_area_pct'] = {'ELAS': 30, 'TECH': 10}
    from web_falso import AGORA
    from webapoio.rodada import Rodada
    r = Rodada(c, None, None, lambda: AGORA, {})
    assert r.r.reservas == {'ELAS': 21, 'TECH': 7, 'MEU_LAR': 0}


def _cfg_fase_a(teto=70, por_menu=10, menus=(PEL, TECH, ELAS)):
    return cfg(('PELANDO',), por_menu=por_menu, teto=teto, menus={'PELANDO': list(menus)})


def _ids(base, de, ate):
    return [f'B0PELA{n:04d}' for n in range(base + de, base + ate)]


def test_fase_a_elas_primeiro_depois_tech_e_fase_b_retoma_da_posicao():
    rotas = {PEL: _pelando(300, 12), TECH: _pelando(200, 12), ELAS: _pelando(100, 30)}
    res, _, _, banco = rodar(rotas, _cfg_fase_a())
    # fase A: 21 de Elas (mesmo com Tech antes no config), 4 de Tech
    # fase B: rodízio de hoje a partir do 1º menu; Elas já tem 21 >= por_menu; Tech retoma da 5ª oferta
    alternado = [x for par in zip(_ids(300, 0, 6), _ids(200, 4, 10), strict=True) for x in par]
    assert _urls(banco) == _ids(100, 0, 21) + _ids(200, 0, 4) + alternado + _ids(300, 6, 10)
    tech = res.resumo[('Pelando', '/c/tech-lover')]
    assert (tech.avaliadas, tech.gravadas, dict(tech.descartes)) == (10, 10, {})
    assert dict(res.areas) == {'ELAS': 21, 'TECH': 10}


def test_fase_a_com_teto_40():
    rotas = {PEL: _pelando(300, 2), TECH: _pelando(200, 5), ELAS: _pelando(100, 30)}
    _res, _, _, banco = rodar(rotas, _cfg_fase_a(teto=40, por_menu=2))
    assert _urls(banco)[:14] == _ids(100, 0, 12) + _ids(200, 0, 2)
    assert _urls(banco)[14:] == [_ids(300, 0, 1)[0], _ids(300, 1, 2)[0]]


def test_fonte_esgotada_segue_para_as_outras_areas():
    deals = [deal_pelando(100 + i) for i in range(8)] + [deal_pelando(190 + i, status='expired') for i in range(3)]
    rotas = {ELAS: Resposta(200, pagina_pelando(deals)), TECH: _pelando(200, 10), PEL: _pelando(300, 1)}
    res, _, _, banco = rodar(rotas, _cfg_fase_a())
    assert _urls(banco)[:12] == _ids(100, 0, 8) + _ids(200, 0, 4)
    assert res.esgotadas == {'ELAS'}


def test_teto_do_site_vale_na_fase_a():
    rotas = {ELAS: _pelando(100, 30), TECH: _pelando(200, 10), PEL: _pelando(300, 10)}
    c = _cfg_fase_a()
    c['sites']['PELANDO']['teto'] = 15
    res, _, abrir, banco = rodar(rotas, c)
    assert _urls(banco) == _ids(100, 0, 15)
    assert abrir.urls == [ELAS]
    # parou pelo teto do site com ofertas no menu: reserva não cheia, mas a fonte não acabou (sem `!`)
    assert res.esgotadas == set()


def test_teto_rodada_vale_na_fase_a():
    rotas = {ELAS: _pelando(100, 30), TECH: _pelando(200, 30), PEL: _pelando(300, 10)}
    c = _cfg_fase_a(teto=10)
    c['cota_area_pct'] = {'ELAS': 100, 'TECH': 100}
    res, _, abrir, banco = rodar(rotas, c)
    assert _urls(banco) == _ids(100, 0, 10)
    assert abrir.urls == [ELAS]
    # Tech 0/10 sem `!`: a rodada acabou no teto_rodada, o menu nem foi lido
    assert res.esgotadas == set()


def test_rodizio_entre_menus_da_mesma_area_na_fase_a():
    elas2 = 'https://www.pelando.com.br/c/elas-2'
    rotas = {ELAS: _pelando(100, 30), elas2: _pelando(200, 30)}
    c = _cfg_fase_a(menus=(ELAS, elas2))
    c['sites']['PELANDO']['areas_menu'] = {'/c/para-elas': 'ELAS', '/c/elas-2': 'ELAS'}
    _res, _, _, banco = rodar(rotas, c)
    fase_a = [x for par in zip(_ids(100, 0, 11), _ids(200, 0, 11), strict=True) for x in par][:21]
    assert _urls(banco)[:21] == fase_a


def test_sem_menu_de_area_grava_o_mesmo_que_o_rodizio_de_hoje():
    pel2 = 'https://www.pelando.com.br/mais-quentes'
    promos = [_promo(500 + i, 'moda-beleza-e-perfumaria') for i in range(8)]
    rotas = {PEL: _pelando(100, 8), pel2: _pelando(200, 8), PEC: Resposta(200, pagina_pechinchou(promos))}
    menus = {'PELANDO': [PEL, pel2], 'PECHINCHOU': [PEC]}
    hoje = cfg(('PELANDO', 'PECHINCHOU'), por_menu=3, teto=30, menus=menus)
    hoje['sites']['PELANDO']['areas_menu'] = {}
    hoje['sites']['PECHINCHOU']['areas_categoria'] = {}
    novo = cfg(('PELANDO', 'PECHINCHOU'), por_menu=3, teto=30, menus=menus)
    *_, banco_hoje = rodar(rotas, hoje)
    res, _, _, banco_novo = rodar(rotas, novo)
    assert [g['url'] for g in banco_novo.gravadas] == [g['url'] for g in banco_hoje.gravadas]
    assert len(banco_novo.gravadas) == 9
    assert dict(res.areas) == {'ELAS': 3}


def test_nada_recusado_por_area_cheia():
    promos = [_promo(500 + i, 'moda-beleza-e-perfumaria') for i in range(5)]
    rotas = {ELAS: _pelando(100, 30), PEC: Resposta(200, pagina_pechinchou(promos))}
    c = cfg(('PELANDO', 'PECHINCHOU'), por_menu=10, teto=70, menus={'PELANDO': [ELAS], 'PECHINCHOU': [PEC]})
    res, _, _, banco = rodar(rotas, c)
    assert [g['origem'] for g in banco.gravadas] == ['PELANDO'] * 21 + ['PECHINCHOU'] * 5
    # Tech e Meu Lar têm fonte só no Pechinchou (slug), que acabou sem nenhuma delas
    assert res.areas['ELAS'] == 26 and res.esgotadas == {'TECH', 'MEU_LAR'}


# -- Saída 5: linha [area] ---------------------------------------------------------------------------------

def _resultado(total, reservas, areas, esgotadas=(), sem_mapa=None):
    from collections import Counter

    from webapoio.rodada import Resultado
    return Resultado(gravadas=total, reservas=reservas, areas=Counter(areas), esgotadas=set(esgotadas),
                     sem_mapa=Counter(sem_mapa or {}))


def test_linha_area_inteira_com_e_sem_exclamacao():
    from webapoio.rodada import linhas_area
    r = _resultado(58, {'ELAS': 21, 'TECH': 4, 'MEU_LAR': 4, 'FAMILIA': 4},
                   {'ELAS': 21, 'TECH': 5, 'MEU_LAR': 4, 'FAMILIA': 2}, esgotadas={'FAMILIA'})
    assert linhas_area(r) == (
        '[area] ELAS=21/21 (36%) TECH=5/4 MEU_LAR=4/4 FAMILIA=2/4! sem_area=26 total=58', None)


def test_linha_area_elas_esgotada_e_percentual_meio_para_cima():
    from webapoio.rodada import linhas_area
    r = _resultado(8, {'ELAS': 21, 'TECH': 4}, {'ELAS': 1, 'TECH': 4}, esgotadas={'ELAS'})
    assert linhas_area(r)[0] == '[area] ELAS=1/21! (13%) TECH=4/4 sem_area=3 total=8'


def test_linha_area_sem_gravadas():
    from webapoio.rodada import linhas_area
    assert linhas_area(_resultado(0, {'ELAS': 21}, {}))[0] == '[area] ELAS=0/21 (0%) sem_area=0 total=0'


def test_linha_sem_mapa_em_ordem_de_contagem():
    from webapoio.rodada import linhas_area
    r = _resultado(6, {}, {}, sem_mapa={'saude': 1, 'bebidas': 3, '-': 1, 'automotivo': 1})
    assert linhas_area(r) == ('[area] sem_area=6 total=6',
                              '[area] sem_mapa: bebidas(3), -(1), automotivo(1), saude(1)')


def test_linha_area_da_rodada_com_fonte_esgotada():
    from webapoio.rodada import linhas_area
    deals = [deal_pelando(100 + i) for i in range(8)] + [deal_pelando(190 + i, status='expired') for i in range(3)]
    rotas = {ELAS: Resposta(200, pagina_pelando(deals)), TECH: _pelando(200, 10), PEL: _pelando(300, 2)}
    res, *_ = rodar(rotas, _cfg_fase_a())
    # Elas: 8/21 e o menu acabou; Tech: 4 na fase A + 6 na fase B; /recentes: 2 sem área
    assert linhas_area(res) == ('[area] ELAS=8/21! (40%) TECH=10/4 sem_area=2 total=20', None)


def test_cli_loga_a_linha_area_e_sem_mapa(tmp_path):
    import logging

    from web_falso import AGORA, AbrirFalso, Avisos, BancoFalso
    from webapoio import cli
    from webapoio.http import Http

    conf = tmp_path / 'conf'
    conf.mkdir()
    (conf / 'config.json').write_text(json.dumps({'pausa_s': [0, 0], 'sites': {
        'PELANDO': {'habilitado': True, 'menus': [ELAS], 'teto': None, 'sitemap': None},
        'PROMOBIT': {'habilitado': False},
        'PECHINCHOU': {'habilitado': True, 'menus': [PEC], 'teto': None, 'sitemap': None}}}), encoding='utf-8')
    promos = [_promo(500, 'saude'), _promo(501, 'eletronicos')]
    abrir = AbrirFalso({ELAS: _pelando(100, 3), PEC: Resposta(200, pagina_pechinchou(promos))})
    linhas = []

    class Coleta(logging.Handler):
        def emit(self, record):
            linhas.append((record.levelname, record.getMessage()))

    logger = logging.getLogger('captura_web')
    h, nivel = Coleta(), logger.level
    logger.addHandler(h)
    logger.setLevel(logging.DEBUG)
    try:
        codigo = cli.main(['--simular'], base=str(tmp_path), configurar=False, avisador=Avisos(),
                          agora=lambda: AGORA, fazer_banco=lambda c: BancoFalso(),
                          fazer_http=lambda ua, p, **kw: Http(ua, p, abrir=abrir, dormir=lambda s: None, **kw))
    finally:
        logger.removeHandler(h)
        logger.setLevel(nivel)
    assert codigo == 0
    area = [x for x in linhas if x[1].startswith('[area]')]
    assert area == [('INFO', '[area] ELAS=3/21! (60%) TECH=1/4! MEU_LAR=0/4! sem_area=1 total=5'),
                    ('DEBUG', '[area] sem_mapa: saude(1)')]


# -- ciclo 1 do Verifier: lado "sem !" e pausa na fase A ------------------------------------------------------

def test_fase_a_respeita_a_pausa_do_pelando():
    from datetime import timedelta

    from web_falso import AGORA, AbrirFalso, BancoFalso
    from webapoio.http import Http
    from webapoio.rodada import Rodada
    promos = [_promo(500 + i, 'moda-beleza-e-perfumaria') for i in range(2)]
    abrir = AbrirFalso({ELAS: _pelando(100, 30), PEC: Resposta(200, pagina_pechinchou(promos))})
    c = cfg(('PELANDO', 'PECHINCHOU'), por_menu=10, teto=70, menus={'PELANDO': [ELAS], 'PECHINCHOU': [PEC]})
    r = Rodada(c, Http('UA', (0, 0), abrir=abrir, dormir=lambda s: None), BancoFalso(), lambda: AGORA, {},
               pausas={'PELANDO': AGORA + timedelta(hours=1)})
    res = r.executar()
    assert abrir.urls == [PEC]
    # Elas sem `!`: o menu do Pelando nem foi lido; Tech e Meu Lar só têm o Pechinchou, que acabou
    assert res.gravadas == 2 and res.esgotadas == {'TECH', 'MEU_LAR'}


def test_area_so_do_pechinchou_sem_exclamacao_se_o_menu_nao_acabou():
    from webapoio.rodada import linhas_area
    promos = [_promo(500 + i, 'saude') for i in range(3)]
    rotas = {PEC: Resposta(200, pagina_pechinchou(promos))}
    c = cfg(('PECHINCHOU',), teto=70)
    c['sites']['PECHINCHOU']['teto'] = 1
    res, *_ = rodar(rotas, c)
    assert linhas_area(res)[0] == '[area] ELAS=0/21 (0%) TECH=0/4 MEU_LAR=0/4 sem_area=1 total=1'


def test_area_do_pechinchou_sem_exclamacao_com_complemento_pendente():
    from web_falso import pagina_pechinchou_promo, sm_xml
    from webapoio.rodada import linhas_area
    sitemap = 'https://pechinchou.com.br/sitemap/last-offers.xml'
    menu = [_promo(500, 'saude'), _promo(501, 'saude'), promo_pechinchou(509, status='CLOSED')]
    rotas = {PEC: Resposta(200, pagina_pechinchou(menu)),
             sitemap: Resposta(200, sm_xml('a', 'b', base='https://pechinchou.com.br/promo/')),
             'https://pechinchou.com.br/promo/a': Resposta(200, pagina_pechinchou_promo(_promo(502, 'saude')))}
    c = cfg(('PECHINCHOU',), teto=3)
    c['sites']['PECHINCHOU'].update({'meta': 20, 'sitemap': sitemap})
    res, _, abrir, _ = rodar(rotas, c)
    # menu lido até o fim; o complemento (meta 20) ainda tinha o que ler quando o teto_rodada 3 parou a rodada
    assert abrir.urls == [PEC, sitemap, 'https://pechinchou.com.br/promo/a']
    assert linhas_area(res)[0] == '[area] ELAS=0/1 (0%) TECH=0/1 MEU_LAR=0/1 sem_area=3 total=3'


def _rodada_pechinchou_com_sitemap(meta, paginas):
    from web_falso import sm_xml
    sitemap = 'https://pechinchou.com.br/sitemap/last-offers.xml'
    menu = [_promo(500, 'saude'), _promo(501, 'saude'), promo_pechinchou(509, status='CLOSED')]
    rotas = {PEC: Resposta(200, pagina_pechinchou(menu)),
             sitemap: Resposta(200, sm_xml(*paginas, base='https://pechinchou.com.br/promo/'))}
    c = cfg(('PECHINCHOU',), teto=70)
    c['sites']['PECHINCHOU'].update({'meta': meta, 'sitemap': sitemap})
    res, _, abrir, _ = rodar(rotas, c)
    return res, abrir, sitemap


def test_area_do_pechinchou_com_exclamacao_quando_o_complemento_acaba():
    from webapoio.rodada import linhas_area
    res, abrir, sitemap = _rodada_pechinchou_com_sitemap(20, ('a', 'b'))
    # menu no fim; as duas páginas do sitemap dão 404 e o complemento acaba abaixo da meta
    assert abrir.urls == [PEC, sitemap, 'https://pechinchou.com.br/promo/a', 'https://pechinchou.com.br/promo/b']
    assert linhas_area(res)[0] == '[area] ELAS=0/21! (0%) TECH=0/4! MEU_LAR=0/4! sem_area=2 total=2'


def test_area_do_pechinchou_sem_exclamacao_com_meta_cheia():
    from webapoio.rodada import linhas_area
    res, abrir, _ = _rodada_pechinchou_com_sitemap(2, ('a', 'b'))
    # meta cheia: o complemento nem roda; parar por cota não é fonte esgotada
    assert abrir.urls == [PEC]
    assert linhas_area(res)[0] == '[area] ELAS=0/21 (0%) TECH=0/4 MEU_LAR=0/4 sem_area=2 total=2'


# -- Teto 40 do Pelando (decisão do dono de 23/12) ----------------------------------------------------------

def test_teto_padrao_do_pelando_deixa_vaga_aos_menus_gerais_depois_das_reservas():
    """Config padrão real: Elas 21, Família 4, Meu Lar 4 e Cultura 1 (só tem 1) somam 30 na fase A; com o teto
    padrão do Pelando (40) a fase B ainda grava 10 dos menus gerais, em rodízio."""
    import copy

    from webapoio.config import PADROES
    c = copy.deepcopy(PADROES)
    for k in ('PROMOBIT', 'PECHINCHOU'):
        c['sites'][k]['habilitado'] = False
    p = 'https://www.pelando.com.br'
    rotas = {f'{p}/recentes': _pelando(1000, 20), f'{p}/mais-baratos': _pelando(2000, 20),
             f'{p}/mais-quentes': _pelando(3000, 20),
             ELAS: _pelando(100, 21), FAM: _pelando(200, 4), LAR: _pelando(300, 4),
             f'{p}/c/cultura': _pelando(400, 1)}
    for vazio in ('tech-lover', 'esporte-e-vida', 'para-eles'):
        rotas[f'{p}/c/{vazio}'] = Resposta(200, pagina_pelando([]))
    res, _, _, banco = rodar(rotas, c)
    fase_a = _ids(100, 0, 21) + _ids(200, 0, 4) + _ids(300, 0, 4) + _ids(400, 0, 1)
    rec, bar, que = _ids(1000, 0, 4), _ids(2000, 0, 3), _ids(3000, 0, 3)
    fase_b = [rec[0], bar[0], que[0], rec[1], bar[1], que[1], rec[2], bar[2], que[2], rec[3]]
    assert _urls(banco) == fase_a + fase_b
    assert res.gravadas == 40
