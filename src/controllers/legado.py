"""Rotas antigas /portal/*, que apenas redirecionam para as atuais."""

from urllib.parse import quote

from fasthtml.common import RedirectResponse

from src.web import rt


@rt("/portal")
def get(q: str = "", categoria: str = ""):
    destino = "/produtos"
    parametros = [f"q={quote(q)}" for q in [q] if q] + [
        f"categoria={quote(categoria)}" for categoria in [categoria] if categoria
    ]
    if parametros:
        destino += "?" + "&".join(parametros)
    return RedirectResponse(destino, status_code=301)


@rt("/portal/fds")
def get(q: str = ""):
    return RedirectResponse(f"/fds?q={quote(q)}" if q else "/fds", status_code=301)


@rt("/portal/produtos/{pid}")
def get(pid: int):
    return RedirectResponse(f"/produtos/{pid}", status_code=301)


@rt("/portal/documentos/{did}")
def get(did: int):
    return RedirectResponse(f"/documentos/{did}", status_code=301)
