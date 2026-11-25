"""Páginas genéricas."""

from fasthtml.common import B, Div, H2, Li, P, Span, Ul

from src.views import componentes as ui


def _em_construcao(titulo: str, subtitulo: str, resumo, itens, tecnico=None,
                   usuario=None, atalhos=None):
    """Molde das páginas cujo escopo já foi definido mas os dados ainda não."""
    return ui.pagina(
        titulo,
        ui.alerta(
            Span(
                B("Área em construção. "),
                "O escopo desta página já está definido (veja abaixo), mas o "
                "cadastro dos dados ainda não foi implementado.",
            ),
            "aviso",
        ),
        Div(
            Div(H2("O que esta área vai conter"), cls="card-titulo"),
            P(resumo),
            Ul(*[Li(t) for t in itens], style="line-height:1.8;margin:0;padding-left:1.2rem"),
            cls="card",
        ),
        Div(
            Div(H2("O que falta no sistema"), cls="card-titulo"),
            Ul(*[Li(t) for t in tecnico],
               style="line-height:1.8;margin:0;padding-left:1.2rem"),
            cls="card",
        )
        if tecnico
        else None,
        Div(*(atalhos or []), cls="barra-acoes") if atalhos else None,
        usuario=usuario,
        subtitulo=subtitulo,
    )
