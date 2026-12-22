"""Página da FDSR: caixa de envio (só aprovadores) e lista de fichas por unidade."""

from fasthtml.common import (
    A,
    B,
    Button,
    Div,
    Form,
    H2,
    Input,
    Label,
    P,
    Span,
    Table,
    Tbody,
    Td,
    Th,
    Thead,
    Tr,
)

from src import config
from src.models import FDS_VALIDADE_ANOS, UNIDADES
from src.views import componentes as ui
from src.views.fds import _pontos_semaforo


def _caixa_envio_fdsr(unidade_atual: str = ""):
    """Caixa de envio da FDSR: nome do resíduo, unidade e o PDF."""
    return Div(
        Div(
            H2("Enviar FDSR"),
            Span("somente aprovadores", cls="direita"),
            cls="card-titulo",
        ),
        P(
            "Anexe a FDSR em PDF. A validade é de "
            f"{FDS_VALIDADE_ANOS} anos, contados do envio, e o responsável "
            "recebe um aviso por e-mail 6 meses antes do vencimento. Enviar de "
            "novo o mesmo resíduo na mesma unidade substitui a versão anterior.",
            cls="pequeno texto-mudo",
        ),
        Form(
            Div(
                ui.campo("Nome do resíduo", "nome_residuo", obrigatório=True,
                         placeholder="Ex.: Óleo lubrificante usado"),
                ui.campo("Unidade", "unidade", valor=unidade_atual, opcoes=UNIDADES,
                         obrigatório=True),
                cls="linha-form",
            ),
            Label(
                Span("Arquivo da FDSR", Span(" *", cls="obr"), cls="rot"),
                Input(type="file", name="arquivo", accept=".pdf", required=True),
                Span(
                    f"Somente PDF, até {config.MAX_UPLOAD_MB} MB.",
                    cls="ajuda",
                ),
                cls="campo",
            ),
            Div(Button("Enviar FDSR", cls="btn verde", type="submit"), cls="barra-acoes"),
            method="post",
            action="/fdsr/enviar",
            enctype="multipart/form-data",
        ),
        cls="card",
    )


def _lista_fdsr(registros: list, total: int, pode_gerir: bool, unidade: str, pagina_url: dict):
    """Fichas enviadas, com a situação da validade e o botão de baixar."""
    titulo = Div(
        H2("Fichas enviadas"),
        Span(f"{total} ficha(s)" + (f" em {unidade}" if unidade else ""), cls="direita"),
        cls="card-titulo",
    )
    if not registros:
        return Div(
            titulo,
            ui.vazio(
                "Nenhuma FDSR enviada"
                + (f" para {unidade}" if unidade else "")
                + " ainda.",
                "▣",
            ),
            cls="card",
        )

    linhas = []
    for f in registros:
        acoes = [A("Baixar", href=f"/fdsr/{f.id}/arquivo", cls="btn pequeno secundario")]
        if pode_gerir:
            acoes.append(
                Form(
                    Button("Remover", cls="btn pequeno vermelho", type="submit"),
                    method="post",
                    action=f"/fdsr/{f.id}/remover",
                    onsubmit="return confirm('Remover esta FDSR da lista?');",
                    cls="acao-linha",
                )
            )
        linhas.append(
            Tr(
                Td(B(f.nome_residuo)),
                Td(Span(f.unidade, cls="chip fabrica")),
                Td(f.enviado_em.strftime("%d/%m/%Y"), cls="nowrap"),
                Td(
                    _pontos_semaforo(f.situacao, f.situacao_label),
                    Span(
                        f"vence em {f.vencimento.strftime('%d/%m/%Y')}",
                        cls="pequeno texto-mudo",
                        style="display:block",
                    ),
                ),
                Td(Div(*acoes, cls="acoes-usuario")),
            )
        )

    return Div(
        titulo,
        Div(
            Table(
                Thead(Tr(Th("Resíduo"), Th("Unidade"), Th("Enviada em"),
                         Th("Validade"), Th(""))),
                Tbody(*linhas),
                cls="dados",
            ),
            style="overflow-x:auto",
        ),
        cls="card",
    )
