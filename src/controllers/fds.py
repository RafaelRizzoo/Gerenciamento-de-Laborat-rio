"""Consulta de FDS, FDSR e download de documentos."""

from urllib.parse import quote

from fasthtml.common import (
    A,
    B,
    Button,
    Div,
    Form,
    H2,
    P,
    RedirectResponse,
    Response,
    Span,
)

from src import config, services as servicos
from src.database import db_session
from src.models import Documento, Fdsr, STATUS_ABERTOS, UNIDADES, Usuario
from src.utilitarios import _msg
from src.views import componentes as ui
from src.views.fds import _cartao_fds, _filtros_fds
from src.views.fdsr import _caixa_envio_fdsr, _lista_fdsr
from src.web import eu, exigir_login, rt


FDSR_POR_PAGINA = 10


@rt("/fdsr")
def get(req, fabrica: str = "", pagina: int = 1, ok: str = "", erro: str = ""):
    """FDSR: filtro de unidade, descrição da norma e as fichas enviadas.
    A consulta é aberta; o envio é só dos aprovadores."""
    usuario = eu(req)
    if fabrica not in UNIDADES:
        fabrica = ""

    with db_session() as s:
        registros = servicos.listar_fdsr(s, fabrica)
        pode_enviar = servicos.pode_enviar_fdsr(
            s, s.get(Usuario, usuario.id) if usuario else None
        )
        total = len(registros)
        paginas = max(1, -(-total // FDSR_POR_PAGINA))
        pagina = min(max(1, pagina), paginas)
        inicio = (pagina - 1) * FDSR_POR_PAGINA
        visiveis = registros[inicio:inicio + FDSR_POR_PAGINA]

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

        corpo = [
            ui.alerta(ok, "sucesso") if ok else None,
            ui.alerta(erro, "erro") if erro else None,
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
            _caixa_envio_fdsr(fabrica) if pode_enviar else None,
            _lista_fdsr(visiveis, total, pode_enviar, fabrica, {}),
            ui.paginacao(pagina, total, FDSR_POR_PAGINA, "/fdsr",
                         {"fabrica": fabrica}, setas_curtas=True),
        ]

    return ui.pagina(
        "FDSR",
        *corpo,
        usuario=usuario,
        subtitulo="Ficha com Dados de Segurança de Resíduos Químicos",
    )


def _volta_fdsr(tipo: str, texto: str, unidade: str = ""):
    destino = "/fdsr" + (f"?fabrica={quote(unidade)}" if unidade else "")
    return RedirectResponse(_msg(destino, tipo, texto), status_code=303)


@rt("/fdsr/enviar")
async def post(req):
    """Recebe o PDF da FDSR. Só aprovadores."""
    barrado = exigir_login(req)
    if barrado:
        return barrado
    usuario = eu(req)
    form = await req.form()
    unidade = (form.get("unidade") or "").strip()
    enviado = form.get("arquivo")

    with db_session() as s:
        autor = s.get(Usuario, usuario.id)
        if not servicos.pode_enviar_fdsr(s, autor):
            return _volta_fdsr("erro", "Só aprovadores podem enviar FDSR.")
        if enviado is None or not getattr(enviado, "filename", ""):
            return _volta_fdsr("erro", "Selecione o arquivo da FDSR.", unidade)
        conteudo = await enviado.read()
        if len(conteudo) > config.MAX_UPLOAD_BYTES:
            return _volta_fdsr(
                "erro", f"O arquivo excede o limite de {config.MAX_UPLOAD_MB} MB.", unidade
            )
        try:
            fdsr = servicos.enviar_fdsr(
                s,
                form.get("nome_residuo"),
                unidade,
                {"nome": enviado.filename, "content_type": "application/pdf",
                 "conteudo": conteudo},
                autor,
            )
        except ValueError as exc:
            return _volta_fdsr("erro", str(exc), unidade)
        nome, un = fdsr.nome_residuo, fdsr.unidade
    return _volta_fdsr("ok", f"FDSR de \"{nome}\" enviada para {un}.", un)


@rt("/fdsr/{fid:int}/arquivo")
def get(fid: int):
    """Abre o PDF da FDSR (consulta aberta, como as FDS aprovadas)."""
    with db_session() as s:
        fdsr = s.get(Fdsr, fid)
        if fdsr is None or not fdsr.ativo:
            return Response("FDSR não encontrada.", status_code=404)
        conteudo, nome = fdsr.conteudo, fdsr.nome_arquivo
    nome_seguro = nome.replace('"', "").replace("\r", "").replace("\n", "")
    return Response(
        conteudo,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"inline; filename*=UTF-8''{quote(nome_seguro)}"
        },
    )


@rt("/fdsr/{fid:int}/remover")
async def post(req, fid: int):
    barrado = exigir_login(req)
    if barrado:
        return barrado
    usuario = eu(req)
    with db_session() as s:
        autor = s.get(Usuario, usuario.id)
        if not servicos.pode_enviar_fdsr(s, autor):
            return _volta_fdsr("erro", "Só aprovadores podem remover uma FDSR.")
        fdsr = s.get(Fdsr, fid)
        if fdsr is None or not fdsr.ativo:
            return _volta_fdsr("erro", "FDSR não encontrada.")
        un, nome = fdsr.unidade, fdsr.nome_residuo
        servicos.remover_fdsr(s, fdsr, autor)
    return _volta_fdsr("ok", f"FDSR de \"{nome}\" removida da lista.", un)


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
