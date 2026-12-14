"""Administração: usuários, notificações e auditoria."""

from fasthtml.common import (
    A,
    B,
    Button,
    Div,
    Form,
    H2,
    RedirectResponse,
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
from src.security import gerar_hash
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
    tabela = Table(
        Thead(Tr(Th("Nome"), Th("E-mail"), Th("Papel"), Th("Setor"), Th("Situação"))),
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
                )
                for u in usuarios
            ]
        ),
        cls="dados",
    )
    formulario = Form(
        Div(
            ui.campo("Nome completo", "nome", obrigatório=True),
            ui.campo("E-mail", "email", "email", obrigatório=True),
            cls="linha-form",
        ),
        Div(
            ui.campo("Papel", "papel", opcoes=[(k, v) for k, v in PAPEIS.items()],
                     obrigatório=True),
            ui.campo("Setor", "setor"),
            ui.campo("Senha inicial", "senha", "password", obrigatório=True),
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
        Div(Div(H2("Usuários cadastrados"), cls="card-titulo"), tabela, cls="card"),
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
    nome = (form.get("nome") or "").strip()
    email = (form.get("email") or "").strip().lower()
    papel = form.get("papel") or "SOLICITANTE"
    senha = form.get("senha") or ""
    if not (nome and email and senha):
        return RedirectResponse("/usuarios?erro=Preencha+todos+os+campos.", status_code=303)
    with db_session() as s:
        if s.scalar(select(Usuario).where(Usuario.email == email)):
            return RedirectResponse("/usuarios?erro=E-mail+ja+cadastrado.", status_code=303)
        s.add(
            Usuario(
                nome=nome,
                email=email,
                senha_hash=gerar_hash(senha),
                papel=papel,
                setor=(form.get("setor") or "").strip() or None,
            )
        )
        servicos.registrar_log(s, "USUARIO_CRIADO", f"{nome} <{email}> como {papel}", eu(req).id)
    return RedirectResponse(
        _msg("/usuarios", "ok", "Usuário cadastrado."), status_code=303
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
