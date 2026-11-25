"""Kit Ambiental: tipos de kit, itens e pontos de coleta."""

from fasthtml.common import (
    A,
    B,
    Button,
    Div,
    Form,
    H2,
    Hr,
    Input,
    Label,
    RedirectResponse,
    Response,
    Span,
)

from src import config, services as servicos
from src.database import db_session
from src.models import ItemKit, PAPEIS_KIT, PontoColetaKit, UNIDADES, UNIDADES_ITEM, Usuario
from src.utilitarios import _msg
from src.views import componentes as ui
from src.views.kit_ambiental import _cartao_kit, _grade_itens, _tabela_pontos
from src.web import eu, exigir_papel, rt


def _pode_kit(req) -> bool:
    return servicos.pode_editar_kit(eu(req))


async def _foto_do_form(form, campo: str = "foto") -> tuple[dict | None, str | None]:
    enviado = form.get(campo)
    if enviado is None or not getattr(enviado, "filename", ""):
        return None, None
    conteudo = await enviado.read()
    if not conteudo:
        return None, None
    if len(conteudo) > config.MAX_UPLOAD_BYTES:
        return None, f"A imagem excede o limite de {config.MAX_UPLOAD_MB} MB."
    tipo = (getattr(enviado, "content_type", "") or "").lower()
    if not tipo.startswith("image/"):
        return None, "O arquivo da foto precisa ser uma imagem (JPG, PNG...)."
    return {"conteudo": conteudo, "content_type": tipo}, None


@rt("/kit-ambiental")
def get(req, fabrica: str = "", ok: str = "", erro: str = ""):
    """Kit Ambiental: o que cada kit tem e onde encontrar."""
    usuario = eu(req)
    pode = _pode_kit(req)
    with db_session() as s:
        kits = servicos.listar_kits(s)
        resumo = servicos.resumo_kits(s)
        agrupado = servicos.pontos_por_fabrica(s, fabrica)

    filtro = Form(
        Div(
            ui.campo("Unidade", "fabrica", valor=fabrica, opcoes=UNIDADES),
            Div(
                Button("Filtrar", cls="btn", type="submit"),
                A("Limpar", href="/kit-ambiental", cls="btn secundario"),
                cls="acao",
            ),
            cls="filtros",
        ),
        method="get",
        action="/kit-ambiental",
    )

    aviso = (
        ui.alerta(
            Span(
                B("Composição pendente: "),
                "os kits ",
                ", ".join(k.codigo for k in resumo["sem_composicao"]),
                " ainda não têm itens cadastrados.",
            ),
            "aviso",
        )
        if pode and resumo["sem_composicao"]
        else None
    )

    return ui.pagina(
        "Kit Ambiental",
        ui.alerta(ok, "sucesso") if ok else None,
        ui.alerta(erro, "erro") if erro else None,
        aviso,
        Div(
            Div(
                H2("Tipos de kit"),
                Span("A composição é a mesma em todas as fábricas", cls="direita"),
                cls="card-titulo",
            ),
            Div(*[_cartao_kit(k, pode) for k in kits], cls="kits-grade")
            if kits
            else ui.vazio("Nenhum kit cadastrado ainda.", "▣"),
            cls="card",
        ),
        Div(
            Div(
                H2("Onde encontrar"),
                Span(
                    f"{sum(len(p) for p in agrupado.values())} ponto(s)",
                    cls="direita",
                ),
                cls="card-titulo",
            ),
            filtro,
            Hr(style="border:0;border-top:1px solid var(--cinza-fundo);margin:1rem 0"),
            _tabela_pontos(agrupado, pode=pode),
            cls="card",
        ),
        usuario=usuario,
        subtitulo="O que cada kit de contenção possui, para que serve e onde encontrar",
        acoes=[A("+ Novo tipo de kit", href="/kit-ambiental/novo", cls="btn")]
        if pode
        else None,
    )


@rt("/kit-ambiental/{kid:int}")
def get(req, kid: int, editar: str = "", ok: str = "", erro: str = ""):
    usuario = eu(req)
    pode = _pode_kit(req)
    with db_session() as s:
        kit = servicos.obter_kit(s, kid)
        if not kit:
            return RedirectResponse(
                _msg("/kit-ambiental", "erro", "Kit não encontrado."), status_code=303
            )
        produtos = servicos.buscar_produtos(s, somente_aprovados=True, limite=None)
        opcoes_produto = [
            (str(p.id), f"{p.codigo_interno} - {p.nome_comercial}") for p in produtos
        ]

    agrupado: dict = {}
    for ponto in kit.pontos_ativos:
        agrupado.setdefault(ponto.fabrica, []).append(ponto)

    ficha = Div(
        Div(
            Div(kit.codigo, cls="selo grande"),
            Div(
                Div("Para que serve", cls="rot"),
                Div(kit.utilidade or Span("Ainda não descrito.", cls="texto-mudo"),
                    cls="val"),
                Div("Quando usar", cls="rot", style="margin-top:.8rem"),
                Div(kit.quando_usar or Span("Ainda não descrito.", cls="texto-mudo"),
                    cls="val"),
                cls="txt",
            ),
            cls="kit-topo",
        ),
        cls="card",
    )

    form_editar = (
        Div(
            Div(H2("Dados do kit"), cls="card-titulo"),
            Form(
                Div(
                    ui.campo("Código", "codigo", valor=kit.codigo, obrigatório=True,
                             ajuda="Ex.: KIT A"),
                    ui.campo("Nome", "nome", valor=kit.nome, obrigatório=True),
                    cls="linha-form",
                ),
                ui.campo("Para que serve", "utilidade", valor=kit.utilidade or "",
                         linhas=2),
                ui.campo("Quando usar", "quando_usar", valor=kit.quando_usar or "",
                         linhas=2,
                         ajuda="Em que situação este kit deve ser acionado."),
                Div(
                    Button("Salvar", cls="btn verde", type="submit"),
                    A("Cancelar", href=f"/kit-ambiental/{kit.id}", cls="btn secundario"),
                    Form(
                        Input(type="hidden", name="ativo", value="0"),
                        Button("Arquivar kit", cls="btn vermelho", type="submit"),
                        method="post",
                        action=f"/kit-ambiental/{kit.id}/situacao",
                        style="margin-left:auto",
                    ),
                    cls="barra-acoes",
                ),
                method="post",
                action=f"/kit-ambiental/{kit.id}/editar",
            ),
            cls="card",
        )
        if (pode and editar)
        else None
    )

    form_item = (
        Div(
            Div(H2("Adicionar item ao kit"), cls="card-titulo"),
            Form(
                Div(
                    ui.campo("Item", "nome", obrigatório=True,
                             placeholder="Ex.: Manta absorvente oleofílica"),
                    ui.campo("Quantidade", "quantidade", placeholder="Ex.: 2"),
                    ui.campo("Unidade", "unidade", opcoes=UNIDADES_ITEM),
                    cls="linha-form",
                ),
                ui.campo("Para que serve", "utilidade", linhas=2,
                         ajuda="Uma linha explicando a utilidade do item no kit."),
                Div(
                    ui.campo("Produto químico vinculado", "produto_id",
                             opcoes=opcoes_produto,
                             ajuda="Opcional. Se o item for um produto cadastrado, "
                                   "o kit passa a mostrar o link para a FDS dele."),
                    Label(
                        Span("Foto do item", cls="rot"),
                        Input(type="file", name="foto", accept="image/*"),
                        Span(f"JPG ou PNG, até {config.MAX_UPLOAD_MB} MB.", cls="ajuda"),
                        cls="campo",
                    ),
                    cls="linha-form",
                ),
                Div(Button("Adicionar item", cls="btn verde", type="submit"),
                    cls="barra-acoes"),
                method="post",
                action=f"/kit-ambiental/{kit.id}/itens",
                enctype="multipart/form-data",
            ),
            cls="card",
        )
        if pode
        else None
    )

    form_ponto = (
        Div(
            Div(H2("Adicionar ponto de coleta"), cls="card-titulo"),
            Form(
                Div(
                    ui.campo("Unidade", "fabrica", opcoes=UNIDADES, obrigatório=True),
                    ui.campo("Onde fica", "local", obrigatório=True,
                             placeholder="Ex.: Corredor da expedição, ao lado do extintor"),
                    cls="linha-form",
                ),
                Div(
                    ui.campo("Responsável", "responsavel",
                             placeholder="Quem procurar naquele ponto"),
                    ui.campo("Ramal", "ramal", placeholder="Ex.: 4721"),
                    cls="linha-form",
                ),
                ui.campo("Observações", "observacoes", linhas=2),
                Div(Button("Adicionar ponto", cls="btn", type="submit"),
                    cls="barra-acoes"),
                method="post",
                action=f"/kit-ambiental/{kit.id}/pontos",
            ),
            cls="card",
        )
        if pode
        else None
    )

    lista_pontos = Div(
        Div(
            H2("Onde encontrar este kit"),
            Span(f"{len(kit.pontos_ativos)} ponto(s)", cls="direita"),
            cls="card-titulo",
        ),
        _tabela_pontos(agrupado, mostrar_kit=False, pode=pode)
        if agrupado
        else ui.vazio("Nenhum ponto cadastrado para este kit.", "⌖"),
        cls="card",
    )

    return ui.pagina(
        f"{kit.codigo} - {kit.nome}",
        ui.alerta(ok, "sucesso") if ok else None,
        ui.alerta(erro, "erro") if erro else None,
        ui.alerta("Este kit está arquivado e não aparece na consulta.", "aviso")
        if not kit.ativo
        else None,
        ficha,
        form_editar,
        Div(
            Div(
                H2("O que tem no kit"),
                Span(f"{len(kit.itens_ativos)} item(ns)", cls="direita"),
                cls="card-titulo",
            ),
            _grade_itens(kit, pode),
            cls="card",
        ),
        form_item,
        lista_pontos,
        form_ponto,
        usuario=usuario,
        subtitulo="Composição válida para todas as fábricas",
        acoes=[A("‹ Kits ambientais", href="/kit-ambiental", cls="btn secundario")],
    )


@rt("/kit-ambiental/itens/{iid:int}/foto")
def get(iid: int):
    """Foto do item (aberta, como o resto da consulta)."""
    with db_session() as s:
        item = s.get(ItemKit, iid)
        if not item or not item.foto:
            return Response("Sem foto", status_code=404)
        dados, tipo = item.foto, item.foto_tipo
    return Response(dados, media_type=tipo or "image/jpeg")


# ------------------------------------------------------------ Manutenção
@rt("/kit-ambiental/novo")
def get(req, erro: str = ""):
    barrado = exigir_papel(req, *PAPEIS_KIT)
    if barrado:
        return barrado
    return ui.pagina(
        "Novo tipo de kit",
        ui.alerta(erro, "erro") if erro else None,
        Div(
            Div(H2("Dados do kit"), cls="card-titulo"),
            Form(
                Div(
                    ui.campo("Código", "codigo", obrigatório=True, placeholder="Ex.: KIT A"),
                    ui.campo("Nome", "nome", obrigatório=True,
                             placeholder="Ex.: Kit de contenção para óleos"),
                    cls="linha-form",
                ),
                ui.campo("Para que serve", "utilidade", linhas=2),
                ui.campo("Quando usar", "quando_usar", linhas=2),
                Div(
                    Button("Criar kit", cls="btn verde", type="submit"),
                    A("Cancelar", href="/kit-ambiental", cls="btn secundario"),
                    cls="barra-acoes",
                ),
                method="post",
                action="/kit-ambiental/novo",
            ),
            cls="card",
        ),
        usuario=eu(req),
        subtitulo="Os itens e os pontos de coleta são cadastrados depois",
        acoes=[A("‹ Kits ambientais", href="/kit-ambiental", cls="btn secundario")],
    )


@rt("/kit-ambiental/novo")
async def post(req):
    barrado = exigir_papel(req, *PAPEIS_KIT)
    if barrado:
        return barrado
    form = await req.form()
    dados = {k: (v.strip() if isinstance(v, str) else v) for k, v in form.items()}
    if not dados.get("nome") or not dados.get("codigo"):
        return RedirectResponse(
            _msg("/kit-ambiental/novo", "erro", "Informe o código e o nome do kit."),
            status_code=303,
        )
    with db_session() as s:
        kit = servicos.criar_kit(s, dados, s.get(Usuario, eu(req).id))
        kid = kit.id
    return RedirectResponse(
        _msg(f"/kit-ambiental/{kid}", "ok", "Kit criado. Agora cadastre os itens."),
        status_code=303,
    )


@rt("/kit-ambiental/{kid:int}/editar")
async def post(req, kid: int):
    barrado = exigir_papel(req, *PAPEIS_KIT)
    if barrado:
        return barrado
    form = await req.form()
    dados = {k: (v.strip() if isinstance(v, str) else v) for k, v in form.items()}
    with db_session() as s:
        kit = servicos.obter_kit(s, kid)
        if not kit:
            return RedirectResponse(
                _msg("/kit-ambiental", "erro", "Kit não encontrado."), status_code=303
            )
        servicos.atualizar_kit(s, kit, dados, s.get(Usuario, eu(req).id))
    return RedirectResponse(
        _msg(f"/kit-ambiental/{kid}", "ok", "Dados do kit atualizados."), status_code=303
    )


@rt("/kit-ambiental/{kid:int}/situacao")
async def post(req, kid: int):
    barrado = exigir_papel(req, *PAPEIS_KIT)
    if barrado:
        return barrado
    form = await req.form()
    ativo = (form.get("ativo") or "0") == "1"
    with db_session() as s:
        kit = servicos.obter_kit(s, kid)
        if kit:
            servicos.arquivar_kit(s, kit, s.get(Usuario, eu(req).id), ativo)
    return RedirectResponse(
        _msg(f"/kit-ambiental/{kid}", "ok",
             "Kit restaurado." if ativo else "Kit arquivado."),
        status_code=303,
    )


@rt("/kit-ambiental/{kid:int}/itens")
async def post(req, kid: int):
    barrado = exigir_papel(req, *PAPEIS_KIT)
    if barrado:
        return barrado
    form = await req.form()
    dados = {k: (v.strip() if isinstance(v, str) else v) for k, v in form.items()}
    if not dados.get("nome"):
        return RedirectResponse(
            _msg(f"/kit-ambiental/{kid}", "erro", "Informe o nome do item."),
            status_code=303,
        )
    produto_id = dados.get("produto_id")
    dados["produto_id"] = int(produto_id) if str(produto_id).isdigit() else None
    foto, erro = await _foto_do_form(form)
    if erro:
        return RedirectResponse(_msg(f"/kit-ambiental/{kid}", "erro", erro), status_code=303)
    with db_session() as s:
        kit = servicos.obter_kit(s, kid)
        if not kit:
            return RedirectResponse(
                _msg("/kit-ambiental", "erro", "Kit não encontrado."), status_code=303
            )
        servicos.adicionar_item(s, kit, dados, foto, s.get(Usuario, eu(req).id))
    return RedirectResponse(
        _msg(f"/kit-ambiental/{kid}", "ok", "Item adicionado ao kit."), status_code=303
    )


@rt("/kit-ambiental/itens/{iid:int}/editar")
def get(req, iid: int, erro: str = ""):
    barrado = exigir_papel(req, *PAPEIS_KIT)
    if barrado:
        return barrado
    with db_session() as s:
        item = s.get(ItemKit, iid)
        if not item:
            return RedirectResponse(
                _msg("/kit-ambiental", "erro", "Item não encontrado."), status_code=303
            )
        kid = item.kit_id
        codigo = item.kit.codigo
        produtos = servicos.buscar_produtos(s, somente_aprovados=True, limite=None)
        opcoes_produto = [
            (str(p.id), f"{p.codigo_interno} - {p.nome_comercial}") for p in produtos
        ]
    return ui.pagina(
        f"Editar item - {item.nome}",
        ui.alerta(erro, "erro") if erro else None,
        Div(
            Div(H2(f"Item do {codigo}"), cls="card-titulo"),
            Form(
                Div(
                    ui.campo("Item", "nome", valor=item.nome, obrigatório=True),
                    ui.campo("Quantidade", "quantidade", valor=item.quantidade or ""),
                    ui.campo("Unidade", "unidade", valor=item.unidade or "",
                             opcoes=UNIDADES_ITEM),
                    cls="linha-form",
                ),
                ui.campo("Para que serve", "utilidade", valor=item.utilidade or "",
                         linhas=2),
                Div(
                    ui.campo("Produto químico vinculado", "produto_id",
                             valor=str(item.produto_id or ""), opcoes=opcoes_produto),
                    Label(
                        Span("Trocar a foto", cls="rot"),
                        Input(type="file", name="foto", accept="image/*"),
                        Span("Deixe em branco para manter a foto atual.", cls="ajuda"),
                        cls="campo",
                    ),
                    cls="linha-form",
                ),
                Label(
                    Input(type="checkbox", name="remover_foto", value="1",
                          style="width:auto;margin-right:.4rem"),
                    "Remover a foto atual",
                    cls="pequeno",
                    style="display:block;margin-bottom:1rem",
                ) if item.tem_foto else None,
                Div(
                    Button("Salvar", cls="btn verde", type="submit"),
                    A("Cancelar", href=f"/kit-ambiental/{kid}", cls="btn secundario"),
                    cls="barra-acoes",
                ),
                method="post",
                action=f"/kit-ambiental/itens/{iid}/editar",
                enctype="multipart/form-data",
            ),
            cls="card",
        ),
        usuario=eu(req),
        acoes=[A("‹ Voltar ao kit", href=f"/kit-ambiental/{kid}", cls="btn secundario")],
    )


@rt("/kit-ambiental/itens/{iid:int}/editar")
async def post(req, iid: int):
    barrado = exigir_papel(req, *PAPEIS_KIT)
    if barrado:
        return barrado
    form = await req.form()
    dados = {k: (v.strip() if isinstance(v, str) else v) for k, v in form.items()}
    produto_id = dados.get("produto_id")
    dados["produto_id"] = int(produto_id) if str(produto_id).isdigit() else None
    dados["remover_foto"] = form.get("remover_foto") == "1"
    foto, erro = await _foto_do_form(form)
    if erro:
        return RedirectResponse(
            _msg(f"/kit-ambiental/itens/{iid}/editar", "erro", erro), status_code=303
        )
    with db_session() as s:
        item = s.get(ItemKit, iid)
        if not item:
            return RedirectResponse(
                _msg("/kit-ambiental", "erro", "Item não encontrado."), status_code=303
            )
        kid = item.kit_id
        servicos.atualizar_item(s, item, dados, foto, s.get(Usuario, eu(req).id))
    return RedirectResponse(
        _msg(f"/kit-ambiental/{kid}", "ok", "Item atualizado."), status_code=303
    )


@rt("/kit-ambiental/itens/{iid:int}/remover")
async def post(req, iid: int):
    barrado = exigir_papel(req, *PAPEIS_KIT)
    if barrado:
        return barrado
    with db_session() as s:
        item = s.get(ItemKit, iid)
        if not item:
            return RedirectResponse("/kit-ambiental", status_code=303)
        kid = item.kit_id
        servicos.remover_item(s, item, s.get(Usuario, eu(req).id))
    return RedirectResponse(
        _msg(f"/kit-ambiental/{kid}", "ok", "Item removido."), status_code=303
    )


@rt("/kit-ambiental/{kid:int}/pontos")
async def post(req, kid: int):
    barrado = exigir_papel(req, *PAPEIS_KIT)
    if barrado:
        return barrado
    form = await req.form()
    dados = {k: (v.strip() if isinstance(v, str) else v) for k, v in form.items()}
    if dados.get("fabrica") not in UNIDADES or not dados.get("local"):
        return RedirectResponse(
            _msg(f"/kit-ambiental/{kid}", "erro",
                 "Informe a fábrica e onde o kit fica."),
            status_code=303,
        )
    with db_session() as s:
        kit = servicos.obter_kit(s, kid)
        if not kit:
            return RedirectResponse(
                _msg("/kit-ambiental", "erro", "Kit não encontrado."), status_code=303
            )
        servicos.adicionar_ponto(s, kit, dados, s.get(Usuario, eu(req).id))
    return RedirectResponse(
        _msg(f"/kit-ambiental/{kid}", "ok", "Ponto de coleta adicionado."),
        status_code=303,
    )


@rt("/kit-ambiental/pontos/{pid:int}/remover")
async def post(req, pid: int):
    barrado = exigir_papel(req, *PAPEIS_KIT)
    if barrado:
        return barrado
    with db_session() as s:
        ponto = s.get(PontoColetaKit, pid)
        if not ponto:
            return RedirectResponse("/kit-ambiental", status_code=303)
        kid = ponto.kit_id
        servicos.remover_ponto(s, ponto, s.get(Usuario, eu(req).id))
    return RedirectResponse(
        _msg(f"/kit-ambiental/{kid}", "ok", "Ponto removido."), status_code=303
    )
