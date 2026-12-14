"""Tela de login corporativo para acesso à Área de Aprovação."""

from fasthtml.common import (
    A,
    B,
    Button,
    Div,
    Form,
    H2,
    I,
    Input,
    P,
    Span,
)

from src import config
from src.views import componentes as ui, idiomas


def _tela_login(
    mensagem: str | None = None,
    usuario: str = "",
    proximo: str = "/aprovacoes",
):
    """Monta a tela de login corporativo.

    A aparência original da tela é mantida. Essa função apenas apresenta
    os campos que serão usados na autenticação pelo LDAP.

    Args:
        mensagem:
            Erro de autenticação ou de autorização que será mostrado
            na tela.

        usuario:
            Matrícula, usuário CFB ou e-mail digitado anteriormente.
            O valor permanece preenchido caso o login apresente erro.

        proximo:
            Endereço para o qual a pessoa será enviada depois do login.
    """

    return idiomas.traduzir(
        (
            # Mantém o cabeçalho original da página.
            *ui.cabeca("Acesso à Área de Aprovação"),

            # Mantém o fundo e a caixa visual utilizados atualmente.
            Div(
                Div(
                    # Identificação da empresa, nome do sistema
                    # e seletor de idioma.
                    Div(
                        B(config.APP_EMPRESA),
                        Span("Gestão de Produtos Químicos"),
                        idiomas.seletor(),
                        cls="topo",
                    ),

                    # Mantém a faixa colorida da tela atual.
                    Div(
                        I(style="background:var(--verde)"),
                        I(style="background:var(--verde-claro)"),
                        I(style="background:var(--azul-claro)"),
                        I(style="background:var(--roxo)"),
                        cls="faixa",
                    ),

                    # Conteúdo central da tela de login.
                    Div(
                        H2("Entrar na Área de Aprovação"),

                        P(
                            "Use seu usuário e sua senha corporativos. "
                            "O acesso será permitido somente às pessoas "
                            "cadastradas como aprovadoras.",
                            cls="texto-mudo pequeno",
                        ),

                        # Exibe mensagens como senha incorreta,
                        # usuário não encontrado ou acesso não autorizado.
                        ui.alerta(mensagem, "erro")
                        if mensagem
                        else None,

                        # Envia as credenciais para a rota POST /login.
                        Form(
                            # O campo aceita matrícula Tenaris,
                            # usuário CFB ou e-mail corporativo.
                            ui.campo(
                                "Usuário corporativo",
                                "usuario",
                                "text",
                                usuario,
                                True,
                            ),

                            # A senha será usada somente para consultar
                            # o LDAP. A aplicação não deve armazená-la.
                            ui.campo(
                                "Senha corporativa",
                                "senha",
                                "password",
                                None,
                                True,
                            ),

                            # Guarda a página que deverá ser aberta
                            # depois que o acesso for autorizado.
                            Input(
                                type="hidden",
                                name="proximo",
                                value=proximo,
                            ),

                            Button(
                                "Entrar",
                                cls="btn",
                                type="submit",
                            ),

                            method="post",
                            action="/login",
                        ),

                        # A consulta pública continua acessível
                        # sem autenticação corporativa.
                        Div(
                            P(
                                "A consulta de produtos e documentos "
                                "não exige login: ",
                                A(
                                    "voltar ao início",
                                    href="/",
                                ),
                            ),
                            cls="login-dicas",
                        ),

                        cls="corpo",
                    ),

                    cls="login-caixa",
                ),

                cls="login-fundo",
            ),
        )
    )