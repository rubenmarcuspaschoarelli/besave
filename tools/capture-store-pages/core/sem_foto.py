"""Aviso de captura sem foto por loja (BSV-78).

Em 15/12/2026 a Amazon trocou a galeria para a conta logada e todas as ofertas
sairam 'ok' sem nenhuma foto, em silencio. Loja que baixa fotos e entrega
SEGUIDAS capturas 'ok' seguidas com zero arquivos tem o seletor da galeria
quebrado: um aviso no Telegram por ocorrencia, lembrete a cada LEMBRETE e um
"fotos voltaram" na primeira captura com foto (padrao da BSV-55).

So capturas 'ok' entram aqui (erro e retida nem contam nem zeram). Estado em
memoria: reiniciar o robo zera a contagem. Relogio e envio entram por parametro.
"""

import os
from datetime import datetime, timedelta

from core.alerta import Avisador

SEGUIDAS = 5
LEMBRETE = timedelta(hours=6)


def contar_fotos(pasta):
    """Arquivos em `pasta`; 0 se ela nao existe."""
    try:
        return sum(1 for f in os.listdir(pasta) if os.path.isfile(os.path.join(pasta, f)))
    except (OSError, TypeError):
        return 0


class _Estado:
    def __init__(self):
        self.seguidas = 0
        self.ultima = None
        self.desde = None
        self.alertado_em = None   # None = sem aviso aberto


class SemFotoLojas:
    def __init__(self, cfg=None, avisar=None, agora=None):
        self.avisar = avisar or Avisador(cfg).avisar
        self.agora = agora or datetime.now
        self.lojas = {}

    def registrar(self, loja, id_oferta, fotos):
        """Captura 'ok' de `loja` com `fotos` arquivos baixados."""
        e = self.lojas.setdefault(loja, _Estado())
        if fotos:
            if e.alertado_em is not None:
                self.avisar(f'Robo das lojas: {loja}: fotos voltaram '
                            f'({e.seguidas} captura(s) sem foto nesta ocorrencia).')
            self.lojas[loja] = _Estado()
            return
        e.seguidas += 1
        e.ultima = id_oferta
        if e.seguidas == SEGUIDAS:
            e.desde = e.alertado_em = self.agora()
            self.avisar(f'Robo das lojas: {loja}: {SEGUIDAS} capturas ok seguidas sem nenhuma foto '
                        f'(ultima: oferta {id_oferta}). O site mostra o placeholder; '
                        'seletor da galeria mudou?')

    def lembrar(self):
        agora = self.agora()
        for loja, e in self.lojas.items():
            if e.alertado_em is not None and agora - e.alertado_em >= LEMBRETE:
                e.alertado_em = agora
                horas = (agora - e.desde).total_seconds() / 3600
                self.avisar(f'Robo das lojas: {loja}: continua sem foto ha {horas:.0f} h '
                            f'({e.seguidas} captura(s) ok sem foto nesta ocorrencia, '
                            f'ultima: oferta {e.ultima}).')
