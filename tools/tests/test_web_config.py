"""BSV-66 Saídas 8, 9 e 10: config.json, usuário do banco, agendamento.
BSV-72: prazo_rodada_min, http_total_s, log_debug, db.call_timeout_s, db.conectar_timeout_s."""

import json
import logging
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from webapoio.config import LIMITE_TAREFA_MIN, PADROES, carregar

WEB = Path(__file__).resolve().parent.parent / 'capture-web-apoio'


def _cfg(tmp_path, dado, ambiente=None):
    p = tmp_path / 'config.json'
    p.write_text(json.dumps(dado), encoding='utf-8')
    return carregar(str(p), ambiente or {})


def test_padroes_da_spec(tmp_path):
    cfg = carregar(str(tmp_path / 'nao-existe.json'), {})
    assert (cfg['pausa_s'], cfg['por_menu'], cfg['teto_rodada'], cfg['idade_max_horas']) == ((3, 6), 10, 70, 24)
    assert cfg['sites'] == {
        'PELANDO': {
            'habilitado': True, 'teto': 40, 'meta': 20, 'complemento_max': 60,
            'sitemap': 'https://www.pelando.com.br/sitemaps/promotions_recent.xml',
            'menus': [
                'https://www.pelando.com.br/recentes',
                'https://www.pelando.com.br/mais-baratos',
                'https://www.pelando.com.br/mais-quentes',
                'https://www.pelando.com.br/c/para-elas',
                'https://www.pelando.com.br/c/para-minha-familia',
                'https://www.pelando.com.br/c/para-meu-lar',
                'https://www.pelando.com.br/c/cultura',
                'https://www.pelando.com.br/c/tech-lover',
                'https://www.pelando.com.br/c/esporte-e-vida',
                'https://www.pelando.com.br/c/para-eles',
            ],
            'areas_menu': {
                '/c/para-elas': 'ELAS', '/c/para-minha-familia': 'FAMILIA', '/c/para-meu-lar': 'MEU_LAR',
                '/c/cultura': 'CULTURA', '/c/tech-lover': 'TECH', '/c/esporte-e-vida': 'ESPORTE_VIDA',
                '/c/para-eles': 'ELES'},
        },
        'PROMOBIT': {'habilitado': True, 'teto': 4, 'intervalo_redirect_s': 60, 'redirect_max': 6,
                     'menus': ['https://www.promobit.com.br/',
                               'https://www.promobit.com.br/promocoes/recentes/',
                               'https://www.promobit.com.br/promocoes/em-alta/',
                               'https://www.promobit.com.br/promocoes/menor-preco/']},
        'PECHINCHOU': {
            'habilitado': True, 'teto': 30, 'meta': 20, 'complemento_max': 60,
            'sitemap': 'https://pechinchou.com.br/sitemap/last-offers.xml',
            'menus': [
                'https://pechinchou.com.br/recentes',
                'https://pechinchou.com.br/destaques',
                'https://pechinchou.com.br/menor-preco',
                'https://pechinchou.com.br/pechinchas',
                'https://pechinchou.com.br/lojas/amazon',
            ],
            'areas_categoria': {'moda-beleza-e-perfumaria': 'ELAS', 'eletronicos': 'TECH',
                                'ar-e-ventilacao': 'MEU_LAR'},
        },
    }
    assert 'Chrome' in cfg['user_agent'] and 'Windows' in cfg['user_agent']


@pytest.mark.parametrize('chave,valor', [
    ('por_menu', 0), ('por_menu', '5'), ('teto_rodada', -1), ('teto_rodada', True), ('pausa_s', [6, 3]),
    ('pausa_s', [1]), ('idade_max_horas', 0), ('user_agent', ''), ('alerta', []),
])
def test_chave_invalida_vira_padrao_com_warn(tmp_path, caplog, chave, valor):
    with caplog.at_level(logging.WARNING, logger='captura_web'):
        cfg = _cfg(tmp_path, {chave: valor})
    padrao = tuple(PADROES[chave]) if chave == 'pausa_s' else PADROES[chave]
    assert cfg[chave] == padrao
    assert any(chave in r.getMessage() for r in caplog.records)


def test_db_invalido_vira_padrao_com_warn(tmp_path, caplog):
    with caplog.at_level(logging.WARNING, logger='captura_web'):
        cfg = _cfg(tmp_path, {'db': 'x'})
    # db inválido cai em {} e recebe os timeouts padrão
    assert cfg['db'].get('call_timeout_s') == 30
    assert cfg['db'].get('conectar_timeout_s') == 20
    assert any('db' in r.getMessage() for r in caplog.records)


def test_valores_validos_sao_usados(tmp_path):
    cfg = _cfg(tmp_path, {'por_menu': 2, 'teto_rodada': 12, 'pausa_s': [1, 2.5], 'idade_max_horas': 6,
                          'sites': {'PROMOBIT': {'habilitado': False}}})
    assert (cfg['por_menu'], cfg['teto_rodada'], cfg['pausa_s'], cfg['idade_max_horas']) == (2, 12, (1, 2.5), 6)
    assert cfg['sites']['PROMOBIT']['habilitado'] is False
    assert cfg['sites']['PELANDO']['habilitado'] is True


def test_menus_fora_do_site_ou_api_ignorados(tmp_path, caplog):
    with caplog.at_level(logging.WARNING, logger='captura_web'):
        cfg = _cfg(tmp_path, {'sites': {
            'PROMOBIT': {'menus': ['https://www.promobit.com.br/api/offers', 'https://www.promobit.com.br/',
                                   'https://evil.com/', 'http://www.promobit.com.br/promocoes/em-alta/']},
            'PECHINCHOU': {'menus': ['https://pechinchou.com.br/api/promos']}}})
    assert cfg['sites']['PROMOBIT']['menus'] == ['https://www.promobit.com.br/']
    assert cfg['sites']['PECHINCHOU']['menus'] == PADROES['sites']['PECHINCHOU']['menus']
    assert len([r for r in caplog.records if 'ignorado' in r.getMessage()]) == 4


def test_senha_do_ambiente_vence(tmp_path):
    cfg = _cfg(tmp_path, {'db': {'usuario': 'BESAVE_WEB', 'senha': 'do-arquivo'}}, {'BESAVE_WEB_SENHA': 'do-env'})
    assert cfg['db']['usuario'] == 'BESAVE_WEB'
    assert cfg['db']['senha'] == 'do-env'
    cfg = _cfg(tmp_path, {'db': {'senha': 'do-arquivo'}}, {})
    assert cfg['db']['senha'] == 'do-arquivo'


def test_config_example_sem_warn_e_sem_segredo(caplog):
    caminho = WEB / 'conf' / 'config.example.json'
    with caplog.at_level(logging.WARNING, logger='captura_web'):
        cfg = carregar(str(caminho), {})
    assert caplog.records == []
    assert cfg['db']['senha'] == '' and cfg['alerta']['telegram_token'] == ''
    # todos os sites e campos devem coincidir com o padrão (incluindo PROMOBIT habilitado)
    assert set(cfg['sites'].keys()) == set(PADROES['sites'].keys())
    for site in ('PELANDO', 'PECHINCHOU'):
        assert cfg['sites'][site] == PADROES['sites'][site]
    pro = cfg['sites']['PROMOBIT']
    assert pro['habilitado'] is True
    assert pro['teto'] == 4 and pro['intervalo_redirect_s'] == 60 and pro['redirect_max'] == 6
    assert set(json.loads(caminho.read_text(encoding='utf-8'))) - {'_obs'} == set(PADROES)


def test_config_json_fora_do_git():
    ignorado = subprocess.run(['git', 'check-ignore', '-q', str(WEB / 'conf' / 'config.json')], cwd=WEB,
                              check=False)
    assert ignorado.returncode == 0


def test_sql_do_usuario():
    texto = (WEB / 'sql' / 'bsv-66-usuario.sql').read_text(encoding='utf-8')
    comandos = [linha for linha in texto.splitlines() if linha.strip() and not linha.startswith('--')]
    assert comandos == [
        'CREATE USER BESAVE_WEB IDENTIFIED BY "&senha";',
        'GRANT CREATE SESSION TO BESAVE_WEB;',
        'GRANT SELECT, INSERT ON BESAVE.OFERTA_FILA_CAPTURA TO BESAVE_WEB;',
        'GRANT SELECT ON BESAVE.OFERTA TO BESAVE_WEB;',
    ]
    assert '-- DROP USER BESAVE_WEB CASCADE;' in texto.splitlines()


# -- BSV-72: novas chaves e validação cruzada ---------------------------------------------------------

def test_novos_padroes_bsv72(tmp_path):
    cfg = _cfg(tmp_path, {})
    assert cfg['prazo_rodada_min'] == 25
    assert cfg['http_total_s'] == 60
    assert cfg['log_debug'] is False
    assert cfg['db']['call_timeout_s'] == 30
    assert cfg['db']['conectar_timeout_s'] == 20


@pytest.mark.parametrize('chave,valor', [
    ('prazo_rodada_min', 0), ('prazo_rodada_min', '10'), ('prazo_rodada_min', True),
    ('http_total_s', -1), ('http_total_s', 0), ('http_total_s', 1.5),
    ('log_debug', 'yes'), ('log_debug', 1),
])
def test_novas_chaves_invalidas_viram_padrao_com_warn(tmp_path, caplog, chave, valor):
    with caplog.at_level(logging.WARNING, logger='captura_web'):
        cfg = _cfg(tmp_path, {chave: valor})
    assert cfg[chave] == PADROES[chave]
    assert any(chave in r.getMessage() for r in caplog.records)


@pytest.mark.parametrize('campo,valor', [
    ('call_timeout_s', 0), ('call_timeout_s', 'x'), ('conectar_timeout_s', -1),
])
def test_db_timeout_invalido_vira_padrao_com_warn(tmp_path, caplog, campo, valor):
    with caplog.at_level(logging.WARNING, logger='captura_web'):
        cfg = _cfg(tmp_path, {'db': {campo: valor}})
    assert cfg['db'][campo] == {'call_timeout_s': 30, 'conectar_timeout_s': 20}[campo]
    assert any(campo in r.getMessage() for r in caplog.records)


def test_soma_acima_do_limite_vira_padrao_com_warn(tmp_path, caplog):
    # prazo=28 + 60/60=1 → 29 < 30, OK
    cfg = _cfg(tmp_path, {'prazo_rodada_min': 28, 'http_total_s': 60})
    assert cfg['prazo_rodada_min'] == 28
    assert cfg['http_total_s'] == 60

    # prazo=29 + 120/60=2 → 31 >= 30, WARN e padrão
    with caplog.at_level(logging.WARNING, logger='captura_web'):
        cfg = _cfg(tmp_path, {'prazo_rodada_min': 29, 'http_total_s': 120})
    assert cfg['prazo_rodada_min'] == PADROES['prazo_rodada_min']
    assert cfg['http_total_s'] == PADROES['http_total_s']
    assert any(str(LIMITE_TAREFA_MIN) in r.getMessage() for r in caplog.records)


def test_soma_igual_ao_limite_vira_padrao_com_warn(tmp_path, caplog):
    # prazo=28 + 120/60=2 → 30 >= 30, WARN e padrão
    with caplog.at_level(logging.WARNING, logger='captura_web'):
        cfg = _cfg(tmp_path, {'prazo_rodada_min': 28, 'http_total_s': 120})
    assert cfg['prazo_rodada_min'] == PADROES['prazo_rodada_min']
    assert cfg['http_total_s'] == PADROES['http_total_s']


def test_db_timeout_valido_usado(tmp_path):
    cfg = _cfg(tmp_path, {'db': {'call_timeout_s': 45, 'conectar_timeout_s': 10}})
    assert cfg['db']['call_timeout_s'] == 45
    assert cfg['db']['conectar_timeout_s'] == 10


def test_nao_importa_outros_robos():
    for arq in WEB.rglob('*.py'):
        codigo = arq.read_text(encoding='utf-8')
        for proibido in ('from core', 'import core', 'from wa', 'import wa', 'from pub', 'import pub',
                         'playwright', 'requests'):
            assert proibido not in codigo, (arq.name, proibido)


@pytest.mark.skipif(sys.platform != 'win32' or not shutil.which('powershell'),
                    reason='Agendador do Windows: so no PC')
def test_agendar_mostra_a_tarefa():
    def rodar(*args):
        r = subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
                            str(WEB / 'agendar.ps1'), '-Mostrar', *args], capture_output=True, text=True,
                           check=False)
        assert r.returncode == 0, r.stderr
        return r.stdout.splitlines()

    py = WEB / '.venv' / 'Scripts' / 'python.exe'
    assert rodar() == [
        'tarefa=besave-captura-web',
        'horarios=08:00,10:00,12:00,15:00,17:00,20:00',
        f'executa={py} "{WEB / "main.py"}"',
        f'pasta={WEB}',
        'logon=Interactive',
        'start_when_available=False',
        'limite=PT30M',
        'instancias=IgnoreNew',
        'repeticao=0',
    ]
    assert rodar('-Horarios', '09:00,18:30')[1] == 'horarios=09:00,18:30'


def test_agendar_registra_com_os_objetos_montados():
    texto = (WEB / 'agendar.ps1').read_text(encoding='utf-8')
    assert ("Register-ScheduledTask -TaskName $Nome -Action $acao -Trigger $gatilhos -Settings $config "
            "-Principal $principal `") in texto
    assert "$Horarios = @('08:00', '10:00', '12:00', '15:00', '17:00', '20:00')" in texto
    assert "New-ScheduledTaskSettingsSet -StartWhenAvailable:$false `" in texto
    assert "-ExecutionTimeLimit (New-TimeSpan -Minutes $LimiteMinutos) -MultipleInstances IgnoreNew `" in texto
    assert "[int]$LimiteMinutos = 30," in texto
    assert ("New-ScheduledTaskPrincipal -UserId $Usuario -LogonType Interactive -RunLevel Limited") in texto
    assert "if ($a -eq '--remover') { $Remover = $true }" in texto
    assert "Unregister-ScheduledTask -TaskName $Nome -Confirm:$false" in texto
    assert 'RepetitionInterval' not in texto and '-StartWhenAvailable `' not in texto


# -- BSV-70: novos campos de config -----------------------------------------------------------------------

def test_padroes_bsv70(tmp_path):
    """Sem arquivo: pausa_bloqueio_horas=12, PROMOBIT teto=4/60/6."""
    cfg = carregar(str(tmp_path / 'nao-existe.json'), {})
    assert cfg['pausa_bloqueio_horas'] == 12
    pro = cfg['sites']['PROMOBIT']
    assert pro['teto'] == 4 and pro['intervalo_redirect_s'] == 60 and pro['redirect_max'] == 6


@pytest.mark.parametrize('campo,valor', [
    ('teto', 0), ('teto', '4'), ('teto', True), ('teto', -1),
    ('intervalo_redirect_s', 0), ('intervalo_redirect_s', 'x'),
    ('redirect_max', 0), ('redirect_max', False),
])
def test_campo_promobit_invalido_vira_padrao_com_warn(tmp_path, caplog, campo, valor):
    with caplog.at_level(logging.WARNING, logger='captura_web'):
        cfg = _cfg(tmp_path, {'sites': {'PROMOBIT': {campo: valor}}})
    padrao = PADROES['sites']['PROMOBIT'][campo]
    assert cfg['sites']['PROMOBIT'][campo] == padrao
    assert any(campo in r.getMessage() for r in caplog.records)


def test_teto_none_explicito_e_valido(tmp_path):
    cfg = _cfg(tmp_path, {'sites': {'PELANDO': {'teto': None}}})
    assert cfg['sites']['PELANDO']['teto'] is None


def test_teto_positivo_aceito(tmp_path):
    cfg = _cfg(tmp_path, {'sites': {'PROMOBIT': {'teto': 2}}})
    assert cfg['sites']['PROMOBIT']['teto'] == 2


@pytest.mark.parametrize('valor', [0, -1, 'x', True])
def test_pausa_bloqueio_horas_invalida_vira_padrao_com_warn(tmp_path, caplog, valor):
    with caplog.at_level(logging.WARNING, logger='captura_web'):
        cfg = _cfg(tmp_path, {'pausa_bloqueio_horas': valor})
    assert cfg['pausa_bloqueio_horas'] == 12
    assert any('pausa_bloqueio_horas' in r.getMessage() for r in caplog.records)


def test_intervalo_e_max_so_afetam_promobit(tmp_path):
    """Pelando e Pechinchou não têm intervalo_redirect_s nem redirect_max."""
    cfg = _cfg(tmp_path, {})
    assert 'intervalo_redirect_s' not in cfg['sites']['PELANDO']
    assert 'redirect_max' not in cfg['sites']['PECHINCHOU']


# -- BSV-71: novos padrões, menus e campos por site -------------------------------------------------------

def test_padroes_bsv71_cotas(tmp_path):
    """CFG-01: por_menu=10, teto_rodada=70."""
    cfg = carregar(str(tmp_path / 'nao-existe.json'), {})
    assert cfg['por_menu'] == 10
    assert cfg['teto_rodada'] == 70


def test_padroes_bsv71_menus_e_teto(tmp_path):
    """CFG-02: Pelando 10 menus e teto=40 (BSV-81, decisão do dono de 23/12); Pechinchou 5 menus (lojas/amazon) e teto=30."""
    cfg = carregar(str(tmp_path / 'nao-existe.json'), {})
    pel = cfg['sites']['PELANDO']
    assert pel['teto'] == 40
    assert len(pel['menus']) == 10
    assert 'https://www.pelando.com.br/c/para-elas' in pel['menus']
    assert 'https://www.pelando.com.br/c/para-eles' in pel['menus']
    pec = cfg['sites']['PECHINCHOU']
    assert pec['teto'] == 30
    assert len(pec['menus']) == 5
    assert 'https://pechinchou.com.br/lojas/amazon' in pec['menus']
    assert 'https://pechinchou.com.br/mais-pontuados' not in pec['menus']


def test_padroes_bsv71_meta_complemento_sitemap(tmp_path):
    """CFG-03: meta=20, complemento_max=60, sitemap URL para Pelando/Pechinchou; Promobit sem esses campos."""
    cfg = carregar(str(tmp_path / 'nao-existe.json'), {})
    for site in ('PELANDO', 'PECHINCHOU'):
        s = cfg['sites'][site]
        assert s['meta'] == 20
        assert s['complemento_max'] == 60
        assert s['sitemap'].startswith('https://')
    pro = cfg['sites']['PROMOBIT']
    assert 'meta' not in pro
    assert 'complemento_max' not in pro
    assert 'sitemap' not in pro


@pytest.mark.parametrize('campo,valor', [
    ('meta', 0), ('meta', '20'), ('meta', True), ('meta', -1),
    ('complemento_max', 0), ('complemento_max', 'x'), ('complemento_max', True),
])
def test_meta_complemento_invalidos_vira_padrao_com_warn(tmp_path, caplog, campo, valor):
    with caplog.at_level(logging.WARNING, logger='captura_web'):
        cfg = _cfg(tmp_path, {'sites': {'PELANDO': {campo: valor}}})
    padrao = PADROES['sites']['PELANDO'][campo]
    assert cfg['sites']['PELANDO'][campo] == padrao
    assert any(campo in r.getMessage() for r in caplog.records)


def test_meta_null_aceito(tmp_path):
    cfg = _cfg(tmp_path, {'sites': {'PELANDO': {'meta': None}}})
    assert cfg['sites']['PELANDO']['meta'] is None


def test_sitemap_invalido_vira_padrao_com_warn(tmp_path, caplog):
    with caplog.at_level(logging.WARNING, logger='captura_web'):
        cfg = _cfg(tmp_path, {'sites': {'PELANDO': {'sitemap': 'https://evil.com/sitemap.xml'}}})
    assert cfg['sites']['PELANDO']['sitemap'] == PADROES['sites']['PELANDO']['sitemap']
    assert any('sitemap' in r.getMessage() for r in caplog.records)


def test_sitemap_null_aceito(tmp_path):
    cfg = _cfg(tmp_path, {'sites': {'PECHINCHOU': {'sitemap': None}}})
    assert cfg['sites']['PECHINCHOU']['sitemap'] is None


def test_meta_complemento_sitemap_nao_afetam_promobit(tmp_path):
    cfg = _cfg(tmp_path, {'sites': {'PROMOBIT': {'meta': 10, 'complemento_max': 30,
                                                  'sitemap': 'https://www.promobit.com.br/sitemap.xml'}}})
    pro = cfg['sites']['PROMOBIT']
    assert 'meta' not in pro
    assert 'complemento_max' not in pro
    assert 'sitemap' not in pro


def test_por_menu_1_e_valido(tmp_path):
    """M-CFG-1: valor 1 é aceito como inteiro positivo (boundary >= 1)."""
    cfg = _cfg(tmp_path, {'por_menu': 1, 'teto_rodada': 1})
    assert cfg['por_menu'] == 1
    assert cfg['teto_rodada'] == 1


def test_meta_complemento_1_sao_validos(tmp_path):
    """M-CFG-1: meta=1 e complemento_max=1 são valores positivos válidos."""
    cfg = _cfg(tmp_path, {'sites': {'PELANDO': {'meta': 1, 'complemento_max': 1}}})
    assert cfg['sites']['PELANDO']['meta'] == 1
    assert cfg['sites']['PELANDO']['complemento_max'] == 1


def test_pausa_s_igual_e_valido(tmp_path):
    """M-CFG-3: pausa_s=[N, N] com valores iguais é válido (regra v[0] <= v[1])."""
    cfg = _cfg(tmp_path, {'pausa_s': [3, 3]})
    assert cfg['pausa_s'] == (3, 3)


# -- BSV-81: desconto mínimo, cota e área da captura -------------------------------------------------------

AREAS_CONTRATO = Path(__file__).resolve().parents[2] / 'packages' / 'contract' / 'schema' / 'enums.schema.json'


def test_padroes_bsv81(tmp_path):
    cfg = carregar(str(tmp_path / 'nao-existe.json'), {})
    assert cfg['desconto_min_pct'] == 15
    assert cfg['cota_area_pct'] == {'ELAS': 30, '_outras': 5}
    assert cfg['sites']['PELANDO']['areas_menu'] == {
        '/c/para-elas': 'ELAS', '/c/para-minha-familia': 'FAMILIA', '/c/para-meu-lar': 'MEU_LAR',
        '/c/cultura': 'CULTURA', '/c/tech-lover': 'TECH', '/c/esporte-e-vida': 'ESPORTE_VIDA',
        '/c/para-eles': 'ELES'}
    assert cfg['sites']['PECHINCHOU']['areas_categoria'] == {
        'moda-beleza-e-perfumaria': 'ELAS', 'eletronicos': 'TECH', 'ar-e-ventilacao': 'MEU_LAR'}


def test_areas_iguais_ao_enum_do_contrato():
    from webapoio.config import AREAS
    enum = json.loads(AREAS_CONTRATO.read_text(encoding='utf-8'))['$defs']['Area']['enum']
    assert list(AREAS) == enum


@pytest.mark.parametrize('valor', [0, 15, 90])
def test_desconto_min_pct_valido(tmp_path, valor):
    assert _cfg(tmp_path, {'desconto_min_pct': valor})['desconto_min_pct'] == valor


@pytest.mark.parametrize('valor', [-1, 91, 15.5, '15', True, None])
def test_desconto_min_pct_invalido_vira_15_com_warn(tmp_path, caplog, valor):
    with caplog.at_level(logging.WARNING, logger='captura_web'):
        cfg = _cfg(tmp_path, {'desconto_min_pct': valor})
    assert cfg['desconto_min_pct'] == 15
    assert [r.getMessage() for r in caplog.records] == ['config: desconto_min_pct invalido; usando o padrao 15']


def test_cota_area_valida(tmp_path):
    assert _cfg(tmp_path, {'cota_area_pct': {'ELAS': 40, 'TECH': 10}})['cota_area_pct'] == {'ELAS': 40, 'TECH': 10}


@pytest.mark.parametrize('valor', [{'ELA': 30}, {'ELAS': 101}, {'ELAS': '30'}, {}, [30], {'ELAS': 30, 'X': 5}])
def test_cota_area_invalida_vira_padrao_com_warn(tmp_path, caplog, valor):
    with caplog.at_level(logging.WARNING, logger='captura_web'):
        cfg = _cfg(tmp_path, {'cota_area_pct': valor})
    assert cfg['cota_area_pct'] == {'ELAS': 30, '_outras': 5}
    assert len(caplog.records) == 1 and 'cota_area_pct invalido' in caplog.records[0].getMessage()


def test_areas_menu_e_categoria_validos(tmp_path):
    cfg = _cfg(tmp_path, {'sites': {'PELANDO': {'areas_menu': {'/c/para-elas': 'ELAS'}},
                                    'PECHINCHOU': {'areas_categoria': {'saude': 'ELAS', 'outros': 'OUTROS'}}}})
    assert cfg['sites']['PELANDO']['areas_menu'] == {'/c/para-elas': 'ELAS'}
    assert cfg['sites']['PECHINCHOU']['areas_categoria'] == {'saude': 'ELAS', 'outros': 'OUTROS'}


@pytest.mark.parametrize('site,chave,valor', [
    ('PELANDO', 'areas_menu', {'/c/para-elas': 'ELAS', '/c/tech-lover': 'TECNOLOGIA'}),
    ('PELANDO', 'areas_menu', {'c/para-elas': 'ELAS'}),
    ('PELANDO', 'areas_menu', ['ELAS']),
    ('PECHINCHOU', 'areas_categoria', {'eletronicos': 'TECH', 'saude': 'Elas'}),
    ('PECHINCHOU', 'areas_categoria', {'eletronicos': None}),
])
def test_area_fora_do_enum_derruba_a_chave_inteira(tmp_path, caplog, site, chave, valor):
    with caplog.at_level(logging.WARNING, logger='captura_web'):
        cfg = _cfg(tmp_path, {'sites': {site: {chave: valor}}})
    assert cfg['sites'][site][chave] == PADROES['sites'][site][chave]
    assert [r.getMessage() for r in caplog.records] == [
        f'config: sites.{site}.{chave} invalido (area fora do enum?); usando o padrao']


def test_bloco_areas_categoria_do_readme_carrega_sem_warn_e_saude_fica_sem_area(tmp_path, caplog):
    """BSV81-21: o bloco do README entra no config.json do dono sem cair no padrão; `saude` sem área."""
    import re
    texto = (WEB / 'README.md').read_text(encoding='utf-8')
    bloco = json.loads('{' + re.search(r'```json\n("areas_categoria".*?)\n```', texto, re.DOTALL).group(1) + '}')
    with caplog.at_level(logging.WARNING, logger='captura_web'):
        cfg = _cfg(tmp_path, {'sites': {'PECHINCHOU': bloco}})
    assert not caplog.records
    mapa = cfg['sites']['PECHINCHOU']['areas_categoria']
    assert mapa == bloco['areas_categoria'] and len(mapa) == 19
    assert 'saude' not in mapa
    assert PADROES['sites']['PECHINCHOU']['areas_categoria'] == {
        'moda-beleza-e-perfumaria': 'ELAS', 'eletronicos': 'TECH', 'ar-e-ventilacao': 'MEU_LAR'}
