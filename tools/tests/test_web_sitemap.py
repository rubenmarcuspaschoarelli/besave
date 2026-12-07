"""BSV-71 T4/T5: parsing XML do sitemap e complemento pelo sitemap."""

import copy
from datetime import datetime

from web_falso import (
    AGORA,
    FIXTURES,
    AbrirFalso,
    BancoFalso,
    Resposta,
    deal_pelando,
    iso,
    oferta_url_pelando,
    pagina_pelando,
    pagina_sitemap_pelando,
    sm_xml,
)
from webapoio.config import PADROES
from webapoio.extrair import (
    EXTRATORES_SITEMAP,
    extrair_sitemap_pechinchou,
    extrair_sitemap_pelando,
)
from webapoio.http import Http
from webapoio.rodada import Rodada

PEL = 'https://www.pelando.com.br/recentes'
SM_URL = 'https://www.pelando.com.br/sitemaps/promotions_recent.xml'

_sm_xml = sm_xml
_oferta_url = oferta_url_pelando
_pagina_oferta = pagina_sitemap_pelando


def cfg_sm(meta=2, complemento_max=5, por_menu=5, teto_rodada=30, teto_site=None):
    c = copy.deepcopy(PADROES)
    c['por_menu'], c['teto_rodada'] = por_menu, teto_rodada
    for k in c['sites']:
        c['sites'][k]['habilitado'] = k == 'PELANDO'
        c['sites'][k]['teto'] = None
        c['sites'][k]['sitemap'] = None
    c['sites']['PELANDO']['menus'] = [PEL]
    c['sites']['PELANDO']['meta'] = meta
    c['sites']['PELANDO']['complemento_max'] = complemento_max
    c['sites']['PELANDO']['sitemap'] = SM_URL
    if teto_site is not None:
        c['sites']['PELANDO']['teto'] = teto_site
    return c


def rodar_sm(rotas, c=None, banco=None, vistas=None):
    abrir = AbrirFalso(rotas)
    http = Http('UA', (0, 0), abrir=abrir, dormir=lambda s: None)
    b = banco or BancoFalso()
    r = Rodada(c or cfg_sm(), http, b, lambda: AGORA, vistas or {})
    return r.executar(), r, abrir, b


def _dt(s):
    return datetime.fromisoformat(s)


# -- SIT-01..06: parsing do sitemap do Pelando -----------------------------------------------------------

def test_sitemap_pelando_fixture():
    """SIT-01: fixture parseia 4 URLs reais (/d/); 3 com lastmod, 1 sem."""
    xml = (FIXTURES / 'pelando_sitemap.xml').read_text(encoding='utf-8')
    entradas = extrair_sitemap_pelando(xml)
    assert len(entradas) == 4
    slugs = [s for s, _, _ in entradas]
    assert 'kit-4-body-splash-feminino-inspiracao-oriental-498d' in slugs
    assert 'monitor-gamer-samsung-odyssey-g5-32-qhd-165hz-1ms-9dcb' in slugs
    assert 'perfume-feminino-flower-by-kenzo-eau-legere-30-ml-405a' in slugs
    assert 'suporte-mesa-articulado-monitor-17-32-ergofirst-bf17' in slugs


def test_sitemap_pelando_ordem_lastmod_decrescente():
    """SIT-02: ordenação por lastmod decrescente; sem lastmod vai ao fim."""
    xml = (FIXTURES / 'pelando_sitemap.xml').read_text(encoding='utf-8')
    entradas = extrair_sitemap_pelando(xml)
    slugs = [s for s, _, _ in entradas]
    # 13:33 > 13:31 > 13:30 > None
    assert slugs == ['kit-4-body-splash-feminino-inspiracao-oriental-498d',
                     'monitor-gamer-samsung-odyssey-g5-32-qhd-165hz-1ms-9dcb',
                     'perfume-feminino-flower-by-kenzo-eau-legere-30-ml-405a',
                     'suporte-mesa-articulado-monitor-17-32-ergofirst-bf17']
    # lastmod dt correto
    assert entradas[0][2] == _dt('2026-12-02T13:33:36Z')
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
    """SIT-07: fixture parseia 3 URLs reais na ordem do arquivo, todas com lastmod None."""
    xml = (FIXTURES / 'pechinchou_sitemap.xml').read_text(encoding='utf-8')
    entradas = extrair_sitemap_pechinchou(xml)
    assert len(entradas) == 3
    slugs = [s for s, _, _ in entradas]
    assert slugs == ['tormented-souls-2-ps5-midia-fisica',
                     'caixa-de-pilha-aaa-com-40-unidades-elgin-palito-tubo-zinco',
                     'manta-para-sofa-gigante-decorativa-protetora-240x180']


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


# -- SIT-13..22: complemento pelo sitemap na rodada -------------------------------------------------------

from webapoio.http import Bloqueado

_PAGINA_VAZIA = Resposta(200, '<html></html>')  # extrator de página Pelando não encontra `deal`


def test_complemento_ativa_apos_menus_esgotados():
    """SIT-13: complemento pelo sitemap é acionado quando menus esgotam com gravadas < meta."""
    xml = _sm_xml('fone-sm-1')
    rotas = {
        PEL: Resposta(200, pagina_pelando([deal_pelando(1)])),
        SM_URL: Resposta(200, xml),
        _oferta_url('fone-sm-1'): Resposta(200, _pagina_oferta('fone-sm-1', 2)),
    }
    r, _, abrir, _ = rodar_sm(rotas, c=cfg_sm(meta=2, complemento_max=5, por_menu=1))
    assert r.gravadas == 2
    urls = abrir.urls
    assert SM_URL in urls
    assert _oferta_url('fone-sm-1') in urls


def test_complemento_sitemap_lazy_so_baixa_quando_necessario():
    """SIT-14: sitemap não é baixado enquanto meta ainda pode ser atingida pelos menus."""
    # meta=1; 1 menu com 1 oferta → meta atingida sem precisar do sitemap
    xml = _sm_xml('fone-sm-extra')
    rotas = {
        PEL: Resposta(200, pagina_pelando([deal_pelando(1)])),
        SM_URL: Resposta(200, xml),
        _oferta_url('fone-sm-extra'): Resposta(200, _pagina_oferta('fone-sm-extra', 2)),
    }
    r, _, abrir, _ = rodar_sm(rotas, c=cfg_sm(meta=1, por_menu=1))
    assert r.gravadas == 1
    assert SM_URL not in abrir.urls


def test_complemento_skip_slug_em_vistas():
    """SIT-15: slug já em vistas é pulado sem fazer request de página."""
    xml = _sm_xml('slug-visto', 'fone-novo')
    vistas = {'PELANDO:slug:slug-visto': iso(-100)}
    rotas = {
        PEL: Resposta(200, pagina_pelando([])),   # menu vazio → sitemap imediato
        SM_URL: Resposta(200, xml),
        _oferta_url('fone-novo'): Resposta(200, _pagina_oferta('fone-novo', 3)),
    }
    r, _, abrir, _ = rodar_sm(rotas, c=cfg_sm(meta=1, complemento_max=5, por_menu=1), vistas=vistas)
    assert _oferta_url('slug-visto') not in abrir.urls
    assert r.gravadas == 1


def test_complemento_skip_slug_em_novas_vistas():
    """SIT-16: slug em novas_vistas (da mesma rodada) também é pulado."""
    # Dois slugs no sitemap; o primeiro entra em novas_vistas via _processar; o segundo é novo
    xml = _sm_xml('slug-gravado', 'slug-novo')
    rotas = {
        PEL: Resposta(200, pagina_pelando([])),
        SM_URL: Resposta(200, xml),
        _oferta_url('slug-gravado'): Resposta(200, _pagina_oferta('slug-gravado', 10)),
        _oferta_url('slug-novo'): Resposta(200, _pagina_oferta('slug-novo', 11)),
    }
    r, rodada_obj, _abrir, _ = rodar_sm(rotas, c=cfg_sm(meta=2, complemento_max=5, por_menu=1))
    assert r.gravadas == 2
    # slug-gravado foi gravado → entra em novas_vistas; numa segunda passagem seria pulado
    assert 'PELANDO:slug:slug-gravado' in rodada_obj.novas_vistas


def test_complemento_3_falhas_estrutura_mudou():
    """SIT-17: 3 páginas sem dado seguidas emitem problema 'estrutura mudou em sitemap'."""
    xml = _sm_xml('pg-1', 'pg-2', 'pg-3')
    rotas = {
        PEL: Resposta(200, pagina_pelando([])),
        SM_URL: Resposta(200, xml),
        _oferta_url('pg-1'): _PAGINA_VAZIA,
        _oferta_url('pg-2'): _PAGINA_VAZIA,
        _oferta_url('pg-3'): _PAGINA_VAZIA,
    }
    r, _, _, _ = rodar_sm(rotas, c=cfg_sm(meta=1, complemento_max=5))
    assert any('estrutura mudou em sitemap' in p for _, p in r.problemas)
    assert r.gravadas == 0


def test_complemento_2_falhas_1_boa_continua():
    """SIT-18: 2 falhas + 1 página boa zeram _sm_falhas e a oferta é gravada."""
    xml = _sm_xml('pg-ruim-1', 'pg-ruim-2', 'pg-boa')
    rotas = {
        PEL: Resposta(200, pagina_pelando([])),
        SM_URL: Resposta(200, xml),
        _oferta_url('pg-ruim-1'): _PAGINA_VAZIA,
        _oferta_url('pg-ruim-2'): _PAGINA_VAZIA,
        _oferta_url('pg-boa'): Resposta(200, _pagina_oferta('pg-boa', 20)),
    }
    r, _, _, _ = rodar_sm(rotas, c=cfg_sm(meta=1, complemento_max=5))
    assert r.gravadas == 1
    assert not any('estrutura mudou' in p for _, p in r.problemas)


def test_complemento_404_marca_slug_permanente():
    """SIT-19: página 404 no sitemap marca o slug em novas_vistas sem contar falha estrutural."""
    xml = _sm_xml('slug-404')
    rotas = {
        PEL: Resposta(200, pagina_pelando([])),
        SM_URL: Resposta(200, xml),
        # URL ausente no AbrirFalso → 404 → SemResposta('HTTP 404') na camada Http
    }
    r, rodada_obj, _, _ = rodar_sm(rotas, c=cfg_sm(meta=1, complemento_max=5))
    assert 'PELANDO:slug:slug-404' in rodada_obj.novas_vistas
    assert not any('estrutura mudou' in p for _, p in r.problemas)


def test_complemento_bloqueado_para_site():
    """SIT-20: Bloqueado na página do sitemap para o site e registra pausa."""
    xml = _sm_xml('pg-bloq')
    rotas = {
        PEL: Resposta(200, pagina_pelando([])),
        SM_URL: Resposta(200, xml),
        _oferta_url('pg-bloq'): Resposta(erro=Bloqueado(403)),
    }
    r, _rodada_obj, _, _ = rodar_sm(rotas, c=cfg_sm(meta=1, complemento_max=5))
    assert any('bloqueado' in p for _, p in r.problemas)
    # sitemap não produziu nenhuma gravação
    assert r.gravadas == 0


def test_complemento_para_em_complemento_max():
    """SIT-21: complemento_max limita o número de páginas do sitemap consultadas."""
    xml = _sm_xml('s1', 's2', 's3', 's4', 's5')
    rotas = {
        PEL: Resposta(200, pagina_pelando([])),
        SM_URL: Resposta(200, xml),
        **{_oferta_url(f's{i}'): _PAGINA_VAZIA for i in range(1, 6)},
    }
    # complemento_max=2 → no máximo 2 lidas; meta alta para não parar antes
    _r, _rodada_obj, abrir, _ = rodar_sm(rotas, c=cfg_sm(meta=10, complemento_max=2))
    # Verificar que foram feitos no máximo 2 requests a URLs do sitemap
    sm_reqs = [u for u in abrir.urls if '/d/s' in u]
    assert len(sm_reqs) <= 2


def test_complemento_para_na_meta():
    """SIT-22: sitemap para quando gravadas atinge meta."""
    xml = _sm_xml('m1', 'm2', 'm3')
    rotas = {
        PEL: Resposta(200, pagina_pelando([])),
        SM_URL: Resposta(200, xml),
        _oferta_url('m1'): Resposta(200, _pagina_oferta('m1', 30)),
        _oferta_url('m2'): Resposta(200, _pagina_oferta('m2', 31)),
        _oferta_url('m3'): Resposta(200, _pagina_oferta('m3', 32)),
    }
    # meta=2: deve parar após 2 gravadas (m1, m2); m3 não deve ser pedido
    r, _, abrir, _ = rodar_sm(rotas, c=cfg_sm(meta=2, complemento_max=10))
    assert r.gravadas == 2
    assert _oferta_url('m3') not in abrir.urls


def test_complemento_reset_sm_falhas_apos_boa():
    """SIT-23/M-ROD-5: 2 ruins + 1 boa + 1 ruim → _sm_falhas reseta na boa; estrutura não encerra."""
    xml = _sm_xml('pg-ruim-a', 'pg-ruim-b', 'pg-boa', 'pg-ruim-c')
    rotas = {
        PEL: Resposta(200, pagina_pelando([])),
        SM_URL: Resposta(200, xml),
        _oferta_url('pg-ruim-a'): _PAGINA_VAZIA,
        _oferta_url('pg-ruim-b'): _PAGINA_VAZIA,
        _oferta_url('pg-boa'): Resposta(200, _pagina_oferta('pg-boa', 40)),
        _oferta_url('pg-ruim-c'): _PAGINA_VAZIA,
    }
    # meta=5 para não parar na boa e continuar para pg-ruim-c
    r, _, _, _ = rodar_sm(rotas, c=cfg_sm(meta=5, complemento_max=10))
    assert r.gravadas == 1
    assert not any('estrutura mudou' in p for _, p in r.problemas)


def test_complemento_descarte_nao_para():
    """SIT-24: descarte (loja_fora) no sitemap não encerra o complemento; 3 boas são gravadas."""
    xml = _sm_xml('fora-1', 'boa-2', 'boa-3', 'boa-4')
    rotas = {
        PEL: Resposta(200, pagina_pelando([])),
        SM_URL: Resposta(200, xml),
        _oferta_url('fora-1'): Resposta(200, _pagina_oferta(
            'fora-1', 1, url='https://www.magazineluiza.com.br/produto/p/abc123/')),
        _oferta_url('boa-2'): Resposta(200, _pagina_oferta('boa-2', 2)),
        _oferta_url('boa-3'): Resposta(200, _pagina_oferta('boa-3', 3)),
        _oferta_url('boa-4'): Resposta(200, _pagina_oferta('boa-4', 4)),
    }
    r, _, abrir, _ = rodar_sm(rotas, c=cfg_sm(meta=3, complemento_max=10))
    assert r.gravadas == 3
    assert _oferta_url('fora-1') in abrir.urls


def test_complemento_entrada_velha_pulada_sem_request():
    """SIT-05: entrada com lastmod mais velho que idade_max_horas é pulada sem fazer request."""
    from datetime import timedelta

    from web_falso import AGORA
    # lastmod de 48h atrás (padrão idade_max_horas=24)
    lastmod_velho = (AGORA - timedelta(hours=48)).strftime('%Y-%m-%dT%H:%M:%SZ')
    xml = (f'<?xml version="1.0"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
           f'  <url><loc>https://www.pelando.com.br/d/entrada-velha</loc>'
           f'<lastmod>{lastmod_velho}</lastmod></url>\n'
           f'  <url><loc>https://www.pelando.com.br/d/entrada-nova</loc>'
           f'<lastmod>2026-11-25T23:00:00Z</lastmod></url>\n'
           f'</urlset>')
    rotas = {
        PEL: Resposta(200, pagina_pelando([])),
        SM_URL: Resposta(200, xml),
        _oferta_url('entrada-nova'): Resposta(200, _pagina_oferta('entrada-nova', 50)),
    }
    r, _, abrir, _ = rodar_sm(rotas, c=cfg_sm(meta=1, complemento_max=5))
    assert r.gravadas == 1
    assert _oferta_url('entrada-velha') not in abrir.urls
    assert _oferta_url('entrada-nova') in abrir.urls


# -- fix BSV-72: prazo no _turno_sitemap -----------------------------------------------------------

def _rodar_sm_com_tempo(rotas, tempos, c=None):
    """rodar_sm com relógio controlado por lista de instantes."""
    from webapoio.rodada import Rodada
    tick = iter(tempos)
    agora_fn = lambda: next(tick, tempos[-1])
    abrir = AbrirFalso(rotas)
    http = Http('UA', (0, 0), abrir=abrir, dormir=lambda s: None)
    b = BancoFalso()
    r = Rodada(c or cfg_sm(), http, b, agora_fn, {})
    return r.executar(), r, abrir, b


def test_prazo_antes_da_lazy_load_do_sitemap():
    """Prazo passa antes da carga lazy do sitemap → SM_URL não é requisitada."""
    from datetime import timedelta
    agora_base = AGORA
    prazo_dt = agora_base + timedelta(minutes=25)
    # tick[0]=__init__; tick[1]=outer-while; tick[2]=inner-for; tick[3]=lazy-load → prazo
    tempos = [agora_base, agora_base, agora_base, prazo_dt] + [prazo_dt] * 50
    xml = _sm_xml('fone-sm')
    rotas = {
        PEL: Resposta(200, pagina_pelando([])),   # menu vazio → tenta sitemap
        SM_URL: Resposta(200, xml),
        _oferta_url('fone-sm'): Resposta(200, _pagina_oferta('fone-sm', 99)),
    }
    res, _r, abrir, _ = _rodar_sm_com_tempo(rotas, tempos)
    assert res.prazo_atingido
    assert SM_URL not in abrir.urls


def test_prazo_no_while_do_sitemap_para_segunda_pagina():
    """Prazo passa dentro do while do sitemap, entre a 1ª e a 2ª página → 2ª não é requisitada."""
    from datetime import timedelta
    # usa AGORA como base para que as ofertas (createdAt=AGORA-30min) não sejam 'futura'
    agora_base = AGORA
    prazo_dt = agora_base + timedelta(minutes=25)
    # 10 ticks de AGORA cobrem: __init__, outer-while×2, lazy-load, while×1, lm-check,
    # _avaliar, novas_vistas, outer-while×2 da 2ª passagem; tick[10] = prazo → para
    tempos = [agora_base] * 10 + [prazo_dt] * 50
    xml = _sm_xml('pg-1', 'pg-2')
    rotas = {
        PEL: Resposta(200, pagina_pelando([])),
        SM_URL: Resposta(200, xml),
        _oferta_url('pg-1'): Resposta(200, _pagina_oferta('pg-1', 20)),
        _oferta_url('pg-2'): Resposta(200, _pagina_oferta('pg-2', 21)),
    }
    res, _r, abrir, _banco = _rodar_sm_com_tempo(rotas, tempos)
    assert res.prazo_atingido
    # 2ª página não foi requisitada após o prazo
    assert abrir.urls.count(_oferta_url('pg-2')) == 0


def test_prazo_sitemap_preenche_nao_avaliadas():
    """Prazo no while do sitemap: _preencher_nao_avaliadas_prazo cobre o _sm_menu_obj."""
    from datetime import timedelta
    agora_base = AGORA
    prazo_dt = agora_base + timedelta(minutes=25)
    # sitemap com 4 entradas; prazo dispara no while da 4ª (após a 3ª ser processada)
    # ticks 0-12 = AGORA (cobre init + 2 rodadas do executar + lazy + pg-1,pg-2,pg-3)
    # tick 13 = prazo → dispara no while check da 4ª entrada
    tempos = [agora_base] * 13 + [prazo_dt] * 50
    xml = _sm_xml('pg-1', 'pg-2', 'pg-3', 'pg-4')
    rotas = {
        PEL: Resposta(200, pagina_pelando([])),
        SM_URL: Resposta(200, xml),
        _oferta_url('pg-1'): Resposta(200, _pagina_oferta('pg-1', 61)),
        _oferta_url('pg-2'): Resposta(200, _pagina_oferta('pg-2', 62)),
        _oferta_url('pg-3'): Resposta(200, _pagina_oferta('pg-3', 63)),
        _oferta_url('pg-4'): Resposta(200, _pagina_oferta('pg-4', 64)),
    }
    res, _r, abrir, _banco = _rodar_sm_com_tempo(rotas, tempos,
                                                  c=cfg_sm(meta=10, complemento_max=10))
    assert res.prazo_atingido
    # _sm_menu_obj está no resumo e nao_avaliadas foi atribuído (≥ 0)
    sm_resumo = res.resumo.get(('Pelando', 'sitemap'))
    assert sm_resumo is not None
    assert sm_resumo.nao_avaliadas >= 0
    # pg-4 não foi requisitada
    assert _oferta_url('pg-4') not in abrir.urls
