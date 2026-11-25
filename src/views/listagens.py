"""Tabelas e filtros reaproveitados em várias telas."""

from fasthtml.common import (
    A,
    B,
    Br,
    Button,
    Div,
    Form,
    Span,
    Table,
    Tbody,
    Td,
    Th,
    Thead,
    Tr,
)

from src.models import CATEGORIAS, STATUS
from src.views import componentes as ui


def _tabela_produtos(produtos, prefixo: str = "", mostrar_fluxo: bool = True):
    if not produtos:
        return ui.vazio("Nenhum produto encontrado com os filtros informados.", "⌕")
    linhas = []
    for p in produtos:
        linhas.append(
            Tr(
                Td(A(p.codigo_interno, href=f"{prefixo}/produtos/{p.id}"), cls="mono nowrap"),
                Td(B(p.nome_comercial), Br(), Span(p.categoria or "-", cls="pequeno texto-mudo")),
                Td(p.fabricante),
                Td(ui.badge(p.status)),
                Td(
                    ui.passos(p),
                    Br(),
                    Span(p.etapa_label or "-", cls="pequeno texto-mudo"),
                )
                if mostrar_fluxo
                else None,
                Td(
                    Span("FDS", cls="badge info") if p.fds else Span("sem FDS", cls="badge neutro")
                ),
                Td(p.atualizado_em.strftime("%d/%m/%Y"), cls="pequeno nowrap"),
            )
        )
    cabecalhos = ["Código", "Produto", "Fabricante", "Status"]
    if mostrar_fluxo:
        cabecalhos.append("Fluxo")
    cabecalhos += ["Docs", "Atualizado"]
    return Div(
        Table(
            Thead(Tr(*[Th(c) for c in cabecalhos])),
            Tbody(*linhas),
            cls="dados",
        ),
        style="overflow-x:auto",
    )


def _barra_filtros(acao: str, termo: str, status: str, categoria: str, com_status: bool = True):
    campos = [
        ui.campo(
            "Buscar",
            "q",
            valor=termo,
            placeholder="nome, fabricante, código ou CAS",
        )
    ]
    if com_status:
        campos.append(
            ui.campo(
                "Status",
                "status",
                valor=status,
                opcoes=[(k, v) for k, v in STATUS.items()],
            )
        )
    campos.append(ui.campo("Categoria", "categoria", valor=categoria, opcoes=CATEGORIAS))
    return Form(
        Div(
            *campos,
            Div(
                Button("Filtrar", cls="btn", type="submit"),
                A("Limpar", href=acao, cls="btn secundario"),
                cls="acao",
            ),
            cls="filtros",
        ),
        method="get",
        action=acao,
    )


def _tabela_eventos(eventos):
    """Histórico de ações. Quando houve troca de status, mostra de onde para onde."""
    if not eventos:
        return ui.vazio("Nenhum evento registrado.")
    return Div(
        Table(
            Thead(
                Tr(Th("Data"), Th("Usuário"), Th("Ação"), Th("Status"), Th("Detalhe"),
                   Th("Produto"))
            ),
            Tbody(
                *[
                    Tr(
                        Td(e.criado_em.strftime("%d/%m/%Y %H:%M"), cls="pequeno nowrap"),
                        Td(
                            e.usuario.nome if e.usuario else "-",
                            Br(),
                            Span(e.usuario.papel_label if e.usuario else "sistema",
                                 cls="pequeno texto-mudo"),
                        ),
                        Td(Span(e.acao, cls="chip")),
                        Td(
                            Span(
                                Span(e.status_anterior_label, cls="badge neutro")
                                if e.status_anterior
                                else None,
                                Span(" → ", cls="texto-mudo") if e.status_anterior else None,
                                ui.badge(e.status_novo),
                                cls="transicao",
                            )
                            if e.status_novo
                            else Span("-", cls="texto-mudo"),
                            cls="nowrap",
                        ),
                        Td(e.detalhe or "-", cls="pequeno"),
                        Td(
                            A(e.produto.codigo_interno, href=f"/produtos/{e.produto_id}", cls="mono")
                            if e.produto
                            else "-"
                        ),
                    )
                    for e in eventos
                ]
            ),
            cls="dados",
        ),
        style="overflow-x:auto",
    )
