"""Minhas solicitações, fila de aprovação e aprovadores por área."""

from fasthtml.common import A, B, Button, Div, Form, H2, P, RedirectResponse, Span
from sqlalchemy import desc, select

from src import services as servicos
from src.database import db_session
from src.models import (
    FLUXO_APROVACAO,
    Produto,
    STATUS,
    STATUS_ABERTOS,
    UNIDADES,
    Usuario,
)
from src.utilitarios import _data, _msg
from src.views import componentes as ui
from src.views.aprovacoes import _gaveta_novo_aprovador, _tabela_solicitacoes
from src.views.listagens import _tabela_produtos
from src.web import eu, exigir_login, exigir_papel, pend, rt


@rt("/minhas")
def get(req):
    barrado = exigir_login(req)
    if barrado:
        return barrado
    usuario = eu(req)
    with db_session() as s:
        produtos = list(
            s.scalars(
                select(Produto)
                .where(Produto.solicitante_id == usuario.id)
                .order_by(desc(Produto.criado_em))
            ).unique()
        )
    return ui.pagina(
        "Minhas solicitações",
        Div(_tabela_produtos(produtos), cls="card"),
        usuario=usuario,
        ativo="/minhas",
        subtitulo=f"{len(produtos)} solicitação(ões) enviada(s) por você",
        acoes=[A("+ Nova solicitação", href="/solicitacoes/nova", cls="btn")],
        pendencias=pend(req),
    )


@rt("/produtos/{pid:int}/tecnico-seguranca")
async def post(req, pid: int):
    """Administrador passa a análise de Segurança para outro técnico."""
    barrado = exigir_papel(req, "ADMIN")
    if barrado:
        return barrado
    usuario = eu(req)
    form = await req.form()
    try:
        novo_id = int(form.get("tecnico_id") or 0)
    except ValueError:
        novo_id = 0
    with db_session() as s:
        produto = s.get(Produto, pid)
        novo = s.get(Usuario, novo_id) if novo_id else None
        if not produto or not novo:
            return RedirectResponse(
                _msg(f"/produtos/{pid}", "erro", "Escolha um técnico válido."),
                status_code=303,
            )
        try:
            servicos.trocar_tecnico_seguranca(s, produto, novo, s.get(Usuario, usuario.id))
        except ValueError as exc:
            return RedirectResponse(_msg(f"/produtos/{pid}", "erro", str(exc)),
                                    status_code=303)
    return RedirectResponse(
        _msg(f"/produtos/{pid}", "ok", f"Técnico de Segurança alterado para {novo.nome}."),
        status_code=303,
    )


@rt("/aprovacoes")
def get(req, sess, status: str = "", fabrica: str = "",
        de: str = "", ate: str = "", q: str = "", ok: str = "", erro: str = ""):
    """Gestão do fluxo de aprovação. Exige login."""
    barrado = exigir_login(req)
    if barrado:
        return barrado
    usuario = eu(req)

    with db_session() as s:
        # Todo aprovador vê as solicitações abertas e age só na sua etapa. A
        # exceção é o técnico de Segurança: ele não vê as solicitações que
        # foram para o colega de outra área.
        u_fila = s.get(Usuario, usuario.id)
        produtos = [
            p for p in servicos.buscar_produtos(
                s, q, status=status, fabrica=fabrica,
                data_de=_data(de), data_ate=_data(ate),
                somente_abertas=not status,
                limite=None,
            )
            if servicos.visivel_na_fila(s, u_fila, p)
        ]
        contagem = {
            chave: sum(1 for p in produtos if p.status == chave)
            for chave in STATUS_ABERTOS
        }
        u_atual = s.get(Usuario, usuario.id)
        areas_usuario = servicos.areas_do_usuario(s, u_atual)
        minhas = sum(
            1 for p in produtos
            if any(p.aguarda_usuario(a, usuario.id) for a in areas_usuario)
        )
        # Quem pode cadastrar aprovador (gaveta lateral): Admin e Aprovador
        # Final cuidam de todas as áreas; um aprovador cuida apenas da própria.
        areas_geridas = servicos.areas_gerenciaveis(s, u_atual)
        gerencia = bool(areas_geridas)

    painel = Div(
        A(
            Div(str(minhas), cls="valor"),
            Div("Aguardando você", cls="rotulo"),
            href="/aprovacoes",
            cls="kpi-fds destaque",
        ),
        A(
            Div(str(contagem.get("PENDENTE", 0)), cls="valor"),
            Div("Pendentes - ninguém analisou", cls="rotulo"),
            href="/aprovacoes?status=PENDENTE",
            cls="kpi-fds",
        ),
        A(
            Div(str(contagem.get("EM_ANALISE", 0)), cls="valor"),
            Div("Em análise", cls="rotulo"),
            href="/aprovacoes?status=EM_ANALISE",
            cls="kpi-fds",
        ),
        cls="painel-fds",
    )

    filtros = Form(
        Div(
            ui.campo("Buscar", "q", valor=q, placeholder="produto, fabricante ou código"),
            ui.campo("Status", "status", valor=status,
                     opcoes=[(k, STATUS[k]) for k in
                             ("PENDENTE", "EM_ANALISE",
                              "APROVADO", "REPROVADO")]),
            ui.campo("Unidade", "fabrica", valor=fabrica, opcoes=UNIDADES),
            ui.campo("Data inicial", "de", tipo="date", valor=de),
            ui.campo("Data final", "ate", tipo="date", valor=ate),
            Div(
                Button("Filtrar", cls="btn", type="submit"),
                A("Limpar", href="/aprovacoes", cls="btn secundario"),
                cls="acao",
            ),
            cls="filtros",
        ),
        method="get",
        action="/aprovacoes",
    )

    # A senha provisória aparece uma única vez, para quem acabou de cadastrar.
    criado = sess.pop("senha_nova", None)
    aviso_senha = (
        Div(
            Div(H2("Acesso criado"), cls="card-titulo"),
            P(
                B(criado["nome"]), " já pode entrar no sistema. Passe estes dados "
                "para a pessoa — a senha aparece só desta vez.",
            ),
            Div(
                Div(Div("E-mail", cls="rot"), Div(criado["email"], cls="val mono"),
                    cls="item"),
                Div(Div("Senha provisória", cls="rot"),
                    Div(criado["senha"], cls="val mono senha-nova"), cls="item"),
                cls="ficha",
            ),
            P(
                "No primeiro acesso o sistema pede para ela trocar por uma senha "
                "própria. O aviso também ficou registrado em ",
                A("Notificações", href="/notificacoes"),
                ", e vai por e-mail assim que o servidor da Tenaris estiver "
                "configurado.",
                cls="pequeno texto-mudo",
            ),
            cls="card destaque-senha",
        )
        if criado and criado.get("senha")
        else None
    )

    return ui.pagina(
        "Aprovações",
        ui.alerta(ok, "sucesso") if ok else None,
        ui.alerta(erro, "erro") if erro else None,
        aviso_senha,
        painel,
        Div(filtros, cls="card"),
        Div(
            Div(
                H2("Solicitações"),
                Span(f"{len(produtos)} registro(s)", cls="direita"),
                cls="card-titulo",
            ),
            _tabela_solicitacoes(produtos, areas_usuario, usuario.id),
            cls="card",
        ),
        _gaveta_novo_aprovador(areas_geridas),
        usuario=usuario,
        subtitulo="Gestão do fluxo de validação dos produtos químicos",
        acoes=[
            A("+ Novo aprovador", href="#novo-aprovador", cls="btn")
            if gerencia else None,
        ],
    )


def _erro_aprovadores(texto: str):
    return RedirectResponse(_msg("/aprovacoes", "erro", texto), status_code=303)


@rt("/aprovadores/novo")
async def post(req, sess):
    """Cadastra uma pessoa e já a vincula a uma área, pela gaveta lateral."""
    barrado = exigir_login(req)
    if barrado:
        return barrado
    usuario = eu(req)
    form = await req.form()
    area = (form.get("area") or "").strip()
    nome = (form.get("nome") or "").strip()
    email = (form.get("email") or "").strip().lower()
    setor = (form.get("setor") or "").strip() or None

    if not nome or "@" not in email:
        return _erro_aprovadores("Informe o nome completo e o e-mail corporativo.")

    with db_session() as s:
        autor = s.get(Usuario, usuario.id)
        geridas = servicos.areas_gerenciaveis(s, autor)
        if not geridas:
            return _erro_aprovadores(
                "Você não gerencia nenhuma área de aprovação."
            )
        if not area and len(geridas) == 1:
            area = geridas[0]
        if area not in geridas:
            return _erro_aprovadores(
                "Você só pode incluir aprovadores nas áreas que gerencia."
            )
        try:
            pessoa, senha = servicos.criar_aprovador(s, area, nome, email, setor, autor)
        except ValueError as exc:
            return _erro_aprovadores(str(exc))
        dados = {"nome": pessoa.nome, "email": pessoa.email, "senha": senha}
        rotulo = dict(FLUXO_APROVACAO).get(area, area)

    if senha:
        # A senha provisória não vai pela URL nem por e-mail: fica guardada na
        # sessão de quem cadastrou e aparece uma única vez na próxima tela.
        sess["senha_nova"] = dados
        return RedirectResponse("/aprovacoes", status_code=303)
    return RedirectResponse(
        _msg("/aprovacoes", "ok",
             f"{dados['nome']} passou a aprovar por {rotulo} com o acesso que já tinha."),
        status_code=303,
    )


@rt("/aprovadores/adicionar")
async def post(req):
    barrado = exigir_login(req)
    if barrado:
        return barrado
    usuario = eu(req)
    form = await req.form()
    area = (form.get("area") or "").strip()
    uid = (form.get("usuario_id") or "").strip()
    if area not in dict(FLUXO_APROVACAO) or not uid.isdigit():
        return _erro_aprovadores("Selecione a área e a pessoa.")
    with db_session() as s:
        autor = s.get(Usuario, usuario.id)
        if not servicos.pode_gerenciar_area(s, autor, area):
            return _erro_aprovadores(
                "Você só pode incluir aprovadores nas áreas que gerencia."
            )
        pessoa = s.get(Usuario, int(uid))
        if not pessoa:
            return _erro_aprovadores("Usuário não encontrado.")
        servicos.adicionar_aprovador(s, area, pessoa, autor)
        nome, rotulo = pessoa.nome, dict(FLUXO_APROVACAO).get(area, area)
    return RedirectResponse(
        _msg("/aprovacoes", "ok", f"{nome} passou a aprovar por {rotulo}."),
        status_code=303,
    )


@rt("/aprovadores/remover")
async def post(req):
    barrado = exigir_login(req)
    if barrado:
        return barrado
    usuario = eu(req)
    form = await req.form()
    area = (form.get("area") or "").strip()
    uid = (form.get("usuario_id") or "").strip()
    if area not in dict(FLUXO_APROVACAO) or not uid.isdigit():
        return _erro_aprovadores("Dados inválidos.")
    with db_session() as s:
        autor = s.get(Usuario, usuario.id)
        if not servicos.pode_gerenciar_area(s, autor, area):
            return _erro_aprovadores(
                "Você só pode remover aprovadores das áreas que gerencia."
            )
        servicos.remover_aprovador(s, area, int(uid), autor)
        rotulo = dict(FLUXO_APROVACAO).get(area, area)
    return RedirectResponse(
        _msg("/aprovacoes", "ok", f"Aprovador removido de {rotulo}."), status_code=303
    )
