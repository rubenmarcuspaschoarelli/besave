"""
Captura os dados de produto das ofertas pendentes e devolve os complementos ao
Oracle.

Fonte dos dados: tabela OFERTA_FILA_CAPTURA (linhas com ST_CAPTURA = '0'),
alimentada pelo AgenteCapturaWhatsapp. Para cada linha o programa abre a URL da
oferta, identifica a loja, captura os campos e chama a stored procedure
STP_OFERTA_FILA_CAPTURA_UPDATE, que grava os complementos e forca ST_CAPTURA='1'
(a linha nao volta nas proximas leituras). O CSV em destino/log/ continua sendo
gravado como copia de seguranca.

Retomada: conf/config.json -> controle.ultimo_id_processado guarda o ultimo
ID_OFERTA gravado com sucesso; a fila e lida com ID_OFERTA > esse valor. Linhas
que falharam ficam com ST_CAPTURA='0' mas atras do ponteiro -> use --desde 0
para reprocessa-las.

Modo monitor (--monitorar): em vez de processar um lote e sair, o programa fica
ligado varrendo a fila a cada N minutos (conf/config.json ->
monitor.intervalo_minutos, padrao 3). Achou pendente, captura na hora; nao
achou, dorme ate a proxima varredura. O Chrome e a conexao ficam abertos entre
as varreduras. Nesse modo a fila e lida DESDE O INICIO (ignora o ponteiro),
porque toda linha processada sai da fila sozinha e uma linha devolvida para '0'
na mao precisa ser vista. Sai com Ctrl+C.

Uso:
    python main.py                     # fila inteira, a partir do ultimo ID
    python main.py --monitorar         # fica vigiando a fila (a cada N minutos)
    python main.py --monitorar --intervalo 5   # ... a cada 5 minutos
    python main.py --limite 5          # so as 5 primeiras (teste)
    python main.py --desde 0           # ignora o ponteiro e reprocessa pendentes
    python main.py --sem-oracle        # captura e grava so no CSV (nao atualiza)
    python main.py --sem-link-afiliado # nao captura o link oficial de afiliado
    python main.py --monitorar --sem-perguntas # systemd: nenhum input()
    python main.py --csv origem/x.csv  # modo antigo: le de um CSV de origem
"""

import argparse
import os
import sys
import time
from datetime import datetime, timedelta
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

from core import (registry, csv_io, estado, pontes, afiliados, produtos, ofertas,
                  cupons, link_afiliado, imagens_produto, imagens_oferta, duplicidade,
                  validade, janela as janela_mod, bloqueio, redirecionamento, batimento,
                  navegador, alerta)
from core import images, processos, shopee_api, sem_foto as sem_foto_mod
from core.url import invisiveis, limpar_url
from core.browser import launch_persistent, PERFIL_DIR
from core.oracle_db import OracleDB, COLUNAS_FILA
from core.caminhos import DESTINO_DIR, IMG_DIR, em_log

# Status cuja falha e NOSSA (a loja ainda nao foi implementada), nao um problema
# da oferta. Ficam com ST_CAPTURA='0' (pendente) para reprocessar sozinhos quando
# a loja passar a ser suportada, em vez de virar erro '9'.
STATUS_MANTER_PENDENTE = {'loja_nao_implementada'}

# Marcas na URL que denunciam parede de bloqueio/login/verificacao, e nao uma
# pagina que simplesmente nao tem produto. Distinguir importa: o
# 'bloqueado_ou_login' e TRANSITORIO (vale reprocessar depois), enquanto o
# 'pagina_sem_produto' e definitivo (o link nunca levou a um produto).
# Casam no CAMINHO da URL, em minusculas (a Amazon escreve 'validateCaptcha').
# Shopee: 'verify/' (traffic/captcha), 'buyer/login'. Mercado Livre:
# 'account-verification', 'captcha' (/captcha/wall/logged), 'lgz/login'.
# Amazon: 'captcha' (/errors/validateCaptcha), 'ap/signin'.
MARCAS_BLOQUEIO = ('verify/', 'account-verification', 'captcha', 'buyer/login',
                   'lgz/login', 'ap/signin')

# Bloqueio nao sai da fila (BSV-55): a linha fica '0', nada e gravado e o
# ponteiro nao passa dela (mesma regra da queda de conexao, BSV-52).
# API de afiliados da Shopee fora, credencial ou limite (BSV-59): mesma regra.
SHOPEE_API_INDISPONIVEL = 'shopee_api_indisponivel'
STATUS_RETER = {'bloqueado_ou_login', 'sessao_afiliado_ausente', 'redirecionamento_indisponivel',
                SHOPEE_API_INDISPONIVEL}


# Estado do navegador nesta execucao (BSV-65): timeouts seguidos, retidas, ocorrencia, relancamentos.
# main() liga o aviso do Telegram e o relancamento preventivo; os testes trocam o objeto inteiro.
NAV = navegador.Controle()


def _url_bloqueada(url):
    caminho = urlparse(url or '').path.lower()
    return any(m in caminho for m in MARCAS_BLOQUEIO)

# --sem-perguntas (BSV-55): partida pelo systemd, sem ninguem no terminal. Ligada,
# nenhum input() e chamado: logins valem pela sessao salva no perfil.
SEM_PERGUNTAS = False


def _gate_fechar_navegadores():
    # Antes de abrir o navegador de automacao, garante que NENHUM Chrome esteja
    # aberto — assim a unica janela na tela sera a da automacao (nao ha como
    # logar na janela errada) e nao ha conflito de perfil.
    if not processos.chrome_aberto():
        return
    if SEM_PERGUNTAS:
        # Ninguem para fechar e nada e morto daqui: sai com erro e o systemd tenta de novo.
        print('[arranque] ERRO: ha navegador aberto e --sem-perguntas nao pergunta nem '
              'fecha processo. Feche-o pela tela (VNC); a unidade tenta de novo sozinha.')
        sys.exit(2)
    while True:
        print('\n' + '=' * 64)
        print('Ha Chrome ABERTO. Feche TODAS as janelas do Chrome (inclusive as')
        print('em segundo plano: bandeja do sistema / Gerenciador de Tarefas) e')
        print('depois pressione S.')
        print('=' * 64)
        resp = input('Fechou tudo? [S = continuar / F = forcar fechamento / Q = sair]: ').strip().lower()
        if resp == 'q':
            sys.exit(0)
        if resp == 'f':
            processos.fechar_chrome_forcado()
            time.sleep(2)
        if not processos.chrome_aberto():
            print('OK: nenhum Chrome aberto.\n')
            return
        print('  ...ainda detectei Chrome aberto. Tente novamente.')


def _status_erro(e):
    """Formata o status de erro p/ DS_CAPTURA com a MENSAGEM real, nao so o
    tipo da excecao -- so a 1a linha (descarta o "Call log:" verboso do
    Playwright), truncada ao limite da coluna (400 CHAR). Sem isso, um
    "erro: Error" generico nao da pista nenhuma p/ diagnosticar depois sem
    reproduzir a mao (foi o caso dos ~1600 erros investigados em 02/09)."""
    primeira_linha = str(e).strip().splitlines()[0] if str(e).strip() else ''
    texto = f'erro: {type(e).__name__}: {primeira_linha}' if primeira_linha else f'erro: {type(e).__name__}'
    return texto[:400]


def _goto_robusto(page, url, timeout=60000):
    # goto que tolera "interrupted by another navigation": alguns links
    # (redirects de encurtador / pos-login) deixam uma navegacao pendente que
    # mata o goto seguinte. Nesse caso espera um pouco e tenta 1x de novo.
    try:
        page.goto(url, wait_until='domcontentloaded', timeout=timeout)
    except Exception as e:
        if 'interrupted by another navigation' in str(e):
            page.wait_for_timeout(1500)
            page.goto(url, wait_until='domcontentloaded', timeout=timeout)
        else:
            raise


PONTE_EXPIRADA = 'expirada'
PONTE_CLOUDFLARE = 'cloudflare'


def _resolver_ponte(page, url, captura):
    # Dominio fora do registry: antes de desistir, abre a pagina e ve se ela e
    # uma PONTE (vitrine de divulgador) — nesse caso o link da loja de verdade
    # esta no proprio HTML. Retorna (url_da_loja, nome_da_loja, marca), com
    # `marca` PONTE_EXPIRADA quando a vitrine responde mas a oferta ja saiu do
    # ar, PONTE_CLOUDFLARE na pagina de bloqueio do Cloudflare (BSV-58), senao None.
    try:
        _goto_robusto(page, url, timeout=60000)
        # Encurtador generico (amzn.promos.link, amzn.to, GA.MA, onelink...):
        # o goto ja seguiu o redirect e a pagina caiu numa loja conhecida. Nao
        # da p/ mapear esses dominios no registry pela loja -- o mesmo
        # amzn.promos.link ja apontou p/ o Mercado Livre -- entao vale o destino.
        loja = registry.resolver_loja(page.url)
        if loja:
            print(f'[captura {captura}] redirect -> {loja}: {page.url[:70]}')
            return page.url, loja, None
        if redirecionamento.pagina_bloqueada_cloudflare(page):
            return None, None, PONTE_CLOUDFLARE
        destino, loja = pontes.resolver_destino(page)
    except Exception as e:
        if navegador.sinal(e):
            raise                       # navegador quebrado: a linha fica retida (BSV-65)
        print(f'[captura {captura}] ponte: {e}')
        return None, None, None
    if destino:
        print(f'[captura {captura}] ponte -> {loja}: {destino[:70]}')
        return destino, loja, None
    if pontes.oferta_expirada(page):
        print(f'[captura {captura}] ponte: promocao encerrada ({page.url[:70]})')
        return None, None, PONTE_EXPIRADA
    return None, None, None


def _gate_login_manual(page):
    # Abre a tela de login da Shopee na janela de automacao e espera o usuario
    # logar manualmente, confirmando com "S". A sessao fica salva no perfil.
    if SEM_PERGUNTAS:
        print('[login] --sem-perguntas: Shopee segue com a sessao salva no perfil.')
        return
    try:
        page.goto('https://shopee.com.br/buyer/login',
                  wait_until='domcontentloaded', timeout=60000)
    except Exception:
        pass
    print('\n' + '=' * 64)
    print('Faca LOGIN na SHOPEE nesta janela de automacao que abriu')
    print('(email/senha, OTP e resolva o captcha se aparecer).')
    print('=' * 64)
    while True:
        resp = input('Logou com sucesso? [S = continuar / Q = sair]: ').strip().lower()
        if resp == 's':
            print('Seguindo para a captura da lista completa...\n')
            return
        if resp == 'q':
            sys.exit(0)


def _assentar_pos_login(page):
    # Apos o login a Shopee ainda tem um redirect PENDENTE (-> shopee.com.br)
    # que, se nao for cancelado, interrompe o primeiro goto do loop e vira uma
    # cascata (cada goto e morto pelo anterior). about:blank cancela a navegacao
    # pendente e nos poe num estado conhecido antes de comecar.
    try:
        page.goto('about:blank', timeout=10000)
    except Exception:
        pass
    page.wait_for_timeout(2000)


def _gate_login_shopee_arranque(page):
    # No modo monitor nao da para esperar o lote chegar para decidir: o programa
    # fica ligado por horas e a Shopee pode aparecer em qualquer varredura. Entao
    # o login e oferecido UMA vez, no arranque, e depois o loop nunca mais para.
    # A sessao dura ~1 dia; expirando, ofertas da Shopee caem em
    # 'bloqueado_ou_login' ate um novo login.
    if SEM_PERGUNTAS:
        print('[login] --sem-perguntas: Shopee segue com a sessao salva no perfil.')
        return
    print('\n' + '=' * 64)
    print('MODO MONITOR: o programa vai ficar ligado vigiando a fila.')
    print('A Shopee exige sessao logada e o login e MANUAL (captcha/OTP).')
    print('Se voce quer capturar ofertas da Shopee nesta sessao, faca o login')
    print('AGORA — depois o loop nao para mais para pedir.')
    print('=' * 64)
    while True:
        resp = input('Login na Shopee agora? [S = sim / N = seguir sem Shopee / Q = sair]: ').strip().lower()
        if resp == 'q':
            sys.exit(0)
        if resp == 's':
            _gate_login_manual(page)
            _assentar_pos_login(page)
            return
        if resp == 'n':
            print('Seguindo sem login: ofertas da Shopee podem cair em '
                  'bloqueado_ou_login.\n')
            return


# Pedacos de URL de tela de login: se a pagina do programa de afiliados caiu
# numa delas, a sessao nao esta ativa.
MARCAS_LOGIN = ('login', 'signin', 'sign-in', 'authenticate')


def _pode_perguntar():
    """Confirma os logins de afiliado pelo teclado? So com terminal e se o
    config.json nao desligar (afiliados.confirmar_no_arranque=false) nem houver
    --sem-perguntas."""
    return not SEM_PERGUNTAS and sys.stdin.isatty() and estado.ler_confirmar_no_arranque()


def _gate_login_afiliado(page, titulo, url, instrucao):
    """Gate generico de login num PROGRAMA DE AFILIADOS: abre a pagina da loja
    na janela da automacao e espera o usuario confirmar que esta logado.

    Diferente do login da Shopee (que a CAPTURA exige), estes sao necessarios
    so para o LINK DE AFILIADO: sem eles o widget nao aparece na pagina e
    DS_URL_AFILIADO fica NULL -- os dados do produto sao capturados do mesmo
    jeito. Por isso a resposta "N" segue em frente em vez de abortar.
    """
    try:
        page.goto(url, wait_until='domcontentloaded', timeout=60000)
    except Exception:  # noqa: BLE001
        pass
    if not _pode_perguntar():
        # Sem ninguem para responder (reboot/queda na VPS): segue e so avisa.
        atual = (page.url or '').lower()
        if any(m in atual for m in MARCAS_LOGIN):
            print(f'[login] AVISO: {titulo} sem login ativo ({page.url[:70]}); '
                  f'as ofertas desta loja ficarao sem DS_URL_AFILIADO.')
            return False
        print(f'[login] {titulo}: sem confirmacao interativa; seguindo.')
        return True
    print('\n' + '=' * 64)
    print(f'{titulo}')
    print(instrucao)
    print('=' * 64)
    while True:
        resp = input('Esta logado? [S = continuar / N = seguir sem este link / Q = sair]: ').strip().lower()
        if resp == 'q':
            sys.exit(0)
        if resp == 's':
            return True
        if resp == 'n':
            print('Seguindo: as ofertas desta loja ficarao sem DS_URL_AFILIADO.\n')
            return False


def _gates_login_afiliados(page):
    """Sequencia de login dos programas de afiliados, no arranque: painel da
    Shopee (o gerador de links mora fora da loja), Amazon e Mercado Livre.

    O login da LOJA Shopee (comprador), que a captura dos produtos exige, ja
    foi oferecido antes disto -- aqui e a conta de AFILIADO, que e outra
    sessao. Amazon e Mercado Livre nao pedem login p/ capturar produto: so o
    widget de afiliado (SiteStripe / barra "GANHOS x%") depende dele.
    """
    _gate_login_afiliado(
        page, 'SHOPEE AFILIADOS (gerador de links)',
        link_afiliado.SHP_URL,
        'Confirme que o formulario "Criar link personalizado" abriu logado.\n'
        'Se caiu na tela de login, faca o login nesta janela agora.')
    _gate_login_afiliado(
        page, 'AMAZON ASSOCIADOS (SiteStripe)',
        'https://www.amazon.com.br',
        'Confirme que a barra do SiteStripe ("Obter link") aparece no topo.\n'
        'Se nao aparecer, faca o login na sua conta de Associados nesta janela.')
    _gate_login_afiliado(
        page, 'MERCADO LIVRE AFILIADOS',
        'https://www.mercadolivre.com.br',
        'Confirme que a barra de afiliado ("GANHOS x%" / "Compartilhar")\n'
        'aparece no topo. Se nao aparecer, faca o login nesta janela.')
    _assentar_pos_login(page)


def _esperar(segundos):
    # Espera fatiada: mantem o Ctrl+C responsivo (um sleep unico e longo demora
    # a devolver o controle no Windows).
    fim = time.time() + segundos
    while True:
        restante = fim - time.time()
        if restante <= 0:
            return
        time.sleep(min(5.0, restante))


def _adaptar_linhas(linhas):
    """Adapta as linhas da fila ao formato do loop de captura.

    O loop espera as chaves 'url' e 'numero_da_captura' (herdadas do modo CSV);
    aqui elas viram apelidos de DS_URL_ORIGEM e ID_OFERTA. As colunas Oracle
    originais ficam na linha e vao inteiras para o CSV de seguranca.
    """
    for linha in linhas:
        bruta = linha.get('DS_URL_ORIGEM') or ''
        linha['url'] = limpar_url(bruta)
        # Caractere invisivel colado no link (U+2060 do WhatsApp Web, BSV-68): limpo aqui, logado.
        tirados = invisiveis(bruta)
        if tirados:
            codigos = ', '.join(f'U+{ord(c):04X}' for c in dict.fromkeys(tirados))
            print(f"[url] linha {linha.get('ID_OFERTA')}: removidos {len(tirados)} "
                  f"caractere(s) invisivel(is) ({codigos})")
        linha['numero_da_captura'] = str(linha.get('ID_OFERTA') or '')
    return linhas


def _ler_pendentes(db, ultimo_id, limite, adiados=None, manual_primeiro=False):
    """Le a fila pendente ja adaptada, tirando os IDs adiados nesta execucao."""
    linhas = _adaptar_linhas(db.ler_fila(ultimo_id=ultimo_id, limite=limite,
                                         manual_primeiro=manual_primeiro))
    if adiados:
        linhas = [l for l in linhas if l.get('ID_OFERTA') not in adiados]
    return linhas


def _ler_pendentes_resiliente(db, ultimo_id, limite, adiados, manual_primeiro=False):
    """Como _ler_pendentes, mas sobrevive a uma queda da conexao.

    Ligado por horas, a sessao Oracle pode morrer por ociosidade (ORA-03113 e
    parentes). Em erro de leitura, reconecta e tenta mais uma vez; se ainda
    assim falhar, devolve None para o monitor dormir e tentar na proxima
    varredura, em vez de derrubar o programa.
    """
    try:
        return _ler_pendentes(db, ultimo_id, limite, adiados, manual_primeiro)
    except Exception as e:  # noqa: BLE001
        print(f'[monitor] falha ao ler a fila: {e}')
    print('[monitor] reconectando ao Oracle...')
    db.desconectar()
    # conectar() marca habilitado=False quando falha; como a conexao ja existiu
    # (o arranque passou), religa a flag para poder tentar de novo.
    db.habilitado = True
    if not db.conectar():
        return None
    try:
        return _ler_pendentes(db, ultimo_id, limite, adiados, manual_primeiro)
    except Exception as e:  # noqa: BLE001
        print(f'[monitor] fila ainda inacessivel: {e}')
        return None


class _Cronometro:
    """Tempo de UMA oferta, fase a fase.

    Nasceu da pergunta "por que a Amazon demora mais de 1 min?" (11/09): sem o
    tempo POR FASE no log, qualquer resposta e chute -- a lentidao pode estar na
    navegacao, na varredura dos seletores, no download das imagens, no link de
    afiliado ou no banco, e cada uma dessas se resolve de um jeito diferente.
    """

    # Fases na ordem em que acontecem (so as > 0,05s entram no log).
    ORDEM = ('redir', 'ponte', 'nav', 'capt', 'img', 'afil', 'db')

    def __init__(self):
        self.inicio = datetime.now()
        self._perf_inicio = time.perf_counter()
        self._t0 = self._perf_inicio
        self._fim = self._perf_inicio
        self.fases = {}

    def marcar(self, fase):
        """Fecha a fase atual: soma o tempo desde a ultima marcacao."""
        agora = time.perf_counter()
        self.fases[fase] = self.fases.get(fase, 0.0) + (agora - self._t0)
        self._t0 = agora
        self._fim = agora

    @property
    def total(self):
        """Tempo ate a ULTIMA marcacao -- nao o relogio de agora. O resumo do
        lote le isto la no fim, e um total "ao vivo" faria a 1a oferta parecer
        ter durado a varredura inteira (visto no ensaio de 11/09: linhas de 14s
        virando media de 35s)."""
        return self._fim - self._perf_inicio

    def resumo(self):
        detalhe = ' | '.join(f'{f} {self.fases[f]:.1f}' for f in self.ORDEM
                             if self.fases.get(f, 0) >= 0.05)
        return f'{self.total:5.1f}s' + (f' ({detalhe})' if detalhe else '')


def _resumo_tempos(tempos):
    """Media por loja no fim do lote: e a leitura que mostra QUAL loja e qual
    fase puxam o tempo p/ cima (uma oferta sozinha nao diz nada)."""
    if not tempos:
        return
    print('\n[tempos] media por loja (segundos):')
    for loja in sorted(tempos):
        crons = tempos[loja]
        n = len(crons)
        total = sum(c.total for c in crons) / n
        partes = []
        for fase in _Cronometro.ORDEM:
            media = sum(c.fases.get(fase, 0.0) for c in crons) / n
            if media >= 0.05:
                partes.append(f'{fase} {media:.1f}')
        pior = max(c.total for c in crons)
        print(f'  {loja or "-":<13} n={n:<4} total {total:5.1f}  '
              f'(pior {pior:5.1f})  = ' + ' | '.join(partes))


def _ao_crash(*_):
    """Evento 'crash' da aba (BSV-65): marca a aba e loga o diagnostico. A linha decide no fim."""
    NAV.crash = True
    print(NAV.diagnostico(), flush=True)


def _nova_page(context):
    page = context.new_page()
    page.set_default_timeout(15000)
    page.on('crash', _ao_crash)
    return page


class _Sessao:
    """Playwright, contexto e aba atuais: a recuperacao do navegador troca os dois ultimos (BSV-65)."""

    def __init__(self, p, context, page, capturar_link=False):
        self.p = p
        self.context = context
        self.page = page
        self.capturar_link = capturar_link


def _primeira_linha(e):
    return (str(e).strip().splitlines() or [''])[0][:200]


def _sair_codigo_3(motivo):
    """Navegador nao reabriu: sai com codigo 3, sem gravar batimento; o vigia reinicia pelo prazo."""
    print(f'[navegador] {motivo}; saindo com codigo {navegador.CODIGO_SAIDA}.', flush=True)
    NAV.avisar(navegador.MSG_NAO_REABRIU)
    raise SystemExit(navegador.CODIGO_SAIDA)


def _relancar(sessao, preventivo=False):
    """Fecha o contexto e relanca o navegador com o mesmo perfil, como no arranque (Saida 3b)."""
    try:
        _fechar_contexto(sessao.context)
    except Exception as e:  # noqa: BLE001 - contexto de um navegador morto pode nao fechar limpo
        print(f'[navegador] fechar o contexto falhou ({type(e).__name__}); relancando assim mesmo.')
    try:
        context = launch_persistent(sessao.p, headless=False)
        if sessao.capturar_link:
            link_afiliado.preparar_contexto(context)
        page = _nova_page(context)
    except Exception as e:  # noqa: BLE001
        _sair_codigo_3(f'relancamento falhou ({type(e).__name__}: {_primeira_linha(e)})')
    sessao.context, sessao.page = context, page
    NAV.relancou(preventivo=preventivo)
    print(f'[navegador] navegador relancado (perfil {os.path.basename(PERFIL_DIR)}).', flush=True)


def _recuperar_navegador(sessao):
    """Depois de um lote parado por navegador quebrado ou timeouts seguidos (Saida 3).

    Aba nova no mesmo contexto; se a aba nova ja quebrou sem nenhuma linha ok no meio (inclusive na
    primeira navegacao), ou se abrir a aba falhar, relanca o navegador; o 3o relancamento por falha em
    60 min, ou um relancamento que falha, sai com codigo 3.
    """
    sinal_txt = NAV.pendente
    NAV.pendente = None
    print(NAV.diagnostico(), flush=True)
    acao = None
    if NAV.aba_nova or NAV.aberta:
        print('[navegador] quebrou de novo sem linha ok desde a ultima recuperacao; relancando o navegador.')
    else:
        try:
            try:
                sessao.page.close()
            except Exception:  # noqa: BLE001 - aba morta pode recusar o close
                pass
            sessao.page = _nova_page(sessao.context)
            NAV.aba_nova = True
            NAV.crash = False
            acao = navegador.ACAO_ABA
            print('[navegador] aba nova aberta no mesmo contexto.', flush=True)
        except Exception as e:  # noqa: BLE001
            print(f'[navegador] abrir aba nova falhou ({type(e).__name__}); relancando o navegador.')
    if acao is None:
        if not NAV.pode_relancar():
            _sair_codigo_3(f'{navegador.MAX_RELANCAMENTOS} relancamentos em 60 min')
        _relancar(sessao)
        acao = navegador.ACAO_RELANCADO
    NAV.aberta = True
    NAV.avisar(navegador.msg_quebrou(sinal_txt, acao, NAV.retidas))


def _relancar_preventivo(sessao):
    """Relancamento preventivo entre lotes (Saida 9): sem Telegram, fora da conta dos 3 em 60 min."""
    print(f'[navegador] relancamento preventivo (monitor.relancar_navegador_horas = '
          f'{NAV.relancar_horas:g} h).', flush=True)
    print(NAV.diagnostico(), flush=True)
    _relancar(sessao, preventivo=True)


def _pausa_padrao():
    return bloqueio.PausaLojas(estado._ler_config(), nome=registry.nome_loja)


def _sem_foto_padrao():
    return sem_foto_mod.SemFotoLojas(estado._ler_config())


def _redir_padrao():
    return redirecionamento.ler_config(estado._ler_config())


def _chave_pausa(url, redir):
    """Chave da PausaLojas para a URL (BSV-58): loja do registry, dominio de redirecionamento ou host."""
    loja = registry.resolver_loja(url)
    if loja:
        return loja
    return (redir.dominio(url) if redir else None) or redirecionamento.host_sem_www(url) or None


def _sondar_tunel(pausa, redir):
    """Pausa do redirect aberta: mede a porta do proxy; a virada fechada -> aberta encerra a pausa (BSV-75)."""
    chaves = pausa.chaves_redirecionamento()
    if not chaves:
        return
    porta = redirecionamento.sondar_porta(redir)
    if porta is None:
        return
    for chave in chaves:
        pausa.medir_tunel(chave, porta)


def _redirecionar(url, redir, pausa, row, rows_seguintes, captura):
    """Encurtador da lista de redirecionamento (BSV-58): resolve o redirect pelo proxy residencial.

    Devolve (url, status): url de destino (ou a original) e status final da linha, ou None para seguir.
    """
    chave = _chave_pausa(url, redir)
    if chave and pausa.em_pausa(chave):
        pausa.reter(chave, row.get('ID_OFERTA'))
        return url, 'loja_pausada'
    dominio = redir.dominio(url) if redir else None
    if not dominio:
        return url, None
    destino, motivo = redirecionamento.resolver(url, redir)
    if destino:
        pausa.registrar_sucesso(dominio)
        print(f'[captura {captura}] redirect (proxy) -> {registry.resolver_loja(destino) or "?"}: '
              f'{destino[:70]}')
        return destino, None
    if motivo == redirecionamento.SEM_REDIRECT:
        print(f'[captura {captura}] redirect (proxy) {dominio}: sem redirect; segue o navegador.')
        return url, None
    print(f'[captura {captura}] redirect (proxy) {dominio}: {motivo}; linha retida.')
    restantes = [r.get('ID_OFERTA') for r in rows_seguintes
                 if _chave_pausa((r.get('url') or '').strip(), redir) == dominio]
    pausa.registrar_bloqueio(dominio, bloqueio.REDIRECIONAMENTO, row.get('ID_OFERTA'), restantes)
    return url, 'redirecionamento_indisponivel'


def _capturar_shopee_api(config, url, captura, img_root):
    """Shopee pela API de afiliados, sem navegador (BSV-59).

    Devolve (campos, status, detalhe): status 'ok', SHOPEE_API_INDISPONIVEL (passageiro, linha
    retida) ou o motivo que vai para DS_CAPTURA ('9'). `detalhe` vai para o aviso; nunca credencial.
    """
    ids, motivo = shopee_api.resolver(url, timeout=config.timeout)
    cliente = shopee_api.Cliente.de_config(config)
    dados = curto = None
    if ids:
        dados, motivo = cliente.produto(*ids)
    if dados:
        curto, motivo = cliente.link_afiliado(*ids)
    if motivo:
        detalhe = f'{motivo}: {cliente.detalhe}' if cliente.detalhe else motivo
        print(f'[captura {captura}] shopee api: {detalhe}')
        status = SHOPEE_API_INDISPONIVEL if motivo in shopee_api.PASSAGEIROS else motivo
        return {}, status, detalhe
    shop_id, item_id = ids
    campos = {k: v for k, v in dados.items() if k != 'imagem_url'}
    campos['url_afiliado'] = curto
    # URL limpa do item: nada da URL do grupo (utm/afiliado de terceiro).
    campos['url_final'] = f'https://shopee.com.br/product/{shop_id}/{item_id}'
    campos['url_besave'] = afiliados.gerar_url('shopee', campos['url_final']) or ''
    folder = os.path.join(img_root, captura or 'sem_numero')
    campos['pasta_imagens'] = folder
    if dados.get('imagem_url'):
        try:
            os.makedirs(folder, exist_ok=True)
            images.download_image(dados['imagem_url'], os.path.join(folder, 'img_1.jpg'))
        except Exception as e:  # noqa: BLE001 - imagem e best-effort, como no navegador
            print(f'[captura {captura}] shopee api: imagem: {type(e).__name__}')
    return campos, 'ok', ''


def _marcar_processada(ritmo):
    """Instante da linha processada (ok/erro/duplicada) para o ritmo dos ultimos 60 min (BSV-74)."""
    marcas = ritmo.setdefault('marcas', [])
    agora = datetime.now()
    marcas[:] = [m for m in marcas if m >= agora - timedelta(minutes=60)]
    marcas.append(agora)


def _processadas_60min(marcas, agora):
    """Processadas nos 60 minutos corridos ate `agora` (inclusive); descarta as mais velhas (BSV-74)."""
    corte = agora - timedelta(minutes=60)
    marcas[:] = [m for m in marcas if m >= corte]
    return sum(1 for m in marcas if m <= agora)


def _processar_lote(page, rows, db, atualiza_banco, img_root, adiados=None, pausa=None, redir=None,
                    cache_lojas=None, _ritmo=None, nao_impl=None, sem_foto=None):
    """Captura cada linha do lote e devolve (out_rows, gravadas, com_erro).

    `adiados` (set, usado pelo monitor): recebe os IDs que continuam pendentes
    de proposito — sem isso o monitor releria a mesma linha a cada varredura.
    `pausa` (core/bloqueio.PausaLojas): lojas em pausa por bloqueios seguidos;
    o monitor passa a mesma entre os lotes.
    `redir` (core/redirecionamento.Config): encurtadores resolvidos pelo proxy; None = le do config.json.
    `cache_lojas` (dict): id_oferta -> loja resolvida; prevenido redirect duplicado (BSV-73).
    `_ritmo` (dict): acumulador de metricas por hora; atualizado in-place (BSV-73).
    `nao_impl` (set, usado pelo monitor): IDs que terminam em loja_nao_implementada; entram e saem
    aqui conforme o resultado da tentativa (BSV-74). O monitor persiste.
    `sem_foto` (core/sem_foto.SemFotoLojas): capturas ok sem foto seguidas por loja (BSV-78); o monitor
    passa a mesma entre os lotes.
    """
    if pausa is None:
        pausa = _pausa_padrao()
    if redir is None:
        redir = _redir_padrao()
    if sem_foto is None:
        sem_foto = _sem_foto_padrao()
    # Lido a cada lote: desligar (habilitado: false) volta ao navegador sem reiniciar (BSV-59).
    shopee_cfg = shopee_api.ler_config(estado._ler_config())
    out_rows = []
    gravadas = 0
    com_erro = 0
    tempos = {}  # loja -> [_Cronometro] (media do lote no fim, _resumo_tempos)
    # Menor ID cuja GRAVACAO falhou por erro de conexao: o ponteiro de retomada
    # nunca passa dele, senao a linha so seria relida com --desde. Linha deixada
    # em '0' de proposito (loja nao implementada) NAO segura o ponteiro.
    # Guardada no db para valer tambem nos lotes seguintes do monitor.
    trava = getattr(db, 'trava_ponteiro', None)

    def _travar(id_oferta):
        nonlocal trava
        trava = id_oferta if trava is None else min(trava, id_oferta)
        db.trava_ponteiro = trava

    def _adiar(id_oferta, perdida_por_conexao=False):
        if perdida_por_conexao:
            _travar(id_oferta)
        if adiados is not None:
            adiados.add(id_oferta)

    # Capturadas ('1') mas ainda sem publicar por falta de conexao/afiliados: o
    # ponteiro nao passa do menor delas; _recuperar_publicacoes as devolve a '0'.
    pendentes = set(estado.ler_publicacao_pendente())

    def _pendente(id_oferta):
        pendentes.add(id_oferta)
        estado.adicionar_publicacao_pendente(id_oferta)
        if adiados is not None:
            adiados.add(id_oferta)

    for pos, row in enumerate(rows):
        cron = _Cronometro()
        detalhe_api = ''
        out = dict(row)
        url = (row.get('url') or '').strip()
        captura = (row.get('numero_da_captura') or '').strip()
        loja = registry.resolver_loja(url)
        out['loja'] = loja or ''
        out['url_final'] = ''  # preenchido com a URL real apos navegar
        out['url_besave'] = ''  # idem, com o NOSSO codigo de afiliado

        expirada = False
        status_pre = None
        quebrado = None          # sinal de navegador quebrado nesta linha (BSV-65)
        timeout_retida = False   # timeout de navegacao: linha retida, conta na sequencia
        por_navegador = False    # linha de loja capturada pelo navegador (batimento e "voltou")
        conferir_fotos = False   # loja que baixa fotos: captura ok sem foto conta (BSV-78)
        if url and loja is None:
            url, status_pre = _redirecionar(url, redir, pausa, row, rows[pos + 1:], captura)
            cron.marcar('redir')
            loja = registry.resolver_loja(url)
            out['loja'] = loja or ''
            if cache_lojas is not None and loja:
                _id_cache = row.get('ID_OFERTA')
                if _id_cache is not None:
                    cache_lojas[_id_cache] = loja
        if url and loja is None and status_pre is None:
            # Pode ser uma pagina-ponte de divulgador: a oferta esta la, mas
            # quem vende e outra loja. A URL de origem continua em out['url'].
            try:
                NAV.navegou()
                destino, loja, marca = _resolver_ponte(page, url, captura)
            except Exception as e:  # noqa: BLE001 - so navegador quebrado sobe da ponte
                destino, loja, marca = None, None, None
                quebrado = navegador.sinal(e)
                status_pre = _status_erro(e)
                print(f'[captura {captura}] ponte: navegador quebrado: {e}')
            cron.marcar('ponte')
            expirada = marca == PONTE_EXPIRADA
            chave = _chave_pausa(url, redir)
            if quebrado:
                pass
            elif marca != PONTE_CLOUDFLARE:
                pausa.registrar_sucesso(chave)      # dominio que bloqueava voltou a responder
            else:
                # Encurtador novo bloqueando o IP da inst1: retida, nunca '9' (BSV-58).
                bloqueado = redirecionamento.host_sem_www(page.url or url) or chave
                na_lista = bool(redir and redir.dominio(url))
                if na_lista:
                    # Ja esta na lista: o proxy respondeu sem redirect e o navegador foi barrado.
                    print(f'[captura {captura}] {bloqueado} bloqueado pelo Cloudflare '
                          '(ja em redirecionamento.dominios; o proxy nao redirecionou).')
                else:
                    print(f'[captura {captura}] {bloqueado} '
                          'bloqueado pelo Cloudflare; incluir em redirecionamento.dominios?')
                restantes = [r.get('ID_OFERTA') for r in rows[pos + 1:]
                             if _chave_pausa((r.get('url') or '').strip(), redir) == chave]
                motivo = bloqueio.REDIRECIONAMENTO if na_lista else bloqueio.CLOUDFLARE
                pausa.registrar_bloqueio(chave, motivo, row.get('ID_OFERTA'), restantes)
                status_pre = 'redirecionamento_indisponivel'
            if loja:
                url = destino
            else:
                # Guarda onde a ponte parou (DS_URL_FINAL), p/ diagnostico.
                try:
                    out['url_final'] = page.url
                except Exception:
                    pass
            out['loja'] = loja or ''

        if status_pre:
            out['status_captura'] = status_pre
        elif not url:
            out['status_captura'] = 'url_vazia'
        elif loja is None:
            # 'oferta_expirada' e definitivo como o 'loja_desconhecida' (ambos
            # viram '9'), mas diz a verdade: o dominio ate seria resolvivel, a
            # oferta e que saiu do ar antes de a fila chegar nela.
            out['status_captura'] = 'oferta_expirada' if expirada else 'loja_desconhecida'
        else:
            store = registry.get_store(loja)
            if store is None:
                out['status_captura'] = 'loja_nao_implementada'
            elif pausa.em_pausa(loja):
                # Fica '0' sem navegar; as outras lojas seguem (BSV-55).
                out['status_captura'] = 'loja_pausada'
                pausa.reter(loja, row.get('ID_OFERTA'))
            elif loja == 'shopee' and shopee_cfg is not None:
                try:
                    campos, out['status_captura'], detalhe_api = _capturar_shopee_api(
                        shopee_cfg, url, captura, img_root)
                except Exception as e:  # noqa: BLE001
                    # Inesperado nao queima a linha em '9': passageiro como api_indisponivel
                    # (retida, conta para a pausa). Log so com tipo + mensagem redigidos.
                    campos, out['status_captura'] = {}, SHOPEE_API_INDISPONIVEL
                    detalhe_api = shopee_api.redigir(f'{type(e).__name__}: {e}', shopee_cfg)[:200]
                    print(f'[captura {captura}] shopee api: excecao inesperada ({detalhe_api})')
                out.update(campos)
                conferir_fotos = bool(getattr(store, 'avisar_sem_foto', False))
                cron.marcar('capt')
            else:
                por_navegador = True
                fase = 'goto'
                try:
                    # goto segue os redirects dos encurtadores (amzn.divulguei.app etc.)
                    NAV.navegou()
                    _goto_robusto(page, url, timeout=60000)
                    fase = 'pagina'
                    NAV.aba_nova = False   # a primeira navegacao da aba nova passou
                    # Hook por loja: fecha popup / clica "Ir para produto" (ML) etc.
                    try:
                        store.prepare(page)
                    except Exception as e:
                        if navegador.sinal(e):
                            raise
                        print(f'[captura {captura}] prepare: {e}')
                    # SPA: espera o container do produto (Shopee). Amazon nao define.
                    if store.ready_selector:
                        try:
                            page.wait_for_selector(store.ready_selector, timeout=25000)
                        except Exception:
                            pass
                    page.wait_for_timeout(store.post_load_wait)
                    # URL real do produto (apos redirects do link curto / previa)
                    out['url_final'] = page.url
                    cron.marcar('nav')

                    # Distingue: (1) bloqueio/login/captcha; (2) anuncio que
                    # saiu do ar (a pagina E de produto, mas nao vende mais);
                    # (3) pagina que nao e de produto (cupom/campanha); (4) ok.
                    sem_produto = (
                        (store.ready_selector and page.locator(store.ready_selector).count() == 0)
                        or store.pagina_sem_produto(page)
                    )
                    try:
                        descarte = store.status_descarte(page)
                    except Exception:  # noqa: BLE001
                        descarte = None
                    if _url_bloqueada(page.url):
                        out['status_captura'] = 'bloqueado_ou_login'
                        print(f'[captura {captura}] bloqueio/login/captcha: {page.url[:70]}')
                    elif descarte:
                        # Motivo fica em DS_CAPTURA (ST_CAPTURA='9'): a oferta
                        # sai da fila com a razao registrada, sem virar linha
                        # boa no feed. Ex.: 'anuncio_pausado' (Mercado Livre).
                        out['status_captura'] = descarte
                        print(f'[captura {captura}] {descarte}: {page.url[:70]}')
                    elif sem_produto:
                        out['status_captura'] = 'pagina_sem_produto'
                        print(f'[captura {captura}] nao e pagina de produto (cupom/campanha/link?): {page.url[:70]}')
                    else:
                        out.update(store.capture(page))
                        cron.marcar('capt')
                        if store.baixar_imagens:
                            folder = os.path.join(img_root, captura or 'sem_numero')
                            store.get_images(page, folder)
                            out['pasta_imagens'] = folder
                            conferir_fotos = bool(getattr(store, 'avisar_sem_foto', False))
                            cron.marcar('img')
                        # URL com o NOSSO codigo de afiliado (LOJA_AFILIADA),
                        # a partir da url_final real do produto. None (loja
                        # sem afiliado ativo/regra) -> fica '' -> NULL no banco.
                        # So REFERENCIA: calculada por regex, nao alimenta o
                        # link de afiliado nem o PRODUTO (esses usam a
                        # DS_URL_AFILIADO, clicada logo abaixo).
                        out['url_besave'] = afiliados.gerar_url(loja, out['url_final']) or ''
                        # Link OFICIAL do programa de afiliados da loja, clicado
                        # no widget da pagina (Amazon/ML) ou gerado no painel
                        # (Shopee). Por ultimo de proposito: o fluxo clica em
                        # botoes e abre outra aba, entao so roda com a captura e
                        # as imagens ja no bolso. Best-effort: devolve campos
                        # vazios se a sessao de afiliado nao estiver logada, sem
                        # derrubar a captura (ver core/link_afiliado.py).
                        out.update(link_afiliado.capturar(
                            page, loja, out['url_final']))
                        cron.marcar('afil')
                        # Sessao de afiliado caida: sem DS_URL_AFILIADO a oferta
                        # nao vai ao site; a linha espera o novo login (BSV-55).
                        if out.get(link_afiliado.MOTIVO) == link_afiliado.SESSAO:
                            out['status_captura'] = 'sessao_afiliado_ausente'
                        else:
                            out['status_captura'] = 'ok'
                except Exception as e:
                    out['status_captura'] = _status_erro(e)
                    print(f'[captura {captura}] erro: {e}')
                    quebrado = navegador.sinal(e)
                    if not quebrado and fase == 'goto' and navegador.e_timeout(e):
                        # 3 timeouts da MESMA linha: link morto, vai para '9' com o motivo de hoje.
                        timeout_retida = not NAV.timeout(row.get('ID_OFERTA'))
                if not quebrado and NAV.crash:
                    # Evento 'crash' da aba numa fase que engole excecao (imagens, descarte...).
                    quebrado = 'Page crashed'
                    out['status_captura'] = 'erro: navegador: Page crashed'

        if quebrado:
            NAV.quebrou(quebrado)
            print(f'[navegador] quebrado ({quebrado}) na linha {captura}: retida; lote interrompido.')
        retida_navegador = bool(quebrado) or timeout_retida
        if por_navegador:
            batimento.registrar_navegador(out['status_captura'] == 'ok')
            if out['status_captura'] == 'ok':
                NAV.ok()

        # Contagem de bloqueios seguidos por loja (pagina ou sessao de afiliado).
        if retida_navegador:
            pass                        # navegador nao e bloqueio da loja: nao conta para a pausa
        elif loja and out['status_captura'] in STATUS_RETER:
            restantes = [r.get('ID_OFERTA') for r in rows[pos + 1:]
                         if registry.resolver_loja((r.get('url') or '').strip()) == loja]
            motivo = (bloqueio.AFILIADO if out['status_captura'] == 'sessao_afiliado_ausente'
                      else bloqueio.SHOPEE_API if out['status_captura'] == SHOPEE_API_INDISPONIVEL
                      else bloqueio.PAGINA)
            pausa.registrar_bloqueio(loja, motivo, row.get('ID_OFERTA'), restantes, detalhe=detalhe_api)
        elif loja and out['status_captura'] == 'ok':
            pausa.registrar_sucesso(loja)

        # Captura ok sem nenhuma foto: galeria trocada? (BSV-78). Erro e retida nem contam nem zeram.
        fotos = None
        if conferir_fotos and not retida_navegador and out['status_captura'] == 'ok':
            fotos = sem_foto_mod.contar_fotos(out.get('pasta_imagens'))
            sem_foto.registrar(loja, row.get('ID_OFERTA') or captura, fotos)
        marca_fotos = ' | fotos=0' if fotos == 0 else ''

        # Loja "ativa" = entra em producao agora (conf/config.json ->
        # "lojas_ativas"). As demais sao capturadas e mapeadas do mesmo jeito,
        # so nascem com ST_ATIVO='0' para nao serem publicadas ainda.
        ativo = registry.loja_ativa(loja, url) if loja else False
        out['st_ativo'] = '1' if ativo else '0'

        # Devolve o resultado ao Oracle. Sucesso -> complementos +
        # ST_CAPTURA='1'; falha -> ST_CAPTURA='9' com o motivo em DS_CAPTURA. Em
        # ambos os casos a linha sai da fila; para reprocessar erros, devolva
        # ST_CAPTURA para '0' (ver o cabecalho de
        # sql/STP_OFERTA_FILA_CAPTURA_ERRO.STP).
        # Fecha o que ficou aberto antes do banco (pagina que nem chegou a
        # capturar, erro no meio do caminho) como tempo de pagina -- senao ele
        # seria cobrado do 'db', que e a fase seguinte.
        cron.marcar('nav')

        status_db = ''
        if atualiza_banco:
            id_oferta = row['ID_OFERTA']
            if out['status_captura'] == 'ok':
                ok, erro = db.atualizar_captura(id_oferta, out, ativo=ativo)
                if ok:
                    gravadas += 1
                    if _ritmo is not None:
                        _ritmo['gravadas'] = _ritmo.get('gravadas', 0) + 1
                        _marcar_processada(_ritmo)
                    status_db = ' | oracle=ok'
                    # (O ponteiro avanca no fim deste bloco, depois da publicacao:
                    # linha nao publicada por falta de conexao o trava, BSV-52.)
                    # Cadastro consolidado de produtos (BESAVE.PRODUTO): le de
                    # volta a linha JA GRAVADA (numeros/LS_* ja convertidos,
                    # ver core/oracle_db.buscar_para_produto) e acha-ou-cria o
                    # produto (core/produtos.py -> STP_PRODUTO_UPSERT), que
                    # tambem grava ID_PRODUTO nesta linha. Best-effort: falha
                    # aqui NUNCA derruba a captura, que ja foi bem-sucedida.
                    try:
                        linha_gravada = db.buscar_para_produto(id_oferta)
                        id_produto, classificacao, erro_produto = (
                            produtos.cadastrar_produto(db, id_oferta, linha_gravada)
                            if linha_gravada else (None, None, 'linha nao encontrada apos gravar')
                        )
                    except Exception as e:  # noqa: BLE001
                        id_produto, classificacao, erro_produto = None, None, str(e)
                    if id_produto is not None:
                        status_db += f' | produto={id_produto}'
                    else:
                        status_db += ' | produto=FALHOU'
                        print(f'[captura {captura}] produto: {erro_produto}')
                    # Publica as fotos desta oferta na pasta do PRODUTO no S3,
                    # convertidas para .webp (mesma resolucao, sem redimensionar).
                    # Sobrepoe o que houver la (a captura mais recente vence).
                    # Best-effort, mesmo padrao do cadastro de produto acima; o
                    # original em destino/img/<ID_OFERTA> nunca e alterado.
                    if id_produto is not None:
                        try:
                            n_imgs = imagens_produto.publicar_imagens_produto(
                                id_produto, out.get('pasta_imagens'))
                            if n_imgs:
                                status_db += f' | imgs_produto={n_imgs}'
                        except Exception as e:  # noqa: BLE001
                            print(f'[captura {captura}] imagens_produto: {e}')
                    # Substitui a imagem original (enviada no grupo do
                    # WhatsApp) pela foto capturada na pagina do produto, no
                    # bucket do site (s3/ofertas/img) -- so para os grupos de
                    # origem marcados em conf/config.json -> "grupos"
                    # (core/estado.usa_imagem_loja). Independe do cadastro de
                    # produto (id_produto) -- e por ID_OFERTA. Best-effort,
                    # mesmo padrao das demais gravacoes de imagem.
                    # Demais grupos (2026-10-08): so quando o site ainda NAO
                    # tem imagem dela -- mensagem do WhatsApp sem foto deixava
                    # a oferta no placeholder (~500 casos); a foto do WhatsApp,
                    # quando existe, nunca e sobrescrita.
                    if (estado.usa_imagem_loja(row.get('DS_ORIGEM'))
                            or not imagens_oferta.tem_imagem_publicada(id_oferta)):
                        try:
                            origem_img = imagens_oferta.primeira_imagem(out.get('pasta_imagens'))
                            if origem_img and imagens_oferta.publicar_imagem_oferta(id_oferta, origem_img):
                                status_db += ' | img_oferta=ok'
                        except Exception as e:  # noqa: BLE001
                            print(f'[captura {captura}] imagens_oferta: {e}')
                    # Cadastro/atualizacao de cupons (BESAVE.CUPOM): roda para
                    # QUALQUER loja com captura ok (nao depende de afiliado
                    # ativo, diferente da publicacao em OFERTA abaixo) e so
                    # grava quando a linha tem DS_CUPOM preenchido -- ver
                    # core/cupons.py. Best-effort, mesmo padrao do cadastro de
                    # produto acima.
                    try:
                        linha_cupom = db.buscar_para_cupom(id_oferta)
                        ids_cupom, erro_cupom = (
                            cupons.publicar_cupom(db, linha_cupom, registry.nome_loja(loja, url))
                            if linha_cupom else (None, 'linha nao encontrada apos gravar')
                        )
                    except Exception as e:  # noqa: BLE001
                        ids_cupom, erro_cupom = None, str(e)
                    if ids_cupom:
                        status_db += f" | cupom={','.join(str(i) for i in ids_cupom)}"
                    elif erro_cupom:
                        status_db += ' | cupom=FALHOU'
                        print(f'[captura {captura}] cupom: {erro_cupom}')
                    # Publica em BESAVE.OFERTA (feed de ofertas aprovadas):
                    # so quando o produto foi cadastrado E a loja tem
                    # afiliado ATIVO em LOJA_AFILIADA -- conceito DIFERENTE
                    # do "ativo" de ST_ATIVO (esse vem de conf/config.json).
                    # Best-effort, mesmo padrao do cadastro de produto acima.
                    # Cache de afiliados fora do ar (LOJA_AFILIADA nao lida): a
                    # linha nao e publicada e trava o ponteiro (BSV-52).
                    cache_afiliados = id_produto is None or afiliados.garantir_carregado(db)
                    if not cache_afiliados:
                        status_db += ' | oferta=FALHOU'
                        print(f'[captura {captura}] oferta: afiliados nao carregado')
                        _pendente(id_oferta)
                    elif id_produto is not None and afiliados.loja_ativa(loja):
                        try:
                            linha_oferta = db.buscar_para_oferta(id_oferta)
                            ok_oferta, erro_oferta = (
                                ofertas.publicar_oferta(
                                    db, id_oferta, id_produto,
                                    registry.nome_loja(loja, url), linha_oferta, classificacao)
                                if linha_oferta else (False, 'linha nao encontrada apos gravar')
                            )
                        except Exception as e:  # noqa: BLE001
                            ok_oferta, erro_oferta = False, str(e)
                        if ok_oferta:
                            status_db += ' | oferta=publicada'
                        elif (erro_oferta or '').startswith(duplicidade.PREFIXO):
                            # Repostagem nas ultimas 24 h (core/duplicidade.py).
                            status_db += f' | oferta={erro_oferta}'
                            if _ritmo is not None:
                                _ritmo['duplicadas'] = _ritmo.get('duplicadas', 0) + 1
                        elif erro_oferta == validade.MOTIVO:
                            # DT_OFERTA alem da validade (core/validade.py).
                            status_db += f' | oferta={erro_oferta}'
                        else:
                            status_db += ' | oferta=FALHOU'
                            print(f'[captura {captura}] oferta: {erro_oferta}')
                            if erro_oferta == ofertas.SEM_CONEXAO:
                                _pendente(id_oferta)
                    # Ponteiro so avanca no sucesso e nunca alem de uma linha nao
                    # gravada nem publicada: se o processo cair, a proxima execucao
                    # recomeca da primeira linha nao gravada.
                    if ((trava is None or id_oferta < trava)
                            and (not pendentes or id_oferta < min(pendentes))):
                        estado.gravar_ultimo_id(id_oferta)
                else:
                    status_db = ' | oracle=FALHOU'
                    print(f'[captura {captura}] oracle: {erro}')
                    # A linha continua '0'; nao insistir nela a cada varredura.
                    _adiar(id_oferta, db.sem_conexao)
            elif retida_navegador:
                # Navegador quebrado ou timeout (BSV-65): nunca '9', nada gravado; o ponteiro para
                # antes dela, como STATUS_RETER.
                status_db = ' | oracle=retida(0)'
                _travar(id_oferta)
            elif out['status_captura'] in STATUS_RETER:
                # Transitorio (sessao/captcha): relida na proxima varredura,
                # sem entrar em `adiados`; o ponteiro para antes dela.
                status_db = ' | oracle=retida(0)'
                _travar(id_oferta)
            elif out['status_captura'] == 'loja_pausada':
                # De proposito, como STATUS_MANTER_PENDENTE, mas sem `adiados`:
                # volta a ser lida quando a pausa vencer.
                status_db = ' | oracle=pausada(0)'
            elif out['status_captura'] in STATUS_MANTER_PENDENTE:
                # A falha e NOSSA (loja ainda sem implementacao), nao da
                # oferta: mantem ST_CAPTURA='0' para reprocessar sozinha
                # quando a loja passar a ser suportada.
                status_db = ' | oracle=pendente(0)'
                _adiar(id_oferta)
                if nao_impl is not None:
                    nao_impl.add(id_oferta)
            else:
                ok, erro = db.marcar_erro(
                    id_oferta, out['status_captura'], out['url_final'], ativo=ativo)
                if ok:
                    com_erro += 1
                    if _ritmo is not None:
                        _ritmo['erro'] = _ritmo.get('erro', 0) + 1
                        _marcar_processada(_ritmo)
                    status_db = ' | oracle=erro(9)'
                else:
                    status_db = ' | oracle=FALHOU'
                    print(f'[captura {captura}] oracle: {erro}')
                    _adiar(id_oferta, db.sem_conexao)

        # Marca so quando a loja TEM fluxo de link de afiliado: '-' ali quer
        # dizer "tentou e nao veio" (sessao deslogada / layout mudou), nao
        # "loja sem programa" -- a diferenca importa p/ diagnosticar rapido.
        marca_afiliado = ''
        if out.get('url_afiliado'):
            marca_afiliado = ' | afiliado=ok'
        elif (out['status_captura'] == 'ok' and link_afiliado.habilitado()
              and loja in link_afiliado.LOJAS):
            marca_afiliado = ' | afiliado=-'

        cron.marcar('db')
        tempos.setdefault(out['loja'], []).append(cron)
        nao_impl_agora = out['status_captura'] in STATUS_MANTER_PENDENTE
        if nao_impl is not None and not nao_impl_agora:
            nao_impl.discard(row.get('ID_OFERTA'))  # qualquer outro resultado tira da lista (BSV-74)
        # loja_nao_implementada e so o redirect, nao uma captura: fora da media do [ritmo] (BSV-74).
        if _ritmo is not None and out.get('loja') and not nao_impl_agora:
            _ritmo.setdefault('tempos', {}).setdefault(out['loja'], []).append(cron)

        out_rows.append(out)
        batimento.bater_linha(out['status_captura'])  # BSV-57: linha concluida = progresso
        print(f'[{cron.inicio:%d/%m %H:%M:%S}] linha {captura:>4} | '
              f'loja={out["loja"] or "-":<13} | '
              f'status={out["status_captura"]}{status_db}{marca_afiliado}{marca_fotos}'
              f' | {cron.resumo()}')
        if NAV.pendente:
            # Navegador quebrado ou timeouts seguidos: as linhas seguintes nao sao tentadas nesta aba.
            break

    _resumo_tempos(tempos)
    return out_rows, gravadas, com_erro


def _gravar_csv(out_rows, header, base):
    out_csv = em_log(f'captura_{base}.csv')
    csv_io.write_destino(out_csv, header, out_rows)
    print(f'\nGravado: {out_csv} ({len(out_rows)} linhas)')
    return out_csv


def _resumo_oracle(total, gravadas, com_erro):
    pendentes = total - gravadas - com_erro
    print(f'Oracle: {gravadas} com sucesso (ST_CAPTURA=1), '
          f'{com_erro} com erro (ST_CAPTURA=9), '
          f'{pendentes} mantida(s) pendente(s) (ST_CAPTURA=0), '
          f'de {total} linha(s). '
          f'Ultimo ID processado: {estado.ler_ultimo_id()}.')
    if com_erro:
        print('Para reprocessar os erros depois de corrigir a causa:')
        print("  UPDATE OFERTA_FILA_CAPTURA SET ST_CAPTURA='0' "
              "WHERE ST_CAPTURA='9' AND DS_CAPTURA='<motivo>';")


def _devolver_a_fila(cur, id_oferta):
    cur.execute("UPDATE OFERTA_FILA_CAPTURA SET ST_CAPTURA = '0' "
                "WHERE ID_OFERTA = :id AND ST_CAPTURA = '1'", id=int(id_oferta))
    return cur.rowcount


def _recuperar_publicacoes(db, adiados):
    """Devolve a '0' as linhas capturadas cuja publicacao ficou pendente (queda
    de conexao na duplicidade, cache de afiliados fora): sao relidas e seguem o
    caminho normal. Persistente; se a causa continua, o id fica para a proxima
    volta (cache: no maximo 1x/min, via afiliados.garantir_carregado)."""
    pendentes = estado.ler_publicacao_pendente()
    if not pendentes or not db:
        return
    if not afiliados.garantir_carregado(db):
        print(f'[pendentes] {len(pendentes)} publicacao(oes) aguardando o cache de afiliados.')
        return
    restantes = list(pendentes)
    for id_oferta in pendentes:
        try:
            db.transacao(lambda cur, i=id_oferta: _devolver_a_fila(cur, i))
        except Exception as e:  # noqa: BLE001
            print(f'[pendentes] {id_oferta} segue pendente: {e}')
            break                       # banco fora: sem laco apertado, tenta na proxima volta
        restantes.remove(id_oferta)
        adiados.discard(id_oferta)
        print(f'[pendentes] {id_oferta} devolvida para a fila (ST_CAPTURA=0).')
    if restantes != pendentes:
        estado.gravar_publicacao_pendente(restantes)


# Varredura de validade no --monitorar: no maximo 1 por hora (UPDATE barato,
# mas nao precisa rodar a cada 3 min).
VALIDADE_A_CADA_S = 3600


def _varrer_validade(db):
    """Desativa as ofertas vencidas (core/validade.py). Best-effort."""
    if not db:
        return
    try:
        n = validade.desativar_vencidas(db)
        if n:
            print(f'[validade] {n} oferta(s) com mais de '
                  f'{estado.ler_validade_ofertas()} dias desativada(s).')
    except Exception as e:  # noqa: BLE001
        print(f'[validade] falhou: {e}')


def _idade_mais_antiga(rows, agora=None):
    """Minutos de atraso da pendente mais antiga em `rows` (DT_CAPTACAO, BSV-73)."""
    if not rows:
        return 0.0
    agora = agora or datetime.now()
    return max(
        ((agora - r['DT_CAPTACAO']).total_seconds() / 60
         for r in rows if r.get('DT_CAPTACAO') is not None),
        default=0.0)


def _imprimir_ritmo(ritmo):
    """Linha [ritmo] HH:00-HH:59 ao virar a hora (BSV-73)."""
    hora = ritmo.get('hora', 0)
    grav = ritmo.get('gravadas', 0)
    dup = ritmo.get('duplicadas', 0)
    err = ritmo.get('erro', 0)
    P = grav + err
    A = grav - dup
    tempos = ritmo.get('tempos', {})
    partes = []
    for loja in sorted(tempos):
        crons = tempos[loja]
        if crons:
            media_s = round(sum(c.total for c in crons) / len(crons))
            partes.append(f'{loja} {media_s}s')
    media = (', media por loja: ' + ', '.join(partes)) if partes else ''
    print(f'[ritmo] {hora:02d}:00-{hora:02d}:59: '
          f'processadas {P} (ok {A}, erro {err}, duplicadas {dup}), '
          f'retidas {ritmo.get("retidas", 0)}, '
          f'pendentes {ritmo.get("pendentes_snapshot", 0)}, '
          f'mais antiga {int(ritmo.get("mais_antiga_min_snapshot", 0))} min'
          f'{media}.')


def _loja_da_linha(r, redir=None, cache_lojas=None):
    """Loja da linha para a pausa: a resolvida (cache, BSV-73) ou a chave da URL original."""
    id_oferta = r.get('ID_OFERTA')
    loja = (cache_lojas.get(id_oferta)
            if cache_lojas is not None and id_oferta is not None else None)
    return loja or _chave_pausa((r.get('url') or '').strip(), redir)


def _sem_ocorrencia_de_pausa(rows, pausa, redir=None, cache_lojas=None):
    """Tira da medida do atraso as linhas de loja com ocorrencia de pausa aberta, em pausa ou com a
    pausa vencida e sem sucesso que a feche (BSV-74). Devolve (linhas_que_contam, {loja: count})."""
    contam = []
    abertas = {}
    for r in rows:
        loja = _loja_da_linha(r, redir, cache_lojas)
        if loja and pausa.ocorrencia_aberta(loja):
            abertas[loja] = abertas.get(loja, 0) + 1
        else:
            contam.append(r)
    return contam, abertas


def _sem_lojas_em_pausa(rows, pausa, redir=None, cache_lojas=None):
    """Tira do lote as linhas de loja em pausa, usando loja resolvida do cache (BSV-73).
    Devolve (linhas_que_ficam, {loja: count})."""
    ficam = []
    retidas = {}
    for r in rows:
        id_oferta = r.get('ID_OFERTA')
        loja = _loja_da_linha(r, redir, cache_lojas)
        if loja and pausa.em_pausa(loja):
            pausa.reter(loja, id_oferta)
            retidas[loja] = retidas.get(loja, 0) + 1
        else:
            ficam.append(r)
    return ficam, retidas


def _descartar_retidas(rows, db, pausa, redir, nao_impl, horas, agora, cache_lojas=None):
    """Descarta ('9', `descartada_tunel_<N>h`) a pendente retida pela pausa do tunel ha mais de `horas` (BSV-77).

    Chave da URL de origem (nao o cache id -> loja); so ocorrencia aberta de REDIRECIONAMENTO; nunca MANUAL
    nem id de loja nao implementada. Falha ao gravar: WARN e a linha segue retida. Devolve as que ficam.
    """
    chaves = set(pausa.chaves_redirecionamento())
    if not horas or not chaves:
        return rows
    n = int(horas)
    motivo = f'descartada_tunel_{n}h'
    corte = timedelta(hours=horas)
    ficam = []
    contas = {}  # chave -> [descartadas, seguem retidas]
    for r in rows:
        chave = _chave_pausa((r.get('url') or '').strip(), redir)
        if chave not in chaves:
            ficam.append(r)
            continue
        conta = contas.setdefault(chave, [0, 0])
        id_oferta = r.get('ID_OFERTA')
        dt = r.get('DT_CAPTACAO')
        manual = str(r.get('DS_TIPO_ORIGEM') or '').strip().upper() == 'MANUAL'
        if (id_oferta is not None and dt is not None and agora - dt > corte
                and not manual and id_oferta not in nao_impl):
            try:
                ok, erro = db.marcar_erro(id_oferta, motivo, None)
            except Exception as e:  # noqa: BLE001 - a linha segue retida; o ciclo nao para
                ok, erro = False, type(e).__name__
            if ok:
                pausa.descartar(chave, id_oferta, n)
                if cache_lojas is not None:
                    cache_lojas.pop(id_oferta, None)
                conta[0] += 1
                continue
            print(f'[WARN] [descarte] linha {id_oferta}: falha ao gravar ST_CAPTURA=9 ({erro}); segue retida.')
        conta[1] += 1
        ficam.append(r)
    for chave, (descartadas, seguem) in sorted(contas.items()):
        if descartadas:
            print(f'[descarte] {chave}: {descartadas} linha(s) retida(s) ha mais de {n} h descartada(s) '
                  f'(ST_CAPTURA=9, DS_CAPTURA={motivo}); {seguem} seguem retidas.')
    return ficam


def _monitorar(context, page, db, args, header, img_root, intervalo_min, janela=None, sessao=None):
    """Varre a fila ate o usuario interromper (Ctrl+C).

    Cada varredura que encontra pendentes vira um lote normal, com seu proprio
    CSV de seguranca; achando a fila vazia, dorme `intervalo_min`. Depois de um
    lote a fila e relida NA HORA — o lote pode ter demorado e algo novo pode ter
    entrado nesse meio tempo.

    `sessao` (_Sessao) leva o Playwright para relancar o navegador (BSV-65); None = so a aba e o contexto.
    """
    sessao = sessao or _Sessao(None, context, page)
    # Ponteiro ignorado por padrao aqui: toda linha processada sai da fila
    # sozinha (vira '1' ou '9') e uma linha devolvida para '0' na mao (ID antigo)
    # precisa ser vista. --desde continua mandando quando informado.
    ultimo_id = args.desde if args.desde is not None else 0
    adiados = set()  # IDs que ficam '0' de proposito -> nao reler a cada ciclo
    ciclos = 0
    total_grav = 0
    total_erro = 0
    normal_s = intervalo_min * 60

    def espera_s():
        # Na janela noturna a pausa e a da janela (cortada no fim dela).
        return janela_mod.espera_s(janela, datetime.now(), normal_s)

    def dormir():
        # Prazo do batimento = hora de acordar + 10 min (BSV-57): dormir nao e ficar parado.
        s = espera_s()
        batimento.bater('dormindo', dorme_s=s)
        _esperar(s)

    print(f'\n[monitor] ligado: varredura a cada {intervalo_min:g} min '
          f'(conf/config.json -> monitor.intervalo_minutos). Ctrl+C para sair.\n')
    if janela:
        print(f'[monitor] janela noturna {janela[0]:%H:%M}-{janela[1]:%H:%M}: '
              f'varredura a cada {janela[2] / 60:g} min dentro dela.')
    ult_validade = 0.0
    pausa = _pausa_padrao()
    sem_foto = _sem_foto_padrao()
    redir = _redir_padrao()
    print(redirecionamento.descrever(redir))
    cache_lojas = {}  # id_oferta -> loja resolvida; evita redirect repetido (BSV-73)
    aviso_descarte = None  # WARN de descartar_retidas_horas invalido sai uma vez por valor (BSV-77)
    # Persistida: sem ela o aviso de atraso mente a cada reinicio (BSV-74).
    nao_impl = set(estado.ler_loja_nao_implementada())
    nao_impl_gravada = sorted(nao_impl)
    podada = False  # a poda roda na primeira leitura sem --limite de cada execucao
    if nao_impl:
        print(f'[monitor] {len(nao_impl)} linha(s) de loja nao implementada fora do aviso de atraso: '
              f'{sorted(nao_impl)}')

    def salvar_nao_impl():
        nonlocal nao_impl_gravada
        atual = sorted(nao_impl)
        if atual != nao_impl_gravada:
            estado.gravar_loja_nao_implementada(atual)
            nao_impl_gravada = atual
    alerta_min = estado.ler_atraso_alerta_min()
    lembrete_min = estado.ler_atraso_lembrete_min()
    avisador_atraso = alerta.Avisador(estado._ler_config())
    atraso_alertado = False
    atraso_desde = None
    atraso_alertado_em = None
    marcas = []  # instantes das processadas, sobrevivem a virada da hora (BSV-74)
    ritmo_atual = {'hora': datetime.now().hour, 'gravadas': 0, 'duplicadas': 0,
                   'erro': 0, 'retidas': 0, 'tempos': {}, 'marcas': marcas,
                   'pendentes_snapshot': 0, 'mais_antiga_min_snapshot': 0.0}
    try:
        while True:
            # Virada de hora: imprime ritmo de cada hora passada e reinicia (BSV-73).
            # Horas puladas (lote longo, janela noturna) saem com processadas 0.
            agora = datetime.now()
            hora_agora = agora.hour
            while ritmo_atual['hora'] != hora_agora:
                _imprimir_ritmo(ritmo_atual)
                prox = (ritmo_atual['hora'] + 1) % 24
                ritmo_atual = {'hora': prox, 'gravadas': 0, 'duplicadas': 0,
                               'erro': 0, 'retidas': 0, 'tempos': {}, 'marcas': marcas,
                               'pendentes_snapshot': 0, 'mais_antiga_min_snapshot': 0.0}
            # Relido a cada volta: incluir um dominio nao exige reiniciar o robo.
            novo = _redir_padrao()
            if novo != redir:
                redir = novo
                print(redirecionamento.descrever(redir))
            batimento.bater('varredura')
            if NAV.preventivo_vencido():  # entre lotes; na janela noturna, so na rodada (BSV-65)
                _relancar_preventivo(sessao)
            pausa.lembrar()
            sem_foto.lembrar()
            _recuperar_publicacoes(db, adiados)
            if time.monotonic() - ult_validade >= VALIDADE_A_CADA_S:
                batimento.bater('validade')  # a varredura de validade e trabalho e pode demorar (BSV-57)
                _varrer_validade(db)
                ult_validade = time.monotonic()
            rows = _ler_pendentes_resiliente(db, ultimo_id, args.limite, adiados,
                                              manual_primeiro=True)
            if rows is None:  # banco fora do ar: tenta na proxima varredura
                print(f'[monitor] nova tentativa em {espera_s() / 60:g} min.')
                dormir()
                continue
            if not podada and not args.limite:
                podada = True
                vistas = {r.get('ID_OFERTA') for r in rows}
                nao_impl &= vistas  # resolvida a mao ou apagada: sai da lista
                salvar_nao_impl()
            _sondar_tunel(pausa, redir)  # tunel de volta encerra a pausa do redirect na hora (BSV-75)
            # Retida pela pausa do tunel ha mais de N h ja passou: sai da fila (BSV-77).
            horas_descarte, aviso = redirecionamento.ler_descartar_horas(estado._ler_config())
            if aviso and aviso != aviso_descarte:
                print(aviso)
            aviso_descarte = aviso
            rows = _descartar_retidas(rows, db, pausa, redir, nao_impl, horas_descarte, datetime.now(),
                                      cache_lojas)
            rows, retidas = _sem_lojas_em_pausa(rows, pausa, redir, cache_lojas)
            # Ocorrencia de pausa aberta (inclui pausa vencida sem sucesso) sai da medida e conta
            # como retida; o lote segue com elas, a sonda e a de sempre (BSV-74).
            rows_medida, abertas = _sem_ocorrencia_de_pausa(rows, pausa, redir, cache_lojas)
            total_retidas = sum(retidas.values()) + sum(abertas.values())
            ritmo_atual['retidas'] = total_retidas
            agora = datetime.now()
            # A fila segue com todas as linhas; as medidas do atraso saem as da lista (BSV-74).
            medida = [r for r in rows_medida if r.get('ID_OFERTA') not in nao_impl]
            idade_min = _idade_mais_antiga(medida, agora)
            ritmo_atual['pendentes_snapshot'] = len(medida)
            ritmo_atual['mais_antiga_min_snapshot'] = idade_min
            todas_retidas = dict(retidas)
            for loja, cnt in abertas.items():
                todas_retidas[loja] = todas_retidas.get(loja, 0) + cnt
            if todas_retidas:
                partes_ret = ', '.join(
                    f'{pausa.nome(loja) or loja}: {cnt}'
                    for loja, cnt in sorted(todas_retidas.items()))
                print(f'[monitor] {total_retidas} linha(s) retida(s) de loja em pausa ({partes_ret}).')
            # Aviso de fila atrasada: mede a pendente mais antiga fora das retidas (BSV-73).
            em_janela_agora = janela_mod.dentro(janela, agora)
            if em_janela_agora and atraso_alertado:
                atraso_alertado = False
                atraso_desde = None
                atraso_alertado_em = None
            elif not em_janela_agora:
                if medida and idade_min >= alerta_min:
                    P_hora = _processadas_60min(marcas, agora)
                    R_hora = ritmo_atual.get('retidas', 0)
                    h_id = int(idade_min) // 60
                    m_id = int(idade_min) % 60
                    texto_atraso = (f'Robo das lojas: fila atrasada: {len(medida)} pendente(s), '
                                    f'a mais antiga ha {h_id} h {m_id:02d} min. '
                                    f'Ritmo da ultima hora: {P_hora} processada(s). '
                                    f'Retidas por pausa: {R_hora}.')
                    if not atraso_alertado:
                        atraso_alertado = True
                        atraso_desde = agora
                        atraso_alertado_em = agora
                        avisador_atraso.avisar(texto_atraso)
                    elif (agora - atraso_alertado_em).total_seconds() / 60 >= lembrete_min:
                        atraso_alertado_em = agora
                        avisador_atraso.avisar(texto_atraso)
                elif atraso_alertado:
                    duracao = (agora - atraso_desde).total_seconds() / 60
                    atraso_alertado = False
                    atraso_desde = None
                    atraso_alertado_em = None
                    avisador_atraso.avisar(
                        f'Robo das lojas: fila em dia (ficou atrasada ~{round(duracao)} min).')
            if not rows:
                print(f'[{datetime.now():%H:%M:%S}] fila vazia; proxima leitura em {espera_s() / 60:g} min.')
                dormir()
                continue

            ciclos += 1
            print(f'\n[{datetime.now():%H:%M:%S}] varredura {ciclos}: '
                  f'{len(rows)} oferta(s) pendente(s).')
            # A janela pode ter sido fechada na mao entre as varreduras.
            if sessao.page.is_closed():
                print('[monitor] a aba foi fechada; abrindo outra.')
                sessao.page = _nova_page(sessao.context)

            out_rows, gravadas, com_erro = _processar_lote(
                sessao.page, rows, db, True, img_root, adiados, pausa, redir,
                cache_lojas=cache_lojas, _ritmo=ritmo_atual, nao_impl=nao_impl, sem_foto=sem_foto)
            salvar_nao_impl()
            if NAV.pendente:  # lote parado por navegador: recupera antes da proxima linha (BSV-65)
                _recuperar_navegador(sessao)
            total_grav += gravadas
            total_erro += com_erro
            _gravar_csv(out_rows, header, f'oracle_{datetime.now():%d_%m_%Y_%H_%M_%S}')
            _resumo_oracle(len(out_rows), gravadas, com_erro)
            if adiados:
                print(f'[monitor] {len(adiados)} linha(s) adiada(s) nesta execucao '
                      f'(seguem ST_CAPTURA=0): {sorted(adiados)}')
            if janela_mod.dentro(janela, datetime.now()):  # na janela nao rele a fila na hora
                print(f'[monitor] janela noturna: proxima rodada em {espera_s() / 60:g} min.')
                dormir()
    except KeyboardInterrupt:
        print('\n[monitor] interrompido (Ctrl+C).')
    finally:
        print(f'[monitor] {ciclos} varredura(s) com trabalho | '
              f'{total_grav} gravada(s) (1) | {total_erro} com erro (9).')


def _lote_com_recuperacao(sessao, rows, db, atualiza_banco, img_root, redir):
    """Lote sem --monitorar: lote parado por navegador recupera e segue da linha retida (BSV-65)."""
    out_rows, gravadas, com_erro = [], 0, 0
    pausa = _pausa_padrao()
    sem_foto = _sem_foto_padrao()
    while rows:
        out, g, e = _processar_lote(sessao.page, rows, db, atualiza_banco, img_root, pausa=pausa, redir=redir,
                                    sem_foto=sem_foto)
        out_rows += out
        gravadas += g
        com_erro += e
        if not NAV.pendente:
            break
        _recuperar_navegador(sessao)
        rows = rows[len(out) - 1:]      # a linha retida volta; as seguintes nem foram tentadas
    return out_rows, gravadas, com_erro


def _fechar_contexto(context):
    """context.close() com a duracao no log (BSV-57): e o numero que decide o prazo do ExecStop (parar_scope.sh)."""
    t0 = time.monotonic()
    try:
        context.close()
    finally:
        print(f'[monitor] contexto fechado em {time.monotonic() - t0:.1f} s', flush=True)


def main():
    ap = argparse.ArgumentParser(
        description='Captura dados de produto das ofertas pendentes no Oracle.')
    ap.add_argument('--limite', type=int, default=0,
                    help='Processa no maximo N linhas da fila (0 = todas). '
                         'No modo monitor, vale por varredura.')
    ap.add_argument('--desde', type=int, default=None,
                    help='Le a fila a partir deste ID_OFERTA, ignorando o ponteiro salvo.')
    ap.add_argument('--sem-oracle', action='store_true', dest='sem_oracle',
                    help='Nao atualiza o banco: so captura e grava o CSV.')
    ap.add_argument('--csv', dest='csv_path', default=None,
                    help='Modo antigo: le as ofertas de um CSV de origem em vez do Oracle.')
    ap.add_argument('--monitorar', action='store_true',
                    help='Fica ligado varrendo a fila a cada N minutos, em vez de '
                         'processar um lote e sair. Ctrl+C para parar.')
    ap.add_argument('--intervalo', type=float, default=None,
                    help='Minutos entre as varreduras do --monitorar '
                         '(padrao: monitor.intervalo_minutos do config.json).')
    ap.add_argument('--sem-link-afiliado', action='store_true', dest='sem_link_afiliado',
                    help='Nao captura o link oficial de afiliado (DS_URL_AFILIADO) '
                         'nem pede os logins dos programas de afiliado. A captura '
                         'dos dados do produto continua igual.')
    ap.add_argument('--sem-perguntas', action='store_true', dest='sem_perguntas',
                    help='Partida automatica (systemd): nunca pergunta nada. Logins '
                         'valem pela sessao do perfil; navegador aberto = sai com erro.')
    args = ap.parse_args()
    global SEM_PERGUNTAS
    SEM_PERGUNTAS = args.sem_perguntas

    # Captura do link de afiliado: ligada por padrao (conf/config.json ->
    # link_afiliado.habilitado); a linha de comando so consegue DESLIGAR.
    capturar_link = estado.ler_link_afiliado() and not args.sem_link_afiliado
    link_afiliado.configurar(capturar_link)

    if args.monitorar and args.csv_path:
        print('--monitorar vigia a fila do Oracle; nao combina com --csv.')
        sys.exit(1)
    if args.monitorar and args.sem_oracle:
        print('--monitorar precisa gravar no Oracle (senao releria as mesmas '
              'linhas para sempre). Rode sem --sem-oracle.')
        sys.exit(1)

    intervalo_min = args.intervalo if args.intervalo else estado.ler_intervalo_monitor()

    db = None
    rows = None
    tem_shopee = False
    # --- Origem: Oracle (padrao) ou CSV (modo antigo) -----------------------
    if args.csv_path:
        if not os.path.exists(args.csv_path):
            print(f'CSV de origem nao encontrado: {args.csv_path}')
            sys.exit(1)
        origem_fields, rows = csv_io.read_origem(args.csv_path)
        base = os.path.splitext(os.path.basename(args.csv_path))[0]
    else:
        db = OracleDB()
        if not db.conectar():
            print('Sem conexao com o Oracle: nao ha fila para capturar.')
            print('Verifique o bloco "db" em conf/config.json (ou use --csv).')
            sys.exit(1)
        # Lojas com afiliado ativo (BESAVE.LOJA_AFILIADA), p/ gerar url_besave.
        # Lido uma vez aqui; o monitor fica horas no ar sem reconectar o
        # suficiente para justificar reler a cada varredura.
        afiliados.carregar(db)
        _recuperar_publicacoes(db, set())
        origem_fields = list(COLUNAS_FILA)
        base = f'oracle_{datetime.now():%d_%m_%Y_%H_%M}'
        # No modo lote a fila e lida ANTES de abrir o navegador: nao havendo
        # nada pendente, nem vale abrir o Chrome. O monitor le dentro do loop.
        if not args.monitorar:
            ultimo_id = args.desde if args.desde is not None else estado.ler_ultimo_id()
            print(f'[fila] Lendo OFERTA_FILA_CAPTURA (ST_CAPTURA=0, ID > {ultimo_id})...')
            try:
                rows = _ler_pendentes(db, ultimo_id, args.limite)
            except Exception as e:
                print(f'Falha ao ler a fila: {e}')
                db.desconectar()
                sys.exit(1)
            if not rows:
                print('Nenhuma oferta pendente (ST_CAPTURA = 0) para capturar.')
                db.desconectar()
                return

    atualiza_banco = db is not None and not args.sem_oracle
    header = csv_io.build_header(origem_fields)

    os.makedirs(IMG_DIR, exist_ok=True)
    img_root = IMG_DIR

    if not args.monitorar:
        print(f'{len(rows)} oferta(s) para capturar.')
        # A Shopee exige sessao logada (login manual). So pede login se o lote
        # tiver alguma URL da Shopee.
        tem_shopee = any(
            registry.resolver_loja((r.get('url') or '').strip()) == 'shopee'
            for r in rows
        )

    # 1) Garante que nenhum Chrome do usuario esteja aberto antes de comecar.
    _gate_fechar_navegadores()

    with sync_playwright() as p:
        # Chrome real com o perfil persistente (Default) -> Shopee ja logada.
        # headless=False: a Amazon renderiza diferente em headless.
        try:
            context = launch_persistent(p, headless=False)
        except Exception as e:
            print('Nao consegui abrir o Chrome com o seu perfil.')
            print(f'  Motivo: {e}')
            print(f'  Perfil: {PERFIL_DIR}')
            print('  >> FECHE o Chrome COMPLETAMENTE (inclusive processos em segundo')
            print('     plano: bandeja do sistema / Gerenciador de Tarefas) e rode de novo.')
            if db:
                db.desconectar()
            sys.exit(1)
        # Permissao de area de transferencia: os botoes "copiar link" das lojas
        # entregam o link do afiliado por la (ver core/link_afiliado.py).
        if capturar_link:
            link_afiliado.preparar_contexto(context)
        # Aba nova propria (o perfil real pode restaurar abas antigas).
        page = _nova_page(context)
        # Navegador quebrado (BSV-65): aviso pelo bloco "alerta" e relancamento preventivo.
        NAV.avisar = alerta.Avisador(estado._ler_config()).avisar
        NAV.relancar_horas = estado.ler_relancar_navegador_horas()
        NAV.relancou(preventivo=True)   # marca o lancamento (nao conta para os 3 em 60 min)
        sessao = _Sessao(p, context, page, capturar_link)

        if args.monitorar:
            # 2) Monitor: o login da Shopee e decidido UMA vez, no arranque.
            _gate_login_shopee_arranque(page)
            # 3) Logins dos programas de afiliado (so p/ o DS_URL_AFILIADO).
            if capturar_link:
                _gates_login_afiliados(page)
            _monitorar(context, page, db, args, header, img_root, intervalo_min,
                       janela_mod.ler_janela(estado._ler_config()), sessao=sessao)
        else:
            # 2) Login manual da Shopee (so quando o lote tem produtos da Shopee).
            if tem_shopee:
                _gate_login_manual(page)
                _assentar_pos_login(page)
            # 3) Logins dos programas de afiliado (so p/ o DS_URL_AFILIADO).
            if capturar_link:
                _gates_login_afiliados(page)
            redir = _redir_padrao()
            print(redirecionamento.descrever(redir))
            out_rows, gravadas, com_erro = _lote_com_recuperacao(
                sessao, rows, db, atualiza_banco, img_root, redir)
            _gravar_csv(out_rows, header, base)
            if atualiza_banco:
                _resumo_oracle(len(out_rows), gravadas, com_erro)
                _varrer_validade(db)

        _fechar_contexto(sessao.context)

    if db:
        db.desconectar()


if __name__ == '__main__':
    main()
