"""`conf/config.json` (BSV-66, Saída 10): padrões da spec; chave inválida -> padrão com WARN."""

import copy
import json
import logging
import os
from urllib.parse import urlsplit

from .oferta import PECHINCHOU, PELANDO, PROMOBIT

log = logging.getLogger('captura_web')

UA_PADRAO = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) '
             'Chrome/131.0.0.0 Safari/537.36')

HOSTS = {PELANDO: 'www.pelando.com.br', PROMOBIT: 'www.promobit.com.br', PECHINCHOU: 'pechinchou.com.br'}

# Enum `Area` do CONTRATO §2.3 (BSV-81: área da captura, só para cota e log).
AREAS = ('TECH', 'PLAYERS', 'MEU_LAR', 'ELAS', 'ELES', 'CULTURA', 'FAMILIA', 'PETS', 'ESPORTE_VIDA', 'OUTROS')
OUTRAS = '_outras'

LIMITE_TAREFA_MIN = 30  # limite do Agendador (agendar.ps1); prazo_rodada_min + http_total_s/60 < isso

PADROES = {
    'db': {},
    'alerta': {},
    'user_agent': UA_PADRAO,
    'pausa_s': [3, 6],
    'por_menu': 10,
    'teto_rodada': 70,
    'idade_max_horas': 24,
    'pausa_bloqueio_horas': 12,
    'prazo_rodada_min': 25,
    'http_total_s': 60,
    'log_debug': False,
    'desconto_min_pct': 15,
    'cota_area_pct': {'ELAS': 30, OUTRAS: 5},
    'sites': {
        PELANDO: {
            'habilitado': True, 'teto': 30,
            'meta': 20, 'complemento_max': 60,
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
                '/c/para-elas': 'ELAS',
                '/c/para-minha-familia': 'FAMILIA',
                '/c/para-meu-lar': 'MEU_LAR',
                '/c/cultura': 'CULTURA',
                '/c/tech-lover': 'TECH',
                '/c/esporte-e-vida': 'ESPORTE_VIDA',
                '/c/para-eles': 'ELES',
            },
        },
        PROMOBIT: {'habilitado': True, 'teto': 4, 'intervalo_redirect_s': 60, 'redirect_max': 6, 'menus': [
            'https://www.promobit.com.br/',
            'https://www.promobit.com.br/promocoes/recentes/',
            'https://www.promobit.com.br/promocoes/em-alta/',
            'https://www.promobit.com.br/promocoes/menor-preco/',
        ]},
        PECHINCHOU: {
            'habilitado': True, 'teto': 30,
            'meta': 20, 'complemento_max': 60,
            'sitemap': 'https://pechinchou.com.br/sitemap/last-offers.xml',
            'menus': [
                'https://pechinchou.com.br/recentes',
                'https://pechinchou.com.br/destaques',
                'https://pechinchou.com.br/menor-preco',
                'https://pechinchou.com.br/pechinchas',
                'https://pechinchou.com.br/lojas/amazon',
            ],
            'areas_categoria': {
                'moda-beleza-e-perfumaria': 'ELAS',
                'eletronicos': 'TECH',
                'ar-e-ventilacao': 'MEU_LAR',
            },
        },
    },
}


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _inteiro_positivo(v):
    return isinstance(v, int) and not isinstance(v, bool) and v >= 1


VALIDADORES = {
    'db': lambda v: isinstance(v, dict),
    'alerta': lambda v: isinstance(v, dict),
    'user_agent': lambda v: isinstance(v, str) and bool(v.strip()),
    'pausa_s': lambda v: (isinstance(v, list) and len(v) == 2 and all(_num(x) for x in v)
                          and 0 <= v[0] <= v[1]),
    'por_menu': _inteiro_positivo,
    'teto_rodada': _inteiro_positivo,
    'idade_max_horas': lambda v: _num(v) and v > 0,
    'pausa_bloqueio_horas': _inteiro_positivo,
    'prazo_rodada_min': _inteiro_positivo,
    'http_total_s': _inteiro_positivo,
    'log_debug': lambda v: isinstance(v, bool),
    'desconto_min_pct': lambda v: isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= 90,
    'cota_area_pct': lambda v: (isinstance(v, dict) and bool(v)
                                and all(k in AREAS or k == OUTRAS for k in v)
                                and all(isinstance(x, int) and not isinstance(x, bool) and 0 <= x <= 100
                                        for x in v.values())),
}
SECRETOS = ('db', 'alerta')

_DB_TIMEOUT_PADROES = {'call_timeout_s': 30, 'conectar_timeout_s': 20}


def menu_permitido(site, url):
    """Só páginas do próprio site, em https, fora de `/api/` (regra 2 da spec)."""
    if not isinstance(url, str):
        return False
    p = urlsplit(url.strip())
    caminho = (p.path or '/').lower()
    return (p.scheme == 'https' and (p.hostname or '').lower() == HOSTS[site]
            and not (caminho == '/api' or caminho.startswith('/api/')))


_CAMPOS_PROMOBIT_INT = ('intervalo_redirect_s', 'redirect_max')

# chave de área por site (BSV-81): {texto: Area}; Pelando = path do menu, Pechinchou = slug da categoria
_CHAVE_AREA = {PELANDO: 'areas_menu', PECHINCHOU: 'areas_categoria'}


def _mapa_area(v, chave):
    if not isinstance(v, dict):
        return False
    for k, a in v.items():
        if not isinstance(k, str) or not k.strip() or a not in AREAS:
            return False
        if chave == 'areas_menu' and not k.startswith('/'):
            return False
    return True


def _sites(bruto):
    sites = copy.deepcopy(PADROES['sites'])
    if bruto is None:
        return sites
    if not isinstance(bruto, dict):
        log.warning('config: sites invalido; usando o padrao')
        return sites
    for chave in sites:
        s = bruto.get(chave)
        if s is None:
            continue
        if not isinstance(s, dict):
            log.warning('config: sites.%s invalido; usando o padrao', chave)
            continue
        if 'habilitado' in s:
            if isinstance(s['habilitado'], bool):
                sites[chave]['habilitado'] = s['habilitado']
            else:
                log.warning('config: sites.%s.habilitado invalido; usando o padrao', chave)
        if 'teto' in s:
            v = s['teto']
            if v is None or _inteiro_positivo(v):
                sites[chave]['teto'] = v
            else:
                log.warning('config: sites.%s.teto invalido; usando o padrao', chave)
        if chave == PROMOBIT:
            for campo in _CAMPOS_PROMOBIT_INT:
                if campo in s:
                    v = s[campo]
                    if _inteiro_positivo(v):
                        sites[chave][campo] = v
                    else:
                        log.warning('config: sites.%s.%s invalido; usando o padrao', chave, campo)
        if chave != PROMOBIT:
            if 'meta' in s:
                v = s['meta']
                if v is None or _inteiro_positivo(v):
                    sites[chave]['meta'] = v
                else:
                    log.warning('config: sites.%s.meta invalido; usando o padrao', chave)
            if 'complemento_max' in s:
                v = s['complemento_max']
                if _inteiro_positivo(v):
                    sites[chave]['complemento_max'] = v
                else:
                    log.warning('config: sites.%s.complemento_max invalido; usando o padrao', chave)
            if 'sitemap' in s:
                v = s['sitemap']
                if v is None or (isinstance(v, str) and menu_permitido(chave, v)):
                    sites[chave]['sitemap'] = v
                else:
                    log.warning('config: sites.%s.sitemap invalido; usando o padrao', chave)
        campo_area = _CHAVE_AREA.get(chave)
        if campo_area and campo_area in s:
            v = s[campo_area]
            if _mapa_area(v, campo_area):
                sites[chave][campo_area] = {k.strip(): a for k, a in v.items()}
            else:
                log.warning('config: sites.%s.%s invalido (area fora do enum?); usando o padrao',
                            chave, campo_area)
        if 'menus' not in s:
            continue
        menus = s['menus']
        if not isinstance(menus, list):
            log.warning('config: sites.%s.menus invalido; usando o padrao', chave)
            continue
        ok = []
        for u in menus:
            if menu_permitido(chave, u):
                ok.append(u.strip())
            else:
                log.warning('config: menu fora do site ou em /api/ ignorado em %s: %r', chave, u)
        if ok:
            sites[chave]['menus'] = ok
        else:
            log.warning('config: sites.%s.menus sem menu valido; usando o padrao', chave)
    return sites


def carregar(caminho, ambiente=None):
    ambiente = os.environ if ambiente is None else ambiente
    bruto = {}
    try:
        with open(caminho, encoding='utf-8') as f:
            bruto = json.load(f)
    except FileNotFoundError:
        log.warning('config: %s ausente; usando os padroes', os.path.basename(caminho))
    except (OSError, ValueError) as e:
        log.warning('config: %s ilegivel (%s); usando os padroes', os.path.basename(caminho),
                    type(e).__name__)
    if not isinstance(bruto, dict):
        log.warning('config: raiz nao e objeto; usando os padroes')
        bruto = {}
    cfg = {}
    for chave, validar in VALIDADORES.items():
        if chave in bruto and validar(bruto[chave]):
            cfg[chave] = copy.deepcopy(bruto[chave])
            continue
        if chave in bruto:
            padrao = 'vazio' if chave in SECRETOS else repr(PADROES[chave])
            log.warning('config: %s invalido; usando o padrao %s', chave, padrao)
        cfg[chave] = copy.deepcopy(PADROES[chave])
    cfg['pausa_s'] = tuple(cfg['pausa_s'])
    cfg['sites'] = _sites(bruto.get('sites'))
    # limites de timeout dentro do bloco db
    db = cfg['db']
    for chave_db, padrao_db in _DB_TIMEOUT_PADROES.items():
        v = db.get(chave_db)
        if v is not None and not _inteiro_positivo(v):
            log.warning('config: db.%s invalido; usando o padrao %d', chave_db, padrao_db)
            db[chave_db] = padrao_db
        elif v is None:
            db[chave_db] = padrao_db
    # validação cruzada: prazo + http deve caber no limite da tarefa
    if cfg['prazo_rodada_min'] + cfg['http_total_s'] / 60 >= LIMITE_TAREFA_MIN:
        log.warning(
            'config: prazo_rodada_min=%d + http_total_s=%d/60 >= %d (limite da tarefa); usando os padroes',
            cfg['prazo_rodada_min'], cfg['http_total_s'], LIMITE_TAREFA_MIN,
        )
        cfg['prazo_rodada_min'] = PADROES['prazo_rodada_min']
        cfg['http_total_s'] = PADROES['http_total_s']
    senha = ambiente.get('BESAVE_WEB_SENHA')
    if senha:
        cfg['db']['senha'] = senha
    return cfg
