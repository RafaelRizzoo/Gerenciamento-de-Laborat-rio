"""Recursos e Documentos: biblioteca digital."""

from datetime import date

from fasthtml.common import (
    A,
    B,
    Button,
    Div,
    Form,
    H2,
    H3,
    Hr,
    Input,
    Label,
    P,
    RedirectResponse,
    Response,
    Span,
    Table,
    Tbody,
    Td,
    Th,
    Thead,
    Tr,
)

from src import config, services as servicos
from src.database import db_session
from src.models import (
    DESCRICAO_SECAO,
    ICONE_SECAO,
    Recurso,
    RecursoArquivo,
    SECOES_RECURSO,
    Usuario,
)
from src.utilitarios import _data, _msg
from src.views import componentes as ui
from src.views.recursos import (
    _cartao_recurso,
    _chips_recurso,
    _filtros_recursos,
    _form_recurso,
    _icone_recurso,
)
from src.web import eu, exigir_papel, rt


def _pode_publicar(req) -> bool:
    return servicos.pode_publicar(eu(req))


@rt("/recursos")
def get(req, q: str = "", secao: str = "", grupo: str = "", periodo: str = "",
        ordem: str = "recentes", arquivados: str = "", tudo: str = "",
        ok: str = "", erro: str = ""):
    """Biblioteca de documentos, formulários, normas, treinamentos e links."""
    usuario = eu(req)
    publica = _pode_publicar(req)
    ver_arquivados = bool(arquivados) and publica

    with db_session() as s:
        ind = servicos.indicadores_recursos(s)
        itens = servicos.buscar_recursos(
            s, q, secao, grupo, periodo, ordem, incluir_arquivados=ver_arquivados
        )
        recentes = servicos.buscar_recursos(s, ordem="recentes")[:6]

    filtrando = bool(q or secao or grupo or periodo or ver_arquivados or tudo)

    cartoes_secao = Div(
        *[
            A(
                Div(ICONE_SECAO.get(chave, "▣"), cls="ic"),
                Div(
                    H3(rotulo),
                    P(DESCRICAO_SECAO.get(chave, "")),
                    cls="txt",
                ),
                Span(str(ind["por_secao"].get(chave, 0)), cls="qtd"),
                href=f"/recursos?secao={chave}",
                cls="secao-item",
            )
            for chave, rotulo in SECOES_RECURSO.items()
        ],
        cls="secoes",
    )

    aviso_revisao = (
        ui.alerta(
            Span(
                B(f"{len(ind['revisao_vencida'])} documento(s) com revisão vencida. "),
                "Confira se ainda são a versão válida: ",
                *[
                    A(r.titulo, href=f"/recursos/{r.id}", style="margin-right:.6rem")
                    for r in ind["revisao_vencida"][:5]
                ],
            ),
            "aviso",
        )
        if publica and ind["revisao_vencida"]
        else None
    )

    resumo = Div(
        Span(B(str(ind["total"])), " documentos publicados"),
        Span("•", cls="ponto"),
        Span(B(str(ind["arquivos"])), " arquivos para download"),
        Span("•", cls="ponto"),
        Span(B(str(ind["links"])), " links úteis"),
        cls="resumo-publico",
    )

    if filtrando:
        corpo = Div(
            Div(
                H2("Resultado da pesquisa"),
                Span(f"{len(itens)} documento(s)", cls="direita"),
                cls="card-titulo",
            ),
            Div(*[_cartao_recurso(r) for r in itens], cls="docs")
            if itens
            else ui.vazio("Nenhum documento encontrado com esses filtros.", "⌕"),
            cls="card",
        )
    else:
        corpo = Div(
            Div(
                Div(H2("Categorias"), cls="card-titulo"),
                cartoes_secao,
                resumo,
                cls="card",
            ),
            Div(
                Div(
                    H2("Atualizados recentemente"),
                    A("Ver todos os documentos", href="/recursos?tudo=1", cls="direita"),
                    cls="card-titulo",
                ),
                Div(*[_cartao_recurso(r) for r in recentes], cls="docs")
                if recentes
                else ui.vazio(
                    "A biblioteca ainda não tem documentos publicados.", "▣"
                ),
                cls="card",
            ),
        )

    acoes = []
    if publica:
        acoes.append(A("+ Publicar documento", href="/recursos/novo", cls="btn"))
        acoes.append(
            A(
                "Ver ativos" if ver_arquivados else "Ver arquivados",
                href="/recursos" if ver_arquivados else "/recursos?arquivados=1",
                cls="btn secundario",
            )
        )

    return ui.pagina(
        "Recursos e Documentos",
        ui.alerta(ok, "sucesso") if ok else None,
        ui.alerta(erro, "erro") if erro else None,
        aviso_revisao,
        Div(_filtros_recursos(q, secao, grupo, periodo, ordem, ver_arquivados), cls="card"),
        corpo,
        usuario=usuario,
        subtitulo="Procedimentos, etiquetas, formulários, normas, treinamentos e links úteis",
        acoes=acoes or None,
    )


# --------------------------------------------------------- Detalhe
@rt("/recursos/{rid:int}")
def get(req, rid: int, ok: str = "", erro: str = ""):
    usuario = eu(req)
    publica = _pode_publicar(req)
    with db_session() as s:
        recurso = s.get(Recurso, rid)
        if not recurso:
            return ui.pagina(
                "Documento não encontrado",
                ui.alerta("Este documento não existe ou foi removido.", "erro"),
                usuario=usuario,
                voltar="/recursos",
            )
        atual = recurso.arquivo_atual
        anteriores = recurso.versoes_anteriores

    ficha = Div(
        ui.item_ficha("Categoria", recurso.secao_label),
        ui.item_ficha("Código do documento", recurso.codigo),
        ui.item_ficha("Versão atual", f"v{recurso.versao_atual}"),
        ui.item_ficha(
            "Última revisão",
            recurso.data_revisao.strftime("%d/%m/%Y") if recurso.data_revisao else None,
        ),
        ui.item_ficha(
            "Próxima revisão",
            Span(
                recurso.proxima_revisao.strftime("%d/%m/%Y"),
                Span(" (vencida)", cls="chip controlado vencida")
                if recurso.revisao_vencida
                else None,
            )
            if recurso.proxima_revisao
            else None,
        ),
        ui.item_ficha("Criado em", recurso.criado_em.strftime("%d/%m/%Y")),
        ui.item_ficha(
            "Responsável pela atualização",
            recurso.responsavel.nome if recurso.responsavel else None,
        ),
        ui.item_ficha("Downloads", str(recurso.downloads or 0)),
        ui.item_ficha("Descrição", recurso.descricao, largo=True),
        ui.item_ficha(
            "Palavras-chave",
            Div(
                *[
                    Span(p.strip(), cls="chip")
                    for p in (recurso.palavras_chave or "").split(",")
                    if p.strip()
                ],
                cls="tags",
            )
            if recurso.palavras_chave
            else None,
            largo=True,
        ),
        cls="ficha",
    )

    if recurso.e_link:
        bloco_arquivo = Div(
            Div(H2("Link"), cls="card-titulo"),
            P(A(recurso.url, href=recurso.url, target="_blank", rel="noopener")),
            A("Abrir link", href=recurso.url, target="_blank", rel="noopener", cls="btn"),
            cls="card",
        )
    else:
        bloco_arquivo = Div(
            Div(
                H2("Versão vigente"),
                Span(f"v{recurso.versao_atual}", cls="direita"),
                cls="card-titulo",
            ),
            Div(
                _icone_recurso(recurso),
                Div(
                    Div(atual.nome_arquivo if atual else "-", cls="nome"),
                    Div(
                        f"{recurso.grupo_label} • {recurso.tamanho_legivel} • "
                        f"enviado em {atual.enviado_em.strftime('%d/%m/%Y')}"
                        if atual
                        else "Nenhum arquivo enviado.",
                        cls="meta",
                    ),
                    cls="info",
                ),
                A("Baixar", href=f"/recursos/{recurso.id}/arquivo", cls="btn"),
                cls="doc",
            )
            if atual
            else ui.vazio("Nenhum arquivo enviado para este item.", "▣"),
            cls="card",
        )

    historico = Div(
        Div(
            H2("Histórico de versões"),
            Span(f"{len(recurso.arquivos)} versão(ões)", cls="direita"),
            cls="card-titulo",
        ),
        Div(
            Table(
                Thead(
                    Tr(Th("Versão"), Th("Arquivo"), Th("Revisão"), Th("Responsável"),
                       Th("Enviado em"), Th("Alterações"), Th(""))
                ),
                Tbody(
                    *[
                        Tr(
                            Td(f"v{a.versao}", cls="mono nowrap"),
                            Td(a.nome_arquivo, cls="pequeno"),
                            Td(
                                a.data_revisao.strftime("%d/%m/%Y") if a.data_revisao else "-",
                                cls="pequeno nowrap",
                            ),
                            Td(a.enviado_por.nome if a.enviado_por else "-", cls="pequeno"),
                            Td(a.enviado_em.strftime("%d/%m/%Y %H:%M"), cls="pequeno nowrap"),
                            Td(a.notas or "-", cls="pequeno"),
                            Td(
                                A("Baixar", href=f"/recursos/arquivo/{a.id}",
                                  cls="btn pequeno secundario")
                            ),
                        )
                        for a in recurso.arquivos
                    ]
                ),
                cls="dados",
            ),
            style="overflow-x:auto",
        )
        if recurso.arquivos
        else ui.vazio("Sem versões registradas.", "⏱"),
        cls="card",
    )

    painel_gestao = None
    if publica:
        form_versao = (
            Form(
                P(
                    "Ao enviar um arquivo novo, a versão atual passa a ser a "
                    f"v{(recurso.versao_atual or 0) + 1} e a anterior continua "
                    "disponível no histórico.",
                    cls="pequeno texto-mudo",
                ),
                Label(
                    Span("Arquivo da nova versão", Span(" *", cls="obr"), cls="rot"),
                    Input(type="file", name="arquivo", required=True),
                    cls="campo",
                ),
                ui.campo("Data da revisão", "data_revisao", "date",
                         date.today().isoformat()),
                ui.campo("O que mudou nesta versão", "notas", linhas=2,
                         placeholder="Ex.: atualização do item 7 - armazenamento"),
                Button("Publicar nova versão", cls="btn verde", type="submit"),
                method="post",
                action=f"/recursos/{recurso.id}/versao",
                enctype="multipart/form-data",
            )
            if not recurso.e_link
            else P(
                "Itens do tipo link não têm versões de arquivo. Use 'Editar' para "
                "trocar o endereço.",
                cls="pequeno texto-mudo",
            )
        )
        painel_gestao = Div(
            Div(H2("Gestão do documento"), cls="card-titulo"),
            Div(
                A("Editar dados", href=f"/recursos/{recurso.id}/editar",
                  cls="btn secundario"),
                Form(
                    Button(
                        "Restaurar" if not recurso.ativo else "Arquivar",
                        cls="btn secundario" if not recurso.ativo else "btn vermelho",
                        type="submit",
                    ),
                    Input(type="hidden", name="ativo", value="1" if not recurso.ativo else "0"),
                    method="post",
                    action=f"/recursos/{recurso.id}/situacao",
                    style="display:inline",
                ),
                cls="barra-acoes",
            ),
            Hr(style="border:0;border-top:1px solid var(--cinza-fundo);margin:1.1rem 0"),
            H3("Nova versão"),
            form_versao,
            cls="card",
        )

    return ui.pagina(
        recurso.titulo,
        ui.alerta(ok, "sucesso") if ok else None,
        ui.alerta(erro, "erro") if erro else None,
        ui.alerta("Este documento está arquivado e não aparece na busca.", "aviso")
        if not recurso.ativo
        else None,
        Div(
            Div(
                Div(Div(H2("Ficha do documento"), cls="card-titulo"), ficha, cls="card"),
                bloco_arquivo,
                historico,
            ),
            Div(
                Div(
                    Div(H2("Identificação"), cls="card-titulo"),
                    _chips_recurso(recurso),
                    P(
                        "Consulta e download liberados a todos os colaboradores.",
                        cls="pequeno texto-mudo",
                        style="margin-top:.8rem",
                    ),
                    cls="card",
                ),
                painel_gestao,
            ),
            cls="grade",
            style="grid-template-columns:minmax(0,1.7fr) minmax(280px,1fr)",
        ),
        usuario=usuario,
        subtitulo=f"{recurso.secao_label} • versão {recurso.versao_atual}",
        acoes=[A("‹ Biblioteca", href="/recursos", cls="btn secundario")],
    )


# --------------------------------------------------------- Downloads
def _entregar(conteudo, nome, tipo):
    return Response(
        conteudo,
        media_type=tipo or "application/octet-stream",
        headers={"Content-Disposition": f'inline; filename="{nome}"'},
    )


@rt("/recursos/{rid:int}/arquivo")
def get(rid: int):
    """Baixa a versão vigente. Aberto a qualquer colaborador."""
    with db_session() as s:
        recurso = s.get(Recurso, rid)
        if not recurso:
            return Response("Documento não encontrado", status_code=404)
        if recurso.e_link and recurso.url:
            return RedirectResponse(recurso.url, status_code=303)
        atual = recurso.arquivo_atual
        if not atual:
            return Response("Este documento não tem arquivo anexado.", status_code=404)
        servicos.registrar_download(s, recurso)
        dados = (atual.conteudo, atual.nome_arquivo, atual.content_type)
    return _entregar(*dados)


@rt("/recursos/arquivo/{aid:int}")
def get(aid: int):
    """Baixa uma versão específica do histórico."""
    with db_session() as s:
        arquivo = s.get(RecursoArquivo, aid)
        if not arquivo:
            return Response("Versão não encontrada", status_code=404)
        dados = (arquivo.conteudo, arquivo.nome_arquivo, arquivo.content_type)
    return _entregar(*dados)


@rt("/recursos/novo")
def get(req, erro: str = ""):
    barrado = exigir_papel(req, *servicos.PAPEIS_BIBLIOTECA)
    if barrado:
        return barrado
    return ui.pagina(
        "Publicar documento",
        ui.alerta(erro, "erro") if erro else None,
        Div(
            Div(H2("Novo item da biblioteca"), cls="card-titulo"),
            _form_recurso(),
            cls="card",
        ),
        usuario=eu(req),
        subtitulo="O documento fica disponível para consulta de todos os colaboradores",
        acoes=[A("‹ Biblioteca", href="/recursos", cls="btn secundario")],
    )


async def _arquivo_do_form(form) -> tuple[dict | None, str | None]:
    enviado = form.get("arquivo")
    if enviado is None or not getattr(enviado, "filename", ""):
        return None, None
    conteudo = await enviado.read()
    if not conteudo:
        return None, None
    if len(conteudo) > config.MAX_UPLOAD_BYTES:
        return None, f"O arquivo excede o limite de {config.MAX_UPLOAD_MB} MB."
    return {
        "nome": enviado.filename,
        "content_type": getattr(enviado, "content_type", None),
        "conteudo": conteudo,
    }, None


def _dados_do_form(form) -> dict:
    return {
        "secao": (form.get("secao") or "").strip(),
        "titulo": (form.get("titulo") or "").strip(),
        "codigo": (form.get("codigo") or "").strip(),
        "descricao": (form.get("descricao") or "").strip(),
        "palavras_chave": (form.get("palavras_chave") or "").strip(),
        "tipo_midia": (form.get("tipo_midia") or "ARQUIVO").strip(),
        "url": (form.get("url") or "").strip(),
        "data_revisao": _data(form.get("data_revisao")),
        "proxima_revisao": _data(form.get("proxima_revisao")),
        "notas": (form.get("notas") or "").strip(),
    }


@rt("/recursos/novo")
async def post(req):
    barrado = exigir_papel(req, *servicos.PAPEIS_BIBLIOTECA)
    if barrado:
        return barrado
    usuario = eu(req)
    form = await req.form()
    dados = _dados_do_form(form)

    if not dados["titulo"] or dados["secao"] not in SECOES_RECURSO:
        return RedirectResponse(
            _msg("/recursos/novo", "erro", "Informe o título e a categoria."),
            status_code=303,
        )

    arquivo, erro = await _arquivo_do_form(form)
    if erro:
        return RedirectResponse(_msg("/recursos/novo", "erro", erro), status_code=303)

    if dados["tipo_midia"] == "LINK":
        if not dados["url"]:
            return RedirectResponse(
                _msg("/recursos/novo", "erro",
                     "Informe o endereço (URL) do link externo."),
                status_code=303,
            )
        arquivo = None
    elif arquivo is None:
        return RedirectResponse(
            _msg("/recursos/novo", "erro",
                 "Selecione o arquivo do documento (ou mude o tipo para 'Link externo')."),
            status_code=303,
        )

    with db_session() as s:
        recurso = servicos.criar_recurso(s, dados, s.get(Usuario, usuario.id), arquivo)
        rid = recurso.id
    return RedirectResponse(
        _msg(f"/recursos/{rid}", "ok", "Documento publicado na biblioteca."),
        status_code=303,
    )


@rt("/recursos/{rid:int}/editar")
def get(req, rid: int, erro: str = ""):
    barrado = exigir_papel(req, *servicos.PAPEIS_BIBLIOTECA)
    if barrado:
        return barrado
    with db_session() as s:
        recurso = s.get(Recurso, rid)
    if not recurso:
        return RedirectResponse(
            _msg("/recursos", "erro", "Documento não encontrado."), status_code=303
        )
    return ui.pagina(
        f"Editar: {recurso.titulo}",
        ui.alerta(erro, "erro") if erro else None,
        ui.alerta(
            "Alterar os dados aqui não cria versão nova. Para substituir o arquivo, "
            "use 'Publicar nova versão' na página do documento.",
            "info",
        ),
        Div(
            Div(H2("Dados do documento"), cls="card-titulo"),
            _form_recurso(recurso),
            cls="card",
        ),
        usuario=eu(req),
        subtitulo=recurso.secao_label,
        acoes=[A("‹ Voltar ao documento", href=f"/recursos/{rid}", cls="btn secundario")],
    )


@rt("/recursos/{rid:int}/editar")
async def post(req, rid: int):
    barrado = exigir_papel(req, *servicos.PAPEIS_BIBLIOTECA)
    if barrado:
        return barrado
    usuario = eu(req)
    form = await req.form()
    dados = _dados_do_form(form)
    if not dados["titulo"]:
        return RedirectResponse(
            _msg(f"/recursos/{rid}/editar", "erro", "O título é obrigatório."),
            status_code=303,
        )
    with db_session() as s:
        recurso = s.get(Recurso, rid)
        if not recurso:
            return RedirectResponse(
                _msg("/recursos", "erro", "Documento não encontrado."), status_code=303
            )
        servicos.atualizar_recurso(s, recurso, dados, s.get(Usuario, usuario.id))
    return RedirectResponse(
        _msg(f"/recursos/{rid}", "ok", "Dados atualizados."), status_code=303
    )


@rt("/recursos/{rid:int}/versao")
async def post(req, rid: int):
    barrado = exigir_papel(req, *servicos.PAPEIS_BIBLIOTECA)
    if barrado:
        return barrado
    usuario = eu(req)
    form = await req.form()
    arquivo, erro = await _arquivo_do_form(form)
    if erro or arquivo is None:
        return RedirectResponse(
            _msg(f"/recursos/{rid}", "erro", erro or "Selecione o arquivo da nova versão."),
            status_code=303,
        )
    with db_session() as s:
        recurso = s.get(Recurso, rid)
        if not recurso:
            return RedirectResponse(
                _msg("/recursos", "erro", "Documento não encontrado."), status_code=303
            )
        servicos.publicar_versao(
            s,
            recurso,
            arquivo,
            s.get(Usuario, usuario.id),
            data_revisao=_data(form.get("data_revisao")) or date.today(),
            notas=(form.get("notas") or "").strip() or None,
        )
        nova = recurso.versao_atual
    return RedirectResponse(
        _msg(f"/recursos/{rid}", "ok", f"Versão v{nova} publicada."), status_code=303
    )


@rt("/recursos/{rid:int}/situacao")
async def post(req, rid: int):
    barrado = exigir_papel(req, *servicos.PAPEIS_BIBLIOTECA)
    if barrado:
        return barrado
    usuario = eu(req)
    form = await req.form()
    ativo = (form.get("ativo") or "0") == "1"
    with db_session() as s:
        recurso = s.get(Recurso, rid)
        if not recurso:
            return RedirectResponse(
                _msg("/recursos", "erro", "Documento não encontrado."), status_code=303
            )
        servicos.arquivar_recurso(s, recurso, s.get(Usuario, usuario.id), ativo)
    return RedirectResponse(
        _msg(f"/recursos/{rid}", "ok",
             "Documento restaurado." if ativo else "Documento arquivado."),
        status_code=303,
    )
