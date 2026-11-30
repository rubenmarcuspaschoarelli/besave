"""BSV-67 CFG-01 (teste real, 28/11): editar o config.json com o robo rodando nao pode se perder no proximo salvar.

O estado em memoria regravava o arquivo inteiro e apagou o `pareamento.numero` escrito por fora. Agora `salvar`
rele o arquivo e preserva as chaves que nao sao `grupos`/`controle`.
"""
import json
import os
import stat
import sys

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


def test_arquivo_ilegivel_grava_a_memoria_e_loga(cfg, capsys):  # CFG-01: disco ilegivel -> como hoje + log
    estado = estado_mod.carregar()
    cfg.write_text("{ quebrado", encoding="utf-8")
    estado_mod.salvar(estado)
    assert "[estado] config.json ilegivel no disco (JSONDecodeError); gravo o estado em memoria." in capsys.readouterr().out
    gravado = json.loads(cfg.read_text(encoding="utf-8"))
    assert gravado["pareamento"] == {"numero": "", "validade_min": 10}
    assert gravado["controle"] == {"ultimo_id_processado": 7}


def test_gravacao_atomica_sem_sobra_do_temporario(cfg, monkeypatch):  # CFG-01: temporario + replace
    estado = estado_mod.carregar()
    trocas = []
    original = os.replace
    monkeypatch.setattr(estado_mod.os, "replace", lambda a, b: (trocas.append((str(a), str(b))), original(a, b)))
    estado_mod.salvar(estado)
    assert len(trocas) == 1 and trocas[0][1] == str(cfg) and trocas[0][0] != str(cfg)
    assert sorted(p.name for p in cfg.parent.iterdir()) == ["config.json"]


def test_falha_na_gravacao_nao_estraga_o_arquivo(cfg, monkeypatch):  # CFG-01: nunca pela metade
    estado = estado_mod.carregar()
    antes = cfg.read_text(encoding="utf-8")

    def falha(*a, **k):
        raise OSError("disco cheio")

    monkeypatch.setattr(estado_mod.os, "replace", falha)
    estado_mod.atualizar_grupo(estado, "g1", estado_mod.parse_dt("28/11/2026 12:00"), "c")
    assert cfg.read_text(encoding="utf-8") == antes
    assert sorted(p.name for p in cfg.parent.iterdir()) == ["config.json"]


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="modo de arquivo Unix (rodar no WSL, licao 32)")
def test_permissao_do_config_e_mantida(cfg):  # CFG-01: o config guarda credenciais (600 na VPS)
    os.chmod(cfg, 0o600)
    estado = estado_mod.carregar()
    estado_mod.salvar(estado)
    assert stat.S_IMODE(os.stat(cfg).st_mode) == 0o600
    assert os.stat(cfg).st_uid == os.getuid()
