"""Aplicação FastHTML: cria o `app`, o `rt` (registro de rotas) e a identificação do usuário logado."""

from urllib.parse import quote

from fasthtml.common import Beforeware, fast_app, FileResponse, RedirectResponse

from src import config, services as servicos
from src.database import db_session
from src.models import Usuario
from src.views import idiomas


def carregar_usuario(req, sess):
    """Carrega o usuario da sessao, se houver. Nunca redireciona."""
    req.scope["usuario"] = None
    req.scope["pendencias"] = 0
    uid = sess.get("uid")
    if not uid:
        return
    with db_session() as s:
        usuario = s.get(Usuario, uid)
        if usuario and usuario.ativo:
            req.scope["usuario"] = usuario
            req.scope["pendencias"] = servicos.contar_pendencias(s, usuario)
        else:
            sess.pop("uid", None)


bware = Beforeware(carregar_usuario)


app, rt = fast_app(
    pico=False,
    surreal=False,
    before=bware,
    secret_key=config.SECRET_KEY,
    title=config.APP_NOME,
    canonical=False,
)


# Idioma da interface (PT / EN / ES) - ver idiomas.py.
idiomas.instalar(app)


def eu(req) -> Usuario | None:
    return req.scope.get("usuario")


def pend(req) -> int:
    return req.scope.get("pendencias", 0)


def logado(req) -> bool:
    return req.scope.get("usuario") is not None


def exigir_login(req):
    """Devolve um redirecionamento para /login quando não há usuario logado.

    Uso no inicio da rota:
        barrado = exigir_login(req)
        if barrado:
            return barrado

    Quem entrou com senha provisória é desviado para a troca de senha antes
    de chegar a qualquer tela que exija login.
    """
    if logado(req):
        usuario = eu(req)
        if getattr(usuario, "precisa_trocar_senha", False) and (
            req.url.path != "/trocar-senha"
        ):
            return RedirectResponse("/trocar-senha", status_code=303)
        return None
    destino = quote(req.url.path, safe="/")
    if req.url.query:
        destino += "%3F" + quote(req.url.query, safe="")
    return RedirectResponse(f"/login?proximo={destino}", status_code=303)


def exigir_papel(req, *papeis: str):
    """Exige login E um dos papeis informados (ADMIN sempre passa)."""
    barrado = exigir_login(req)
    if barrado:
        return barrado
    usuario = eu(req)
    if usuario.papel == "ADMIN" or usuario.papel in papeis:
        return None
    return RedirectResponse(
        "/?erro=" + quote("Seu perfil não tem permissão para acessar essa área."),
        status_code=303,
    )


@rt("/static/{fname:path}.{ext:static}")
def arquivos_estaticos(fname: str, ext: str):
    return FileResponse(config.BASE_DIR / "static" / f"{fname}.{ext}")
