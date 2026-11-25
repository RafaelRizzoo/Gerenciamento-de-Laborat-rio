"""Página inicial e painel de indicadores."""

from fasthtml.common import A, Div, H2, Span
from sqlalchemy import desc, select

from src import config, services as servicos
from src.database import db_session, descricao_conexao
from src.models import Produto, Usuario
from src.views import componentes as ui
from src.views.listagens import _tabela_produtos
from src.web import eu, exigir_login, rt


@rt("/")
def get(req, erro: str = "", ok: str = ""):
    """Pagina inicial PUBLICA: hero de busca + atalhos para as areas do sistema."""
    usuario = eu(req)

    atalhos = [
        ui.cartao_atalho(
            ui.ICONES["fds"], "FDS",
            "Consulte as Fichas de Dados de Segurança dos produtos químicos cadastrados.",
            "/fds", "verde",
        ),
        ui.cartao_atalho(
            ui.ICONES["nova"], "Cadastro",
            "Cadastre um novo produto químico anexando a FDS e inicie o fluxo de aprovação.",
            "/solicitacoes/nova", "azul",
        ),
        ui.cartao_atalho(
            ui.ICONES["fdsr"], "FDSR",
            "Ficha com Dados de Segurança de Resíduos Químicos: o que é e qual "
            "norma a orienta.",
            "/fdsr", "verde",
        ),
        ui.cartao_atalho(
            ui.ICONES["kit"], "Kit Ambiental",
            "O que cada kit de contenção possui, para que serve e onde encontrar.",
            "/kit-ambiental", "azul",
        ),
        ui.cartao_atalho(
            ui.ICONES["controlados"], "Produtos Controlados",
            "Produtos sujeitos a controle da Polícia Federal e do Exército, com "
            "autorização e validade.",
            "/produtos-controlados", "verde",
        ),
        ui.cartao_atalho(
            ui.ICONES["recursos"], "Recursos e Documentos",
            "Procedimentos, formulários, normas externas e material de treinamento.",
            "/recursos", "azul",
        ),
        ui.cartao_atalho(
            ui.ICONES["aprovacoes"], "Aprovações",
            "Acompanhe o fluxo de aprovação e o status das solicitações.",
            "/aprovacoes", "verde", etiqueta=None if usuario else "login",
        ),
    ]

    return ui.molde_simples(
        "Início",
        ui.hero(),
        Div(
            ui.alerta(erro, "erro") if erro else None,
            ui.alerta(ok, "sucesso") if ok else None,
            Div(*atalhos, cls="atalhos"),
            cls="faixa-atalhos",
        ),
        usuario=usuario,
    )


@rt("/painel")
def get(req):
    """Dashboard com indicadores. Exige login."""
    barrado = exigir_login(req)
    if barrado:
        return barrado
    usuario = eu(req)
    with db_session() as s:
        ind = servicos.indicadores(s)
        recentes = list(
            s.scalars(select(Produto).order_by(desc(Produto.criado_em)).limit(8)).unique()
        )
        minhas_pendencias = servicos.solicitacoes_pendentes_de(
            s, s.get(Usuario, usuario.id)
        )[:5]

    kpis = Div(
        A(
            Div("Total de produtos", cls="rotulo"),
            Div(str(ind["total"]), cls="valor"),
            Div("cadastrados no sistema", cls="nota"),
            href="/historico",
            cls="kpi",
        ),
        A(
            Div("Em andamento", cls="rotulo"),
            Div(
                str(
                    ind["por_status"].get("PENDENTE", 0)
                    + ind["por_status"].get("EM_ANALISE", 0)
                ),
                cls="valor",
            ),
            Div("pendentes + em análise", cls="nota"),
            href="/aprovacoes",
            cls="kpi ambar",
        ),
        A(
            Div("Produtos Aprovados", cls="rotulo"),
            Div(str(ind["por_status"].get("APROVADO", 0)), cls="valor"),
            Div("liberados para uso", cls="nota"),
            href="/produtos",
            cls="kpi verde",
        ),
        A(
            Div("Produtos Reprovados", cls="rotulo"),
            Div(str(ind["por_status"].get("REPROVADO", 0)), cls="valor"),
            Div("não liberados", cls="nota"),
            href="/historico?status=REPROVADO",
            cls="kpi vermelho",
        ),
        A(
            Div("Descontinuados", cls="rotulo"),
            Div(str(ind["por_status"].get("DESCONTINUADO", 0)), cls="valor"),
            Div("fora de uso", cls="nota"),
            href="/historico?status=DESCONTINUADO",
            cls="kpi roxo",
        ),
        A(
            Div("Fichas FDS", cls="rotulo"),
            Div(str(ind["total_fds"]), cls="valor"),
            Div(f"{ind['total_documentos']} documentos no total", cls="nota"),
            href="/fds",
            cls="kpi azul-claro",
        ),
        cls="grade grade-6",
        style="margin-bottom:1.15rem",
    )

    alertas = []
    if not config.SMTP_ATIVO:
        alertas.append(
            ui.alerta(
                Span(
                    "Servidor de e-mail (SMTP) não configurado: as notificações estão sendo ",
                    "gravadas na ",
                    A("caixa de saída", href="/notificacoes"),
                    " em vez de enviadas.",
                ),
                "info",
            )
        )

    graficos = Div(
        Div(
            Div(H2("Produtos por categoria"), cls="card-titulo"),
            ui.barras(ind["por_categoria"][:8]),
            cls="card",
        ),
        Div(
            Div(
                H2("Pendências por área"),
                Span(cls="direita"),
                cls="card-titulo",
            ),
            ui.barras(ind["por_etapa"]) if ind["por_etapa"] else ui.vazio("Nenhuma pendência.", "✓"),
            cls="card",
        ),
        cls="grade grade-2",
    )

    tabela_recentes = Div(
        Div(
            H2("Últimas solicitações"),
            A("Ver histórico completo", href="/historico", cls="direita"),
            cls="card-titulo",
        ),
        _tabela_produtos(recentes),
        cls="card",
    )

    fila = Div(
        Div(H2("Aguardando sua análise"), cls="card-titulo"),
        _tabela_produtos(minhas_pendencias)
        if minhas_pendencias
        else ui.vazio("Nada pendente para o seu papel.", "✓"),
        cls="card",
    )

    return ui.pagina(
        "Painel de indicadores",
        *alertas,
        kpis,
        fila if usuario.papel != "SOLICITANTE" else None,
        graficos,
        tabela_recentes,
        usuario=usuario,
        subtitulo=f"Visão geral - banco: {descricao_conexao()}",
    )
