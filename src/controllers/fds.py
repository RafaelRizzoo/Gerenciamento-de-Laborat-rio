"""Consulta de FDS, FDSR e download de documentos."""

from fasthtml.common import A, B, Button, Div, Form, H2, P, Response, Span

from src import services as servicos
from src.database import db_session
from src.models import Documento, STATUS_ABERTOS, UNIDADES
from src.views import componentes as ui
from src.views.fds import _cartao_fds, _filtros_fds
from src.web import eu, rt


@rt("/fdsr")
def get(req, fabrica: str = ""):
    """FDSR: filtro de unidade e a descrição da norma, só para consulta."""
    usuario = eu(req)
    if fabrica not in UNIDADES:
        fabrica = ""

    filtro = Form(
        Div(
            ui.campo("Unidade", "fabrica", valor=fabrica, opcoes=UNIDADES),
            Div(
                Button("Filtrar", cls="btn", type="submit"),
                A("Limpar", href="/fdsr", cls="btn secundario"),
                cls="acao",
            ),
            cls="filtros",
        ),
        method="get",
        action="/fdsr",
    )

    return ui.pagina(
        "FDSR",
        Div(filtro, cls="card"),
        Div(
            Div(
                H2("Descrição da norma"),
                Span(f"Unidade: {fabrica}", cls="direita") if fabrica else None,
                cls="card-titulo",
            ),
            P(
                "A FDSR é um documento que apresenta informações sobre os riscos "
                "dos resíduos químicos, orientando sobre seu manuseio, "
                "armazenamento, transporte, medidas de segurança e procedimentos "
                "de emergência, visando à proteção da saúde humana e do meio "
                "ambiente."
            ),
            P(B("Referência normativa: "), "ABNT NBR 16725:2023."),
            P(
                B("Trecho de referência da norma: "),
                "A FDSR deve apresentar informações sobre os perigos dos resíduos "
                "químicos e recomendações de segurança relacionadas ao transporte, "
                "manuseio, armazenamento e procedimentos de emergência.",
            ),
            cls="card",
        ),
        usuario=usuario,
        subtitulo="Ficha com Dados de Segurança de Resíduos Químicos",
    )


FDS_POR_PAGINA = 10


@rt("/fds")
def get(req, q: str = "", fabrica: str = "", area: str = "", tipo_produto: str = "",
        orgao: str = "", situacao: str = "", pagina: int = 1, solicitante: str = ""):
    """Repositório único de consulta das Fichas de Dados de Segurança."""
    usuario = eu(req)
    with db_session() as s:
        solicitantes = servicos.solicitantes_com_fds(s)
        produtos = servicos.buscar_produtos(
            s, q, somente_aprovados=True, fabrica=fabrica, area=area,
            tipo_produto=tipo_produto, orgao=orgao,
            solicitante_id=int(solicitante) if solicitante.isdigit() else None,
            limite=None,
        )
        produtos = servicos.filtrar_por_situacao_fds(produtos, situacao)
        # O que exige acao aparece primeiro: vencidas, depois a vencer.
        ordem = {"VENCIDA": 0, "PROXIMA": 1, "SEM_FDS": 2, "VIGENTE": 3}
        produtos.sort(key=lambda p: (ordem.get(p.fds_situacao, 9), p.nome_comercial))
        ind = servicos.indicadores(s)

    # Os mesmos três cartões da página inicial, para a leitura ser a mesma
    # em todo o sistema.
    pendentes = sum(ind["por_status"].get(e, 0) for e in STATUS_ABERTOS)
    painel = Div(
        A(
            Div("Produtos Aprovados", cls="rotulo"),
            Div(str(ind["por_status"].get("APROVADO", 0)), cls="valor"),
            Div("liberados para uso", cls="nota"),
            href="/produtos",
            cls="kpi-inicio verde",
        ),
        A(
            Div("Produtos Pendentes", cls="rotulo"),
            Div(str(pendentes), cls="valor"),
            Div("em análise pelas áreas", cls="nota"),
            href="/aprovacoes",
            cls="kpi-inicio ambar",
        ),
        A(
            Div("Produtos Reprovados", cls="rotulo"),
            Div(str(ind["por_status"].get("REPROVADO", 0)), cls="valor"),
            Div("não liberados", cls="nota"),
            href="/historico?status=REPROVADO",
            cls="kpi-inicio vermelho",
        ),
        cls="painel-inicio",
    )

    # 10 por página: acima disso a tela vira um rolar sem fim.
    total = len(produtos)
    paginas = max(1, -(-total // FDS_POR_PAGINA))
    pagina = min(max(1, pagina), paginas)
    inicio = (pagina - 1) * FDS_POR_PAGINA
    visiveis = produtos[inicio:inicio + FDS_POR_PAGINA]
    cartoes = [_cartao_fds(p) for p in visiveis]
    navegacao = ui.paginacao(
        pagina, total, FDS_POR_PAGINA, "/fds",
        {"q": q, "fabrica": fabrica, "area": area, "tipo_produto": tipo_produto,
         "orgao": orgao, "situacao": situacao, "solicitante": solicitante},
        setas_curtas=True,
    )

    return ui.pagina(
        "Fichas de Dados de Segurança",
        painel,
        Div(
            _filtros_fds(q, fabrica, area, tipo_produto, orgao, situacao,
                         solicitante, solicitantes),
            cls="card",
        ),
        H2("Resultado da consulta", cls="titulo-resultado"),
        *(cartoes if cartoes else [Div(ui.vazio("Nenhuma FDS encontrada com esses filtros.", "▣"), cls="card")]),
        navegacao,
        usuario=usuario,
        subtitulo="Repositório único de consulta dos produtos químicos aprovados",
    )


@rt("/documentos/{did}")
def get(req, did: int):
    """Download aberto. Sem login, apenas FDS e Ficha de Emergência de
    produtos APROVADOS podem ser baixadas."""
    publico = eu(req) is None
    with db_session() as s:
        doc = s.get(Documento, did)
        if not doc:
            return Response("Documento não encontrado", status_code=404)
        if publico and (
            doc.tipo not in ("FDS", "FICHA_EMERGENCIA")
            or not doc.produto.disponivel_publico
        ):
            return Response(
                "Documento disponível apenas para usuários autenticados.", status_code=403
            )
        conteudo, nome, tipo = doc.conteudo, doc.nome_arquivo, doc.content_type
    return Response(
        conteudo,
        media_type=tipo or "application/octet-stream",
        headers={"Content-Disposition": f'inline; filename="{nome}"'},
    )
