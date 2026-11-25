"""Cobrança automática de solicitações paradas."""

from datetime import datetime, timedelta

from sqlalchemy import select

from src.models import Produto, STATUS_ABERTOS
from src.services import notificacoes
from src.services.auditoria import registrar_log


DIAS_LEMBRETE = 7


def solicitacoes_atrasadas(sessao, dias: int = DIAS_LEMBRETE) -> list[Produto]:
    """Solicitações abertas que passaram do prazo sem novo lembrete."""
    limite = datetime.now() - timedelta(days=dias)
    abertas = list(
        sessao.scalars(
            select(Produto).where(Produto.status.in_(STATUS_ABERTOS)).order_by(Produto.criado_em)
        ).unique()
    )
    pendentes = []
    for produto in abertas:
        referencia = produto.ultimo_lembrete_em or produto.criado_em
        if referencia and referencia <= limite:
            pendentes.append(produto)
    return pendentes


def enviar_lembretes(sessao, dias: int = DIAS_LEMBRETE) -> int:
    """Cobra os aprovadores pendentes e avisa o solicitante. Retorna quantas
    solicitações foram cobradas."""
    enviados = 0
    for produto in solicitacoes_atrasadas(sessao, dias):
        notificacoes.notificar_lembrete(sessao, produto)
        produto.ultimo_lembrete_em = datetime.now()
        registrar_log(
            sessao,
            "LEMBRETE_ENVIADO",
            "Cobrança automática das áreas pendentes: "
            + (", ".join(produto.areas_pendentes_labels) or "-"),
            None,
            produto.id,
        )
        enviados += 1
    sessao.flush()
    return enviados
