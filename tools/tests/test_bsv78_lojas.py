"""BSV-78: fotos da Amazon na galeria nova e aviso de captura sem foto.

Parte 1: AmazonStore real sobre os recortes de #imageBlock (Chromium do Playwright, `set_content`, sem rede),
com `download_image` falso. Parte 2: `SemFotoLojas` e o laco real `_processar_lote` (linha de log e Telegram
comparados inteiros, licao 14).
"""
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import ClassVar

import pytest
from conftest import Loja

WEB = Path(__file__).resolve().parent / "fixtures" / "web"
IMG = "https://m.media-amazon.com/images/I/"
FOTOS_NOVA = ["61ZAwjio00L", "61ca2wuUVIL", "71Kq3mNbP2L", "61Rt8vXcW4L", "71Hd5sJfQ9L", "61Pz2yLmN7L"]
FOTOS_ATUAL = ["71zU53m4T9L", "61ZAwjio00L"]


# --- parte 1: galeria da Amazon -------------------------------------------------------------------------


@pytest.fixture(scope="module")
def navegador():
    sync = pytest.importorskip("playwright.sync_api")
    with sync.sync_playwright() as p:
        try:
            b = p.chromium.launch(headless=True)
        except Exception as e:  # noqa: BLE001
            pytest.skip(f"Chromium do Playwright indisponivel ({type(e).__name__})")
        yield b
        b.close()


@pytest.fixture
def amazon(navegador, monkeypatch, tmp_path):
    """(abrir(html) -> page, baixar(page) -> (n, urls), store). `download_image` falso grava 1 byte."""
    pytest.importorskip("requests")
    antes = set(sys.modules)
    from stores.amazon import AmazonStore
    # O modulo de onde a AmazonStore herda (o `core.base_store` do pacote pode ser de outro teste).
    base_store = sys.modules[AmazonStore.__mro__[1].__module__]
    baixadas = []

    def download_falso(url, destino):
        baixadas.append(url)
        Path(destino).write_bytes(b"x")
        return True
    monkeypatch.setattr(base_store, "download_image", download_falso)
    store = AmazonStore()
    ctxs = []

    def abrir(html):
        ctx = navegador.new_context()
        ctxs.append(ctx)
        page = ctx.new_page()
        page.set_content(html)
        return page

    def baixar(page, pasta="img"):
        baixadas.clear()
        n = store.get_images(page, str(tmp_path / pasta))
        return n, list(baixadas)
    yield abrir, baixar, store
    for c in ctxs:
        c.close()
    for nome in set(sys.modules) - antes:
        sys.modules.pop(nome, None)


def fixture(nome):
    return (WEB / f"amazon_galeria_{nome}.html").read_text(encoding="utf-8")


def test_galeria_nova_baixa_as_6_fotos_na_ordem_dos_slots(amazon):
    abrir, baixar, _ = amazon
    n, urls = baixar(abrir(fixture("nova")))
    assert urls == [f"{IMG}{f}.jpg" for f in FOTOS_NOVA]
    assert n == 6


def test_galeria_nova_ordena_pelo_slot_e_nao_pela_pagina(amazon):
    abrir, baixar, _ = amazon
    html = ('<div id="imageBlock">'
            f'<img class="media-block-image-tag" data-mb-pv-slot-index="2" src="{IMG}71CCCCCCCCL._AC_SF1_.jpg">'
            f'<img class="media-block-image-tag" data-mb-pv-slot-index="0" src="{IMG}71AAAAAAAAL._AC_SF1_.jpg">'
            f'<img class="media-block-image-tag" data-mb-pv-slot-index="1" src="{IMG}71BBBBBBBBL._AC_SF1_.jpg">'
            '</div>')
    _, urls = baixar(abrir(html))
    assert urls == [f"{IMG}71AAAAAAAAL.jpg", f"{IMG}71BBBBBBBBL.jpg", f"{IMG}71CCCCCCCCL.jpg"]


def test_galeria_nova_nunca_usa_miniatura_de_botao(amazon):
    """Mesmo uma <img> com a classe da galeria dentro de <button> (miniatura) fica de fora."""
    abrir, baixar, _ = amazon
    html = ('<div id="imageBlock">'
            f'<button><img class="media-block-image-tag" data-mb-pv-slot-index="0" src="{IMG}41MiniaturL._SS40_.jpg">'
            '</button>'
            f'<img class="media-block-image-tag" data-mb-pv-slot-index="0" src="{IMG}61ZAwjio00L._AC_SF1_.jpg">'
            '</div>')
    _, urls = baixar(abrir(html))
    assert urls == [f"{IMG}61ZAwjio00L.jpg"]


def test_galeria_nova_ignora_img_de_fora_da_galeria(amazon):
    """Outra <img> em #imageBlock, fora de botao e sem a classe da galeria (lupa, carregando), fica de fora."""
    abrir, baixar, _ = amazon
    html = ('<div id="imageBlock">'
            f'<img class="a-dynamic-image zoom-lupa" src="{IMG}41LupaZoomXL._SS40_.jpg">'
            f'<img class="media-block-image-tag" data-mb-pv-slot-index="0" src="{IMG}61ZAwjio00L._AC_SF1_.jpg">'
            f'<div><img alt="carregando" src="{IMG}01CarregandL._AC_.gif"></div>'
            '</div>')
    _, urls = baixar(abrir(html))
    assert urls == [f"{IMG}61ZAwjio00L.jpg"]


def test_galeria_de_hoje_nao_muda_e_nem_consulta_o_formato_novo(amazon, monkeypatch):
    abrir, baixar, store = amazon
    consultas = []
    monkeypatch.setattr(store, "_urls_galeria_nova", lambda page: consultas.append(1) or [])
    n, urls = baixar(abrir(fixture("atual")))
    assert urls == [f"{IMG}{f}.jpg" for f in FOTOS_ATUAL]
    assert n == 2
    assert consultas == []


def test_com_os_dois_formatos_usa_o_de_hoje(amazon):
    abrir, baixar, _ = amazon
    n, urls = baixar(abrir(fixture("ambas")))
    assert urls == [f"{IMG}{f}.jpg" for f in FOTOS_ATUAL]
    assert n == 2


def test_src_invalido_ou_data_e_pulado(amazon):
    abrir, baixar, _ = amazon
    html = ('<div id="imageBlock">'
            '<img class="media-block-image-tag" data-mb-pv-slot-index="0" '
            'src="data:image/gif;base64,R0lGODlhAQABAAAAACw=">'
            '<img class="media-block-image-tag" data-mb-pv-slot-index="1" src="">'
            '<img class="media-block-image-tag" data-mb-pv-slot-index="2">'
            '<img class="media-block-image-tag" data-mb-pv-slot-index="3" src="/imagens/relativa.jpg">'
            f'<img class="media-block-image-tag" data-mb-pv-slot-index="4" src="{IMG}61ca2wuUVIL._AC_SF1_.jpg">'
            '</div>')
    n, urls = baixar(abrir(html))
    assert urls == [f"{IMG}61ca2wuUVIL.jpg"]
    assert n == 1


def test_galeria_vazia_nos_dois_formatos_da_zero_fotos(amazon, tmp_path):
    abrir, baixar, _ = amazon
    html = ('<div id="imageBlock"><button><img alt="Product Video" src="https://x/v.jpg"></button></div>'
            f'<img class="media-block-image-tag" data-mb-pv-slot-index="0" src="{IMG}99ForaBloco._AC_.jpg">')
    n, urls = baixar(abrir(html), "vazia")
    assert (n, urls) == (0, [])
    from core.sem_foto import contar_fotos
    assert contar_fotos(str(tmp_path / "vazia")) == 0


# --- parte 2: aviso de captura sem foto -----------------------------------------------------------------

T0 = datetime(2026, 12, 15, 12, 2)


class Relogio:
    def __init__(self):
        self.t = T0

    def __call__(self):
        return self.t


def aviso5(loja, id_oferta):
    return (f"Robo das lojas: {loja}: 5 capturas ok seguidas sem nenhuma foto (ultima: oferta {id_oferta}). "
            "O site mostra o placeholder; seletor da galeria mudou?")


def voltaram(loja, n):
    return f"Robo das lojas: {loja}: fotos voltaram ({n} captura(s) sem foto nesta ocorrencia)."


@pytest.fixture
def sf():
    from core import sem_foto
    avisos, rel = [], Relogio()
    return sem_foto.SemFotoLojas(avisar=avisos.append, agora=rel), avisos, rel


def test_unidade_quinta_sem_foto_avisa_e_sexta_nao(sf):
    s, avisos, _ = sf
    for i in range(4):
        s.registrar("amazon", 78898 + i, 0)
    assert avisos == []
    s.registrar("amazon", 78942, 0)
    assert avisos == [aviso5("amazon", 78942)]
    s.registrar("amazon", 78950, 0)
    assert avisos == [aviso5("amazon", 78942)]
    s.registrar("amazon", 78951, 3)
    assert avisos == [aviso5("amazon", 78942), voltaram("amazon", 6)]


def test_unidade_foto_antes_da_quinta_zera_sem_aviso(sf):
    s, avisos, _ = sf
    for i in range(4):
        s.registrar("amazon", i, 0)
    s.registrar("amazon", 10, 2)
    for i in range(4):
        s.registrar("amazon", 20 + i, 0)
    assert avisos == []
    s.registrar("amazon", 30, 0)
    assert avisos == [aviso5("amazon", 30)]


def test_unidade_contadores_por_loja(sf):
    s, avisos, _ = sf
    for i in range(4):
        s.registrar("amazon", i, 0)
        s.registrar("mercadolivre", 100 + i, 0)
    s.registrar("mercadolivre", 200, 1)       # foto no ML nao zera a Amazon
    s.registrar("amazon", 4, 0)
    assert avisos == [aviso5("amazon", 4)]


def test_unidade_lembrete_a_cada_6_h(sf):
    s, avisos, rel = sf
    for i in range(5):
        s.registrar("amazon", 78898 + i, 0)
    rel.t = T0 + timedelta(hours=5, minutes=59)
    s.lembrar()
    assert avisos == [aviso5("amazon", 78902)]
    s.registrar("amazon", 78910, 0)
    rel.t = T0 + timedelta(hours=6)
    s.lembrar()
    lembrete = ("Robo das lojas: amazon: continua sem foto ha 6 h (6 captura(s) ok sem foto nesta ocorrencia, "
                "ultima: oferta 78910).")
    assert avisos == [aviso5("amazon", 78902), lembrete]
    rel.t = T0 + timedelta(hours=11)
    s.lembrar()
    assert len(avisos) == 2
    rel.t = T0 + timedelta(hours=12)
    s.lembrar()
    assert avisos[-1] == lembrete.replace("ha 6 h", "ha 12 h")


# --- laco real -------------------------------------------------------------------------------------------


class LojaFotos(Loja):
    """Loja que baixa fotos: `fotos[id]` arquivos na pasta da captura (o id); ausente = 0."""
    baixar_imagens = True
    avisar_sem_foto = True

    def __init__(self, fotos):
        self.fotos = fotos

    def get_images(self, page, folder):
        os.makedirs(folder, exist_ok=True)
        n = self.fotos.get(int(os.path.basename(folder)), 0)
        for i in range(n):
            Path(folder, f"img_{i + 1}.jpg").write_bytes(b"x")
        return n


class Cron:
    """Cronometro fixo: a linha de log sai igual em toda execucao."""
    ORDEM = ()
    inicio = T0
    total = 0.0
    fases: ClassVar[dict] = {}

    def marcar(self, fase):
        pass

    def resumo(self):
        return "  0.0s"


class Pagina:
    url = "https://www.amazon.com.br/dp/B07Y5MWJPK"

    def wait_for_timeout(self, ms):
        pass

    def is_closed(self):
        return False


@pytest.fixture
def lote(lojas, monkeypatch, tmp_path, capsys):
    """rodar(seq) com seq = [(loja, id, fotos | 'erro' | 'retida' | 'schemaorg')] -> (avisos, linhas)."""
    monkeypatch.setattr(lojas, "_Cronometro", Cron)
    avisos = []
    sem_foto = lojas.sem_foto_mod.SemFotoLojas(avisar=avisos.append, agora=Relogio())
    pausa = lojas.bloqueio.PausaLojas(avisar=lambda t: None)
    dominios = {"amazon": "https://www.amazon.com.br/dp/", "mercadolivre": "https://www.mercadolivre.com.br/p/",
                "schemaorg": "https://www.epocacosmeticos.com.br/p/"}

    def rodar(seq):
        fotos = {i: f for _, i, f in seq if isinstance(f, int)}
        loja_por_url = {}
        rows = []
        for loja, i, f in seq:
            url = f"{dominios[loja]}{i}"
            loja_por_url[url] = (loja, f)
            rows.append({"ID_OFERTA": i, "url": url, "numero_da_captura": str(i)})
        lojas_fotos = LojaFotos(fotos)

        class LojaGenerica(LojaFotos):
            avisar_sem_foto = False

            def get_images(self, page, folder):
                os.makedirs(folder, exist_ok=True)
                return 0

        def get_store(loja):
            return LojaGenerica({}) if loja == "schemaorg" else lojas_fotos
        monkeypatch.setattr(lojas.registry, "resolver_loja", lambda url: loja_por_url.get(url, (None,))[0])
        monkeypatch.setattr(lojas.registry, "get_store", get_store)

        def goto(page, url, timeout=0):
            page.url = url
            if loja_por_url[url][1] == "erro":
                raise RuntimeError("pagina respondeu 500")
        monkeypatch.setattr(lojas, "_goto_robusto", goto)
        monkeypatch.setattr(lojas.link_afiliado, "capturar", lambda page, loja, url: (
            {lojas.link_afiliado.MOTIVO: lojas.link_afiliado.SESSAO}
            if loja_por_url.get(url, (None, None))[1] == "retida" else {}))
        capsys.readouterr()
        lojas._processar_lote(Pagina(), rows, None, False, str(tmp_path / "img"), pausa=pausa, sem_foto=sem_foto)
        linhas = [linha for linha in capsys.readouterr().out.splitlines() if "] linha " in linha]
        return avisos, linhas
    return rodar


def linha(id_oferta, loja, status, fotos0=False):
    return (f"[15/12 12:02:00] linha {id_oferta:>4} | loja={loja:<13} | status={status}"
            f"{' | fotos=0' if fotos0 else ''} |   0.0s")


def test_laco_linha_inteira_com_e_sem_foto(lote):
    _, linhas = lote([("amazon", 101, 0), ("amazon", 102, 2)])
    assert linhas == [linha(101, "amazon", "ok", fotos0=True), linha(102, "amazon", "ok")]


def test_laco_quinta_avisa_sexta_nao_e_foto_fecha_com_n(lote):
    seq = [("amazon", 78898 + i, 0) for i in range(4)]
    avisos, _ = lote(seq)
    assert avisos == []
    avisos, _ = lote([("amazon", 78942, 0)])
    assert avisos == [aviso5("amazon", 78942)]
    avisos, _ = lote([("amazon", 78943, 0)])
    assert avisos == [aviso5("amazon", 78942)]
    avisos, _ = lote([("amazon", 78944, 1)])
    assert avisos == [aviso5("amazon", 78942), voltaram("amazon", 6)]


def test_laco_erro_9_no_meio_nao_conta_nem_zera(lote):
    seq = [("amazon", 1, 0), ("amazon", 2, 0), ("amazon", 3, "erro"), ("amazon", 4, 0), ("amazon", 5, 0)]
    avisos, linhas = lote(seq)
    assert avisos == []                                  # o erro nao contou: so 4 sem foto
    assert " | fotos=0" not in linhas[2]
    avisos, _ = lote([("amazon", 6, 0)])
    assert avisos == [aviso5("amazon", 6)]               # e nao zerou: a 5a sem foto avisa


def test_laco_retida_no_meio_nao_conta_nem_zera(lote):
    seq = [("amazon", 1, 0), ("amazon", 2, 0), ("amazon", 3, "retida"), ("amazon", 4, 0), ("amazon", 5, 0)]
    avisos, _ = lote(seq)
    assert avisos == []
    avisos, _ = lote([("amazon", 6, 0)])
    assert avisos == [aviso5("amazon", 6)]


def test_laco_contadores_por_loja(lote):
    seq = []
    for i in range(4):
        seq += [("amazon", 10 + i, 0), ("mercadolivre", 20 + i, 0)]
    seq += [("mercadolivre", 30, 2), ("amazon", 14, 0)]
    avisos, _ = lote(seq)
    assert avisos == [aviso5("amazon", 14)]


def test_laco_schemaorg_nunca_avisa_nem_marca(lote):
    avisos, linhas = lote([("schemaorg", 40 + i, "schemaorg") for i in range(6)])
    assert avisos == []
    assert all(" | fotos=" not in x for x in linhas)


def test_laco_shopee_pela_api_conta_sem_foto(lojas, monkeypatch, tmp_path):
    """Shopee pela API (BSV-59): `imageUrl` sem arquivo na pasta conta como captura ok sem foto."""
    monkeypatch.setattr(lojas, "_Cronometro", Cron)
    monkeypatch.setattr(lojas.registry, "resolver_loja", lambda url: "shopee")
    monkeypatch.setattr(lojas.registry, "get_store", lambda loja: LojaFotos({}))
    monkeypatch.setattr(lojas.shopee_api, "ler_config", lambda cfg: object())
    monkeypatch.setattr(lojas, "_capturar_shopee_api", lambda cfg, url, captura, img_root: (
        {"pasta_imagens": os.path.join(img_root, captura)}, "ok", ""))
    avisos = []
    sem_foto = lojas.sem_foto_mod.SemFotoLojas(avisar=avisos.append, agora=Relogio())
    rows = [{"ID_OFERTA": 500 + i, "url": f"https://shopee.com.br/p/{i}", "numero_da_captura": str(500 + i)}
            for i in range(5)]
    lojas._processar_lote(Pagina(), rows, None, False, str(tmp_path / "img"),
                          pausa=lojas.bloqueio.PausaLojas(avisar=lambda t: None), sem_foto=sem_foto)
    assert avisos == [aviso5("shopee", 504)]


@pytest.mark.parametrize("loja, modulo, classe, avisa", [
    ("amazon", "stores.amazon", "AmazonStore", True),
    ("mercadolivre", "stores.mercadolivre", "MercadoLivreStore", True),
    ("shopee", "stores.shopee", "ShopeeStore", True),
    ("schemaorg", "stores.schemaorg", "SchemaOrgStore", False),
])
def test_laco_lojas_reais_ligadas_ao_aviso(lojas, monkeypatch, tmp_path, loja, modulo, classe, avisa):
    """Classes reais das lojas: so os hooks de pagina sao neutralizados; o resto (inclusive quem avisa) e o real."""
    import importlib
    real = getattr(importlib.import_module(modulo), classe)

    def sem_foto_na_pasta(self, page, folder):
        os.makedirs(folder, exist_ok=True)
        return 0
    teste = type(f"{classe}Teste", (real,), {
        "ready_selector": None, "post_load_wait": 0, "prepare": lambda self, page: None,
        "pagina_sem_produto": lambda self, page: False, "status_descarte": lambda self, page: None,
        "capture": lambda self, page: {}, "get_images": sem_foto_na_pasta})
    monkeypatch.setattr(lojas, "_Cronometro", Cron)
    monkeypatch.setattr(lojas.registry, "resolver_loja", lambda url: loja)
    monkeypatch.setattr(lojas.registry, "get_store", lambda nome: teste())
    monkeypatch.setattr(lojas.shopee_api, "ler_config", lambda cfg: None)     # Shopee pelo navegador
    avisos = []
    sem_foto = lojas.sem_foto_mod.SemFotoLojas(avisar=avisos.append, agora=Relogio())
    rows = [{"ID_OFERTA": 600 + i, "url": f"https://loja.example/p/{i}", "numero_da_captura": str(600 + i)}
            for i in range(5)]
    lojas._processar_lote(Pagina(), rows, None, False, str(tmp_path / "img"),
                          pausa=lojas.bloqueio.PausaLojas(avisar=lambda t: None), sem_foto=sem_foto)
    assert avisos == ([aviso5(loja, 604)] if avisa else [])
