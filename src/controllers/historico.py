"""Histórico de alterações dos produtos."""

from fasthtml.common import A, Div, H2, Span
from sqlalchemy import desc, select

from src import services as servicos
from src.database import db_session
from src.models import LogAuditoria
from src.views import componentes as ui
from src.views.listagens import _barra_filtros, _tabela_eventos, _tabela_produtos
from src.web import eu, rt


@rt("/historico")
def get(req, q: str = "", status: str = "", categoria: str = ""):
    usuario = eu(req)
    publico = usuario is None
    if publico:
        status = "APROVADO"
    with db_session() as s:
        produtos = servicos.buscar_produtos(s, q, status, categoria, limite=None)
        eventos = list(
            s.scalars(
                select(LogAuditoria).order_by(desc(LogAuditoria.criado_em)).limit(12)
            ).unique()
        )
    return ui.pagina(
        "Histórico completo",
        Div(
            _barra_filtros("/historico", q, status, categoria, com_status=not publico),
            cls="card",
        ),
        ui.alerta(
            "Consulta pública: apenas produtos aprovados. O histórico completo, "
            "com solicitações em análise e reprovadas, exige login.",
            "info",
        )
        if publico
        else None,
        Div(
            Div(
                H2("Produtos aprovados" if publico else "Todas as solicitações"),
                Span(f"{len(produtos)} registro(s)", cls="direita"),
                cls="card-titulo",
            ),
            _tabela_produtos(produtos, mostrar_fluxo=not publico),
            cls="card",
        ),
        Div(
            Div(H2("Movimentações recentes"),
                A("Auditoria completa", href="/auditoria", cls="direita"),
                cls="card-titulo"),
            _tabela_eventos(eventos),
            cls="card",
        )
        if not publico
        else None,
        usuario=usuario,
        subtitulo="Produtos aprovados" if publico
        else "Aprovados, reprovados, descontinuados e em análise",
    )
