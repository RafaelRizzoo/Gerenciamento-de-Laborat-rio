"""Tela de login."""

from fasthtml.common import A, B, Button, Code, Div, Form, H2, I, Input, P, Span

from src import config
from src.views import componentes as ui, idiomas


def _tela_login(mensagem: str | None = None, email: str = "", proximo: str = "/"):
    return idiomas.traduzir((
        *ui.cabeca("Acesso ao sistema"),
        Div(
            Div(
                Div(
                    B(config.APP_EMPRESA),
                    Span("Gestão de Produtos Químicos"),
                    idiomas.seletor(),
                    cls="topo",
                ),
                Div(
                    I(style="background:var(--verde)"),
                    I(style="background:var(--verde-claro)"),
                    I(style="background:var(--azul-claro)"),
                    I(style="background:var(--roxo)"),
                    cls="faixa",
                ),
                Div(
                    H2("Entrar"),
                    P(
                        "A identificação é necessária apenas para enviar novas "
                        "solicitações e registrar pareceres de aprovação.",
                        cls="texto-mudo pequeno",
                    ),
                    ui.alerta(mensagem, "erro") if mensagem else None,
                    Form(
                        ui.campo("E-mail corporativo", "email", "email", email, True),
                        ui.campo("Senha", "senha", "password", None, True),
                        Input(type="hidden", name="proximo", value=proximo),
                        Button("Entrar", cls="btn", type="submit"),
                        method="post",
                        action="/login",
                    ),
                    Div(
                        P(
                            "Consulta de produtos e FDS não exige login: ",
                            A("voltar ao início", href="/"),
                        ),
                        Div(
                            "Usuários de teste: ",
                            Code("ana.silva@tenaris.com"),
                            " ... senha ",
                            Code("tenaris123"),
                            cls="pequeno",
                        ),
                        cls="login-dicas",
                    ),
                    cls="corpo",
                ),
                cls="login-caixa",
            ),
            cls="login-fundo",
        ),
    ))
