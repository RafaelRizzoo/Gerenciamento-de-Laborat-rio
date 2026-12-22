"""Tarefas em segundo plano: cobrança de solicitações paradas e aviso de vencimento."""

import threading
import time

from src import config
from src import services as servicos
from src.database import db_session


def _rotina_lembretes():
    """Verifica as solicitações paradas ao subir e a cada 12 horas.

    Quem preferir controlar pelo Agendador de Tarefas do Windows pode
    desligar com LEMBRETES_ATIVOS=0 no .env e chamar `scripts/lembretes.py`.
    """

    def laco():
        time.sleep(20)  # deixa o servidor terminar de subir
        while True:
            try:
                with db_session() as s:
                    enviados = servicos.enviar_lembretes(s, config.LEMBRETE_DIAS)
                    avisados = servicos.enviar_avisos_vencimento(s)
                    avisados += servicos.enviar_avisos_vencimento_fdsr(s)
                if enviados:
                    print(f"[lembretes] {enviados} solicitação(ões) cobrada(s).")
                if avisados:
                    print(f"[lembretes] {avisados} aviso(s) de vencimento enviado(s).")
            except Exception as exc:  # pragma: no cover
                print(f"[lembretes] falha ao verificar: {exc}")
            time.sleep(12 * 60 * 60)

    threading.Thread(target=laco, daemon=True, name="lembretes").start()


def iniciar():
    """Liga a cobrança automática, se estiver habilitada no .env."""
    if config.LEMBRETES_ATIVOS:
        _rotina_lembretes()
