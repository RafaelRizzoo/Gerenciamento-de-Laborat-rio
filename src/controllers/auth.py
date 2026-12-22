"""Login LDAP, logout e seleção de idioma.

A autenticação utiliza o usuário e a senha corporativos.

O LDAP confirma a identidade da pessoa, mas não libera o acesso
automaticamente. Quem entra pela primeira vez é cadastrado sozinho, sem
nenhum poder (Solicitante), e aguarda o administrador classificá-lo em
Usuários. Só quem é Admin, Aprovador Final ou aprovador de alguma área,
e está ativo, chega à Área de Aprovação.

A senha corporativa é usada apenas durante a autenticação e nunca
é armazenada na sessão ou no banco deste sistema.
"""

from datetime import datetime
from urllib.parse import unquote

from fasthtml.common import RedirectResponse
from sqlalchemy import func, select

from src import services as servicos
from src.database import db_session
from src.ldap_auth import LDAPAuthenticator
from src.models import AreaAprovador, FLUXO_APROVACAO, Usuario
from src.views import idiomas
from src.views.auth import _tela_login
from src.web import rt


# Cria o autenticador uma única vez quando a aplicação é iniciada.
# As conexões com o LDAP serão abertas somente durante cada tentativa
# de autenticação.
autenticador_ldap = LDAPAuthenticator()


def _usuario_autorizado_na_aprovacao(
    sessao,
    usuario: Usuario | None,
) -> bool:
    """Confirma se o usuário pode acessar a Área de Aprovação.

    A autenticação LDAP sozinha não libera o acesso. A pessoa também
    precisa estar ativa no banco e atender pelo menos uma destas regras:

    1. possuir papel ADMIN;
    2. possuir papel APROVADOR_FINAL;
    3. possuir vínculo ativo na tabela area_aprovadores;
    4. possuir, por compatibilidade, um papel correspondente a uma
       das áreas do fluxo de aprovação.
    """

    # Usuário inexistente ou desativado nunca pode acessar a área.
    if usuario is None or not usuario.ativo:
        return False

    # Administradores e aprovadores finais podem acessar todas as áreas.
    if usuario.papel in ("ADMIN", "APROVADOR_FINAL"):
        return True

    # Verifica se existe um vínculo ativo entre o usuário e alguma
    # área do fluxo de aprovação.
    vinculo_ativo = sessao.scalar(
        select(AreaAprovador.id).where(
            AreaAprovador.usuario_id == usuario.id,
            AreaAprovador.ativo.is_(True),
        )
    )

    if vinculo_ativo is not None:
        return True

    # Mantém compatibilidade com cadastros antigos em que o nome
    # da área está diretamente no campo papel, mas ainda não existe
    # um vínculo na tabela area_aprovadores.
    areas_validas = {
        codigo
        for codigo, _rotulo in FLUXO_APROVACAO
    }

    return usuario.papel in areas_validas


@rt("/login")
def get(proximo: str = "/aprovacoes"):
    """Exibe a tela de autenticação corporativa.

    Por padrão, depois do login, a pessoa será encaminhada para
    a Área de Aprovação.

    IMPORTANTE: a função precisa se chamar `get` (e a de baixo, `post`).
    O FastHTML só liga a rota a um método HTTP específico quando o nome da
    função é literalmente "get"/"post"/etc.; com qualquer outro nome, ele
    registra a MESMA rota para todos os métodos, e a primeira a ser
    declarada passa a responder por tudo - inclusive POST. Foi o que
    acontecia aqui antes: o envio do formulário de login (POST) caía
    sempre nesta função (GET), e a autenticação de baixo nunca era
    chamada. Não renomeie para algo mais descritivo sem alterar também
    o `@rt`, ou o login volta a quebrar silenciosamente.
    """

    return _tela_login(
        proximo=proximo or "/aprovacoes",
    )


@rt("/login")
async def post(req, sess):
    """Autentica no LDAP e verifica a autorização no banco.

    Fluxo realizado:

    1. recebe usuário e senha corporativos;
    2. autentica a pessoa no LDAP;
    3. obtém o e-mail corporativo retornado pelo diretório;
    4. localiza o usuário correspondente no banco;
    5. confirma que a pessoa é aprovadora;
    6. grava somente o ID interno na sessão.
    """

    form = await req.form()

    # O campo aceita matrícula Tenaris, usuário CFB
    # ou e-mail corporativo.
    login_corporativo = (
        form.get("usuario") or ""
    ).strip()

    # A senha é utilizada somente durante a autenticação LDAP.
    # A aplicação não guarda esse valor no banco nem na sessão.
    senha = form.get("senha") or ""

    # Define a página que deverá ser aberta após o login.
    proximo = (
        form.get("proximo")
        or "/aprovacoes"
    )

    # Remove qualquer sessão anterior antes da nova autenticação.
    sess.pop("uid", None)

    # Envia as credenciais ao LDAP corporativo.
    sucesso, erro, dados_ldap = autenticador_ldap.authenticate(
        login_corporativo,
        senha,
    )

    # Remove a referência local à senha assim que a tentativa termina.
    # Isso não apaga a memória imediatamente, mas evita uso posterior.
    senha = None

    # Quando o LDAP rejeita as credenciais, apresenta somente uma
    # mensagem amigável. Detalhes técnicos não são exibidos na tela.
    if not sucesso:
        mensagem = (
            erro.message
            if erro
            else "Não foi possível realizar a autenticação corporativa."
        )

        # Tentativa recusada pelo diretório: fica no histórico para auditoria.
        # Só o nome de usuário informado e o motivo; nunca a senha.
        with db_session() as sessao_log:
            servicos.registrar_log(
                sessao_log,
                "LOGIN_FALHOU",
                f"Usuário informado: {login_corporativo[:80]} | motivo: "
                f"{erro.result.value if erro else 'desconhecido'}",
                None,
            )

        return _tela_login(
            mensagem,
            login_corporativo,
            proximo,
        )

    # Proteção para o caso de uma implementação LDAP retornar sucesso
    # sem devolver o dicionário com as informações do usuário.
    if not isinstance(dados_ldap, dict):
        return _tela_login(
            "A autenticação foi concluída, mas os dados do usuário "
            "não foram retornados pelo diretório corporativo.",
            login_corporativo,
            proximo,
        )

    # O e-mail retornado pelo LDAP será usado para encontrar a pessoa
    # cadastrada como aprovadora no banco do sistema.
    email_ldap = str(
        dados_ldap.get("email") or ""
    ).strip().lower()

    # O LDAP precisa devolver um e-mail para que o sistema relacione
    # a identidade corporativa ao cadastro interno do aprovador.
    if not email_ldap:
        return _tela_login(
            "Sua conta foi autenticada, mas o LDAP não retornou seu "
            "e-mail corporativo. Solicite a verificação do seu cadastro "
            "no diretório corporativo.",
            login_corporativo,
            proximo,
        )

    with db_session() as sessao:
        # Acha a pessoa pelo e-mail (ou pelo usuário de rede, se o e-mail
        # mudou). Quem entra pela primeira vez é cadastrado sozinho, sem
        # nenhum poder, e fica na fila de classificação do administrador.
        usuario, criado, recusa = servicos.localizar_ou_cadastrar(
            sessao,
            dados_ldap,
        )

        if usuario is None:
            servicos.registrar_log(
                sessao,
                "LOGIN_NEGADO",
                f"{email_ldap}: autenticado no diretório, mas não pode se "
                f"cadastrar sozinho ({recusa}).",
                None,
            )

            if recusa == "dominio":
                return _tela_login(
                    "Seu usuário corporativo foi autenticado, mas o domínio "
                    "do seu e-mail não está autorizado a se cadastrar neste "
                    "sistema. Procure o administrador.",
                    login_corporativo,
                    proximo,
                )

            return _tela_login(
                "Seu usuário corporativo foi autenticado, mas não está "
                "cadastrado neste sistema. Procure o administrador.",
                login_corporativo,
                proximo,
            )

        # Conta desativada pelo administrador.
        if not usuario.ativo:
            servicos.registrar_log(
                sessao,
                "LOGIN_NEGADO",
                f"{email_ldap}: conta desativada.",
                usuario.id,
            )
            return _tela_login(
                "Seu acesso está desativado. Procure o administrador.",
                login_corporativo,
                proximo,
            )

        # Cadastrada, mas ainda sem área de aprovação ou papel autorizado.
        if not _usuario_autorizado_na_aprovacao(
            sessao,
            usuario,
        ):
            aguardando = bool(
                usuario.autocadastro_em and not usuario.classificado_em
            )

            servicos.registrar_log(
                sessao,
                "LOGIN_AGUARDANDO" if aguardando else "LOGIN_NEGADO",
                f"{email_ldap}: autenticado, mas sem permissão na Área de "
                "Aprovação"
                + (" (aguardando classificação)." if aguardando else "."),
                usuario.id,
            )

            if aguardando:
                return _tela_login(
                    "Seu acesso foi registrado e está aguardando a liberação "
                    "do administrador. Assim que ele classificar o seu "
                    "usuário, entre de novo.",
                    login_corporativo,
                    proximo,
                )

            return _tela_login(
                "Seu usuário corporativo foi autenticado, mas não possui "
                "permissão para acessar a Área de Aprovação.",
                login_corporativo,
                proximo,
            )

        # Mantém o nome e o setor do cadastro alinhados aos dados
        # atuais do diretório, sem alterar papel nem áreas de aprovação.
        nome_ldap = str(
            dados_ldap.get("display_name") or ""
        ).strip()

        setor_ldap = str(
            dados_ldap.get("department") or ""
        ).strip()

        if nome_ldap:
            usuario.nome = nome_ldap

        if setor_ldap:
            usuario.setor = setor_ldap

        usuario.ultimo_login_em = datetime.now()

        # A sessão guarda somente o ID interno usado pelas rotas
        # existentes. A senha e os dados técnicos do LDAP não são salvos.
        sess["uid"] = usuario.id

        # Registra o acesso para auditoria sem armazenar senha,
        # DN, grupos ou outros dados sensíveis do LDAP.
        servicos.registrar_log(
            sessao,
            "LOGIN_LDAP",
            f"Acesso LDAP de {usuario.email}",
            usuario.id,
        )

    # Decodifica o destino informado pelo formulário.
    destino = unquote(proximo)

    # Evita redirecionamentos para endereços externos.
    # Somente caminhos internos iniciados por uma única barra são aceitos.
    if (
        not destino.startswith("/")
        or destino.startswith("//")
    ):
        destino = "/aprovacoes"

    return RedirectResponse(
        destino,
        status_code=303,
    )


@rt("/logout")
def encerrar_sessao(sess):
    """Encerra a sessão local da Área de Aprovação.

    O logout não altera nem encerra a conta corporativa. Ele apenas
    remove o acesso ativo dentro desta aplicação.
    """

    sess.pop("uid", None)

    return RedirectResponse(
        "/",
        status_code=303,
    )


@rt("/idioma/{codigo}")
def alterar_idioma(req, sess, codigo: str):
    """Altera o idioma da interface e retorna à página anterior."""

    sess["idioma"] = idiomas.definir(codigo)

    volta = req.headers.get("referer") or "/"

    # Quando o navegador envia a URL completa, mantém somente
    # o caminho interno da aplicação.
    if "://" in volta:
        parte_interna = volta.split("://", 1)[1]

        volta = (
            "/" + parte_interna.split("/", 1)[1]
            if "/" in parte_interna
            else "/"
        )

    # Impede que o endereço de retorno abra um site externo.
    if (
        not volta.startswith("/")
        or volta.startswith("//")
    ):
        volta = "/"

    return RedirectResponse(
        volta,
        status_code=303,
    )
