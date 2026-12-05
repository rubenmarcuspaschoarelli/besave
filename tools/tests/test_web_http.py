"""BSV-66 Saída 1: requisição (cabeçalhos, pausa, repetição, 403/429, sem redirect).
BSV-72: http_total_s, deadline por requisição."""

import time
import urllib.error
import urllib.request

import pytest
from web_falso import AbrirFalso, Resposta
from webapoio import http as mod
from webapoio.http import Bloqueado, Http, SemResposta

UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0.0.0'


def _http(rotas, pausas=None, http_total_s=60):
    abrir = AbrirFalso(rotas)
    dormidas = [] if pausas is None else pausas
    h = Http(UA, (3, 6), abrir=abrir, dormir=dormidas.append, sortear=lambda a, b: (a, b),
             http_total_s=http_total_s)
    return h, abrir, dormidas


def test_cabecalhos_e_timeout():
    h, abrir, _ = _http({'https://x.com.br/a': Resposta(200, 'ok')})
    assert h.get('https://x.com.br/a') == 'ok'
    _url, headers, timeout, seguir = abrir.pedidos[0]
    assert headers == {'User-agent': UA, 'Accept-language': 'pt-BR'}
    assert timeout == 20
    assert seguir is True


def test_pausa_aleatoria_entre_todas_as_requisicoes():
    h, _abrir, dormidas = _http({'https://x.com.br/a': Resposta(200, 'a'),
                                'https://amzn.to/b': Resposta(302, location='https://www.amazon.com.br/dp/B0')})
    h.get('https://x.com.br/a')
    h.location('https://amzn.to/b')
    h.get('https://x.com.br/a')
    assert dormidas == [(3, 6), (3, 6)]
    assert h.requisicoes == 3


def test_uma_repeticao_em_timeout_e_5xx():
    h, abrir, dormidas = _http({'https://x.com.br/a': [Resposta(erro=TimeoutError('t')), Resposta(200, 'ok')],
                                'https://x.com.br/b': [Resposta(503), Resposta(200, 'b')]})
    assert h.get('https://x.com.br/a') == 'ok'
    assert h.get('https://x.com.br/b') == 'b'
    assert abrir.urls == ['https://x.com.br/a'] * 2 + ['https://x.com.br/b'] * 2
    assert len(dormidas) == 3


@pytest.mark.parametrize('respostas', [
    [Resposta(erro=urllib.error.URLError('x')), Resposta(erro=TimeoutError())],
    [Resposta(500), Resposta(502)],
])
def test_duas_falhas_viram_sem_resposta(respostas):
    h, abrir, _ = _http({'https://x.com.br/a': respostas})
    with pytest.raises(SemResposta):
        h.get('https://x.com.br/a')
    assert len(abrir.pedidos) == 2


@pytest.mark.parametrize('codigo', [403, 429])
def test_403_429_bloqueado_sem_repetir(codigo):
    h, abrir, _ = _http({'https://x.com.br/a': Resposta(codigo)})
    with pytest.raises(Bloqueado) as e:
        h.get('https://x.com.br/a')
    assert e.value.codigo == codigo
    assert len(abrir.pedidos) == 1


def test_404_sem_resposta_sem_repetir():
    h, abrir, _ = _http({})
    with pytest.raises(SemResposta):
        h.get('https://x.com.br/nada')
    assert len(abrir.pedidos) == 1


def test_location_sem_seguir_redirect():
    h, abrir, _ = _http({'https://meli.la/a': Resposta(301, location='https://www.mercadolivre.com.br/p/MLB1'),
                         'https://meli.la/b': Resposta(200, 'sem redirect')})
    assert h.location('https://meli.la/a') == 'https://www.mercadolivre.com.br/p/MLB1'
    assert h.location('https://meli.la/b') is None
    assert [p[3] for p in abrir.pedidos] == [False, False]


def test_abrir_urllib_sem_redirect_sem_cookies(monkeypatch):
    usados = []

    class Opener:
        def __init__(self, handlers):
            usados.append(handlers)

        def open(self, req, timeout):
            raise urllib.error.HTTPError(req.full_url, 302, 'Found', {'Location': 'https://destino'}, None)

    monkeypatch.setattr(urllib.request, 'build_opener', lambda *hs: Opener(hs))
    req = urllib.request.Request('https://amzn.to/x')
    status, headers, _ = mod.abrir_urllib(req, 20, False)
    assert (status, headers['Location']) == (302, 'https://destino')
    (handlers,) = usados
    assert len(handlers) == 1 and isinstance(handlers[0], urllib.request.HTTPRedirectHandler)
    assert handlers[0].redirect_request(req, None, 302, 'Found', {}, 'https://destino') is None
    mod.abrir_urllib(req, 20, True)
    assert usados[1] == ()  # opener padrão: sem HTTPCookieProcessor


def test_request_padrao_sem_accept_encoding():
    capturado = []
    h = Http(UA, (0, 0), abrir=lambda req, t, s, d=None: capturado.append(req) or (200, {}, b''),
             dormir=lambda s: None)
    h.get('https://x.com.br/a')
    nomes = {k.lower() for k, _ in capturado[0].header_items()}
    assert 'accept-encoding' not in nomes and 'cookie' not in nomes


# -- BSV-72: http_total_s, deadline -------------------------------------------------------------------

class AbrirLento:
    """Simula resposta que chega lentamente: leva `demora_s` segundos por chamada."""
    def __init__(self, demora_s, dormir=time.sleep):
        self.demora_s = demora_s
        self.dormir = dormir
        self.chamadas = 0

    def __call__(self, req, timeout, seguir, deadline=None):
        self.chamadas += 1
        self.dormir(self.demora_s)
        if deadline is not None and time.monotonic() > deadline:
            raise TimeoutError('http_total_s excedido')
        return 200, {}, b'ok'


def test_corpo_rapido_retornado_inteiro():
    """Requisição dentro do prazo → retorna o corpo completo."""
    h, abrir, _ = _http({'https://x.com.br/a': Resposta(200, 'tudo ok')}, http_total_s=60)
    assert h.get('https://x.com.br/a') == 'tudo ok'


def test_corpo_lento_alem_do_prazo_sem_resposta():
    """Corpo que demora mais que http_total_s → SemResposta após uma repetição."""
    dormidos = []
    lento = AbrirLento(demora_s=0, dormir=lambda s: None)  # demora simulada pelo deadline já passado

    class AbrirDeadlineForcado:
        """Simula deadline já expirado ao ser chamado."""
        def __init__(self):
            self.chamadas = 0

        def __call__(self, req, timeout, seguir, deadline=None):
            self.chamadas += 1
            # simula que o prazo passou antes desta chamada
            raise TimeoutError('http_total_s excedido (simul)')

    abrir = AbrirDeadlineForcado()
    h = Http(UA, (0, 0), abrir=abrir, dormir=dormidos.append, sortear=lambda a, b: 0, http_total_s=1)
    with pytest.raises(SemResposta):
        h.get('https://x.com.br/a')
    assert abrir.chamadas == 2  # uma tentativa + uma repetição


def test_abrir_urllib_lento_levanta_timeout_quando_deadline_passou():
    """abrir_urllib: leitura em blocos levanta TimeoutError quando deadline já passou."""
    import io
    import urllib.request

    class FakeResponse:
        status = 200
        headers = {}

        def __enter__(self): return self
        def __exit__(self, *a): pass

        def read(self, n):
            return b'x' * n  # corpo infinito simulado

    deadline_passado = time.monotonic() - 1  # deadline já expirado
    req = urllib.request.Request('https://x.com.br/a',
                                 headers={'User-agent': UA, 'Accept-language': 'pt-BR'})

    # Monkeypatching: faz build_opener retornar um opener que fornece o FakeResponse
    class FakeOpener:
        def open(self, req, timeout):
            return FakeResponse()

    import unittest.mock as mock
    with mock.patch('urllib.request.build_opener', return_value=FakeOpener()):
        with pytest.raises(TimeoutError):
            mod.abrir_urllib(req, 20, True, deadline=deadline_passado)


def test_deadline_passado_ao_abrir_urllib_sem_leitura():
    """Deadline passado antes de ler o corpo → levanta TimeoutError no primeiro bloco."""
    import unittest.mock as mock
    import urllib.request

    class SlowResponse:
        status = 200
        headers = {}

        def __enter__(self): return self
        def __exit__(self, *a): pass

        def read(self, n):
            return b'dado'  # retorna imediatamente, mas deadline já passou

    class FakeOpener:
        def open(self, req, timeout):
            return SlowResponse()

    with mock.patch('urllib.request.build_opener', return_value=FakeOpener()):
        req = urllib.request.Request('https://x.com.br/a',
                                     headers={'User-agent': UA, 'Accept-language': 'pt-BR'})
        with pytest.raises(TimeoutError):
            mod.abrir_urllib(req, 20, True, deadline=time.monotonic() - 1)
