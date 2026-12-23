"""Uma rodada: lê os menus, filtra, grava na fila com cotas e rodízio (BSV-66/BSV-70).

Rodízio: um turno por site (Pelando → Promobit → Pechinchou) grava no máximo uma oferta; dentro do site,
começa no menu seguinte ao da última gravação; menu esgotado passa ao próximo no mesmo turno. A lista de
um menu só é baixada quando o turno chega nele: atingido o teto, nenhuma requisição a mais.
"""

import logging
from collections import Counter
from dataclasses import dataclass, field
from datetime import timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from urllib.parse import urlsplit

from . import cupons as cup
from .banco import BancoFora, BancoTimeout, ErroDado
from .config import OUTRAS
from .estado import atualizar_em_curso
from .extrair import (
    EXTRATORES,
    EXTRATORES_PAGINA,
    EXTRATORES_SITEMAP,
    url_redirect_promobit,
)
from .http import Bloqueado, SemResposta
from .oferta import NOMES, PECHINCHOU, PELANDO, PROMOBIT
from .url import chave_loja, eh_encurtador, host, limpar, resolver_encurtador

log = logging.getLogger('captura_web')

_BRASILIA = timezone(timedelta(hours=-3))

ORDEM_SITES = (PELANDO, PROMOBIT, PECHINCHOU)
TIPO_ORIGEM = 'CAPTURA WEB'
REDIRECT_PROMOBIT = 'https://www.promobit.com.br/Redirect/to/{id}/'
DOMINIOS_PROMOBIT = ('amazon.com.br', 'mercadolivre.com.br', 'shopee.com.br')
FUTURO_MAX = timedelta(minutes=10)
TITULO_MAX = 350

# Descartes que não voltam numa rodada seguinte: entram no estado local com as gravadas.
# Fora: futura, sem_url, encurtador_nao_resolvido, erro_banco, erro_insert (podem dar certo depois).
PERMANENTES = {'gravada', 'incompleta', 'status', 'tipo', 'oculta', 'tipo_preco', 'preco_texto', 'antiga',
               'loja_fora', 'url_invalida', 'url_longa', 'ml_social', 'vista_rodada', 'vista_fila', 'vista_oferta',
               'mesmo_titulo', 'sem_preco', 'desconto_baixo'}
INVALIDAS = {'incompleta', 'status', 'tipo', 'oculta', 'tipo_preco', 'preco_texto'}


def rotulo_menu(url):
    return urlsplit(url).path or '/'


def reserva(pct, teto_rodada):
    """`ceil(pct × teto_rodada / 100)` em inteiros."""
    return -(-pct * teto_rodada // 100)


def desconto_pct(de, por):
    """`round((1 - por/de) * 100)` (CONTRATO §3, meio para cima); None sem `de` ou com `de <= por`."""
    if de is None or por is None or de <= por:
        return None
    return int(((1 - por / de) * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


@dataclass
class ResumoMenu:
    lidas: int = 0
    validas: int = 0
    gravadas: int = 0
    avaliadas: int = 0
    nao_avaliadas: int = 0      # só quando o site para (403/429): lidas que ficaram sem avaliação
    descartes: Counter = field(default_factory=Counter)
    ids: list = field(default_factory=list)


@dataclass
class _Menu:
    url: str
    rotulo: str
    ofertas: list | None = None
    pos: int = 0
    gravadas: int = 0
    fim: bool = False
    resumo: ResumoMenu = field(default_factory=ResumoMenu)


@dataclass
class _Site:
    chave: str
    menus: list
    ponteiro: int = 0
    parado: bool = False
    gravadas: int = 0
    teto: int | None = None
    # complemento pelo sitemap (BSV-71)
    meta: int | None = None
    sitemap_cfg: str | None = None     # URL do sitemap
    complemento_max: int = 60
    _sm_entradas: list = field(default_factory=list)
    _sm_pos: int = 0
    _sm_lidas: int = 0
    _sm_gravadas: int = 0
    _sm_paginas: int = 0               # requisições de página feitas no sitemap
    _sm_falhas: int = 0                # `pagina_sem_dado` consecutivas
    _sm_fim: bool = False
    _slugs_rodada: set = field(default_factory=set)
    _sm_menu_obj: object = field(default=None, repr=False)  # _Menu sintético para o sitemap


@dataclass
class ResultadoSitemap:
    gravadas: int = 0
    lidas: int = 0
    paginas: int = 0


@dataclass
class Resultado:
    gravadas: int = 0
    ids: list = field(default_factory=list)
    problemas: list = field(default_factory=list)   # [(site, problema)]
    banco_fora: bool = False
    resumo: dict = field(default_factory=dict)       # {(site, rotulo): ResumoMenu}
    linhas: list = field(default_factory=list)       # linhas gravadas (ou que seriam, no simular)
    pausas_novas: dict = field(default_factory=dict) # {chave_site: datetime UTC} (BSV-70)
    resumo_sitemap: dict = field(default_factory=dict)  # {site_chave: ResultadoSitemap}
    prazo_atingido: bool = False
    ultimo_passo: str | None = None
    prazo_min: int = 25
    areas: Counter = field(default_factory=Counter)     # gravadas por área da captura (BSV-81)
    sem_mapa: Counter = field(default_factory=Counter)  # gravadas do Pechinchou com slug sem área
    reservas: dict = field(default_factory=dict)        # {área: reserva}, Elas primeiro (BSV-81)
    esgotadas: set = field(default_factory=set)         # áreas com reserva não cheia e fonte esgotada


def mensagem(resultado):
    """Texto da mensagem única da rodada, ou None sem problema (Saída 7, BSV-72)."""
    n = resultado.gravadas
    if resultado.banco_fora:
        return f'Captura web: banco fora do ar; gravadas {n} oferta(s) antes da falha.'
    partes = []
    if resultado.prazo_atingido:
        passo = resultado.ultimo_passo or 'desconhecido'
        partes.append(f'rodada parou no prazo de {resultado.prazo_min} min (último passo: {passo})')
    if resultado.problemas:
        ordem = [NOMES[k] for k in ORDEM_SITES]
        problemas = sorted(resultado.problemas, key=lambda p: ordem.index(p[0]))
        for site, problema in problemas:
            partes.append(f'{site} {problema}')
    if not partes:
        return None
    return f'Captura web: {"; ".join(partes)}. Gravadas {n} oferta(s).'


class Rodada:
    def __init__(self, cfg, http, banco, agora, vistas, simular=False, pausas=None,
                 em_curso_path=None):
        self.cfg = cfg
        self.http = http
        self.banco = banco
        self.agora = agora
        self.vistas = vistas          # {site:id -> ISO}: lido no início, atualizado no fim pelo chamador
        self.simular = simular
        self.pausas = pausas or {}    # {chave_site: datetime UTC} vigentes (BSV-70)
        self.novas_vistas = {}
        self.chaves_rodada = set()
        self._slugs_rodada = set()  # slugs do sitemap já gravados nesta rodada (chave SITE:slug:*)
        self._redirect_count = 0
        self._ultimo_redirect_inicio = None
        self._banco_timeout_count = 0  # consecutivos em gravar (BSV-72)
        self._em_curso_path = em_curso_path
        self._ultimo_passo = None  # último passo executado (http/banco, site, rotulo)
        self._rotulo_atual = None  # rótulo do menu em processamento (para _avaliar)
        prazo_min = cfg.get('prazo_rodada_min') or 25
        self._prazo_dt = agora() + timedelta(minutes=prazo_min)
        self._prazo_min = prazo_min
        self.r = Resultado(prazo_min=prazo_min)
        self._areas_menu = (cfg['sites'].get(PELANDO) or {}).get('areas_menu') or {}
        self._areas_categoria = (cfg['sites'].get(PECHINCHOU) or {}).get('areas_categoria') or {}
        self.sites = []
        for chave in ORDEM_SITES:
            s = cfg['sites'].get(chave) or {}
            if not s.get('habilitado'):
                continue
            menus = [_Menu(u, rotulo_menu(u)) for u in s.get('menus') or []]
            for m in menus:
                self.r.resumo[(NOMES[chave], m.rotulo)] = m.resumo
            if menus:
                teto = s.get('teto')
                meta = s.get('meta')
                sitemap_cfg = s.get('sitemap') if meta is not None else None
                complemento_max = s.get('complemento_max', 60)
                site = _Site(chave, menus, teto=teto, meta=meta,
                             sitemap_cfg=sitemap_cfg, complemento_max=complemento_max)
                self.sites.append(site)
        self._calcular_reservas()

    def _site(self, chave):
        return next((s for s in self.sites if s.chave == chave), None)

    def _calcular_reservas(self):
        """Áreas com fonte nesta rodada: Elas primeiro, depois menus do Pelando e `areas_categoria`."""
        ordem = []
        pel, pec = self._site(PELANDO), self._site(PECHINCHOU)
        for m in pel.menus if pel else []:
            a = self._areas_menu.get(m.rotulo)
            if a and a not in ordem:
                ordem.append(a)
        for a in self._areas_categoria.values() if pec else []:
            if a not in ordem:
                ordem.append(a)
        if 'ELAS' in ordem:
            ordem.remove('ELAS')
            ordem.insert(0, 'ELAS')
        cota = self.cfg.get('cota_area_pct') or {}
        teto = self.cfg['teto_rodada']
        self.r.reservas = {a: reserva(cota.get(a, cota.get(OUTRAS, 0)), teto) for a in ordem}

    def _parar_bloqueado(self, site, codigo):
        """Para o site por bloqueio (403/429): registra problema, preenche nao_avaliadas e agenda pausa."""
        self._problema(site, f'bloqueado (HTTP {codigo})')
        site.parado = True
        for m in site.menus:
            m.resumo.nao_avaliadas = m.resumo.lidas - m.resumo.avaliadas
        if site._sm_menu_obj is not None:
            sm = site._sm_menu_obj
            sm.resumo.nao_avaliadas = site._sm_lidas - sm.resumo.avaliadas
        if not self.simular:
            horas = self.cfg.get('pausa_bloqueio_horas', 12)
            self.r.pausas_novas[site.chave] = self.agora() + timedelta(hours=horas)

    def _prazo_passou(self):
        return self.agora() >= self._prazo_dt

    # -- laço ---------------------------------------------------------------------------------------
    def executar(self):
        teto = self.cfg['teto_rodada']
        try:
            self._fase_a()
            while self.r.gravadas < teto:
                if self._prazo_passou():
                    self.r.prazo_atingido = True
                    self.r.ultimo_passo = self._ultimo_passo
                    self._preencher_nao_avaliadas_prazo()
                    break
                algum = False
                for site in self.sites:
                    if self.r.gravadas >= teto:
                        break
                    if self._prazo_passou():
                        self.r.prazo_atingido = True
                        self.r.ultimo_passo = self._ultimo_passo
                        self._preencher_nao_avaliadas_prazo()
                        break
                    if self._turno(site):
                        algum = True
                if self.r.prazo_atingido:
                    break
                if not algum:
                    break
        except BancoFora as e:
            log.error('banco fora do ar (%s); rodada interrompida', e)
            self.r.banco_fora = True
        self.r.esgotadas = {a for a, res in self.r.reservas.items()
                            if self.r.areas[a] < res and self._fonte_esgotada(a)}
        for site in self.sites:
            if site.meta is not None:
                self.r.resumo_sitemap[site.chave] = ResultadoSitemap(
                    gravadas=site._sm_gravadas,
                    lidas=site._sm_lidas,
                    paginas=site._sm_paginas,
                )
        self.r.ultimo_passo = self._ultimo_passo
        return self.r

    def _fase_a(self):
        """Reserva (BSV-81): só os menus de área do Pelando, área a área (Elas primeiro), até a reserva
        encher ou a fonte acabar. Não muda o ponteiro do site; cada menu guarda a `pos` para a fase B."""
        pel = self._site(PELANDO)
        if pel is None or pel.parado or self._em_pausa(pel):
            return
        teto = self.cfg['teto_rodada']
        for area, res in self.r.reservas.items():
            menus = [m for m in pel.menus if self._areas_menu.get(m.rotulo) == area]
            limite = max(self.cfg['por_menu'], res)
            k = 0
            while menus and self.r.areas[area] < res:
                if pel.parado or self.r.gravadas >= teto or self._prazo_passou():
                    return
                lido = False
                for j in range(len(menus)):
                    menu = menus[(k + j) % len(menus)]
                    if menu.fim or menu.gravadas >= limite:
                        continue
                    lido = self._ler_menu(pel, menu)
                    if lido is None:
                        return
                    if lido:
                        k = (k + j + 1) % len(menus)
                        break
                if not lido:
                    break  # fonte da área esgotada

    def _fonte_esgotada(self, area):
        """Nada mais a ler para a área nesta rodada: menus do Pelando no fim (ou site parado) e, se a área
        tem slug no Pechinchou, o Pechinchou parado ou com menus e complemento acabados."""
        pel, pec = self._site(PELANDO), self._site(PECHINCHOU)
        for m in pel.menus if pel else []:
            if self._areas_menu.get(m.rotulo) == area and not (m.fim or pel.parado):
                return False
        if pec and area in self._areas_categoria.values() and not pec.parado:
            if not all(m.fim for m in pec.menus):
                return False
            if pec.meta is not None and pec.sitemap_cfg and not pec._sm_fim and pec.gravadas < pec.meta:
                return False
        return True

    def _preencher_nao_avaliadas_prazo(self):
        """Preenche nao_avaliadas em todos os menus e no sitemap ainda não esgotados."""
        for site in self.sites:
            if site.parado:
                continue
            for m in site.menus:
                if m.ofertas is not None and not m.fim:
                    m.resumo.nao_avaliadas = max(0, m.resumo.lidas - m.resumo.avaliadas)
            if site._sm_menu_obj is not None and not site._sm_fim:
                sm = site._sm_menu_obj
                sm.resumo.nao_avaliadas = max(0, site._sm_lidas - sm.resumo.avaliadas)

    def _registrar_passo(self, tipo, site_chave, rotulo):
        """Registra o passo atual: loga DEBUG, atualiza em_curso se configurado."""
        passo = f'{tipo} {site_chave.lower()} {rotulo}'
        self._ultimo_passo = passo
        log.debug('passo: %s', passo)
        if self._em_curso_path is not None:
            brt = self.agora().astimezone(_BRASILIA).isoformat(timespec='seconds')
            atualizar_em_curso(self._em_curso_path, passo, brt)

    def _redirect_max_atingido(self, site):
        """True se o Promobit atingiu redirect_max; marca site parado e contabiliza nao_avaliadas."""
        if site.chave != PROMOBIT:
            return False
        s_cfg = self.cfg['sites'].get(PROMOBIT) or {}
        redirect_max = s_cfg.get('redirect_max', 6)
        if self._redirect_count >= redirect_max:
            site.parado = True
            for m in site.menus:
                m.resumo.nao_avaliadas = m.resumo.lidas - m.resumo.avaliadas
            return True
        return False

    def _problema(self, site, texto):
        item = (NOMES[site.chave], texto)
        if item not in self.r.problemas:
            self.r.problemas.append(item)

    def _em_pausa(self, site):
        pausa_ate = self.pausas.get(site.chave)
        if pausa_ate is not None and pausa_ate > self.agora():
            hora_bra = pausa_ate.astimezone(_BRASILIA).strftime('%d/%m %H:%M')
            log.info('%s em pausa ate %s (Brasilia) por bloqueio; site pulado.', NOMES[site.chave], hora_bra)
            site.parado = True
            return True
        return False

    def _ler_menu(self, site, menu):
        """Lê o menu da `pos` até gravar uma (True) ou esgotar (False); None = o site para neste turno."""
        try:
            if menu.ofertas is None:
                self._baixar(site, menu)
            while not menu.fim and menu.pos < len(menu.ofertas):
                if self._prazo_passou():
                    return None
                oferta = menu.ofertas[menu.pos]
                if self._redirect_max_atingido(site):
                    return None
                menu.pos += 1
                self._rotulo_atual = menu.rotulo
                if self._processar(site, menu, oferta):
                    site.gravadas += 1
                    if site.teto is not None and site.gravadas >= site.teto:
                        site.parado = True
                    return True
            menu.fim = True
        except Bloqueado as e:
            log.warning('%s bloqueado (HTTP %s) em %s; site parado na rodada',
                        NOMES[site.chave], e.codigo, menu.rotulo)
            self._parar_bloqueado(site, e.codigo)
            return None
        return False

    def _turno(self, site):
        if site.parado:
            return False
        if self._em_pausa(site):
            return False
        n = len(site.menus)
        for k in range(n):
            i = (site.ponteiro + k) % n
            menu = site.menus[i]
            if menu.fim or menu.gravadas >= self.cfg['por_menu']:
                continue
            lido = self._ler_menu(site, menu)
            if lido is None:
                return False
            if lido:
                site.ponteiro = (i + 1) % n
                return True
        # menus esgotados: tenta complemento pelo sitemap
        if (site.meta is not None and site.sitemap_cfg and not site._sm_fim and not site.parado
                and site.gravadas < site.meta):
            return self._turno_sitemap(site)
        return False

    def _turno_sitemap(self, site):
        """Avança no sitemap até gravar uma oferta, esgotar o complemento ou o sitemap acabar."""
        if site._sm_fim or site.parado:
            return False
        if site.meta is not None and site.gravadas >= site.meta:
            return False

        # Carrega o sitemap na primeira vez (lazy)
        if not site._sm_entradas and site._sm_pos == 0 and not site._sm_fim:
            if self._prazo_passou():
                self.r.prazo_atingido = True
                self.r.ultimo_passo = self._ultimo_passo
                self._preencher_nao_avaliadas_prazo()
                return False
            extrator = EXTRATORES_SITEMAP.get(site.chave)
            if not extrator:
                site._sm_fim = True
                return False
            self._rotulo_atual = 'sitemap'
            self._registrar_passo('http', site.chave, 'sitemap')
            try:
                xml = self.http.get(site.sitemap_cfg)
            except SemResposta as e:
                log.warning('%s sitemap sem resposta (%s); complemento desativado', NOMES[site.chave], e)
                site._sm_fim = True
                return False
            except Bloqueado as e:
                log.warning('%s bloqueado (HTTP %s) no sitemap; site parado', NOMES[site.chave], e.codigo)
                self._parar_bloqueado(site, e.codigo)
                return False
            site._sm_entradas = extrator(xml)
            if not site._sm_entradas:
                log.warning('%s sitemap vazio ou ilegivel; complemento desativado', NOMES[site.chave])
                site._sm_fim = True
                return False

        # Percorre o sitemap até gravar uma oferta ou atingir condição terminal
        while site._sm_pos < len(site._sm_entradas):
            if self._prazo_passou():
                self.r.prazo_atingido = True
                self.r.ultimo_passo = self._ultimo_passo
                self._preencher_nao_avaliadas_prazo()
                return False
            if site._sm_lidas >= site.complemento_max:
                site._sm_fim = True
                return False
            if site.teto is not None and site.gravadas >= site.teto:
                site._sm_fim = True
                return False
            if site.meta is not None and site.gravadas >= site.meta:
                return False

            slug, url_pagina, lm = site._sm_entradas[site._sm_pos]
            site._sm_pos += 1

            # Skip por idade (lastmod antes de idade_max_horas); não conta em _sm_lidas
            if lm is not None:
                idade_max = timedelta(hours=self.cfg.get('idade_max_horas', 24))
                if self.agora() - lm > idade_max:
                    continue

            # Skip se slug já visto nesta rodada ou no estado local
            chave_slug_sm = f'{site.chave}:slug:{slug}'
            if chave_slug_sm in self._slugs_rodada or chave_slug_sm in self.vistas or \
               chave_slug_sm in self.novas_vistas:
                continue

            site._sm_lidas += 1
            sm_menu = self._sm_menu(site)
            sm_menu.resumo.lidas += 1

            extrator_pagina = EXTRATORES_PAGINA.get(site.chave)
            if not extrator_pagina:
                site._sm_fim = True
                return False
            self._rotulo_atual = 'sitemap'
            self._registrar_passo('http', site.chave, 'sitemap')
            try:
                html_pagina = self.http.get(url_pagina)
            except SemResposta as e:
                sm_menu.resumo.avaliadas += 1
                if '404' in str(e):
                    self.novas_vistas[chave_slug_sm] = self.agora().isoformat().replace('+00:00', 'Z')
                    sm_menu.resumo.descartes['sem_pagina'] += 1
                else:
                    log.warning('%s sitemap pagina sem resposta (%s): %s', NOMES[site.chave], e, url_pagina)
                continue  # descarte: tenta a próxima entrada no mesmo turno
            except Bloqueado as e:
                log.warning('%s bloqueado (HTTP %s) em pagina do sitemap; site parado',
                            NOMES[site.chave], e.codigo)
                self._parar_bloqueado(site, e.codigo)
                return False

            site._sm_paginas += 1
            extr = extrator_pagina(html_pagina)
            if extr.erro or not extr.ofertas:
                sm_menu.resumo.avaliadas += 1
                sm_menu.resumo.descartes['pagina_sem_dado'] += 1
                site._sm_falhas += 1
                if site._sm_falhas >= 3:
                    log.error('%s sitemap: estrutura mudou (3 paginas sem dado)', NOMES[site.chave])
                    self._problema(site, 'estrutura mudou em sitemap')
                    site._sm_fim = True
                    return False
                continue  # página ruim mas < 3 falhas; tenta a próxima entrada
            site._sm_falhas = 0
            oferta = extr.ofertas[0]
            if self._processar(site, sm_menu, oferta):
                site.gravadas += 1
                site._sm_gravadas += 1
                self._slugs_rodada.add(chave_slug_sm)
                if site.teto is not None and site.gravadas >= site.teto:
                    site.parado = True
                return True
            continue  # descarte (loja_fora, antiga, etc.): _processar registrou o motivo; tenta próxima

        site._sm_fim = True
        return False

    def _sm_menu(self, site):
        """_Menu sintético (criado uma vez) para contabilizar o sitemap no resumo."""
        if site._sm_menu_obj is None:
            m = _Menu(site.sitemap_cfg or '', 'sitemap')
            site._sm_menu_obj = m
            self.r.resumo[(NOMES[site.chave], 'sitemap')] = m.resumo
        return site._sm_menu_obj

    def _baixar(self, site, menu):
        menu.ofertas = []
        self._registrar_passo('http', site.chave, menu.rotulo)
        try:
            pagina = self.http.get(menu.url)
        except SemResposta as e:
            log.warning('%s %s sem resposta (%s)', NOMES[site.chave], menu.rotulo, e)
            self._problema(site, 'sem resposta')
            menu.fim = True
            return
        extr = EXTRATORES[site.chave](pagina)
        if extr.erro:
            log.error('%s %s: estrutura mudou (%s)', NOMES[site.chave], menu.rotulo, extr.erro)
            self._problema(site, f'estrutura mudou em {menu.rotulo}')
            menu.fim = True
            return
        menu.ofertas = extr.ofertas
        menu.resumo.lidas = len(extr.ofertas)

    def _processar(self, site, menu, oferta):
        """Avalia uma oferta; True se gravou (ou gravaria, no simular)."""
        motivo, linha = self._avaliar(site, oferta)
        menu.resumo.avaliadas += 1
        if motivo not in INVALIDAS:
            menu.resumo.validas += 1
        if motivo in PERMANENTES and oferta.id_origem:
            ts = self.agora().isoformat().replace('+00:00', 'Z')
            self.novas_vistas[oferta.chave_local] = ts
            cs = oferta.chave_slug
            if cs:
                self.novas_vistas[cs] = ts
        if motivo != 'gravada':
            menu.resumo.descartes[motivo] += 1
            return False
        menu.gravadas += 1
        menu.resumo.gravadas += 1
        self.r.gravadas += 1
        area = self.area_captura(site, menu, oferta)
        if area:
            self.r.areas[area] += 1
        elif site.chave == PECHINCHOU:
            self.r.sem_mapa[oferta.categoria or '-'] += 1
        self.r.linhas.append(linha)
        if linha.get('id') is not None:
            menu.resumo.ids.append(linha['id'])
            self.r.ids.append(linha['id'])
        return True

    def area_captura(self, site, menu, oferta):
        """Área da captura (BSV-81): menu do Pelando ou categoria do Pechinchou; só para cota e log."""
        if site.chave == PELANDO:
            return self._areas_menu.get(menu.rotulo) if menu.rotulo != 'sitemap' else None
        if site.chave == PECHINCHOU:
            return self._areas_categoria.get(oferta.categoria)
        return None

    # -- filtros, na ordem da Saída 3 ----------------------------------------------------------------
    def _avaliar(self, site, oferta):
        if oferta.invalida:
            return oferta.invalida, None
        agora = self.agora()
        if oferta.publicada is None:
            return 'incompleta', None
        if agora - oferta.publicada > timedelta(hours=self.cfg['idade_max_horas']):
            return 'antiga', None
        if oferta.publicada - agora > FUTURO_MAX:
            return 'futura', None
        # BSV-81: antes de qualquer requisição extra; sem `de` passa; Promobit sem mudança (regra 3)
        if site.chave != PROMOBIT:
            pct = desconto_pct(oferta.preco_de, oferta.preco_por)
            if pct is not None and pct < self.cfg.get('desconto_min_pct', 15):
                return 'desconto_baixo', None

        url = oferta.url
        if site.chave == PROMOBIT:
            if oferta.loja_origem not in DOMINIOS_PROMOBIT:
                return 'loja_fora', None
            if oferta.chave_local in self.vistas:
                return 'vista_local', None
            s_cfg = self.cfg['sites'].get(PROMOBIT) or {}
            redirect_max = s_cfg.get('redirect_max', 6)
            intervalo = s_cfg.get('intervalo_redirect_s', 60)
            if self._ultimo_redirect_inicio is not None and intervalo > 0:
                elapsed = (self.agora() - self._ultimo_redirect_inicio).total_seconds()
                falta = intervalo - elapsed
                if falta > 0:
                    self.http.dormir(falta)
            self._ultimo_redirect_inicio = self.agora()
            self._redirect_count += 1
            log.info('[promobit] redirect %s (%d/%d)', oferta.id_origem, self._redirect_count, redirect_max)
            self._registrar_passo('http', site.chave, '/redirect')
            try:
                url = url_redirect_promobit(self.http.get(REDIRECT_PROMOBIT.format(id=oferta.id_origem)))
            except SemResposta:
                url = None
            if not url:
                return 'sem_url', None
        if oferta.chave_local in self.vistas:
            return 'vista_local', None
        cs = oferta.chave_slug
        if cs and cs in self.vistas:
            return 'vista_local', None
        if eh_encurtador(url):
            self._registrar_passo('http', site.chave, '/encurtador')
            url = resolver_encurtador(url, self.http.location)
            if not url:
                return 'encurtador_nao_resolvido', None
        loja, limpa, motivo = limpar(url)
        if motivo:
            if motivo == 'loja_fora':
                log.info('%s %s: loja fora (%s)', NOMES[site.chave], oferta.id_origem, host(url))
            return motivo, None
        chave, trecho = chave_loja(limpa)
        id_produto = chave or limpa
        if id_produto in self.chaves_rodada:
            return 'vista_rodada', None
        if self.banco is not None:
            self._registrar_passo('banco', site.chave, self._rotulo_atual or '?')
            try:
                vista = self.banco.ja_vista(trecho, oferta.preco_por, loja, oferta.titulo)
            except ErroDado as e:
                log.error('consulta de ja vista falhou (%s); oferta %s pulada', e, oferta.chave_local)
                return 'erro_banco', None
            if vista:
                return vista, None

        if oferta.preco_por is None or oferta.preco_por <= 0:
            return 'sem_preco', None

        codigos = cup.separar(oferta.cupons, ref=oferta.chave_local)
        linha = {
            'origem': site.chave,
            'titulo': oferta.titulo.strip()[:TITULO_MAX],
            'preco_de': oferta.preco_de,
            'preco_por': oferta.preco_por,
            'url': limpa,
            'loja': loja,
            'cupom': cup.ds_cupom(codigos),
            'cupom_loja': loja if codigos else None,
        }
        if self.simular:
            log.info('[simular] gravaria %s %s %s R$ %s %s', NOMES[site.chave], loja, limpa,
                     oferta.preco_por, linha['titulo'])
            self.chaves_rodada.add(id_produto)
            return 'gravada', dict(linha, id=None)
        self._registrar_passo('banco', site.chave, self._rotulo_atual or '?')
        try:
            id_oferta = self.banco.gravar(linha)
        except BancoTimeout:
            # INSERT pode ou não ter feito COMMIT; não repetir. Dois seguidos -> BancoFora.
            self._banco_timeout_count += 1
            log.warning('gravar timeout (banco_timeout #%d); oferta %s pulada',
                        self._banco_timeout_count, oferta.chave_local)
            if self._banco_timeout_count >= 2:
                raise BancoFora('dois banco_timeout seguidos')
            return 'banco_timeout', None
        except ErroDado as e:
            log.error('INSERT falhou (%s); oferta %s pulada', e, oferta.chave_local)
            return 'erro_insert', None
        self._banco_timeout_count = 0  # INSERT bem-sucedido reset o contador
        log.info('gravada ID_OFERTA=%s %s %s %s', id_oferta, NOMES[site.chave], loja, limpa)
        self.chaves_rodada.add(id_produto)
        return 'gravada', dict(linha, id=id_oferta)


def linhas_meta(resultado, cfg):
    """Linhas [meta] por site com meta configurada; retorna lista de (texto, abaixo_da_meta)."""
    saida = []
    for chave in ORDEM_SITES:
        s = cfg['sites'].get(chave) or {}
        if not s.get('habilitado'):
            continue
        meta = s.get('meta')
        if meta is None:
            continue
        nome = NOMES[chave]
        complemento_max = s.get('complemento_max', 60)
        sm = resultado.resumo_sitemap.get(chave)
        sm_gravadas = sm.gravadas if sm else 0
        sm_paginas = sm.paginas if sm else 0
        menus_gravadas = sum(
            r.gravadas for (site, rot), r in resultado.resumo.items()
            if site == nome and rot != 'sitemap'
        )
        total = menus_gravadas + sm_gravadas
        abaixo = total < meta
        sufixo = '; abaixo da meta' if abaixo else ''
        linha = (f'[meta] {nome}: gravadas={total} meta={meta} '
                 f'(menus={menus_gravadas}, sitemap={sm_gravadas}; '
                 f'paginas={sm_paginas}/{complemento_max}{sufixo})')
        saida.append((linha, abaixo))
    return saida


def linhas_area(resultado):
    """(linha INFO `[area]`, linha DEBUG `[area] sem_mapa: …` ou None) — BSV-81 Saída 5."""
    total = resultado.gravadas
    partes = []
    for area, res in resultado.reservas.items():
        g = resultado.areas[area]
        parte = f'{area}={g}/{res}' + ('!' if area in resultado.esgotadas else '')
        if area == 'ELAS':
            pct = int((Decimal(100 * g) / total).quantize(Decimal(1), rounding=ROUND_HALF_UP)) if total else 0
            parte += f' ({pct}%)'
        partes.append(parte)
    sem_area = total - sum(resultado.areas.values())
    info = ' '.join(['[area]', *partes, f'sem_area={sem_area}', f'total={total}'])
    debug = None
    if resultado.sem_mapa:
        itens = sorted(resultado.sem_mapa.items(), key=lambda kv: (-kv[1], kv[0]))
        debug = '[area] sem_mapa: ' + ', '.join(f'{s}({n})' for s, n in itens)
    return info, debug


def linhas_resumo(resultado):
    """Linhas do resumo para o log, por site e menu."""
    saida = []
    for (site, rotulo), r in resultado.resumo.items():
        descartes = ', '.join(f'{k}={v}' for k, v in sorted(r.descartes.items())) or '-'
        nao = f' nao_avaliadas={r.nao_avaliadas}' if r.nao_avaliadas else ''
        saida.append(f'[resumo] {site} {rotulo}: lidas={r.lidas} validas={r.validas} '
                     f'gravadas={r.gravadas}{nao} descartes: {descartes} ids={r.ids}')
    return saida
