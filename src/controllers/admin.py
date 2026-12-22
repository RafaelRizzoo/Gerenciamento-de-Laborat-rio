"""Administração: usuários, notificações e auditoria."""

from fasthtml.common import (
    A,
    B,
    Button,
    Div,
    Form,
    H2,
    Input,
    Option,
    P,
    RedirectResponse,
    Select,
    Span,
    Table,
    Tbody,
    Td,
    Th,
    Thead,
    Tr,
)
from sqlalchemy import desc, select

from src import config, services as servicos
from src.database import db_session
from src.models import LogAuditoria, Notificacao, PAPEIS, Usuario
from src.utilitarios import _msg
from src.views import componentes as ui
from src.views.listagens import _tabela_eventos
from src.web import eu, exigir_login, exigir_papel, pend, rt


@rt("/usuarios")
def get(req, ok: str = "", erro: str = ""):
    barrado = exigir_papel(req, "ADMIN")
    if barrado:
        return barrado
    usuario = eu(req)
    with db_session() as s:
        usuarios = list(s.scalars(select(Usuario).order_by(Usuario.nome)))
        aguardando = servicos.aguardando_classificacao(s)

    papeis_liberacao = [(k, v) for k, v in PAPEIS.items() if k != "SOLICITANTE"]

    def fila_acoes(u):
        return Div(
            Form(
                Select(
                    *[Option(rotulo, value=chave) for chave, rotulo in papeis_liberacao],
                    name="papel",
                    aria_label=f"Papel de {u.nome}",
                ),
                Button("Liberar", cls="btn pequeno verde", type="submit"),
                method="post",
                action=f"/usuarios/{u.id}/liberar",
                cls="acao-linha",
            ),
            Form(
                Button("Dispensar", cls="btn pequeno vermelho", type="submit"),
                method="post",
                action=f"/usuarios/{u.id}/dispensar",
                cls="acao-linha",
            ),
            cls="acoes-usuario",
        )

    cartao_fila = (
        Div(
            Div(
                H2("Aguardando classificação"),
                Span(f"{len(aguardando)} pessoa(s)", cls="direita"),
                cls="card-titulo",
            ),
            P(
                "Estas pessoas entraram pela primeira vez com o usuário corporativo "
                "e ainda não têm acesso à Área de Aprovação. Escolha a área de "
                "aprovação (ou administrador) para liberar, ou dispense.",
                cls="pequeno texto-mudo",
            ),
            Div(
                Table(
                    Thead(Tr(Th("Nome"), Th("E-mail"), Th("Setor no diretório"),
                             Th("Primeiro acesso"), Th("Ações"))),
                    Tbody(
                        *[
                            Tr(
                                Td(B(u.nome)),
                                Td(u.email, cls="pequeno"),
                                Td(u.setor or "-"),
                                Td(u.autocadastro_em.strftime("%d/%m/%Y %H:%M"),
                                   cls="nowrap"),
                                Td(fila_acoes(u)),
                            )
                            for u in aguardando
                        ]
                    ),
                    cls="dados",
                ),
                style="overflow-x:auto",
            ),
            cls="card",
        )
        if aguardando
        else None
    )

    def acoes(u):
        if u.id == usuario.id:
            return Span("você", cls="pequeno texto-mudo")
        return Div(
            Form(
                Select(
                    *[Option(rotulo, value=chave, selected=(chave == u.papel))
                      for chave, rotulo in PAPEIS.items()],
                    name="papel",
                    aria_label=f"Papel de {u.nome}",
                ),
                Button("Alterar", cls="btn pequeno secundario", type="submit"),
                method="post",
                action=f"/usuarios/{u.id}/papel",
                cls="acao-linha",
            ),
            Form(
                Input(type="hidden", name="ativo", value="0" if u.ativo else "1"),
                Button(
                    "Desativar" if u.ativo else "Ativar",
                    cls="btn pequeno " + ("vermelho" if u.ativo else "verde"),
                    type="submit",
                ),
                method="post",
                action=f"/usuarios/{u.id}/ativo",
                cls="acao-linha",
            ),
            cls="acoes-usuario",
        )

    tabela = Table(
        Thead(Tr(Th("Nome"), Th("E-mail"), Th("Papel"), Th("Setor"), Th("Situação"),
                 Th("Ações"))),
        Tbody(
            *[
                Tr(
                    Td(B(u.nome)),
                    Td(u.email, cls="pequeno"),
                    Td(Span(u.papel_label, cls="badge info")),
                    Td(u.setor or "-"),
                    Td(
                        Span("Ativo", cls="badge aprovado")
                        if u.ativo
                        else Span("Inativo", cls="badge neutro")
                    ),
                    Td(acoes(u)),
                )
                for u in usuarios
            ]
        ),
        cls="dados",
    )
    formulario = Form(
        Div(
            ui.campo("Nome completo", "nome", obrigatório=True),
            ui.campo("E-mail corporativo", "email", "email", obrigatório=True,
                     ajuda="Precisa ser igual ao e-mail do diretório corporativo."),
            cls="linha-form",
        ),
        Div(
            ui.campo("Papel", "papel", opcoes=[(k, v) for k, v in PAPEIS.items()],
                     obrigatório=True),
            ui.campo("Setor", "setor"),
            cls="linha-form",
        ),
        Div(Button("Cadastrar usuário", cls="btn", type="submit"), cls="barra-acoes"),
        method="post",
        action="/usuarios",
    )
    return ui.pagina(
        "Usuários e papéis",
        ui.alerta(ok, "sucesso") if ok else None,
        ui.alerta(erro, "erro") if erro else None,
        ui.alerta(
            "Todos entram com o usuário e a senha corporativos (LDAP); aqui não há "
            "senha. Quem entra pela primeira vez cai em \"Aguardando classificação\". "
            "Para tirar o acesso de alguém, use Desativar: trocar o papel "
            "não remove os vínculos com as áreas de aprovação.",
            "info",
        ),
        cartao_fila,
        Div(Div(H2("Usuários cadastrados"), cls="card-titulo"),
            Div(tabela, style="overflow-x:auto"), cls="card"),
        Div(Div(H2("Novo usuário"), cls="card-titulo"), formulario, cls="card"),
        usuario=usuario,
        ativo="/usuarios",
        subtitulo="Cada papel corresponde a uma etapa do fluxo de aprovação",
        pendencias=pend(req),
    )


@rt("/usuarios")
async def post(req):
    barrado = exigir_papel(req, "ADMIN")
    if barrado:
        return barrado
    form = await req.form()
    with db_session() as s:
        autor = s.get(Usuario, eu(req).id)
        try:
            servicos.criar_usuario(
                s,
                form.get("nome"),
                form.get("email"),
                form.get("papel") or "SOLICITANTE",
                form.get("setor"),
                autor,
            )
        except ValueError as exc:
            return RedirectResponse(_msg("/usuarios", "erro", str(exc)), status_code=303)
    return RedirectResponse(
        _msg("/usuarios", "ok", "Usuário cadastrado. Ele entra com o usuário e a senha corporativos."),
        status_code=303,
    )


@rt("/usuarios/{uid:int}/ativo")
async def post(req, uid: int):
    barrado = exigir_papel(req, "ADMIN")
    if barrado:
        return barrado
    form = await req.form()
    ativar = (form.get("ativo") or "") == "1"
    with db_session() as s:
        autor = s.get(Usuario, eu(req).id)
        alvo = s.get(Usuario, uid)
        if alvo is None:
            return RedirectResponse(_msg("/usuarios", "erro", "Usuário não encontrado."),
                                    status_code=303)
        try:
            servicos.definir_ativo(s, alvo, ativar, autor)
        except ValueError as exc:
            return RedirectResponse(_msg("/usuarios", "erro", str(exc)), status_code=303)
        nome = alvo.nome
    return RedirectResponse(
        _msg("/usuarios", "ok", f"{nome} {'ativado' if ativar else 'desativado'}."),
        status_code=303,
    )


@rt("/usuarios/{uid:int}/papel")
async def post(req, uid: int):
    barrado = exigir_papel(req, "ADMIN")
    if barrado:
        return barrado
    form = await req.form()
    papel = (form.get("papel") or "").strip()
    with db_session() as s:
        autor = s.get(Usuario, eu(req).id)
        alvo = s.get(Usuario, uid)
        if alvo is None:
            return RedirectResponse(_msg("/usuarios", "erro", "Usuário não encontrado."),
                                    status_code=303)
        try:
            servicos.definir_papel(s, alvo, papel, autor)
        except ValueError as exc:
            return RedirectResponse(_msg("/usuarios", "erro", str(exc)), status_code=303)
        nome, rotulo = alvo.nome, PAPEIS.get(papel, papel)
    return RedirectResponse(
        _msg("/usuarios", "ok", f"Papel de {nome} alterado para {rotulo}."),
        status_code=303,
    )


@rt("/usuarios/{uid:int}/liberar")
async def post(req, uid: int):
    """Classifica quem entrou pela primeira vez: aprovador de uma área ou admin."""
    barrado = exigir_papel(req, "ADMIN")
    if barrado:
        return barrado
    form = await req.form()
    papel = (form.get("papel") or "").strip()
    with db_session() as s:
        autor = s.get(Usuario, eu(req).id)
        alvo = s.get(Usuario, uid)
        if alvo is None:
            return RedirectResponse(_msg("/usuarios", "erro", "Usuário não encontrado."),
                                    status_code=303)
        try:
            servicos.liberar_acesso(s, alvo, papel, autor)
        except ValueError as exc:
            return RedirectResponse(_msg("/usuarios", "erro", str(exc)), status_code=303)
        nome, rotulo = alvo.nome, PAPEIS.get(papel, papel)
    return RedirectResponse(
        _msg("/usuarios", "ok", f"{nome} liberado como {rotulo}. Já pode entrar."),
        status_code=303,
    )


@rt("/usuarios/{uid:int}/dispensar")
async def post(req, uid: int):
    """Recusa o acesso de quem se cadastrou sozinho."""
    barrado = exigir_papel(req, "ADMIN")
    if barrado:
        return barrado
    with db_session() as s:
        autor = s.get(Usuario, eu(req).id)
        alvo = s.get(Usuario, uid)
        if alvo is None:
            return RedirectResponse(_msg("/usuarios", "erro", "Usuário não encontrado."),
                                    status_code=303)
        try:
            servicos.dispensar_acesso(s, alvo, autor)
        except ValueError as exc:
            return RedirectResponse(_msg("/usuarios", "erro", str(exc)), status_code=303)
        nome = alvo.nome
    return RedirectResponse(
        _msg("/usuarios", "ok", f"Acesso de {nome} dispensado."), status_code=303
    )


@rt("/notificacoes")
def get(req):
    # Caixa de saída traz destinatários e assuntos de e-mails internos: só Admin.
    barrado = exigir_papel(req, "ADMIN")
    if barrado:
        return barrado
    usuario = eu(req)
    with db_session() as s:
        itens = list(
            s.scalars(select(Notificacao).order_by(desc(Notificacao.criado_em)).limit(150)).unique()
        )
    tabela = Table(
        Thead(Tr(Th("Data"), Th("Destinatário"), Th("Assunto"), Th("Produto"), Th("Situação"))),
        Tbody(
            *[
                Tr(
                    Td(n.criado_em.strftime("%d/%m/%Y %H:%M"), cls="pequeno nowrap"),
                    Td(n.destinatario, cls="pequeno"),
                    Td(n.assunto, cls="pequeno"),
                    Td(
                        A(n.produto.codigo_interno, href=f"/produtos/{n.produto_id}", cls="mono")
                        if n.produto
                        else "-"
                    ),
                    Td(
                        Span("Enviado", cls="badge aprovado")
                        if n.enviado
                        else Span("Não enviado", cls="badge em-analise", title=n.erro or "")
                    ),
                )
                for n in itens
            ]
        ),
        cls="dados",
    )
    aviso = (
        ui.alerta(
            Span(
                B("SMTP não configurado. "),
                "Um servidor SMTP é o serviço que efetivamente envia e-mails "
                "(no caso da Tenaris, o servidor de e-mail corporativo). Enquanto o endereco "
                "não for informado no arquivo .env, o sistema apenas registra aqui o que seria "
                "enviado - nada sai para a caixa de entrada de ninguem.",
            ),
            "aviso",
        )
        if not config.SMTP_ATIVO
        else ui.alerta(f"Enviando e-mails via {config.SMTP_HOST}:{config.SMTP_PORT}.", "sucesso")
    )
    return ui.pagina(
        "Notificações",
        aviso,
        Div(Div(H2("Caixa de saída"), cls="card-titulo"),
            tabela if itens else ui.vazio("Nenhuma notificação gerada ainda.", "✉"), cls="card"),
        usuario=usuario,
        ativo="/notificacoes",
        subtitulo="Todo e-mail disparado pelo fluxo de aprovação fica registrado aqui",
        pendencias=pend(req),
    )


@rt("/auditoria")
def get(req, q: str = ""):
    # O log de ações mostra quem fez o quê: exige login, como o histórico de cada produto.
    barrado = exigir_login(req)
    if barrado:
        return barrado
    usuario = eu(req)
    with db_session() as s:
        consulta = select(LogAuditoria).order_by(desc(LogAuditoria.criado_em)).limit(300)
        if q:
            like = f"%{q}%"
            consulta = select(LogAuditoria).where(
                LogAuditoria.acao.like(like) | LogAuditoria.detalhe.like(like)
            ).order_by(desc(LogAuditoria.criado_em)).limit(300)
        eventos = list(s.scalars(consulta).unique())
    busca = Form(
        Div(
            ui.campo("Buscar no log", "q", valor=q, placeholder="ação ou detalhe"),
            Div(
                Button("Buscar", cls="btn", type="submit"),
                A("Limpar", href="/auditoria", cls="btn secundario"),
                cls="acao",
            ),
            cls="filtros",
        ),
        method="get",
        action="/auditoria",
    )
    return ui.pagina(
        "Log de auditoria",
        Div(busca, cls="card"),
        Div(
            Div(H2("Eventos"), Span(f"{len(eventos)} registro(s)", cls="direita"), cls="card-titulo"),
            _tabela_eventos(eventos),
            cls="card",
        ),
        usuario=usuario,
        ativo="/auditoria",
        subtitulo="Rastreabilidade de todas as ações do sistema",
        pendencias=pend(req),
    )
