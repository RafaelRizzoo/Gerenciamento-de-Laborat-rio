"""Login, logout, idioma e troca de senha."""

from urllib.parse import unquote

from fasthtml.common import A, Button, Div, Form, RedirectResponse
from sqlalchemy import select

from src import services as servicos
from src.database import db_session
from src.models import Usuario
from src.security import verificar_senha
from src.utilitarios import _msg
from src.views import componentes as ui, idiomas
from src.views.auth import _tela_login
from src.web import eu, logado, rt


@rt("/login")
def get(proximo: str = "/"):
    return _tela_login(proximo=proximo or "/")


@rt("/login")
async def post(req, sess):
    form = await req.form()
    email = (form.get("email") or "").strip().lower()
    senha = form.get("senha") or ""
    proximo = form.get("proximo") or "/"
    with db_session() as s:
        usuario = s.scalar(select(Usuario).where(Usuario.email == email))
        if not usuario or not usuario.ativo or not verificar_senha(senha, usuario.senha_hash):
            return _tela_login("E-mail ou senha inválidos.", email, proximo)
        sess["uid"] = usuario.id
        servicos.registrar_log(s, "LOGIN", f"Acesso de {usuario.email}", usuario.id)
    destino = unquote(proximo)
    return RedirectResponse(destino if destino.startswith("/") else "/", status_code=303)


@rt("/logout")
def get(sess):
    sess.pop("uid", None)
    return RedirectResponse("/", status_code=303)


@rt("/idioma/{codigo}")
def get(req, sess, codigo: str):
    sess["idioma"] = idiomas.definir(codigo)
    volta = req.headers.get("referer") or "/"
    # Só aceita voltar para dentro do próprio sistema.
    if "://" in volta:
        corte = volta.split("://", 1)[1]
        volta = "/" + corte.split("/", 1)[1] if "/" in corte else "/"
    return RedirectResponse(volta if volta.startswith("/") else "/", status_code=303)


SENHA_MINIMA = 8


@rt("/trocar-senha")
def get(req, erro: str = "", ok: str = ""):
    if not logado(req):
        return RedirectResponse("/login?proximo=/trocar-senha", status_code=303)
    usuario = eu(req)
    obrigatoria = bool(getattr(usuario, "precisa_trocar_senha", False))

    formulario = Form(
        ui.campo("Senha atual", "atual", tipo="password", obrigatório=True,
                 ajuda="A provisória que você recebeu." if obrigatoria else None),
        ui.campo("Nova senha", "nova", tipo="password", obrigatório=True,
                 ajuda=f"Pelo menos {SENHA_MINIMA} caracteres."),
        ui.campo("Repita a nova senha", "confirma", tipo="password", obrigatório=True),
        Div(
            Button("Salvar senha", cls="btn verde", type="submit"),
            A("Cancelar", href="/", cls="btn secundario") if not obrigatoria else None,
            cls="barra-acoes",
        ),
        method="post",
        action="/trocar-senha",
    )

    return ui.pagina(
        "Trocar senha",
        ui.alerta(erro, "erro") if erro else None,
        ui.alerta(ok, "sucesso") if ok else None,
        ui.alerta(
            "Seu acesso foi criado com uma senha provisória. Escolha uma senha "
            "sua para continuar.",
            "aviso",
        ) if obrigatoria else None,
        Div(formulario, cls="card"),
        usuario=usuario,
        voltar=None if obrigatoria else "/",
        subtitulo=usuario.email,
    )


@rt("/trocar-senha")
async def post(req, sess):
    if not logado(req):
        return RedirectResponse("/login", status_code=303)
    usuario = eu(req)
    form = await req.form()
    atual = form.get("atual") or ""
    nova = form.get("nova") or ""
    confirma = form.get("confirma") or ""

    def voltar(texto):
        return RedirectResponse(_msg("/trocar-senha", "erro", texto), status_code=303)

    with db_session() as s:
        pessoa = s.get(Usuario, usuario.id)
        if not verificar_senha(atual, pessoa.senha_hash):
            return voltar("A senha atual não confere.")
        if len(nova) < SENHA_MINIMA:
            return voltar(f"A nova senha precisa de pelo menos {SENHA_MINIMA} caracteres.")
        if nova != confirma:
            return voltar("As duas senhas digitadas não são iguais.")
        if verificar_senha(nova, pessoa.senha_hash):
            return voltar("A nova senha precisa ser diferente da atual.")
        servicos.definir_senha(s, pessoa, nova)
    return RedirectResponse(
        _msg("/", "ok", "Senha alterada. Bom trabalho!"), status_code=303
    )
