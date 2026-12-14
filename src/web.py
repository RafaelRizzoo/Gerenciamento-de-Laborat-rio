# -*- coding: utf-8 -*-

"""
Aplicação FastHTML do Sistema de Gestão de Produtos Químicos.

Este arquivo é responsável por:
1. Criar a aplicação web.
2. Identificar o usuário autenticado.
3. Recuperar os dados da sessão.
4. Verificar as permissões de acesso.
5. Registrar os arquivos estáticos.

A autenticação LDAP é realizada em:
src/controllers/auth.py

A senha corporativa não é armazenada neste arquivo.
"""

from urllib.parse import quote

from fasthtml.common import (
    Beforeware,
    fast_app,
    FileResponse,
    RedirectResponse,
)

from src import config, services as servicos
from src.database import db_session
from src.models import Usuario
from src.views import idiomas


# =============================================================
# IDENTIFICAÇÃO DO USUÁRIO
# =============================================================

def carregar_usuario(req, sess):
    """
    Recupera o usuário autenticado na sessão.

    Após o login LDAP, o sistema guarda o ID interno
    do usuário em sess["uid"].

    Esta função consulta o banco para identificar
    a pessoa que está utilizando o sistema.

    Páginas públicas continuam funcionando sem login.
    """

    # Inicializa os dados da requisição.
    req.scope["usuario"] = None
    req.scope["pendencias"] = 0

    # Recupera o ID armazenado na sessão.
    uid = sess.get("uid")

    # Se não existir usuário autenticado,
    # permite continuar normalmente.
    if not uid:
        return

    # Consulta o usuário no banco de dados.
    with db_session() as s:
        usuario = s.get(Usuario, uid)

        # Mantém a sessão somente para usuários ativos.
        if usuario and usuario.ativo:

            # Disponibiliza o usuário para as rotas.
            req.scope["usuario"] = usuario

            # Recupera a quantidade de pendências.
            req.scope["pendencias"] = (
                servicos.contar_pendencias(s, usuario)
            )

        else:
            # Remove a sessão de usuários inexistentes
            # ou desativados.
            sess.pop("uid", None)


# =============================================================
# CONFIGURAÇÃO DO BEFOREWARE
# =============================================================

# Executa a identificação do usuário antes de cada rota.
bware = Beforeware(carregar_usuario)


# =============================================================
# CRIAÇÃO DA APLICAÇÃO FASTHTML
# =============================================================

app, rt = fast_app(
    pico=False,
    surreal=False,

    # Executa o carregamento do usuário.
    before=bware,

    # Chave utilizada para proteger as sessões.
    secret_key=config.SECRET_KEY,

    # Nome da aplicação.
    title=config.APP_NOME,

    canonical=False,
)


# =============================================================
# CONFIGURAÇÃO DOS IDIOMAS
# =============================================================

# Mantém os idiomas português, inglês e espanhol.
idiomas.instalar(app)


# =============================================================
# RECUPERAR USUÁRIO AUTENTICADO
# =============================================================

def eu(req) -> Usuario | None:
    """
    Retorna o usuário autenticado.

    Caso ninguém esteja logado, retorna None.
    """
    return req.scope.get("usuario")


# =============================================================
# CONSULTAR PENDÊNCIAS
# =============================================================

def pend(req) -> int:
    """
    Retorna a quantidade de pendências
    associadas ao usuário autenticado.
    """
    return req.scope.get("pendencias", 0)


# =============================================================
# VERIFICAR LOGIN
# =============================================================

def logado(req) -> bool:
    """
    Verifica se existe um usuário autenticado.

    O LDAP não é consultado novamente aqui.
    A autenticação acontece na tela de login.
    """
    return req.scope.get("usuario") is not None


# =============================================================
# EXIGIR AUTENTICAÇÃO
# =============================================================

def exigir_login(req):
    """
    Protege as páginas que exigem autenticação.

    Se o usuário estiver autenticado, permite continuar.

    Caso contrário, direciona para a tela de login LDAP,
    preservando o endereço da página solicitada.

    A antiga obrigação de trocar a senha provisória
    foi removida porque a senha agora é corporativa.
    """

    # Usuário autenticado pode continuar.
    if logado(req):
        return None

    # Guarda o endereço da página solicitada.
    destino = quote(
        req.url.path,
        safe="/",
    )

    # Preserva os parâmetros da URL.
    if req.url.query:
        destino += "%3F" + quote(
            req.url.query,
            safe="",
        )

    # Redireciona para o login corporativo.
    return RedirectResponse(
        f"/login?proximo={destino}",
        status_code=303,
    )


# =============================================================
# VERIFICAR PERMISSÕES
# =============================================================

def exigir_papel(req, *papeis: str):
    """
    Verifica se o usuário possui permissão.

    Primeiro exige autenticação.

    Depois verifica se o papel do usuário permite
    acessar a funcionalidade solicitada.

    A regra ADMIN é mantida temporariamente
    para preservar a compatibilidade com o sistema.

    As permissões definitivas serão revisadas
    durante a adaptação dos demais controllers.
    """

    # Verifica se o usuário está autenticado.
    barrado = exigir_login(req)

    if barrado:
        return barrado

    # Recupera o usuário atual.
    usuario = eu(req)

    # Mantém as permissões existentes.
    if usuario.papel == "ADMIN" or usuario.papel in papeis:
        return None

    # Bloqueia o acesso quando não existe permissão.
    return RedirectResponse(
        "/?erro=" + quote(
            "Seu perfil não tem permissão para acessar essa área."
        ),
        status_code=303,
    )


# =============================================================
# ARQUIVOS ESTÁTICOS
# =============================================================

@rt("/static/{fname:path}.{ext:static}")
def arquivos_estaticos(fname: str, ext: str):
    """
    Disponibiliza os arquivos estáticos do sistema.

    Exemplos:
    - CSS
    - JavaScript
    - Imagens
    - Ícones

    Mantém o funcionamento visual original do site.
    """

    return FileResponse(
        config.BASE_DIR / "static" / f"{fname}.{ext}"
    )