"""Cartão, semáforo e filtros da consulta de FDS."""

from fasthtml.common import A, Button, Div, Form, H3, I, Span

from src.models import (
    AREAS_POR_UNIDADE,
    ORGAOS_CONTROLADORES,
    SITUACOES_FDS,
    SITUACOES_FDS_FILTRO,
    SITUACOES_FDS_TELA,
    TIPOS_PRODUTO,
    UNIDADES,
)
from src.views import componentes as ui


def _pontos_semaforo(situacao: str, texto: str | None = None):
    """Bolinha colorida + rótulo da situação da FDS."""
    classe = situacao.lower().replace("_", "-")
    return Span(
        I(cls="ponto"),
        texto or SITUACOES_FDS.get(situacao, situacao),
        cls=f"semaforo {classe}",
    )


def _cartao_fds(produto, publico: bool = False):
    """Um produto na página de FDS: identificação, situação e documentos."""
    situacao = produto.fds_situacao
    fds = produto.fds
    # Só o PDF da FDS vigente aparece aqui; a Ficha de Emergência fica na
    # "Ver ficha completa".
    docs = [fds] if fds else []

    if fds:
        # A validade conta da aprovação no sistema (3 anos).
        data_validade = produto.fds_vencimento
        venc = data_validade.strftime("%d/%m/%Y") if data_validade else "-"
        dias = produto.fds_dias_restantes
        if dias is None:
            prazo = "validade começa na aprovação"
        elif situacao == "VENCIDA":
            prazo = f"venceu em {venc} ({abs(dias)} dias atrás)"
        elif situacao == "PROXIMA":
            prazo = f"vence em {venc} (faltam {dias} dias)"
        else:
            prazo = f"válida até {venc}"
        revisao = (
            f"aprovada em {produto.data_aprovacao.strftime('%d/%m/%Y')}"
            if produto.data_aprovacao
            else "aguardando aprovação"
        )
        linha_prazo = Div(
            Span(f"v{fds.versao}", cls="chip versao"),
            Span(revisao, cls="pequeno texto-mudo"),
            Span("·", cls="pequeno texto-mudo"),
            Span(prazo, cls="pequeno texto-mudo"),
            cls="fds-prazo",
        )
    else:
        linha_prazo = Div(
            Span("Nenhuma FDS anexada a este produto.", cls="pequeno texto-mudo"),
            cls="fds-prazo",
        )

    etiquetas = []
    for nome in produto.fabricas_nomes:
        etiquetas.append(Span(nome, cls="chip fabrica"))
    if produto.tipo_produto:
        etiquetas.append(Span(produto.tipo_produto, cls="chip tipo"))
    for risco in produto.riscos_nomes:
        etiquetas.append(Span(risco, cls="chip risco"))
    for controle in produto.controles:
        etiquetas.append(
            Span(
                controle.orgao_label,
                cls="chip controlado" + (" vencida" if controle.vencida else ""),
                title=(
                    f"Licença {controle.numero_licenca or 'sem número'}"
                    + (
                        f" - válida até {controle.validade_licenca.strftime('%d/%m/%Y')}"
                        if controle.validade_licenca
                        else ""
                    )
                ),
            )
        )

    return Div(
        Div(
            Div(
                H3(produto.nome_comercial),
                Div(
                    Span(produto.codigo_interno, cls="mono"),
                    Span("·", cls="sep"),
                    Span(produto.fabricante),
                    Span("·", cls="sep"),
                    Span(produto.categoria or "sem categoria"),
                    cls="fds-sub",
                ),
                cls="fds-ident",
            ),
            _pontos_semaforo(situacao, SITUACOES_FDS_TELA.get(situacao)),
            cls="fds-topo",
        ),
        Div(*etiquetas, cls="fds-etiquetas") if etiquetas else None,
        linha_prazo,
        Div(*[ui.cartao_documento(d) for d in docs], cls="docs") if docs else None,
        Div(
            A("Ver ficha completa", href=f"/produtos/{produto.id}", cls="btn pequeno secundario"),
            cls="fds-acoes",
        ),
        cls="card cartao-fds",
    )


def _filtros_fds(q, fabrica, area, tipo_produto, orgao, situacao, solicitante="",
                 solicitantes=()):
    return Form(
        Div(
            ui.campo(
                "Buscar", "q", valor=q,
                placeholder="produto, nome técnico, fabricante, código ou CAS",
            ),
            ui.campo("Unidade", "fabrica", valor=fabrica, opcoes=UNIDADES),
            ui.campo("Área", "area", valor=area, grupos=AREAS_POR_UNIDADE),
            ui.campo(
                "Solicitante", "solicitante", valor=solicitante,
                opcoes=list(solicitantes),
            ),
            ui.campo("Tipo de produto", "tipo_produto", valor=tipo_produto, opcoes=TIPOS_PRODUTO),
            ui.campo(
                "Produto controlado", "orgao", valor=orgao,
                opcoes=[("QUALQUER", "Qualquer órgão")]
                + [(k, v) for k, v in ORGAOS_CONTROLADORES.items()],
            ),
            ui.campo(
                "Situação da FDS", "situacao", valor=situacao,
                opcoes=[(k, v) for k, v in SITUACOES_FDS_FILTRO.items()],
            ),
            Div(
                Button("Filtrar", cls="btn", type="submit"),
                A("Limpar", href="/fds", cls="btn secundario"),
                cls="acao",
            ),
            cls="filtros filtros-linha",
        ),
        method="get",
        action="/fds",
    )
