"""BSV-67 CFG-01 (teste real, 28/11): editar o config.json com o robo rodando nao pode se perder no proximo salvar.

O estado em memoria regravava o arquivo inteiro e apagou o `pareamento.numero` escrito por fora. Agora `salvar`
rele o arquivo e preserva as chaves que nao sao `grupos`/`controle`.
"""
import json

import pytest
from wa import estado as estado_mod


@pytest.fixture
def cfg(tmp_path, monkeypatch):
    caminho = tmp_path / "conf" / "config.json"
    caminho.parent.mkdir()
    caminho.write_text(json.dumps({
        "grupos": {"g1": {"ultima_data_hora": "28/11/2026 10:00", "ultimo_data_id": "a", "atualizado_em": ""}},
        "controle": {"ultimo_id_processado": 7},
        "pareamento": {"numero": "", "validade_min": 10},
        "alerta": {"telegram_token": "", "telegram_chat_id": ""},
    }), encoding="utf-8")
    monkeypatch.setattr(estado_mod, "ESTADO_PATH", caminho)
    return caminho


def _editar_por_fora(caminho, **mudancas):
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    dados.update(mudancas)
    caminho.write_text(json.dumps(dados), encoding="utf-8")


def test_chave_escrita_por_fora_sobrevive_ao_salvar(cfg):  # CFG-01
    estado = estado_mod.carregar()                                   # partida: o robo le o arquivo
    _editar_por_fora(cfg, pareamento={"numero": "5511987650000", "validade_min": 10, "bloqueio_min": 60},
                     nova_chave={"x": 1})
    estado_mod.atualizar_grupo(estado, "g1", estado_mod.parse_dt("28/11/2026 11:00"), "b")   # salva
    gravado = json.loads(cfg.read_text(encoding="utf-8"))
    assert gravado["pareamento"] == {"numero": "5511987650000", "validade_min": 10, "bloqueio_min": 60}
    assert gravado["nova_chave"] == {"x": 1}
    assert gravado["grupos"]["g1"]["ultima_data_hora"] == "28/11/2026 11:00"     # o que e do robo vem da memoria
    assert gravado["grupos"]["g1"]["ultimo_data_id"] == "b"
    assert estado["pareamento"]["numero"] == "5511987650000"                     # a memoria fica igual ao disco


def test_grupos_e_controle_vem_da_memoria(cfg):  # CFG-01: so as chaves do operador vem do disco
    estado = estado_mod.carregar()
    _editar_por_fora(cfg, grupos={}, controle={"ultimo_id_processado": 1})
    estado_mod.set_ultimo_id(estado, 9)
    gravado = json.loads(cfg.read_text(encoding="utf-8"))
    assert gravado["controle"] == {"ultimo_id_processado": 9}
    assert list(gravado["grupos"]) == ["g1"]


def test_arquivo_ilegivel_grava_a_memoria(cfg):  # CFG-01: sem o arquivo legivel, nada muda em relacao a antes
    estado = estado_mod.carregar()
    cfg.write_text("{ quebrado", encoding="utf-8")
    estado_mod.salvar(estado)
    gravado = json.loads(cfg.read_text(encoding="utf-8"))
    assert gravado["pareamento"] == {"numero": "", "validade_min": 10}
    assert gravado["controle"] == {"ultimo_id_processado": 7}
