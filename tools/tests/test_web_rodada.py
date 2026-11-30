"""BSV-66 Saída 7: cotas com rodízio, avisos (texto inteiro), --simular, trava; fixtures de ponta a ponta."""

import json
from decimal import Decimal

import pytest
from test_web_filtros import PEC, PEL, PRO, cfg, rodar
from web_falso import (
    AGORA,
    AbrirFalso,
    Avisos,
    BancoFalso,
    Resposta,
    deal_pelando,
    fixture,
    oferta_promobit,
    pagina_pechinchou,
    pagina_pelando,
    pagina_promobit,
    promo_pechinchou,
    redirect_promobit,
)
from webapoio import cli
from webapoio.banco import BancoFora
from webapoio.estado import Trava, gravar_pausas, ler_pausas
from webapoio.http import Http
from webapoio.rodada import mensagem

PEL2 = 'https://www.pelando.com.br/mais-quentes'
PRO2 = 'https://www.promobit.com.br/promocoes/recentes/'
PEC2 = 'https://pechinchou.com.br/destaques'
RED = 'https://www.promobit.com.br/Redirect/to/{}/'
TRES = ('PELANDO', 'PROMOBIT', 'PECHINCHOU')


def _rotas_tres_sites(n=4):
    rotas = {}
    for menu, base in ((PEL, 100), (PEL2, 200)):
        rotas[menu] = Resposta(200, pagina_pelando([deal_pelando(base + i) for i in range(n)]))
    for menu, base in ((PRO, 300), (PRO2, 400)):
        rotas[menu] = Resposta(200, pagina_promobit([oferta_promobit(base + i) for i in range(n)]))
        for i in range(n):
            rotas[RED.format(base + i)] = Resposta(200, redirect_promobit(
                f'https://www.amazon.com.br/dp/B0PROM{base + i:04d}?tag=promobit-d-20'))
    for menu, base in ((PEC, 500), (PEC2, 600)):
        rotas[menu] = Resposta(200, pagina_pechinchou([promo_pechinchou(base + i) for i in range(n)]))
    return rotas


MENUS2 = {'PELANDO': [PEL, PEL2], 'PROMOBIT': [PRO, PRO2], 'PECHINCHOU': [PEC, PEC2]}


def test_rodizio_entre_sites_e_menus_com_teto():
    res, _, abrir, banco = rodar(_rotas_tres_sites(), cfg(TRES, por_menu=2, teto=7, menus=MENUS2))
    assert [g['url'] for g in banco.gravadas] == [
        'https://www.amazon.com.br/dp/B0PELA0100',
        'https://www.amazon.com.br/dp/B0PROM0300',
        'https://www.amazon.com.br/dp/B0PECH0500',
        'https://www.amazon.com.br/dp/B0PELA0200',
        'https://www.amazon.com.br/dp/B0PROM0400',
        'https://www.amazon.com.br/dp/B0PECH0600',
        'https://www.amazon.com.br/dp/B0PELA0101',
    ]
    # teto atingido: nenhuma requisição depois da 7ª gravação
    assert abrir.urls == [PEL, PRO, RED.format(300), PEC, PEL2, PRO2, RED.format(400), PEC2]
    assert res.gravadas == 7


def test_por_menu_limita_cada_menu():
    res, _, abrir, banco = rodar(_rotas_tres_sites(), cfg(('PELANDO',), por_menu=2, teto=30, menus=MENUS2))
    assert [g['url'] for g in banco.gravadas] == [
        'https://www.amazon.com.br/dp/B0PELA0100', 'https://www.amazon.com.br/dp/B0PELA0200',
        'https://www.amazon.com.br/dp/B0PELA0101', 'https://www.amazon.com.br/dp/B0PELA0201']
    assert abrir.urls == [PEL, PEL2]
    assert [r.gravadas for r in res.resumo.values()] == [2, 2]


def test_teto_30_divide_os_tres_sites():
    rotas = _rotas_tres_sites(n=6)
    _res, _, _, banco = rodar(rotas, cfg(TRES, por_menu=5, teto=30, menus=MENUS2))
    origens = [g['origem'] for g in banco.gravadas]
    assert len(origens) == 30
    assert {o: origens.count(o) for o in set(origens)} == {'PELANDO': 10, 'PROMOBIT': 10, 'PECHINCHOU': 10}


def test_menu_esgotado_passa_ao_proximo_no_mesmo_turno():
    rotas = _rotas_tres_sites()
    rotas[PEL] = Resposta(200, pagina_pelando([deal_pelando(1, status='expired')]))
    _res, _, _abrir, banco = rodar(rotas, cfg(('PELANDO',), por_menu=1, teto=30, menus=MENUS2))
    assert [g['url'] for g in banco.gravadas] == ['https://www.amazon.com.br/dp/B0PELA0200']


# -- avisos ---------------------------------------------------------------------------------------------

def test_403_para_o_site_os_outros_seguem_e_uma_mensagem():
    rotas = _rotas_tres_sites()
    rotas[PRO] = Resposta(403)
    res, _, abrir, banco = rodar(rotas, cfg(TRES, por_menu=1, teto=30, menus=MENUS2))
    assert PRO2 not in abrir.urls and abrir.urls.count(PRO) == 1
    assert {g['origem'] for g in banco.gravadas} == {'PELANDO', 'PECHINCHOU'}
    assert mensagem(res) == 'Captura web: Promobit bloqueado (HTTP 403). Gravadas 4 oferta(s).'


def test_429_no_redirect_tambem_para_o_site():
    rotas = _rotas_tres_sites()
    rotas[RED.format(300)] = Resposta(429)
    res, _, abrir, _ = rodar(rotas, cfg(('PROMOBIT',), menus=MENUS2))
    assert abrir.urls == [PRO, RED.format(300)]
    assert mensagem(res) == 'Captura web: Promobit bloqueado (HTTP 429). Gravadas 0 oferta(s).'


def test_estrutura_mudou_e_sem_resposta_numa_mensagem():
    rotas = _rotas_tres_sites()
    rotas[PEL2] = Resposta(200, '<html>layout novo</html>')
    rotas[PEC] = Resposta(503)
    res, *_ = rodar(rotas, cfg(TRES, por_menu=1, teto=30, menus=MENUS2))
    assert mensagem(res) == ('Captura web: Pelando estrutura mudou em /mais-quentes; Pechinchou sem resposta. '
                             'Gravadas 4 oferta(s).')


def test_tudo_ok_sem_mensagem_e_site_sem_oferta_valida_nao_e_problema():
    rotas = _rotas_tres_sites()
    rotas[PEL] = Resposta(200, pagina_pelando([deal_pelando(1, status='expired')]))
    rotas[PEL2] = Resposta(200, pagina_pelando([]))
    res, *_ = rodar(rotas, cfg(TRES, menus=MENUS2))
    assert res.problemas == []
    assert mensagem(res) is None


def test_banco_fora_no_meio_para_a_rodada():
    class Cai(BancoFalso):
        def gravar(self, linha):
            if self.gravadas:
                raise BancoFora('ORA-03113')
            return super().gravar(linha)

    res, _, abrir, _banco = rodar(_rotas_tres_sites(), cfg(TRES, menus=MENUS2), banco=Cai())
    assert res.banco_fora and res.gravadas == 1
    assert abrir.urls == [PEL, PRO, RED.format(300)]
    assert mensagem(res) == 'Captura web: banco fora do ar; gravadas 1 oferta(s) antes da falha.'


# -- ponta a ponta sobre as fixtures reais ----------------------------------------------------------------

def test_fixtures_reais_ponta_a_ponta():
    rotas = {PEL: Resposta(200, fixture('pelando_lista.html')),
             PRO: Resposta(200, fixture('promobit_lista.html')),
             PEC: Resposta(200, fixture('pechinchou_lista.html')),
             RED.format(3255118): Resposta(200, fixture('promobit_redirect.html')),
             RED.format(3255116): Resposta(200, redirect_promobit(
                 'https://www.amazon.com.br/dp/B0CARREG01?tag=promobit-d-20')),
             RED.format(3255208): Resposta(200, redirect_promobit(
                 'https://www.mercadolivre.com.br/gta-vi/p/MLB55443322?matt_tool=promobit#reviews')),
             RED.format(3255106): Resposta(200, redirect_promobit(
                 'https://shopee.com.br/Fralda-Pampers-i.11111.22222?utm_source=promobit')),
             'https://meli.la/29Szz1p': Resposta(302, location=(
                 'https://produto.mercadolivre.com.br/MLB-3456789012-oculos-pace-_JM?matt_word=pechinchou'))}
    res, _, _, banco = rodar(rotas, cfg(TRES))
    # rodízio: 140513 (antiga) e 137960 (CLOSED) passam no mesmo turno do Pechinchou; Magalu nunca entra
    linhas = [(g['origem'], g['loja'], g['url'], g['preco_por'], g['preco_de'], g['cupom'], g['cupom_loja'])
              for g in banco.gravadas]
    assert linhas == [
        ('PELANDO', 'AMAZON', 'https://www.amazon.com.br/dp/B0FP8KDP36', Decimal('181.00'), None, None, None),
        ('PROMOBIT', 'AMAZON', 'https://www.amazon.com.br/dp/B0GSBW1WV7', Decimal('19.69'), Decimal('23.99'),
         None, None),
        ('PECHINCHOU', 'AMAZON', 'https://www.amazon.com.br/dp/B088C4QZV2', Decimal('23.97'), Decimal('29.90'),
         None, None),
        ('PELANDO', 'AMAZON', 'https://www.amazon.com.br/dp/B0FV52C6FM', Decimal('5.99'), None, None, None),
        ('PROMOBIT', 'AMAZON', 'https://www.amazon.com.br/dp/B0CARREG01', Decimal('25.00'), Decimal('28.87'),
         None, None),
        ('PECHINCHOU', 'MERCADO LIVRE', 'https://produto.mercadolivre.com.br/MLB-3456789012-oculos-pace-_JM',
         Decimal('76.00'), Decimal('199.00'), 'FORTUNABLACK15', 'MERCADO LIVRE'),
        ('PELANDO', 'SHOPEE', 'https://shopee.com.br/product/1599614108/58261587064', Decimal('570.00'), None,
         None, None),
        ('PROMOBIT', 'MERCADO LIVRE', 'https://www.mercadolivre.com.br/gta-vi/p/MLB55443322', Decimal('343.48'),
         Decimal('499.00'), 'LIVREOFF', 'MERCADO LIVRE'),
        ('PROMOBIT', 'SHOPEE', 'https://shopee.com.br/product/11111/22222', Decimal('118.66'), Decimal('227.12'),
         None, None),
    ]
    assert banco.gravadas[0]['titulo'] == 'Fone Samsung Galaxy Buds Core sem fio'
    # 140513 (Pechinchou) foi publicada há 33 h: antiga
    assert res.resumo[('Pechinchou', '/recentes')].descartes['antiga'] == 1
    assert mensagem(res) is None
    # nada com marca de terceiro
    texto = json.dumps([g['url'] for g in banco.gravadas])
    for marca in ('tag=', 'utm_', 'matt_', 'meli.la', 'amzn.to'):
        assert marca not in texto


def test_so_paginas_da_spec_sao_pedidas():
    import re
    _res, _, abrir, _ = rodar(_rotas_tres_sites(n=6), cfg(TRES, menus=MENUS2))
    permitidas = {u for menus in MENUS2.values() for u in menus}
    for url in abrir.urls:
        assert url in permitidas or re.fullmatch(r'https://www\.promobit\.com\.br/Redirect/to/\d+/', url), url
        assert '/api/' not in url


def test_log_sem_url_de_terceiro(caplog):
    test_fixtures_reais_ponta_a_ponta()
    texto = caplog.text
    for marca in ('tag=', 'utm_', 'matt_', 'mmp_pid', 'seller_id', 'promoter_id'):
        assert marca not in texto


# -- CLI: --simular, estado local, trava ----------------------------------------------------------------

def _cli(tmp_path, argv, banco, avisos, rotas=None):
    rotas = rotas if rotas is not None else _rotas_tres_sites()
    conf = tmp_path / 'conf'
    conf.mkdir(exist_ok=True)
    sites_cfg = {}
    for k, v in MENUS2.items():
        s = {'habilitado': True, 'menus': v, 'teto': None}
        if k == 'PROMOBIT':
            s.update({'intervalo_redirect_s': 0, 'redirect_max': 10000})
        sites_cfg[k] = s
    (conf / 'config.json').write_text(json.dumps({'pausa_s': [0, 0], 'sites': sites_cfg}),
                                      encoding='utf-8')
    abrir = AbrirFalso(rotas)
    codigo = cli.main(argv, base=str(tmp_path), configurar=False, avisador=avisos, agora=lambda: AGORA,
                      fazer_http=lambda ua, p: Http(ua, p, abrir=abrir, dormir=lambda s: None),
                      fazer_banco=lambda c: banco)
    return codigo, abrir


def test_simular_nao_grava_nem_atualiza_estado(tmp_path):
    banco, avisos = BancoFalso(), Avisos()
    codigo, _abrir = _cli(tmp_path, ['--simular'], banco, avisos)
    assert codigo == 0
    assert banco.gravadas == []
    assert banco.consultas  # as consultas de já vista rodam
    assert not (tmp_path / 'estado' / 'vistas.json').exists()
    assert avisos.textos == []


def test_simular_respeita_cotas():
    res, _, _, banco = rodar(_rotas_tres_sites(), cfg(TRES, por_menu=2, teto=7, menus=MENUS2), simular=True)
    assert res.gravadas == 7 and banco.gravadas == []
    assert [linha['url'] for linha in res.linhas][:3] == ['https://www.amazon.com.br/dp/B0PELA0100',
                                                          'https://www.amazon.com.br/dp/B0PROM0300',
                                                          'https://www.amazon.com.br/dp/B0PECH0500']


def test_segunda_rodada_pula_as_ja_gravadas(tmp_path):
    banco = BancoFalso()
    codigo, _ = _cli(tmp_path, [], banco, Avisos())
    assert codigo == 0 and len(banco.gravadas) == 24
    vistas = json.loads((tmp_path / 'estado' / 'vistas.json').read_text(encoding='utf-8'))
    assert 'PELANDO:p100' in vistas and 'PROMOBIT:300' in vistas and 'PECHINCHOU:500:produto-500' in vistas
    banco2 = BancoFalso()
    _, abrir2 = _cli(tmp_path, [], banco2, Avisos())
    assert banco2.gravadas == []
    # Promobit: já vista no estado local não gasta o redirect
    assert not any('/Redirect/to/' in u for u in abrir2.urls)


def test_banco_fora_no_inicio_avisa_e_nao_le_sites(tmp_path):
    avisos = Avisos()
    codigo, abrir = _cli(tmp_path, [], BancoFalso(conecta=False), avisos)
    assert codigo == 1
    assert abrir.urls == []
    assert avisos.textos == ['Captura web: banco fora do ar; gravadas 0 oferta(s) antes da falha.']


def test_mensagem_vai_ao_avisador_uma_vez(tmp_path):
    rotas = _rotas_tres_sites()
    rotas[PRO] = Resposta(403)
    rotas[PEC2] = Resposta(200, '<html/>')
    avisos = Avisos()
    _cli(tmp_path, [], BancoFalso(), avisos, rotas)
    assert avisos.textos == [('Captura web: Promobit bloqueado (HTTP 403); Pechinchou estrutura mudou em '
                             '/destaques. Gravadas 12 oferta(s).')]


def test_segunda_instancia_sai_com_codigo_2(tmp_path):
    banco = BancoFalso()
    with Trava(str(tmp_path / 'estado' / 'rodada.lock')):
        codigo, abrir = _cli(tmp_path, [], banco, Avisos())
    assert codigo == 2
    assert abrir.urls == [] and banco.gravadas == []
    codigo, _ = _cli(tmp_path, ['--simular'], BancoFalso(), Avisos())
    assert codigo == 0  # trava liberada


@pytest.mark.parametrize('argv', [['--simular'], []])
def test_log_de_arquivo_com_rotacao_14_dias(tmp_path, argv):
    import logging
    cli.configurar_log(str(tmp_path))
    try:
        (h,) = [h for h in logging.getLogger('captura_web').handlers if hasattr(h, 'backupCount')]
        assert (h.backupCount, h.when) == (14, 'MIDNIGHT')
        assert h.baseFilename == str(tmp_path / 'log' / 'captura_web.log')
    finally:
        for h in list(logging.getLogger('captura_web').handlers):
            logging.getLogger('captura_web').removeHandler(h)
            h.close()
        logging.getLogger('captura_web').propagate = True


def test_resumo_lidas_validas_gravadas_e_descartes_da_fixture():
    from webapoio.rodada import linhas_resumo
    res, *_ = rodar({PEL: Resposta(200, fixture('pelando_lista.html'))}, cfg(('PELANDO',)))
    assert linhas_resumo(res) == [
        ('[resumo] Pelando /recentes: lidas=6 validas=4 gravadas=3 descartes: loja_fora=1, status=1, tipo=1 '
        'ids=[1001, 1002, 1003]')]


def test_resumo_conta_nao_avaliadas_quando_o_site_para():
    from webapoio.rodada import linhas_resumo
    ofs = [oferta_promobit(1, dominio='magazineluiza.com.br')] + [oferta_promobit(10 + i) for i in range(11)]
    rotas = {PRO: Resposta(200, pagina_promobit(ofs)), RED.format(10): Resposta(429)}
    res, _, abrir, _ = rodar(rotas, cfg(('PROMOBIT',)))
    assert abrir.urls == [PRO, RED.format(10)]
    assert linhas_resumo(res) == [
        '[resumo] Promobit /: lidas=12 validas=1 gravadas=0 nao_avaliadas=11 descartes: loja_fora=1 ids=[]']
    assert mensagem(res) == 'Captura web: Promobit bloqueado (HTTP 429). Gravadas 0 oferta(s).'


def test_resumo_conta_nao_avaliadas_em_todos_os_menus_lidos_do_site():
    from webapoio.rodada import linhas_resumo
    rotas = _rotas_tres_sites(n=3)
    rotas[RED.format(301)] = Resposta(403)  # 3º turno: volta ao menu / e o 2º redirect dele é recusado
    res, *_ = rodar(rotas, cfg(('PROMOBIT',), menus=MENUS2))
    assert linhas_resumo(res) == [
        '[resumo] Promobit /: lidas=3 validas=1 gravadas=1 nao_avaliadas=2 descartes: - ids=[1001]',
        ('[resumo] Promobit /promocoes/recentes/: lidas=3 validas=1 gravadas=1 nao_avaliadas=2 descartes: - '
        'ids=[1002]')]


def test_nao_avaliadas_conta_tambem_as_invalidas_avaliadas():
    from webapoio.rodada import linhas_resumo
    ofs = ([oferta_promobit(1, dominio='magazineluiza.com.br'), oferta_promobit(2, status='FINISHED')]
           + [oferta_promobit(10 + i) for i in range(11)])
    rotas = {PRO: Resposta(200, pagina_promobit(ofs)), RED.format(10): Resposta(429)}
    res, *_ = rodar(rotas, cfg(('PROMOBIT',)))
    assert linhas_resumo(res) == [
        ('[resumo] Promobit /: lidas=13 validas=1 gravadas=0 nao_avaliadas=11 descartes: loja_fora=1, status=1 '
        'ids=[]')]


# -- BSV-70: ler_pausas / gravar_pausas -----------------------------------------------------------------------

def test_ler_pausas_ausente(tmp_path):
    assert ler_pausas(str(tmp_path / 'nao-existe.json'), AGORA) == {}


def test_ler_pausas_ilegivel(tmp_path, caplog):
    import logging
    p = tmp_path / 'pausas.json'
    p.write_text('{invalido', encoding='utf-8')
    with caplog.at_level(logging.WARNING, logger='captura_web'):
        resultado = ler_pausas(str(p), AGORA)
    assert resultado == {}
    assert any('pausas' in r.getMessage() for r in caplog.records)


def test_ler_pausas_expirada_sai(tmp_path):
    from datetime import UTC, timedelta
    p = tmp_path / 'pausas.json'
    passado = (AGORA - timedelta(hours=1)).isoformat().replace('+00:00', 'Z')
    p.write_text(f'{{"PROMOBIT": "{passado}"}}', encoding='utf-8')
    assert ler_pausas(str(p), AGORA) == {}


def test_ler_pausas_vigente(tmp_path):
    from datetime import UTC, timedelta
    p = tmp_path / 'pausas.json'
    futuro = (AGORA + timedelta(hours=12)).isoformat().replace('+00:00', 'Z')
    p.write_text(f'{{"PROMOBIT": "{futuro}"}}', encoding='utf-8')
    result = ler_pausas(str(p), AGORA)
    assert 'PROMOBIT' in result
    assert result['PROMOBIT'] > AGORA


def test_gravar_pausas_atomico(tmp_path):
    from datetime import UTC, timedelta
    p = tmp_path / 'estado' / 'pausas.json'
    futuro = AGORA + timedelta(hours=12)
    gravar_pausas(str(p), {'PROMOBIT': futuro})
    assert p.exists()
    result = ler_pausas(str(p), AGORA)
    assert 'PROMOBIT' in result and result['PROMOBIT'] > AGORA


# -- BSV-70: teto do site, intervalo redirect, pausa -------------------------------------------------------

import copy
from datetime import UTC, timedelta

from webapoio.config import PADROES
from webapoio.rodada import Rodada


def _cfg_pro(teto=4, intervalo=60, redirect_max=6, outros_sites=(), menus_pro=None, menus_outros=None):
    """Config com PROMOBIT habilitado e parâmetros BSV-70 controláveis."""
    c = copy.deepcopy(PADROES)
    c['por_menu'] = 10
    c['teto_rodada'] = 30
    todos = list(outros_sites) + ['PROMOBIT']
    menus_outros = menus_outros or {}
    padrao_outros = {PEL: PEL, PEC: PEC}
    for k in c['sites']:
        c['sites'][k]['habilitado'] = k in todos
        c['sites'][k]['teto'] = None
        if k != 'PROMOBIT':
            c['sites'][k]['menus'] = menus_outros.get(k) or [PEL if k == 'PELANDO' else PEC]
        else:
            c['sites'][k]['menus'] = menus_pro or [PRO]
    c['sites']['PROMOBIT']['teto'] = teto
    c['sites']['PROMOBIT']['intervalo_redirect_s'] = intervalo
    c['sites']['PROMOBIT']['redirect_max'] = redirect_max
    return c


def _rodar_bsv70(rotas, c, pausas=None, simular=False, dormir_calls=None):
    """rodar() com suporte a pausas e captura de chamadas ao dormir."""
    dormidos = dormir_calls if dormir_calls is not None else []
    abrir = AbrirFalso(rotas)
    http = Http('UA', (0, 0), abrir=abrir, dormir=lambda s: dormidos.append(s))
    banco = BancoFalso()
    r = Rodada(c, http, banco, lambda: AGORA, {}, simular=simular, pausas=pausas or {})
    res = r.executar()
    return res, r, abrir, banco, dormidos


def _rodar_bsv70_tempo(rotas, c, tempos, dormir_calls=None):
    """rodar() com relógio que avança a cada chamada ao agora()."""
    dormidos = dormir_calls if dormir_calls is not None else []
    tick = iter(tempos)
    agora_fn = lambda: next(tick, tempos[-1])
    abrir = AbrirFalso(rotas)
    http = Http('UA', (0, 0), abrir=abrir, dormir=lambda s: dormidos.append(s))
    banco = BancoFalso()
    r = Rodada(c, http, banco, agora_fn, {}, pausas={})
    res = r.executar()
    return res, r, abrir, banco, dormidos


# -- teto do site ---

def test_teto_site_promobit_4_gravadas_outros_seguem():
    """AC-1: teto=4, 12 candidatas → 4 Promobit gravadas; Pelando e Pechinchou seguem."""
    rotas = {}
    # Promobit: 12 ofertas válidas no menu
    rotas[PRO] = Resposta(200, pagina_promobit([oferta_promobit(300 + i) for i in range(12)]))
    for i in range(12):
        rotas[RED.format(300 + i)] = Resposta(200, redirect_promobit(
            f'https://www.amazon.com.br/dp/B0PROM{300 + i:04d}?tag=p-20'))
    # Pelando: 6 ofertas
    rotas[PEL] = Resposta(200, pagina_pelando([deal_pelando(100 + i) for i in range(6)]))
    # Pechinchou: 6 ofertas
    rotas[PEC] = Resposta(200, pagina_pechinchou([promo_pechinchou(500 + i) for i in range(6)]))

    c = _cfg_pro(teto=4, outros_sites=('PELANDO', 'PECHINCHOU'))
    res, _, abrir, banco, _ = _rodar_bsv70(rotas, c)

    origens = [g['origem'] for g in banco.gravadas]
    assert origens.count('PROMOBIT') == 4
    assert origens.count('PELANDO') > 0 and origens.count('PECHINCHOU') > 0
    # nenhuma req ao Promobit depois da 4ª gravada: o redirect do 5º nunca é pedido
    red_urls = [u for u in abrir.urls if '/Redirect/to/' in u]
    assert len(red_urls) == 4


def test_sem_teto_promobit_sem_cap():
    """AC-2: teto=None → sem limite próprio, comportamento igual ao de hoje."""
    rotas = {}
    rotas[PRO] = Resposta(200, pagina_promobit([oferta_promobit(300 + i) for i in range(6)]))
    for i in range(6):
        rotas[RED.format(300 + i)] = Resposta(200, redirect_promobit(
            f'https://www.amazon.com.br/dp/B0PROM{300 + i:04d}?tag=p-20'))
    c = _cfg_pro(teto=None)
    c['teto_rodada'] = 6
    res, _, _, banco, _ = _rodar_bsv70(rotas, c)
    assert len(banco.gravadas) == 6


# -- intervalo redirect ---

def test_intervalo_redirect_dorme_diferenca():
    """AC-3: 20 s elapsed → dormir(40); 70 s elapsed → sem dormir extra.

    agora() é chamado 3 vezes por oferta (pausa-check, _avaliar, agora_now do redirect).
    Com n<=3 → t0 (1ª oferta), n>3 → t1 (2ª oferta).
    """
    rotas = {PRO: Resposta(200, pagina_promobit([oferta_promobit(300), oferta_promobit(301)]))}
    for i in (300, 301):
        rotas[RED.format(i)] = Resposta(200, redirect_promobit(
            f'https://www.amazon.com.br/dp/B0PROM{i:04d}?tag=p-20'))

    def _fazer_agora(delta_s):
        """Retorna mock agora: 3 primeiras chamadas = AGORA, restantes = AGORA + delta_s."""
        n = [0]
        def _agora():
            n[0] += 1
            return AGORA if n[0] <= 3 else AGORA + timedelta(seconds=delta_s)
        return _agora

    def _rodar_com_tempo(delta_s):
        dormidos = []
        abrir = AbrirFalso(rotas)
        http = Http('UA', (0, 0), abrir=abrir, dormir=lambda s: dormidos.append(s))
        banco = BancoFalso()
        c = _cfg_pro(teto=None, intervalo=60, redirect_max=6)
        c['teto_rodada'] = 2
        r = Rodada(c, http, banco, _fazer_agora(delta_s), {}, pausas={})
        r.executar()
        return dormidos

    # Cenário A: 20 s elapsed → dormir(40)
    dormidos_a = _rodar_com_tempo(20)
    assert any(abs(d - 40) < 1 for d in dormidos_a), f'esperado 40 em {dormidos_a}'

    # Cenário B: 70 s → sem dormir extra (somente pausa_s=0 do Http)
    dormidos_b = _rodar_com_tempo(70)
    assert not any(d >= 1 for d in dormidos_b), f'esperado nenhum>=1 em {dormidos_b}'


# -- redirect_max ---

def test_redirect_max_6_conta_descartes(caplog):
    """AC-4: redirect_max=6 com descartes (vista_fila) → 6 chamadas, não 7; nao_avaliadas no resumo."""
    import logging
    from webapoio.rodada import linhas_resumo

    # 10 ofertas Promobit; primeira virarás vista logo (descarte vista_fila depois do redirect)
    ofs = [oferta_promobit(300 + i) for i in range(10)]
    rotas = {PRO: Resposta(200, pagina_promobit(ofs))}
    for i in range(10):
        rotas[RED.format(300 + i)] = Resposta(200, redirect_promobit(
            f'https://www.amazon.com.br/dp/B0PROM{300 + i:04d}?tag=p-20'))

    # pre-marca as 2 primeiras como vista_fila (banco.ja_vista retorna 'vista_fila')
    banco = BancoFalso(vistas={f'B0PROM{300 + i:04d}': 'vista_fila' for i in range(2)})
    abrir = AbrirFalso(rotas)
    http = Http('UA', (0, 0), abrir=abrir, dormir=lambda s: None)
    c = _cfg_pro(teto=None, intervalo=0, redirect_max=6)
    r = Rodada(c, http, banco, lambda: AGORA, {}, pausas={})
    res = r.executar()

    red_urls = [u for u in abrir.urls if '/Redirect/to/' in u]
    assert len(red_urls) == 6

    linhas = linhas_resumo(res)
    assert len(linhas) == 1
    assert 'nao_avaliadas=4' in linhas[0]


def test_log_redirect_linha_inteira(caplog):
    """AC-5: linha '[promobit] redirect <id> (n/6)' comparada inteira."""
    import logging
    rotas = {PRO: Resposta(200, pagina_promobit([oferta_promobit(300)]))}
    rotas[RED.format(300)] = Resposta(200, redirect_promobit(
        'https://www.amazon.com.br/dp/B0PROM0300?tag=p-20'))
    c = _cfg_pro(teto=1, intervalo=0, redirect_max=6)
    with caplog.at_level(logging.INFO, logger='captura_web'):
        _rodar_bsv70(rotas, c)
    assert any('[promobit] redirect 300 (1/6)' == r.getMessage() for r in caplog.records)


# -- pausa ---

def test_bloqueio_429_registra_pausa_nova():
    """AC-6: 429 → resultado.pausas_novas tem PROMOBIT com até = agora + 12h."""
    rotas = {PRO: Resposta(200, pagina_promobit([oferta_promobit(300)]))}
    rotas[RED.format(300)] = Resposta(429)
    c = _cfg_pro(teto=None, intervalo=0, redirect_max=6)
    res, *_ = _rodar_bsv70(rotas, c)
    assert 'PROMOBIT' in res.pausas_novas
    esperado = AGORA + timedelta(hours=12)
    diff = abs((res.pausas_novas['PROMOBIT'] - esperado).total_seconds())
    assert diff < 2


def test_pausa_vigente_pula_site_sem_req(caplog):
    """AC-7: pausa vigente → zero req, linha de pausa no log, sem problema no resultado."""
    import logging
    futuro = AGORA + timedelta(hours=6)
    rotas = {PRO: Resposta(200, pagina_promobit([oferta_promobit(300)]))}
    c = _cfg_pro()
    with caplog.at_level(logging.INFO, logger='captura_web'):
        res, _, abrir, _, _ = _rodar_bsv70(rotas, c, pausas={'PROMOBIT': futuro})
    assert not any('/Redirect/to/' in u or u == PRO for u in abrir.urls)
    assert any('pausa' in r.getMessage() and 'Promobit' in r.getMessage() for r in caplog.records)
    assert res.gravadas == 0


def test_pausa_linha_aparece_exatamente_uma_vez(caplog):
    """Correção 1: com vários turnos do rodízio, a linha de pausa sai exatamente 1 vez."""
    import logging
    futuro = AGORA + timedelta(hours=6)
    # Pelando tem 6 ofertas → 6 turnos no rodízio; Promobit em pausa
    rotas = _rotas_tres_sites(n=6)
    c = _cfg_pro(outros_sites=('PELANDO',))
    c['teto_rodada'] = 20
    with caplog.at_level(logging.INFO, logger='captura_web'):
        _rodar_bsv70(rotas, c, pausas={'PROMOBIT': futuro})
    ocorrencias = sum(1 for r in caplog.records
                      if 'pausa' in r.getMessage() and 'Promobit' in r.getMessage())
    assert ocorrencias == 1


def test_pausa_vencida_site_volta():
    """AC-8: pausa vencida → site processa normalmente."""
    passado = AGORA - timedelta(hours=1)
    rotas = {PRO: Resposta(200, pagina_promobit([oferta_promobit(300)]))}
    rotas[RED.format(300)] = Resposta(200, redirect_promobit(
        'https://www.amazon.com.br/dp/B0PROM0300?tag=p-20'))
    c = _cfg_pro(teto=1, intervalo=0, redirect_max=6)
    res, _, _, banco, _ = _rodar_bsv70(rotas, c, pausas={'PROMOBIT': passado})
    assert res.gravadas == 1 and len(banco.gravadas) == 1


def test_pausa_linha_completa_no_log(caplog):
    """AC-7: linha de pausa exata (texto inteiro)."""
    import logging
    from datetime import timezone
    # pausa até 2026-12-01 02:48 UTC = 01/12 23:48 Brasília
    ate_utc = AGORA.replace(year=2026, month=12, day=1, hour=2, minute=48, second=0)
    c = _cfg_pro()
    with caplog.at_level(logging.INFO, logger='captura_web'):
        _rodar_bsv70({}, c, pausas={'PROMOBIT': ate_utc})
    esperada = 'Promobit em pausa ate 30/11 23:48 (Brasilia) por bloqueio; site pulado.'
    assert any(esperada == r.getMessage() for r in caplog.records)


def test_simular_com_pausa_pula_sem_gravar(tmp_path):
    """AC-10: --simular + pausa → site pulado, pausas_novas vazio."""
    futuro = AGORA + timedelta(hours=6)
    rotas = {PRO: Resposta(200, pagina_promobit([oferta_promobit(300)]))}
    c = _cfg_pro()
    res, _, abrir, _, _ = _rodar_bsv70(rotas, c, pausas={'PROMOBIT': futuro}, simular=True)
    assert not any(PRO == u for u in abrir.urls)
    assert res.pausas_novas == {}


def test_simular_bloqueio_sem_pausa_nova():
    """AC-10: --simular + 429 → site para, sem nova pausa registrada."""
    rotas = {PRO: Resposta(200, pagina_promobit([oferta_promobit(300)]))}
    rotas[RED.format(300)] = Resposta(429)
    c = _cfg_pro(teto=None, intervalo=0, redirect_max=6)
    res, *_ = _rodar_bsv70(rotas, c, simular=True)
    assert res.pausas_novas == {}


def test_pelando_pechinchou_sem_teto_promobit():
    """AC-11: Pelando e Pechinchou não usam teto do Promobit nem intervalo/max."""
    rotas = {PEL: Resposta(200, pagina_pelando([deal_pelando(100 + i) for i in range(8)]))}
    c = copy.deepcopy(PADROES)
    c['por_menu'] = 10
    c['teto_rodada'] = 30
    for k in c['sites']:
        c['sites'][k]['habilitado'] = k == 'PELANDO'
        c['sites'][k]['teto'] = None
    c['sites']['PELANDO']['menus'] = [PEL]
    res, _, _, banco, _ = _rodar_bsv70(rotas, c)
    assert len(banco.gravadas) == 8  # sem cap


# -- BSV-70 CLI: pausas.json -----------------------------------------------------------------------

def _cli_bsv70(tmp_path, argv, rotas, banco=None, avisos=None, agora_fn=None):
    """CLI helper com config que tem PROMOBIT habilitado e parâmetros BSV-70."""
    banco = banco or BancoFalso()
    avisos = avisos or Avisos()
    conf = tmp_path / 'conf'
    conf.mkdir(exist_ok=True)
    sites_cfg = {
        'PROMOBIT': {'habilitado': True, 'menus': [PRO], 'teto': None,
                     'intervalo_redirect_s': 0, 'redirect_max': 10000},
        'PELANDO': {'habilitado': False, 'menus': [PEL], 'teto': None},
        'PECHINCHOU': {'habilitado': False, 'menus': [PEC], 'teto': None},
    }
    (conf / 'config.json').write_text(
        json.dumps({'pausa_s': [0, 0], 'pausa_bloqueio_horas': 12, 'sites': sites_cfg}),
        encoding='utf-8')
    abrir = AbrirFalso(rotas)
    agora = agora_fn or (lambda: AGORA)
    codigo = cli.main(argv, base=str(tmp_path), configurar=False, avisador=avisos, agora=agora,
                      fazer_http=lambda ua, p: Http(ua, p, abrir=abrir, dormir=lambda s: None),
                      fazer_banco=lambda c: banco)
    return codigo, abrir


def test_cli_grava_pausas_apos_bloqueio(tmp_path):
    """AC-9: 429 → pausas.json criado com PROMOBIT e tempo de expiração."""
    rotas = {PRO: Resposta(200, pagina_promobit([oferta_promobit(300)]))}
    rotas[RED.format(300)] = Resposta(429)
    codigo, _ = _cli_bsv70(tmp_path, [], rotas)
    assert codigo == 0
    p = tmp_path / 'estado' / 'pausas.json'
    assert p.exists()
    pausas = ler_pausas(str(p), AGORA)
    assert 'PROMOBIT' in pausas
    assert pausas['PROMOBIT'] > AGORA


def test_cli_simular_nao_grava_pausas(tmp_path):
    """AC-10: --simular + 429 → pausas.json intacto (não criado)."""
    rotas = {PRO: Resposta(200, pagina_promobit([oferta_promobit(300)]))}
    rotas[RED.format(300)] = Resposta(429)
    codigo, _ = _cli_bsv70(tmp_path, ['--simular'], rotas)
    assert codigo == 0
    assert not (tmp_path / 'estado' / 'pausas.json').exists()


def test_cli_pausa_vencida_sai_do_arquivo(tmp_path):
    """Pausa vencida lida do arquivo não é regravada."""
    # pré-escreve uma pausa expirada
    estado = tmp_path / 'estado'
    estado.mkdir(exist_ok=True)
    passado = (AGORA - timedelta(hours=1)).isoformat().replace('+00:00', 'Z')
    (estado / 'pausas.json').write_text(f'{{"PROMOBIT": "{passado}"}}', encoding='utf-8')

    # rodada normal (sem bloqueio): pausa expirada deve sair do arquivo
    rotas = {PRO: Resposta(200, pagina_promobit([oferta_promobit(300)]))}
    rotas[RED.format(300)] = Resposta(200, redirect_promobit(
        'https://www.amazon.com.br/dp/B0PROM0300?tag=p-20'))
    codigo, _ = _cli_bsv70(tmp_path, [], rotas)
    assert codigo == 0
    p = estado / 'pausas.json'
    # arquivo deve existir (regravado sem a pausa expirada) ou pode não existir (vazio → apagado)
    if p.exists():
        pausas_relidas = ler_pausas(str(p), AGORA)
        assert 'PROMOBIT' not in pausas_relidas
