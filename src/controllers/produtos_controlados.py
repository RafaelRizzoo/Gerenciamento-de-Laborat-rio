"""Produtos sujeitos a controle da Polícia Federal e do Exército."""

from fasthtml.common import (
    A,
    B,
    Br,
    Button,
    Div,
    Form,
    H2,
    Span,
    Table,
    Tbody,
    Td,
    Th,
    Thead,
    Tr,
)

from src import services as servicos
from src.database import db_session
from src.models import ORGAOS_CONTROLADORES
from src.views import componentes as ui
from src.views.fds import _pontos_semaforo
from src.web import eu, rt


@rt("/produtos-controlados")
def get(req, q: str = "", orgao: str = ""):
    """Produtos sujeitos a controle legal, com licença e validade."""
    usuario = eu(req)
    with db_session() as s:
        produtos = servicos.buscar_produtos(
            s, q, somente_aprovados=usuario is None,
            orgao=orgao or "QUALQUER", limite=None,
        )

    vencidas = sum(1 for p in produtos if p.licenca_vencida)

    linhas = []
    for p in produtos:
        for c in p.controles:
            if orgao and c.orgao != orgao:
                continue
            linhas.append(
                Tr(
                    Td(A(p.codigo_interno, href=f"/produtos/{p.id}"), cls="mono nowrap"),
                    Td(B(p.nome_comercial), Br(),
                       Span(p.fabricante, cls="pequeno texto-mudo")),
                    Td(B(c.orgao_label), cls="nowrap"),
                    Td(c.numero_licenca or Span("-", cls="texto-mudo"), cls="mono pequeno"),
                    Td(
                        Span(
                            c.validade_licenca.strftime("%d/%m/%Y"),
                            cls="badge reprovado" if c.vencida else "badge aprovado",
                        )
                        if c.validade_licenca
                        else Span("não informada", cls="texto-mudo pequeno"),
                        cls="nowrap",
                    ),
                    Td(_pontos_semaforo(p.fds_situacao), cls="nowrap"),
                    Td(ui.badge(p.status)),
                )
            )

    busca = Form(
        Div(
            ui.campo("Buscar", "q", valor=q, placeholder="produto, fabricante ou código"),
            ui.campo(
                "Órgão controlador", "orgao", valor=orgao,
                opcoes=[(k, v) for k, v in ORGAOS_CONTROLADORES.items()],
            ),
            Div(
                Button("Filtrar", cls="btn", type="submit"),
                A("Limpar", href="/produtos-controlados", cls="btn secundario"),
                cls="acao",
            ),
            cls="filtros",
        ),
        method="get",
        action="/produtos-controlados",
    )

    return ui.pagina(
        "Produtos Controlados",
        ui.alerta(
            Span(
                B(f"{vencidas} produto(s) com licença vencida. "),
                "Operar com autorização expirada é irregular - renove antes do uso.",
            ),
            "erro",
        )
        if vencidas
        else None,
        Div(busca, cls="card"),
        Div(
            Div(
                H2("Produtos sujeitos a controle legal"),
                Span(f"{len(linhas)} vínculo(s)", cls="direita"),
                cls="card-titulo",
            ),
            Div(
                Table(
                    Thead(
                        Tr(Th("Código"), Th("Produto"), Th("Órgão"), Th("Licença"),
                           Th("Validade"), Th("FDS"), Th("Status"))
                    ),
                    Tbody(*linhas),
                    cls="dados",
                ),
                style="overflow-x:auto",
            )
            if linhas
            else ui.vazio("Nenhum produto controlado encontrado.", "⚿"),
            cls="card",
        ),
        usuario=usuario,
        subtitulo="Polícia Federal, Polícia Civil e Exército Brasileiro",
    )
