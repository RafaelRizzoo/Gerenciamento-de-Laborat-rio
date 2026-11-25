"""Consulta de produtos, classificação e ficha (detalhe) do produto."""

from fasthtml.common import (
    A,
    B,
    Br,
    Button,
    Div,
    Form,
    H2,
    Hr,
    Input,
    Label,
    P,
    Span,
    Table,
    Tbody,
    Td,
    Th,
    Thead,
    Tr,
)
from sqlalchemy import desc, select

from src import services as servicos
from src.controllers.solicitacoes import _e_minha
from src.database import db_session
from src.models import (
    CATEGORIAS,
    EPIS,
    FDS_VALIDADE_ANOS,
    FLUXO_APROVACAO,
    LogAuditoria,
    MOTIVOS_REPROVACAO,
    ORGAOS_CONTROLADORES,
    Produto,
    TIPOS_DOCUMENTO,
    Usuario,
)
from src.views import componentes as ui
from src.views.fds import _pontos_semaforo
from src.views.listagens import _barra_filtros, _tabela_eventos, _tabela_produtos
from src.web import eu, rt


@rt("/produtos")
def get(req, q: str = "", status: str = "", categoria: str = ""):
    """Consulta aberta. Sem login, apenas produtos APROVADOS aparecem."""
    usuario = eu(req)
    publico = usuario is None
    if publico:
        status = "APROVADO"
    with db_session() as s:
        produtos = servicos.buscar_produtos(
            s, q, status or "APROVADO", categoria, somente_aprovados=not status
        )
    return ui.pagina(
        "Produtos químicos",
        Div(
            _barra_filtros(
                "/produtos", q, status or "APROVADO", categoria, com_status=not publico
            ),
            cls="card",
        ),
        ui.alerta(
            "Consulta pública: são exibidos apenas os produtos aprovados e liberados "
            "para uso. Para ver solicitações em análise, reprovadas ou descontinuadas, "
            "é necessário entrar no sistema.",
            "info",
        )
        if publico
        else None,
        Div(
            Div(
                H2("Resultado da consulta"),
                Span(f"{len(produtos)} produto(s)", cls="direita"),
                cls="card-titulo",
            ),
            _tabela_produtos(produtos, mostrar_fluxo=not publico),
            cls="card",
        ),
        usuario=usuario,
        subtitulo="Catálogo de produtos químicos cadastrados",
    )


@rt("/classificacao")
def get(req, q: str = "", categoria: str = ""):
    """Consulta aberta de classificação de perigo (GHS, ONU, EPI)."""
    usuario = eu(req)
    with db_session() as s:
        produtos = servicos.buscar_produtos(
            s, q, categoria=categoria, somente_aprovados=usuario is None, limite=None
        )
    linhas = [
        Tr(
            Td(A(p.codigo_interno, href=f"/produtos/{p.id}"), cls="mono nowrap"),
            Td(B(p.nome_comercial), Br(),
               Span(p.fabricante, cls="pequeno texto-mudo")),
            Td(p.categoria or "-"),
            Td(p.estado_fisico or "-"),
            Td(p.classificacao_ghs or Span("não informada", cls="texto-mudo")),
            Td(Span(p.onu_numero, cls="mono") if p.onu_numero else "-", cls="nowrap"),
            Td(p.epi_recomendado or "-", cls="pequeno"),
            Td(ui.badge(p.status)),
        )
        for p in produtos
    ]
    tabela = (
        Div(
            Table(
                Thead(
                    Tr(
                        Th("Código"), Th("Produto"), Th("Categoria"), Th("Estado físico"),
                        Th("Classificação GHS"), Th("ONU"), Th("EPI recomendado"), Th("Status"),
                    )
                ),
                Tbody(*linhas),
                cls="dados",
            ),
            style="overflow-x:auto",
        )
        if linhas
        else ui.vazio("Nenhum produto encontrado.", "◈")
    )
    busca = Form(
        Div(
            ui.campo("Buscar", "q", valor=q,
                     placeholder="produto, fabricante, código, CAS ou classificação"),
            ui.campo("Categoria", "categoria", valor=categoria, opcoes=CATEGORIAS),
            Div(
                Button("Filtrar", cls="btn", type="submit"),
                A("Limpar", href="/classificacao", cls="btn secundario"),
                cls="acao",
            ),
            cls="filtros",
        ),
        method="get",
        action="/classificacao",
    )
    return ui.pagina(
        "Classificação de perigo",
        Div(busca, cls="card"),
        ui.alerta(
            "A classificação abaixo reproduz o que consta na FDS do produto. "
            "Em caso de divergência, a FDS do fabricante prevalece.",
            "aviso",
        ),
        Div(
            Div(
                H2("Classificação, riscos e cuidados"),
                Span(f"{len(produtos)} produto(s)", cls="direita"),
                cls="card-titulo",
            ),
            tabela,
            cls="card",
        ),
        usuario=usuario,
        subtitulo="Classificação GHS, número ONU e EPI recomendado por produto",
    )


@rt("/produtos/{pid}")
def get(req, sess, pid: int, ok: str = "", erro: str = ""):
    usuario = eu(req)
    publico = usuario is None
    # Quem enviou a solicitação sem login acompanha a própria ficha enquanto
    # durar a sessão do navegador, mesmo antes da aprovação.
    minha = publico and _e_minha(sess, pid)
    with db_session() as s:
        produto = s.get(Produto, pid)
        if not produto:
            return ui.pagina(
                "Produto não encontrado",
                ui.alerta("Registro inexistente.", "erro"),
                usuario=usuario,
            )
        if publico and not minha and not produto.disponivel_publico:
            return ui.pagina(
                "Produto não disponível para consulta pública",
                ui.alerta(
                    "Somente produtos aprovados ficam disponíveis sem login. "
                    "Se você participa do fluxo de aprovação, entre no sistema.",
                    "aviso",
                ),
                Div(
                    A("Entrar no sistema", href=f"/login?proximo=/produtos/{pid}", cls="btn"),
                    A("Consultar produtos aprovados", href="/produtos", cls="btn secundario"),
                    cls="barra-acoes",
                ),
                usuario=usuario,
            )
        u_atual = None if publico else s.get(Usuario, usuario.id)
        areas_permitidas = (
            [] if publico else servicos.areas_para_decidir(s, u_atual, produto)
        )
        pode = bool(areas_permitidas)
        # Renovação: o responsável pelo produto manda de volta para a aprovação
        # quando faltam 6 meses ou menos para vencer (ou já venceu).
        pode_renovar = (
            not publico and produto.pode_renovar
            and servicos.pode_renovar(u_atual, produto)
        )
        # Técnicos que podem assumir a Segurança (só o admin usa esta lista).
        tecnicos_troca = (
            servicos.aprovadores_da_area(s, "SEGURANCA")
            if (not publico and usuario is not None and usuario.papel == "ADMIN")
            else []
        )
        # Na ordem da lista oficial, não na ordem em que foram marcados.
        epis_marcados = set(produto.epis_nomes)
        epis_obrigatorios = [e for e in EPIS if e in epis_marcados]
        # Já existe controle registrado? O Químico edita em vez de recomeçar.
        controle_atual = {}
        for c in produto.controles:
            controle_atual = {
                "orgao": c.orgao,
                "numero_licenca": c.numero_licenca or "",
                "validade_licenca": (
                    c.validade_licenca.isoformat() if c.validade_licenca else ""
                ),
            }
            break
        eventos = (
            []
            if publico
            else list(
                s.scalars(
                    select(LogAuditoria)
                    .where(LogAuditoria.produto_id == pid)
                    .order_by(desc(LogAuditoria.criado_em))
                ).unique()
            )
        )

    ficha = Div(
        ui.item_ficha("Código interno", Span(produto.codigo_interno, cls="mono")),
        ui.item_ficha("Nome comercial", B(produto.nome_comercial)),
        ui.item_ficha("Nome técnico", produto.nome_tecnico),
        ui.item_ficha("Fabricante", produto.fabricante),
        ui.item_ficha("Categoria", produto.categoria),
        ui.item_ficha("Tipo de produto", produto.tipo_produto),
        ui.item_ficha(
            "Números CAS",
            Div(*[Span(c, cls="chip") for c in produto.cas_numeros], cls="chips")
            if produto.cas_numeros else None,
        ),
        ui.item_ficha("Estado físico", produto.estado_fisico),
        ui.item_ficha(
            "Unidades autorizadas",
            Div(*[Span(n, cls="chip fabrica") for n in produto.fabricas_nomes],
                cls="fds-etiquetas")
            if produto.fabricas_nomes
            else None,
            largo=True,
        ),
        ui.item_ficha("Processo em que é utilizado", produto.processo),
        ui.item_ficha("Unidade solicitante", produto.unidade_da_solicitacao),
        ui.item_ficha("Área solicitante", produto.area_solicitante
                      or produto.setor_solicitante),
        ui.item_ficha("Técnico de Segurança responsável",
                      produto.tecnico_seguranca.nome
                      if produto.tecnico_seguranca else None),
        ui.item_ficha("Forma de aplicação", produto.forma_aplicacao),
        ui.item_ficha("Prazo de utilização", produto.prazo_utilizacao),
        ui.item_ficha("Local de armazenamento", produto.local_armazenamento),
        ui.item_ficha(
            "Consumo estimado",
            f"{produto.consumo_estimado} {produto.unidade or ''}".strip()
            if produto.consumo_estimado
            else None,
        ),
        ui.item_ficha("Classificação GHS", produto.classificacao_ghs),
        ui.item_ficha("Número ONU", produto.onu_numero),
        ui.item_ficha("Inflamável", produto.inflamavel_label),
        ui.item_ficha("Cancerígeno", produto.cancerigeno_label),
        ui.item_ficha("Ponto de fulgor", produto.ponto_fulgor),
        ui.item_ficha("Funcionários expostos", produto.expostos_label),
        ui.item_ficha(
            "Classes de risco",
            Div(*[Span(r, cls="chip risco") for r in produto.riscos_nomes],
                cls="fds-etiquetas")
            if produto.riscos_nomes
            else None,
            largo=True,
        ),
        ui.item_ficha("Composição", produto.composicao, largo=True),
        ui.item_ficha("Aplicação / finalidade", produto.aplicacao, largo=True),
        ui.item_ficha("Necessidade de uso", produto.necessidade_uso, largo=True),
        ui.item_ficha("Função dos colaboradores expostos", produto.funcoes_expostas,
                      largo=True),
        ui.item_ficha("Solicitante terceiro", produto.terceiro_label, largo=True),
        ui.item_ficha(
            "Gestor Tenaris do contrato",
            f"{produto.gestor_contrato} ({produto.gestor_email})"
            if produto.gestor_contrato and produto.gestor_email
            else produto.gestor_contrato,
            largo=True,
        ),
        ui.item_ficha("EPI recomendado", produto.epi_recomendado, largo=True),
        ui.item_ficha("Restrições de uso", produto.restricoes_uso, largo=True),
        ui.item_ficha("Observações", produto.observacoes, largo=True),
        ui.item_ficha(
            "Solicitante",
            (
                f"{produto.solicitante.nome} - {produto.criado_em.strftime('%d/%m/%Y')}"
                if publico
                else f"{produto.solicitante.nome} ({produto.solicitante.email}) - "
                f"{produto.criado_em.strftime('%d/%m/%Y %H:%M')}"
            ),
            largo=True,
        ),
        ui.item_ficha("Motivo do encerramento", produto.motivo_encerramento, largo=True)
        if produto.motivo_encerramento
        else None,
        cls="ficha",
    )

    # EPI definido pela Segurança: destaque, porque é o que quem vai manusear
    # o produto precisa ver primeiro.
    cartao_epi = (
        Div(
            Div(
                H2("EPI obrigatório"),
                Span(f"{len(epis_obrigatorios)} item(ns)", cls="direita"),
                cls="card-titulo",
            ),
            P("Definido pela área de Segurança na análise desta FDS.",
              cls="pequeno texto-mudo"),
            Div(*[Span(e, cls="chip epi") for e in epis_obrigatorios], cls="lista-epi"),
            cls="card destaque-epi",
        )
        if epis_obrigatorios
        else None
    )

    rotulos_areas = dict(FLUXO_APROVACAO)
    form_decisao = (
        Form(
            # Quem responde por mais de uma área escolhe por qual está opinando.
            ui.campo(
                "Registrar parecer como", "area", valor=areas_permitidas[0],
                obrigatório=True,
                opcoes=[(a, rotulos_areas.get(a, a)) for a in areas_permitidas],
            )
            if len(areas_permitidas) > 1
            else Input(type="hidden", name="area",
                       value=areas_permitidas[0] if areas_permitidas else ""),
            ui.campo(
                "Parecer técnico",
                "parecer",
                linhas=3,
                obrigatório=True,
                ajuda="O parecer fica registrado no histórico do produto.",
            ),
            ui.campo(
                "Motivo (obrigatório ao reprovar)", "motivo", opcoes=MOTIVOS_REPROVACAO,
                ajuda="Só é usado quando a decisão é reprovar.",
            ),
            # A área de Segurança define o EPI obrigatório a partir da FDS.
            Div(
                Span("EPI obrigatório para este produto", cls="rot"),
                P(
                    "Marque o que a FDS exige. O que você marcar aqui aparece na "
                    "ficha do produto e no aviso de aprovação.",
                    cls="pequeno texto-mudo",
                ),
                Div(
                    *[
                        Label(
                            Input(type="checkbox", name="epis", value=e,
                                  checked=(e in epis_marcados)),
                            Span(e),
                            cls="caixa-marcar",
                        )
                        for e in EPIS
                    ],
                    cls="grupo-marcar",
                ),
                cls="campo",
            ) if "SEGURANCA" in areas_permitidas else None,
            # A área de Saúde avalia a exposição ocupacional: quantas pessoas
            # têm contato direto e em que função. Saiu do cadastro porque o
            # solicitante não sabe responder.
            Div(
                Span("Exposição ocupacional", cls="rot"),
                P(
                    "Avaliação da área de Saúde. Aparece na ficha do produto "
                    "depois de aprovado.",
                    cls="pequeno texto-mudo",
                ),
                Div(
                    ui.campo(
                        "Funcionários expostos", "funcionarios_expostos", "number",
                        valor=("" if produto.funcionarios_expostos is None
                               else str(produto.funcionarios_expostos)),
                        ajuda="Quantas pessoas têm contato direto com o produto.",
                    ),
                    ui.campo(
                        "Função dos colaboradores expostos", "funcoes_expostas",
                        valor=produto.funcoes_expostas or "",
                        placeholder="Ex.: operador de pintura, mecânico de manutenção",
                    ),
                    cls="linha-form",
                ),
                cls="campo",
            ) if "SAUDE" in areas_permitidas else None,
            # O Químico Responsável é quem sabe se o produto é controlado e
            # qual a licença - o solicitante não tem essa informação.
            Div(
                Span("Controle regulatório", cls="rot"),
                P(
                    "Produto sujeito a controle da Polícia Federal, Polícia Civil "
                    "ou Exército? Informe o órgão e a licença.",
                    cls="pequeno texto-mudo",
                ),
                Div(
                    ui.campo("Produto controlado", "orgao_controlador",
                             opcoes=[("NAO", "Não controlado")]
                             + [(k, v) for k, v in ORGAOS_CONTROLADORES.items()],
                             valor=controle_atual.get("orgao", "NAO")),
                    ui.campo("Número da licença", "numero_licenca",
                             valor=controle_atual.get("numero_licenca", "")),
                    ui.campo("Validade da licença", "validade_licenca", tipo="date",
                             valor=controle_atual.get("validade_licenca", "")),
                    cls="linha-form",
                ),
                cls="campo",
            ) if "QUIMICO_RESPONSAVEL" in areas_permitidas else None,
            Div(
                Button("Aprovar", cls="btn verde", type="submit", name="decisao",
                       value="APROVADO"),
                Button("Reprovar", cls="btn vermelho", type="submit", name="decisao",
                       value="REPROVADO"),
                cls="barra-acoes",
            ),
            method="post",
            action=f"/produtos/{produto.id}/decisao",
        )
        if pode
        else None
    )

    docs_visiveis = (
        [d for d in produto.documentos if d.tipo in ("FDS", "FICHA_EMERGENCIA")]
        if publico
        else list(produto.documentos)
    )
    documentos = Div(
        Div(
            H2("Documentos de segurança" if publico else "Documentos anexados"),
            Span(f"{len(docs_visiveis)} arquivo(s)", cls="direita"),
            cls="card-titulo",
        ),
        Div(*[ui.cartao_documento(d) for d in docs_visiveis], cls="docs")
        if docs_visiveis
        else ui.vazio("Nenhum documento disponível.", "▣"),
        Hr(style="border:0;border-top:1px solid var(--cinza-fundo);margin:1.1rem 0")
        if not publico
        else None,
        Form(
            Div(
                ui.campo(
                    "Tipo do documento", "tipo", opcoes=[(k, v) for k, v in TIPOS_DOCUMENTO.items()],
                    obrigatório=True,
                ),
                Label(
                    Span("Arquivo", Span(" *", cls="obr"), cls="rot"),
                    Input(type="file", name="arquivo", required=True),
                    cls="campo",
                ),
                ui.campo("Data de revisão", "data_revisao", tipo="date",
                         ajuda="Obrigatória para FDS."),
                Div(Button("Anexar", cls="btn secundario", type="submit"), cls="acao"),
                cls="filtros",
            ),
            method="post",
            action=f"/produtos/{produto.id}/documentos",
            enctype="multipart/form-data",
        )
        if not publico
        else None,
        cls="card",
    )

    acoes_status = []
    if not publico and usuario.papel in ("ADMIN", "APROVADOR_FINAL", "QUIMICO_RESPONSAVEL"):
        if produto.status == "APROVADO":
            acoes_status.append(
                Form(
                    ui.campo("Motivo da descontinuação", "motivo", linhas=2, obrigatório=True),
                    Button("Descontinuar produto", cls="btn vermelho", type="submit"),
                    method="post",
                    action=f"/produtos/{produto.id}/descontinuar",
                )
            )
        elif produto.status == "DESCONTINUADO":
            acoes_status.append(
                Form(
                    P("Reativar este produto e devolvê-lo ao catálogo de aprovados."),
                    Button("Reativar produto", cls="btn verde", type="submit"),
                    method="post",
                    action=f"/produtos/{produto.id}/reativar",
                )
            )

    situacao = produto.fds_situacao
    fds = produto.fds
    if fds:
        linhas_fds = [
            Tr(
                Td(Span(f"v{d.versao}", cls="mono nowrap")),
                Td(
                    d.data_revisao.strftime("%d/%m/%Y")
                    if d.data_revisao
                    else Span("não informada", cls="texto-mudo"),
                    cls="nowrap",
                ),
                Td(
                    produto.fds_vencimento.strftime("%d/%m/%Y")
                    if d.id == fds.id and produto.fds_vencimento
                    else Span("-", cls="texto-mudo"),
                    cls="nowrap",
                ),
                Td(A(d.nome_arquivo, href=f"/documentos/{d.id}"), cls="pequeno"),
                Td(
                    Span("vigente", cls="badge aprovado")
                    if d.id == fds.id
                    else Span("anterior", cls="badge neutro")
                ),
            )
            for d in produto.fds_versoes
        ]
        venc_fds = produto.fds_vencimento
        if produto.data_aprovacao and venc_fds:
            resumo_validade = (
                f"Aprovada em {produto.data_aprovacao.strftime('%d/%m/%Y')}. "
                f"Validade de {FDS_VALIDADE_ANOS} anos: "
                + (
                    f"venceu em {venc_fds.strftime('%d/%m/%Y')}."
                    if situacao == "VENCIDA"
                    else f"vence em {venc_fds.strftime('%d/%m/%Y')}."
                )
            )
        else:
            resumo_validade = (
                f"A validade de {FDS_VALIDADE_ANOS} anos começa a contar quando "
                "o produto for aprovado."
            )
        bloco_renovacao = None
        if produto.em_renovacao:
            bloco_renovacao = ui.alerta(
                "Renovação em andamento: as áreas estão analisando de novo. O "
                "produto continua consultável com a aprovação atual até a "
                "nova aprovação sair.",
                "info",
            )
        elif pode_renovar:
            bloco_renovacao = Form(
                P(
                    "Esta aprovação está perto de vencer. Para renovar, o "
                    "produto passa pela aprovação de novo; não é preciso "
                    "cadastrar nada outra vez.",
                    cls="pequeno",
                ),
                Button("Renovar aprovação", cls="btn verde", type="submit"),
                method="post",
                action=f"/produtos/{produto.id}/renovar",
            )
        cartao_fds = Div(
            Div(
                H2("Ficha de Dados de Segurança"),
                Span(_pontos_semaforo(situacao), cls="direita"),
                cls="card-titulo",
            ),
            P(resumo_validade, cls="pequeno texto-mudo"),
            bloco_renovacao,
            Div(
                Table(
                    Thead(Tr(Th("Versão"), Th("Revisão"), Th("Vence em"),
                             Th("Arquivo"), Th(""))),
                    Tbody(*linhas_fds),
                    cls="dados",
                ),
                style="overflow-x:auto",
            ),
            cls="card",
        )
    else:
        cartao_fds = Div(
            Div(
                H2("Ficha de Dados de Segurança"),
                Span(_pontos_semaforo("SEM_FDS"), cls="direita"),
                cls="card-titulo",
            ),
            ui.vazio("Nenhuma FDS anexada a este produto.", "▣"),
            cls="card",
        )

    if produto.controles:
        cartao_controle = Div(
            Div(
                H2("Controle regulatório"),
                Span("produto controlado", cls="badge roxo direita"),
                cls="card-titulo",
            ),
            Div(
                Table(
                    Thead(Tr(Th("Órgão"), Th("Licença"), Th("Validade"))),
                    Tbody(
                        *[
                            Tr(
                                Td(B(c.orgao_label)),
                                Td(c.numero_licenca or Span("-", cls="texto-mudo"),
                                   cls="mono pequeno"),
                                Td(
                                    Span(
                                        c.validade_licenca.strftime("%d/%m/%Y"),
                                        cls="badge reprovado" if c.vencida else "badge aprovado",
                                    )
                                    if c.validade_licenca
                                    else Span("não informada", cls="texto-mudo"),
                                    cls="nowrap",
                                ),
                            )
                            for c in produto.controles
                        ]
                    ),
                    cls="dados",
                ),
                style="overflow-x:auto",
            ),
            cls="card",
        )
    else:
        cartao_controle = None

    # Só o administrador troca o técnico de Segurança de uma solicitação (por
    # ausência ou férias), e só enquanto a Segurança ainda não deu parecer.
    cartao_troca_tecnico = None
    if (
        not publico
        and usuario is not None
        and usuario.papel == "ADMIN"
        and produto.aberta
        and "SEGURANCA" in produto.areas_pendentes
        and tecnicos_troca
    ):
        atual = produto.tecnico_seguranca
        cartao_troca_tecnico = Div(
            Div(H2("Técnico de Segurança"), cls="card-titulo"),
            P(
                "Em caso de ausência, passe a análise de Segurança para outro "
                "técnico. A troca fica registrada no histórico.",
                cls="texto-mudo pequeno",
            ),
            Form(
                ui.campo(
                    "Responsável", "tecnico_id",
                    valor=str(atual.id) if atual else "",
                    opcoes=[(str(u.id), u.nome) for u in tecnicos_troca],
                    obrigatório=True,
                ),
                Div(Button("Trocar técnico", cls="btn", type="submit"), cls="barra-acoes"),
                method="post",
                action=f"/produtos/{produto.id}/tecnico-seguranca",
            ),
            cls="card",
        )

    coluna_esq = Div(
        Div(Div(H2("Ficha do produto"), Span(ui.badge(produto.status), cls="direita"),
                cls="card-titulo"), ficha, cls="card"),
        cartao_fds,
        cartao_controle,
        documentos,
        Div(Div(H2("Histórico de alterações"), cls="card-titulo"), _tabela_eventos(eventos),
            cls="card") if not publico else None,
    )
    coluna_dir = Div(
        Div(
            Div(
                H2("Fluxo de aprovação"),
                Span(
                    f"{produto.progresso[0]}/{produto.progresso[1]} etapas",
                    cls="direita",
                ),
                cls="card-titulo",
            ),
            ui.linha_fluxo(produto),
            cls="card",
        ),
        cartao_epi,
        cartao_troca_tecnico,
        # O cartão só aparece para quem tem alguma área pendente nesta
        # solicitação. Encerrada, ou de área que não é a sua, nem é exibido.
        Div(
            Div(H2("Registrar parecer"), cls="card-titulo"),
            form_decisao,
            cls="card",
        )
        if form_decisao is not None and not publico
        else None,
        # Aviso só para o administrador: sem isso ele procura um botão de
        # aprovar que, de propósito, não existe mais para o cargo dele.
        Div(
            P(
                "Você administra o sistema, mas o parecer de cada área é "
                "exclusivo de quem responde por ela. Para opinar, é preciso "
                "estar cadastrado como aprovador da área em Aprovações.",
                cls="texto-mudo pequeno",
            ),
            cls="card",
        )
        if (
            not publico
            and form_decisao is None
            and produto.aberta
            and usuario is not None
            and usuario.papel == "ADMIN"
        )
        else None,
        *[Div(Div(H2("Situação do produto"), cls="card-titulo"), a, cls="card") for a in acoes_status],
    )

    return ui.pagina(
        produto.nome_comercial,
        ui.alerta(ok, "sucesso") if ok else None,
        ui.alerta(erro, "erro") if erro else None,
        ui.alerta(
            Span(
                B("Aguardando correção do solicitante. "),
                produto.pendencia or "",
            ),
            "aviso",
        )
        if produto.aguardando_correcao
        else None,
        Div(
            coluna_esq,
            coluna_dir,
            cls="grade",
            style="grid-template-columns:minmax(0,1.65fr) minmax(280px,1fr)",
        ),
        usuario=usuario,
        subtitulo=f"{produto.codigo_interno} - {produto.fabricante}",
        acoes=[
            A("Editar ficha", href=f"/produtos/{produto.id}/editar", cls="btn")
            if not publico
            else None,
            A("Ver todos os produtos", href="/produtos", cls="btn secundario"),
        ],
    )
