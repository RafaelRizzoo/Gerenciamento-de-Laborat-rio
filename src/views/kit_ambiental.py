"""Cartões, tabelas e grades do Kit Ambiental."""

from fasthtml.common import (
    A,
    B,
    Button,
    Div,
    Form,
    H3,
    Img,
    P,
    Span,
    Table,
    Tbody,
    Td,
    Th,
    Thead,
    Tr,
)

from src.views import componentes as ui


def _cartao_kit(kit, pode: bool):
    fabricas = kit.fabricas
    return Div(
        Div(
            Div(kit.codigo, cls="selo"),
            Div(
                H3(kit.nome),
                P(kit.utilidade or "Utilidade ainda não descrita.",
                  cls="texto-mudo" if not kit.utilidade else None),
                cls="txt",
            ),
            cls="kit-topo",
        ),
        Div(
            Span(f"{len(kit.itens_ativos)} item(ns)", cls="chip tipo"),
            Span(f"{len(kit.pontos_ativos)} ponto(s) de coleta", cls="chip"),
            *[Span(f, cls="chip fabrica") for f in fabricas],
            Span("composição a definir", cls="chip controlado vencida")
            if kit.sem_composicao
            else None,
            cls="tags",
        ),
        Div(
            A("Ver o que tem no kit", href=f"/kit-ambiental/{kit.id}", cls="btn"),
            A("Editar", href=f"/kit-ambiental/{kit.id}?editar=1", cls="btn secundario")
            if pode
            else None,
            cls="barra-acoes",
        ),
        cls="kit-card",
    )


def _tabela_pontos(agrupado: dict, mostrar_kit: bool = True, pode: bool = False):
    if not agrupado:
        return ui.vazio("Nenhum ponto de coleta cadastrado ainda.", "⌖")
    blocos = []
    for fabrica, pontos in agrupado.items():
        blocos.append(
            Div(
                Div(
                    H3(fabrica),
                    Span(f"{len(pontos)} kit(s)", cls="qtd"),
                    cls="fabrica-titulo",
                ),
                Div(
                    Table(
                        Thead(
                            Tr(
                                Th("Kit") if mostrar_kit else None,
                                Th("Onde fica"),
                                Th("Quem procurar"),
                                Th("Observações"),
                                Th("") if pode else None,
                            )
                        ),
                        Tbody(
                            *[
                                Tr(
                                    Td(
                                        A(p.kit.codigo, href=f"/kit-ambiental/{p.kit_id}",
                                          cls="mono")
                                    ) if mostrar_kit else None,
                                    Td(B(p.local)),
                                    Td(p.contato or Span("-", cls="texto-mudo"),
                                       cls="pequeno"),
                                    Td(p.observacoes or "-", cls="pequeno"),
                                    Td(
                                        Form(
                                            Button("remover", cls="tirar", type="submit"),
                                            method="post",
                                            action=f"/kit-ambiental/pontos/{p.id}/remover",
                                        ),
                                        cls="nowrap",
                                    )
                                    if pode
                                    else None,
                                )
                                for p in pontos
                            ]
                        ),
                        cls="dados",
                    ),
                    style="overflow-x:auto",
                ),
                cls="fabrica-bloco",
            )
        )
    return Div(*blocos, cls="fabricas")


# ------------------------------------------------------------- Detalhe
def _grade_itens(kit, pode: bool):
    itens = kit.itens_ativos
    if not itens:
        return ui.vazio(
            "A composição deste kit ainda não foi cadastrada.", "▣"
        )
    cartoes = []
    for item in itens:
        cartoes.append(
            Div(
                Div(
                    Img(src=f"/kit-ambiental/itens/{item.id}/foto", alt=item.nome)
                    if item.tem_foto
                    else Span("sem foto", cls="sem-foto"),
                    cls="item-foto",
                ),
                Div(
                    Div(
                        B(item.nome),
                        Span(item.quantidade_label, cls="chip versao")
                        if item.quantidade
                        else None,
                        cls="item-nome",
                    ),
                    P(item.utilidade or "Utilidade não descrita.",
                      cls="item-uso" + ("" if item.utilidade else " texto-mudo")),
                    Div(
                        A(
                            f"FDS - {item.produto.nome_comercial}",
                            href=f"/produtos/{item.produto_id}",
                            cls="chip info",
                        )
                        if item.produto_id and item.produto
                        else None,
                        A("editar", href=f"/kit-ambiental/itens/{item.id}/editar",
                          cls="pequeno") if pode else None,
                        Form(
                            Button("remover", cls="tirar", type="submit"),
                            method="post",
                            action=f"/kit-ambiental/itens/{item.id}/remover",
                            style="display:inline",
                        ) if pode else None,
                        cls="item-acoes",
                    ),
                    cls="item-txt",
                ),
                cls="item-kit",
            )
        )
    return Div(*cartoes, cls="itens-kit")
