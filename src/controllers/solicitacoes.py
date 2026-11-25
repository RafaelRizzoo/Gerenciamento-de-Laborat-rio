"""Cadastro de produto: leitura da FDS, formulário, envio e recibo."""

import secrets
from datetime import date, datetime

from fasthtml.common import (
    A,
    B,
    Button,
    Div,
    Fieldset,
    Form,
    H2,
    Input,
    Label,
    Legend,
    Li,
    Ol,
    P,
    RedirectResponse,
    Span,
)

from src import config, services as servicos
from src.database import db_session
from src.models import (
    AREAS_APROVACAO,
    CLASSES_RISCO,
    FORMAS_APLICACAO,
    par_valido,
    PRAZOS_UTILIZACAO,
    Produto,
    SIM_NAO,
    tecnico_da_area,
    TECNICOS_SEGURANCA,
    UNIDADES,
    UNIDADES_CONSUMO,
)
from src.services import extracao
from src.utilitarios import _CAS_FORMATO, _data, _ler_cas, _msg
from src.views import componentes as ui
from src.views.solicitacao import _formulario_solicitacao
from src.web import eu, rt


@rt("/solicitacoes/nova")
def get(req, erro: str = ""):
    """Passo 1: anexar a FDS. Os dados são extraídos dela no passo 2.

    Aberto: qualquer colaborador cadastra sem login. Quem não está
    identificado informa nome e e-mail no passo 2.
    """
    usuario = eu(req)

    formulario = Form(
        Fieldset(
            Legend("Ficha de Dados de Segurança"),
            P(
                "Anexe a FDS mais recente fornecida pelo fabricante, em PDF. "
                "O sistema lê o documento e preenche o que encontrar; você "
                "confere e completa o resto no passo seguinte.",
                cls="texto-mudo",
            ),
            Label(
                Span("Arquivo da FDS", Span(" *", cls="obr"), cls="rot"),
                Input(type="file", name="arquivo_fds", accept=".pdf", required=True),
                Span(
                    f"Somente PDF, até {config.MAX_UPLOAD_MB} MB. A leitura acontece "
                    "no próprio servidor - o arquivo não sai da rede interna.",
                    cls="ajuda",
                ),
                cls="campo",
            ),
            cls="secao",
        ),
        Div(
            Button("Ler a FDS e continuar", cls="btn verde", type="submit"),
            A("Cancelar", href="/", cls="btn secundario"),
            cls="barra-acoes",
        ),
        method="post",
        action="/solicitacoes/ler-fds",
        enctype="multipart/form-data",
    )

    return ui.pagina(
        "Nova solicitação de produto químico",
        ui.alerta(erro, "erro") if erro else None,
        Div(
            Div(
                Div(Span("1", cls="num"), Span("Anexar a FDS"), cls="etapa-form atual"),
                Div(Span("2", cls="num"), Span("Conferir e completar"), cls="etapa-form"),
                Div(Span("3", cls="num"), Span("Enviar para aprovação"), cls="etapa-form"),
                cls="passos-form",
            ),
            cls="card",
        ),
        Div(
            Div(H2("Passo 1 de 3 - documento do produto"), cls="card-titulo"),
            formulario,
            cls="card",
        ),
        usuario=usuario,
        subtitulo="A leitura da FDS preenche automaticamente parte do formulário",
    )


_RASCUNHOS: dict[str, dict] = {}


_RASCUNHO_VALIDADE = 3600  # segundos


_RASCUNHO_MAXIMO = 50


def _limpar_rascunhos() -> None:
    agora = datetime.now().timestamp()
    velhos = [
        t for t, r in _RASCUNHOS.items() if agora - r["criado"] > _RASCUNHO_VALIDADE
    ]
    for t in velhos:
        _RASCUNHOS.pop(t, None)
    while len(_RASCUNHOS) > _RASCUNHO_MAXIMO:
        _RASCUNHOS.pop(next(iter(_RASCUNHOS)), None)


def _guardar_rascunho(conteudo: bytes, nome: str, content_type: str | None) -> str:
    _limpar_rascunhos()
    token = secrets.token_urlsafe(16)
    _RASCUNHOS[token] = {
        "conteudo": conteudo,
        "nome": nome,
        "content_type": content_type,
        "criado": datetime.now().timestamp(),
    }
    return token


@rt("/solicitacoes/ler-fds")
async def post(req):
    """Recebe a FDS, extrai o que consegue e mostra o formulário do passo 2."""
    usuario = eu(req)
    form = await req.form()
    enviado = form.get("arquivo_fds")
    if enviado is None or not getattr(enviado, "filename", ""):
        return RedirectResponse(
            _msg("/solicitacoes/nova", "erro", "Selecione o arquivo da FDS."),
            status_code=303,
        )
    conteudo = await enviado.read()
    if len(conteudo) > config.MAX_UPLOAD_BYTES:
        return RedirectResponse(
            _msg("/solicitacoes/nova", "erro",
                 f"O arquivo excede o limite de {config.MAX_UPLOAD_MB} MB."),
            status_code=303,
        )
    if not conteudo[:5].startswith(b"%PDF"):
        return RedirectResponse(
            _msg("/solicitacoes/nova", "erro",
                 "O arquivo não é um PDF válido. Anexe a FDS em PDF."),
            status_code=303,
        )

    dados, preenchidos, aviso = extracao.extrair_de_pdf(conteudo, enviado.filename or "")
    token = _guardar_rascunho(
        conteudo, enviado.filename, getattr(enviado, "content_type", None)
    )
    return _formulario_solicitacao(
        usuario, token, enviado.filename, dados, preenchidos, aviso
    )


@rt("/solicitacoes/nova")
async def post(req, sess):
    """Passo 3: valida tudo, grava a solicitação e dispara o fluxo."""
    usuario = eu(req)
    form = await req.form()
    dados = {k: (v.strip() if isinstance(v, str) else v) for k, v in form.items()}

    token = dados.get("token") or ""
    rascunho = _RASCUNHOS.get(token)
    if not rascunho:
        return RedirectResponse(
            _msg("/solicitacoes/nova", "erro",
                 "A sessão do formulário expirou. Anexe a FDS novamente."),
            status_code=303,
        )

    riscos = [r for r in form.getlist("riscos") if r in CLASSES_RISCO]
    unidade_solicitante = dados.get("unidade_solicitante") or ""
    revisao = _data(dados.get("data_revisao_fds"))

    def voltar(mensagem: str):
        """Reapresenta o passo 2 com o que o usuário já digitou."""
        preservado = dict(dados)
        preservado["riscos"] = riscos
        return _formulario_solicitacao(
            usuario, token, rascunho["nome"], preservado,
            preenchidos=[], erro=mensagem,
        )

    # --- validações automáticas (todos os campos são obrigatórios) ---
    obrigatorios = [
        ("nome_comercial", "Nome comercial"),
        ("fabricante", "Nome do fabricante"),
        ("numero_cas", "Números CAS"),
        ("tipo_produto", "Tipo de produto"),
        ("estado_fisico", "Estado físico"),
        ("area_solicitante", "Área solicitante"),
        ("aplicacao", "Finalidade de uso"),
        ("forma_aplicacao", "Forma de aplicação"),
        ("prazo_utilizacao", "Prazo de utilização"),
        ("consumo_estimado", "Quantidade prevista"),
        ("unidade", "Unidade de medida"),
        ("inflamavel", "Inflamável"),
        ("cancerigeno", "Cancerígeno"),
        ("classificacao_ghs", "Classificação GHS"),
        ("observacoes", "Observações"),
    ]
    # O solicitante Tenaris pode ficar em branco quando a solicitação vem de
    # uma empresa terceira. Nesse caso o terceiro e o gestor do contrato
    # (que recebe os avisos) passam a ser obrigatórios.
    sem_solicitante_tenaris = not (
        dados.get("solicitante_nome") or dados.get("solicitante_email")
    )
    if sem_solicitante_tenaris:
        obrigatorios = [
            ("terceiro_nome", "Nome do solicitante terceiro"),
            ("terceiro_empresa", "Empresa do terceiro"),
            ("gestor_contrato", "Gestor Tenaris do contrato"),
            ("gestor_email", "E-mail do gestor"),
        ] + obrigatorios
    faltando =[rotulo for campo, rotulo in obrigatorios if not dados.get(campo)]
    if unidade_solicitante not in UNIDADES:
        faltando.append("Unidade solicitante")
    if not riscos:
        faltando.append("Classe de risco")
    if revisao is None:
        faltando.append("Data de revisão da FDS")
    if dados.get("inflamavel") not in SIM_NAO:
        faltando.append("Inflamável")
    if dados.get("cancerigeno") not in SIM_NAO:
        faltando.append("Cancerígeno")
    if dados.get("prazo_utilizacao") and dados["prazo_utilizacao"] not in PRAZOS_UTILIZACAO:
        faltando.append("Prazo de utilização")
    if dados.get("unidade") and dados["unidade"] not in UNIDADES_CONSUMO:
        faltando.append("Unidade de medida")
    if dados.get("forma_aplicacao") and dados["forma_aplicacao"] not in FORMAS_APLICACAO:
        faltando.append("Forma de aplicação")
    if faltando:
        return voltar("Preencha os campos obrigatórios: " + ", ".join(dict.fromkeys(faltando)) + ".")

    # A área tem de ser de fato da unidade escolhida: "Qualidade" existe em
    # Pinda e no MC, "TCHB" só no MC. Sem esta conferência o cadastro aceita
    # um par que não existe na planta.
    if not par_valido(unidade_solicitante, dados.get("area_solicitante")):
        return voltar(
            f"A área \"{dados.get('area_solicitante')}\" não é da unidade "
            f"{unidade_solicitante}. Escolha uma área da unidade selecionada."
        )

    # Solicitante terceiro é opcional, mas pela metade não serve: se a
    # solicitação vem de uma empresa terceira, precisamos saber de quem é a
    # empresa e quem na Tenaris responde pelo contrato.
    terceiro = {
        "terceiro_nome": "Nome do solicitante terceiro",
        "terceiro_empresa": "Empresa do terceiro",
        "gestor_contrato": "Gestor Tenaris do contrato",
    }
    if any(dados.get(c) for c in list(terceiro) + ["gestor_email"]):
        faltam_terceiro = [rot for c, rot in terceiro.items() if not dados.get(c)]
        if faltam_terceiro:
            return voltar(
                "Solicitação de empresa terceira: preencha também "
                + ", ".join(faltam_terceiro) + "."
            )
        if dados.get("gestor_email") and "@" not in dados["gestor_email"]:
            return voltar("Informe um e-mail válido para o gestor do contrato.")

    # O ponto de fulgor só faz sentido (e é exigido) para inflamáveis.
    if dados.get("inflamavel") == "SIM" and not dados.get("ponto_fulgor"):
        return voltar(
            "Produto inflamável: informe o ponto de fulgor (seção 9 da FDS)."
        )

    if dados.get("solicitante_email") and "@" not in dados["solicitante_email"]:
        return voltar("Informe um e-mail corporativo válido.")

    if revisao > date.today():
        return voltar("A data de revisão da FDS não pode estar no futuro.")

    # Um CAS por linha. A FDS traz um por substância da composição, então a
    # mistura tem vários; aqui só se confere o formato.
    cas = _ler_cas(dados.get("numero_cas"))
    invalidos = [c for c in cas if not _CAS_FORMATO.fullmatch(c)]
    if invalidos:
        return voltar(
            "Número CAS fora do formato: " + ", ".join(invalidos[:3])
            + ". O formato é 67-64-1."
        )
    if not cas:
        return voltar("Informe pelo menos um número CAS.")
    dados["cas"] = cas
    dados["numero_cas"] = cas[0]

    # Técnico de Segurança: área com responsável fixo manda; as demais pedem
    # a escolha do solicitante.
    tecnico = tecnico_da_area(unidade_solicitante, dados.get("area_solicitante"))
    if not tecnico:
        tecnico = (dados.get("tecnico_seguranca") or "").strip()
        if tecnico not in TECNICOS_SEGURANCA:
            return voltar(
                "Escolha o técnico de Segurança responsável por esta área."
            )
    dados["tecnico_seguranca"] = tecnico
    dados["unidade_solicitante"] = unidade_solicitante

    dados["fabricas"] = [unidade_solicitante]
    dados["setor_solicitante"] = dados.get("area_solicitante")
    dados["riscos"] = riscos
    # O controle regulatório (órgão, licença e validade) é preenchido pelo
    # Químico Responsável na análise: o solicitante não tem essa informação.

    arquivos = [
        {
            "tipo": "FDS",
            "nome": rascunho["nome"],
            "content_type": rascunho["content_type"],
            "conteudo": rascunho["conteudo"],
            "data_revisao": revisao,
        }
    ]

    with db_session() as s:
        duplicado = servicos.produto_duplicado(
            s, dados["nome_comercial"], dados["fabricante"]
        )
        if duplicado and not dados.get("confirmar_duplicado"):
            info = dict(dados)
            info["riscos"] = riscos
            info["_duplicado"] = f"{duplicado.codigo_interno} - {duplicado.nome_comercial}"
            info["_duplicado_url"] = f"/produtos/{duplicado.id}"
            return _formulario_solicitacao(
                usuario, token, rascunho["nome"], info, preenchidos=[],
                erro="Já existe um cadastro com esse nome comercial e fabricante. "
                     "Confira o registro indicado acima; se ainda assim for outro "
                     "produto, reenvie o formulário para confirmar.",
            )
        dados["codigo_interno"] = servicos.proximo_codigo(s)
        # O solicitante vem do formulário, não de quem está logado: assim dá
        # para cadastrar em nome de um colega que não tem acesso ao sistema.
        # Quem não mexeu no campo cai no próprio cadastro de qualquer forma,
        # porque ele vem preenchido com os dados de quem entrou.
        if not servicos.tecnico_por_nome(s, dados["tecnico_seguranca"]):
            return voltar(
                f"O técnico {dados['tecnico_seguranca']} ainda não tem login no "
                "sistema. Peça ao administrador para cadastrá-lo em Aprovações."
            )
        if sem_solicitante_tenaris:
            # Pedido de terceiro: quem recebe os avisos é o gestor do contrato.
            solicitante = servicos.obter_ou_criar_solicitante(
                s, dados.get("gestor_contrato"), dados.get("gestor_email")
            )
        else:
            solicitante = servicos.obter_ou_criar_solicitante(
                s, dados.get("solicitante_nome"), dados.get("solicitante_email")
            )
        produto = servicos.criar_solicitacao(s, dados, solicitante, arquivos)
        pid = produto.id

    _RASCUNHOS.pop(token, None)
    # Quem cadastrou sem login precisa continuar enxergando o que acabou de
    # enviar - a ficha só fica pública depois de aprovada.
    _guardar_minha(sess, pid)
    return RedirectResponse(f"/solicitacoes/recibo/{pid}", status_code=303)


_MINHAS_NA_SESSAO = 20


def _guardar_minha(sess, pid: int) -> None:
    """Marca na sessão do navegador que esta pessoa enviou esta solicitação."""
    try:
        minhas = [int(x) for x in (sess.get("minhas") or [])]
    except (TypeError, ValueError):
        minhas = []
    if pid not in minhas:
        minhas.append(pid)
    sess["minhas"] = minhas[-_MINHAS_NA_SESSAO:]


def _e_minha(sess, pid: int) -> bool:
    try:
        return pid in [int(x) for x in (sess.get("minhas") or [])]
    except (TypeError, ValueError):
        return False


@rt("/solicitacoes/recibo/{pid:int}")
def get(req, sess, pid: int):
    """Confirmação do envio, com o protocolo e o que acontece daqui pra frente."""
    usuario = eu(req)
    if usuario is None and not _e_minha(sess, pid):
        return RedirectResponse(f"/produtos/{pid}", status_code=303)

    with db_session() as s:
        produto = s.get(Produto, pid)
        if not produto:
            return ui.pagina("Solicitação não encontrada",
                             ui.alerta("Registro inexistente.", "erro"), usuario=usuario)
        codigo = produto.codigo_interno
        nome = produto.nome_comercial
        fabricante = produto.fabricante or "-"
        email = produto.solicitante.email if produto.solicitante else ""
        tecnico = produto.tecnico_seguranca.nome if produto.tecnico_seguranca else None

    areas = ", ".join(rotulo for _, rotulo in AREAS_APROVACAO)

    return ui.pagina(
        "Solicitação enviada",
        ui.alerta(
            f"Pronto! A solicitação foi registrada com o protocolo {codigo}.", "ok"
        ),
        Div(
            Div(H2("Comprovante"), cls="card-titulo"),
            Div(
                ui.item_ficha("Protocolo", Span(codigo, cls="mono")),
                ui.item_ficha("Produto", B(nome)),
                ui.item_ficha("Fabricante", fabricante),
                ui.item_ficha("Avisos enviados para", email),
                cls="ficha",
            ),
            cls="card",
        ),
        Div(
            Div(H2("O que acontece agora"), cls="card-titulo"),
            Ol(
                Li(B("Análise das áreas. "),
                   f"A solicitação está com {areas} ao mesmo tempo - não há ordem "
                   "entre elas, cada uma dá o seu parecer quando puder."),
                Li(B("Técnico de Segurança. "),
                   "Na Segurança, só o técnico responsável recebe a solicitação: ",
                   tecnico, ".")
                if tecnico else None,
                Li(B("Aprovador Final. "),
                   "Concluídas as áreas, a solicitação segue para o "
                   "Aprovador Final, que fecha a aprovação."),
                Li(B("Avisos. "),
                   "Você recebe um e-mail a cada parecer registrado e outro quando "
                   "o fluxo terminar. Se nada se mover, as áreas são cobradas "
                   "automaticamente a cada 7 dias."),
                cls="lista-passos",
            ),
            P(
                "Enquanto o servidor de e-mail da Tenaris não estiver configurado, "
                "os avisos ficam registrados dentro do sistema em vez de sair por "
                "e-mail.",
                cls="pequeno texto-mudo",
            ) if not config.SMTP_ATIVO else None,
            cls="card",
        ),
        Div(
            A("Acompanhar esta solicitação", href=f"/produtos/{pid}", cls="btn"),
            A("Cadastrar outro produto", href="/solicitacoes/nova", cls="btn secundario"),
            A("Voltar ao início", href="/", cls="btn secundario"),
            cls="barra-acoes",
        ),
        usuario=usuario,
        subtitulo=f"{codigo} - {nome}",
    )
