"""Ações sobre o produto: editar, decidir, descontinuar, reativar, renovar e anexar documentos."""

from fasthtml.common import (
    A,
    B,
    Button,
    Div,
    Fieldset,
    Form,
    Input,
    Label,
    Legend,
    P,
    RedirectResponse,
    Span,
)
from sqlalchemy import select

from src import config, services as servicos
from src.database import db_session
from src.models import (
    AREAS_POR_UNIDADE,
    CLASSES_RISCO,
    Documento,
    EPIS,
    ESTADOS_FISICOS,
    FLUXO_APROVACAO,
    FORMAS_APLICACAO,
    ORGAOS_CONTROLADORES,
    par_valido,
    PRAZOS_UTILIZACAO,
    Produto,
    SIM_NAO,
    TIPOS_DOCUMENTO,
    TIPOS_PRODUTO,
    UNIDADES,
    UNIDADES_CONSUMO,
    Usuario,
)
from src.services import notificacoes
from src.utilitarios import _CAS_FORMATO, _data, _ler_cas, _ler_controles, _msg
from src.views import componentes as ui
from src.web import eu, exigir_login, exigir_papel, rt


@rt("/produtos/{pid}/editar")
def get(req, pid: int, erro: str = ""):
    """Edita identificação, aplicação e controle regulatório de um produto.

    Só quem aprova por alguma área pode editar - o solicitante e outros
    usuários logados não."""
    barrado = exigir_login(req)
    if barrado:
        return barrado
    usuario = eu(req)
    with db_session() as s:
        u_atual = s.get(Usuario, usuario.id)
        if not servicos.areas_do_usuario(s, u_atual):
            return RedirectResponse(
                _msg(f"/produtos/{pid}", "erro",
                     "Só aprovadores podem editar a ficha do produto."),
                status_code=303,
            )
        produto = s.get(Produto, pid)
        if not produto:
            return ui.pagina("Produto não encontrado",
                             ui.alerta("Registro inexistente.", "erro"), usuario=usuario)
        controles = {c.orgao: c for c in produto.controles}
        dados = {
            "nome_comercial": produto.nome_comercial,
            "fabricante": produto.fabricante or "",
            "numero_sap": produto.numero_sap or "",
            "tipo_produto": produto.tipo_produto or "",
            "numero_cas": "\n".join(produto.cas_numeros),
            "estado_fisico": produto.estado_fisico or "",
            "unidade_solicitante": produto.unidade_da_solicitacao or "",
            "area_solicitante": produto.area_solicitante or "",
            "aplicacao": produto.aplicacao or "",
            "forma_aplicacao": produto.forma_aplicacao or "",
            "prazo_utilizacao": produto.prazo_utilizacao or "",
            "consumo_estimado": produto.consumo_estimado or "",
            "unidade": produto.unidade or "",
            "terceiro_nome": produto.terceiro_nome or "",
            "terceiro_empresa": produto.terceiro_empresa or "",
            "gestor_contrato": produto.gestor_contrato or "",
            "gestor_email": produto.gestor_email or "",
            "inflamavel": produto.inflamavel or "",
            "cancerigeno": produto.cancerigeno or "",
            "ponto_fulgor": produto.ponto_fulgor or "",
            "classificacao_ghs": produto.classificacao_ghs or "",
            "onu_numero": produto.onu_numero or "",
            "observacoes": produto.observacoes or "",
        }
        riscos_marcados = set(produto.riscos_nomes)
        codigo, nome = produto.codigo_interno, produto.nome_comercial

    formulario = Form(
        Fieldset(
            Legend("Solicitante terceiro"),
            Div(
                ui.campo("Nome do solicitante terceiro", "terceiro_nome",
                         valor=dados["terceiro_nome"]),
                ui.campo("Empresa", "terceiro_empresa", valor=dados["terceiro_empresa"]),
                cls="linha-form",
            ),
            Div(
                ui.campo("Gestor Tenaris do contrato", "gestor_contrato",
                         valor=dados["gestor_contrato"]),
                ui.campo("E-mail do gestor", "gestor_email", tipo="email",
                         valor=dados["gestor_email"]),
                cls="linha-form",
            ),
            cls="secao",
        ),
        Fieldset(
            Legend("Identificação do produto"),
            Div(
                ui.campo("Nome comercial", "nome_comercial",
                         valor=dados["nome_comercial"], obrigatório=True),
                ui.campo("Nome do fabricante", "fabricante",
                         valor=dados["fabricante"], obrigatório=True),
                cls="linha-form",
            ),
            Div(
                ui.campo("Número SAP", "numero_sap", valor=dados["numero_sap"],
                         ajuda="Código do produto no SAP. Pode ser preenchido pelo aprovador."),
                cls="linha-form",
            ),
            Div(
                ui.campo("Números CAS", "numero_cas", valor=dados["numero_cas"],
                         linhas=5, ajuda="Um número por linha."),
                Div(
                    ui.campo("Tipo de produto", "tipo_produto",
                             valor=dados["tipo_produto"], opcoes=TIPOS_PRODUTO),
                    ui.campo("Estado físico", "estado_fisico",
                             valor=dados["estado_fisico"], opcoes=ESTADOS_FISICOS),
                    cls="coluna-form",
                ),
                cls="linha-dupla",
            ),
            cls="secao",
        ),
        Fieldset(
            Legend("Uso na planta"),
            Div(
                ui.campo("Unidade solicitante", "unidade_solicitante",
                         valor=dados["unidade_solicitante"], opcoes=UNIDADES,
                         obrigatório=True, ajuda="Onde o produto é utilizado."),
                ui.campo("Área solicitante", "area_solicitante",
                         valor=dados["area_solicitante"], grupos=AREAS_POR_UNIDADE,
                         obrigatório=True,
                         ajuda="Escolha uma área da unidade selecionada."),
                cls="linha-form",
            ),
            Div(
                ui.campo("Finalidade de uso", "aplicacao", valor=dados["aplicacao"],
                         linhas=5,
                         ajuda="Onde e como o produto será aplicado no processo."),
                Div(
                    ui.campo("Forma de aplicação", "forma_aplicacao",
                             valor=dados["forma_aplicacao"], opcoes=FORMAS_APLICACAO,
                             ajuda="Como o produto é aplicado no processo."),
                    ui.campo("Prazo de utilização", "prazo_utilizacao",
                             valor=dados["prazo_utilizacao"], opcoes=PRAZOS_UTILIZACAO),
                    cls="coluna-form",
                ),
                cls="linha-dupla",
            ),
            Div(
                ui.campo("Quantidade prevista", "consumo_estimado",
                         valor=dados["consumo_estimado"],
                         ajuda="Consumo em condições máximas."),
                ui.campo("Unidade de medida", "unidade", valor=dados["unidade"],
                         opcoes=UNIDADES_CONSUMO),
                cls="linha-dupla",
            ),
            cls="secao",
        ),
        Fieldset(
            Legend("Classificação de risco e controle"),
            Div(
                Span("Classe de risco", cls="rot"),
                Div(
                    *[
                        Label(
                            Input(type="checkbox", name="riscos", value=c,
                                  checked=(c in riscos_marcados)),
                            Span(c),
                            cls="caixa-marcar",
                        )
                        for c in CLASSES_RISCO
                    ],
                    cls="grupo-marcar",
                ),
                cls="campo",
            ),
            Div(
                ui.campo("Inflamável", "inflamavel", valor=dados["inflamavel"],
                         opcoes=[(k, v) for k, v in SIM_NAO.items()]),
                ui.campo("Cancerígeno", "cancerigeno", valor=dados["cancerigeno"],
                         opcoes=[(k, v) for k, v in SIM_NAO.items()]),
                ui.campo("Ponto de fulgor", "ponto_fulgor", valor=dados["ponto_fulgor"],
                         placeholder="Ex.: 32 °C",
                         ajuda="Obrigatório quando o produto for inflamável "
                               "(seção 9 da FDS)."),
                cls="linha-form",
            ),
            Div(
                ui.campo("Classificação GHS", "classificacao_ghs",
                         valor=dados["classificacao_ghs"]),
                ui.campo("Número ONU", "onu_numero", valor=dados["onu_numero"],
                         ajuda="Deixe vazio se não aplicável."),
                cls="linha-form",
            ),
            cls="secao",
        ),
        Fieldset(
            Legend("Observações"),
            ui.campo("Observações", "observacoes", valor=dados["observacoes"], linhas=3,
                     ajuda="Informações complementares para os aprovadores."),
            cls="secao",
        ),
        Fieldset(
            Legend("Controle regulatório"),
            P("Desmarque um órgão para remover o controle correspondente.",
              cls="pequeno texto-mudo"),
            *[
                Div(
                    Label(
                        Input(type="checkbox", name="orgaos", value=chave,
                              checked=(chave in controles)),
                        Span(B(rotulo)),
                        cls="caixa-marcar destacada",
                    ),
                    Div(
                        ui.campo(
                            "Número da licença", f"licenca_{chave}",
                            valor=(controles[chave].numero_licenca or ""
                                   if chave in controles else ""),
                        ),
                        ui.campo(
                            "Validade da licença", f"validade_{chave}", tipo="date",
                            valor=(
                                controles[chave].validade_licenca.isoformat()
                                if chave in controles and controles[chave].validade_licenca
                                else ""
                            ),
                        ),
                        cls="linha-form",
                    ),
                    cls="bloco-orgao",
                )
                for chave, rotulo in ORGAOS_CONTROLADORES.items()
            ],
            cls="secao",
        ),
        Div(
            Button("Salvar alterações", cls="btn verde", type="submit"),
            A("Cancelar", href=f"/produtos/{pid}", cls="btn secundario"),
            cls="barra-acoes",
        ),
        method="post",
        action=f"/produtos/{pid}/editar",
    )

    return ui.pagina(
        f"Editar: {nome}",
        ui.alerta(erro, "erro") if erro else None,
        ui.alerta(
            "Alterações aqui não reabrem o fluxo de aprovação. Toda mudança fica "
            "registrada no histórico do produto.",
            "info",
        ),
        Div(formulario, cls="card"),
        usuario=usuario,
        subtitulo=f"{codigo} - dados de identificação, aplicação e controle",
        acoes=[A("Voltar à ficha", href=f"/produtos/{pid}", cls="btn secundario")],
    )


@rt("/produtos/{pid}/editar")
async def post(req, pid: int):
    barrado = exigir_login(req)
    if barrado:
        return barrado
    usuario = eu(req)
    with db_session() as s:
        if not servicos.areas_do_usuario(s, s.get(Usuario, usuario.id)):
            return RedirectResponse(
                _msg(f"/produtos/{pid}", "erro",
                     "Só aprovadores podem editar a ficha do produto."),
                status_code=303,
            )
    form = await req.form()
    dados = {k: (v.strip() if isinstance(v, str) else v) for k, v in form.items()}
    dados["controles"] = _ler_controles(form)
    dados["riscos"] = [r for r in form.getlist("riscos") if r in CLASSES_RISCO]

    if "numero_cas" in form:
        cas = _ler_cas(dados.get("numero_cas"))
        invalidos = [c for c in cas if not _CAS_FORMATO.fullmatch(c)]
        if invalidos:
            return RedirectResponse(
                _msg(f"/produtos/{pid}/editar", "erro",
                     "Número CAS fora do formato: " + ", ".join(invalidos[:3])
                     + ". O formato é 67-64-1."),
                status_code=303,
            )
        dados["cas"] = cas

    for obrigatorio, rotulo in (("nome_comercial", "Nome comercial"),
                                ("fabricante", "Nome do fabricante")):
        if obrigatorio in dados and not dados[obrigatorio]:
            return RedirectResponse(
                _msg(f"/produtos/{pid}/editar", "erro", f"{rotulo} é obrigatório."),
                status_code=303,
            )

    if dados.get("inflamavel") == "SIM" and not (dados.get("ponto_fulgor") or "").strip():
        return RedirectResponse(
            _msg(f"/produtos/{pid}/editar", "erro",
                 "Produto inflamável: informe o ponto de fulgor (seção 9 da FDS)."),
            status_code=303,
        )

    # A área precisa ser da unidade escolhida. A unidade solicitante também
    # passa a ser a unidade autorizada do produto (como no cadastro).
    unidade = (dados.get("unidade_solicitante") or "").strip()
    area = (dados.get("area_solicitante") or "").strip()
    if unidade:
        if unidade not in UNIDADES:
            return RedirectResponse(
                _msg(f"/produtos/{pid}/editar", "erro", "Escolha uma unidade válida."),
                status_code=303,
            )
        if area and not par_valido(unidade, area):
            return RedirectResponse(
                _msg(f"/produtos/{pid}/editar", "erro",
                     f'A área "{area}" não pertence à unidade {unidade}. '
                     "Escolha uma área da unidade selecionada."),
                status_code=303,
            )
        dados["fabricas"] = [unidade]

    with db_session() as s:
        produto = s.get(Produto, pid)
        if not produto:
            return RedirectResponse("/produtos", status_code=303)
        servicos.atualizar_ficha(s, produto, dados, s.get(Usuario, usuario.id))
    return RedirectResponse(
        _msg(f"/produtos/{pid}", "ok", "Ficha atualizada."), status_code=303
    )


@rt("/produtos/{pid}/decisao")
async def post(req, pid: int):
    barrado = exigir_login(req)
    if barrado:
        return barrado
    usuario = eu(req)
    form = await req.form()
    decisao = (form.get("decisao") or "").upper()
    parecer = (form.get("parecer") or "").strip()
    motivo = (form.get("motivo") or "").strip()
    if decisao not in ("APROVADO", "REPROVADO"):
        return RedirectResponse(
            _msg(f"/produtos/{pid}", "erro", "Decisão inválida."), status_code=303
        )
    if not parecer:
        return RedirectResponse(
            _msg(f"/produtos/{pid}", "erro", "Informe o parecer técnico."), status_code=303
        )
    if decisao == "REPROVADO":
        if not motivo:
            return RedirectResponse(
                _msg(f"/produtos/{pid}", "erro",
                     "Selecione o motivo da reprovação."),
                status_code=303,
            )
        parecer = f"[{motivo}] {parecer}"
    area = (form.get("area") or "").strip() or None
    epis = [e for e in form.getlist("epis") if e in EPIS]
    # Exposição ocupacional: só a área de Saúde preenche.
    expostos = None
    if "funcionarios_expostos" in form or "funcoes_expostas" in form:
        quantos = (form.get("funcionarios_expostos") or "").strip()
        if quantos and not quantos.isdigit():
            return RedirectResponse(
                _msg(f"/produtos/{pid}", "erro",
                     "Funcionários expostos deve ser um número (ex.: 4)."),
                status_code=303,
            )
        expostos = {
            "funcionarios_expostos": int(quantos) if quantos else None,
            "funcoes_expostas": form.get("funcoes_expostas") or "",
        }
    # Controle regulatório: só o Químico Responsável preenche.
    orgao = (form.get("orgao_controlador") or "NAO").strip()
    numero_licenca = (form.get("numero_licenca") or "").strip()
    validade_licenca = _data(form.get("validade_licenca"))
    if orgao in ORGAOS_CONTROLADORES and not numero_licenca:
        return RedirectResponse(
            _msg(f"/produtos/{pid}", "erro",
                 "Produto controlado exige o número da licença do órgão escolhido."),
            status_code=303,
        )
    with db_session() as s:
        produto = s.get(Produto, pid)
        u = s.get(Usuario, usuario.id)
        permitidas = servicos.areas_para_decidir(s, u, produto) if produto else []
        if not permitidas:
            return RedirectResponse(
                _msg(f"/produtos/{pid}", "erro",
                     "Você não responde por nenhuma área pendente desta solicitação."),
                status_code=303,
            )
        # Área vazia (formulário antigo, ou quem responde por uma só) assume
        # a única área possível. Já uma área PREENCHIDA que não é dele é
        # recusada, nunca trocada em silêncio pela dele: o parecer tem de
        # ficar registrado na área que a pessoa de fato assinou.
        if area is None:
            if len(permitidas) == 1:
                area = permitidas[0]
            else:
                return RedirectResponse(
                    _msg(f"/produtos/{pid}", "erro",
                         "Escolha por qual área está opinando."),
                    status_code=303,
                )
        elif area not in permitidas:
            return RedirectResponse(
                _msg(f"/produtos/{pid}", "erro",
                     "Você não responde pela área escolhida nesta solicitação."),
                status_code=303,
            )
        if area == "QUIMICO_RESPONSAVEL" and "orgao_controlador" in form:
            servicos.aplicar_controles(
                s, produto,
                [{
                    "orgao": orgao,
                    "numero_licenca": numero_licenca or None,
                    "validade_licenca": validade_licenca,
                }] if orgao in ORGAOS_CONTROLADORES else [],
            )
        servicos.registrar_decisao(
            s, produto, u, decisao, parecer, area=area,
            epis=epis if area == "SEGURANCA" else None,
            expostos=expostos if area == "SAUDE" else None,
        )
        rotulo = dict(FLUXO_APROVACAO).get(area, area)
    return RedirectResponse(
        _msg(f"/produtos/{pid}", "ok", f"Parecer de {rotulo} registrado."),
        status_code=303,
    )


@rt("/produtos/{pid}/descontinuar")
async def post(req, pid: int):
    barrado = exigir_papel(req, "APROVADOR_FINAL", "QUIMICO_RESPONSAVEL")
    if barrado:
        return barrado
    usuario = eu(req)
    form = await req.form()
    motivo = (form.get("motivo") or "").strip()
    if not motivo:
        return RedirectResponse(f"/produtos/{pid}?erro=Informe+o+motivo.", status_code=303)
    with db_session() as s:
        produto = s.get(Produto, pid)
        servicos.descontinuar(s, produto, s.get(Usuario, usuario.id), motivo)
    return RedirectResponse(f"/produtos/{pid}?ok=Produto+descontinuado.", status_code=303)


@rt("/produtos/{pid}/reativar")
async def post(req, pid: int):
    barrado = exigir_papel(req, "APROVADOR_FINAL", "QUIMICO_RESPONSAVEL")
    if barrado:
        return barrado
    usuario = eu(req)
    with db_session() as s:
        produto = s.get(Produto, pid)
        servicos.reativar(s, produto, s.get(Usuario, usuario.id))
    return RedirectResponse(f"/produtos/{pid}?ok=Produto+reativado.", status_code=303)


@rt("/produtos/{pid}/renovar")
async def post(req, pid: int):
    """Manda o produto de volta para a aprovação (validade perto de vencer)."""
    barrado = exigir_login(req)
    if barrado:
        return barrado
    usuario = eu(req)
    with db_session() as s:
        produto = s.get(Produto, pid)
        if not produto:
            return RedirectResponse("/produtos", status_code=303)
        try:
            servicos.renovar_aprovacao(s, produto, s.get(Usuario, usuario.id))
        except ValueError as exc:
            return RedirectResponse(_msg(f"/produtos/{pid}", "erro", str(exc)), status_code=303)
    return RedirectResponse(
        _msg(f"/produtos/{pid}", "ok",
             "Renovação iniciada: as áreas foram avisadas e vão analisar de novo."),
        status_code=303,
    )


@rt("/produtos/{pid}/documentos")
async def post(req, pid: int):
    barrado = exigir_login(req)
    if barrado:
        return barrado
    usuario = eu(req)
    form = await req.form()
    enviado = form.get("arquivo")
    tipo = form.get("tipo") or "OUTRO"
    if enviado is None or not getattr(enviado, "filename", ""):
        return RedirectResponse(f"/produtos/{pid}?erro=Selecione+um+arquivo.", status_code=303)
    conteudo = await enviado.read()
    if len(conteudo) > config.MAX_UPLOAD_BYTES:
        return RedirectResponse(
            _msg(f"/produtos/{pid}", "erro",
                 f"Arquivo maior que {config.MAX_UPLOAD_MB} MB."),
            status_code=303,
        )
    revisao = _data(form.get("data_revisao"))
    if tipo == "FDS" and revisao is None:
        return RedirectResponse(
            _msg(f"/produtos/{pid}", "erro",
                 "Informe a data de revisão da FDS para calcular a validade."),
            status_code=303,
        )
    with db_session() as s:
        anteriores = s.scalars(
            select(Documento).where(Documento.produto_id == pid, Documento.tipo == tipo)
        ).all()
        s.add(
            Documento(
                produto_id=pid,
                tipo=tipo,
                nome_arquivo=enviado.filename,
                content_type=getattr(enviado, "content_type", None),
                tamanho=len(conteudo),
                conteudo=conteudo,
                versao=len(anteriores) + 1,
                data_revisao=revisao,
                enviado_por_id=usuario.id,
            )
        )
        servicos.registrar_log(
            s,
            "DOCUMENTO_ANEXADO",
            f"{TIPOS_DOCUMENTO.get(tipo, tipo)}: {enviado.filename}",
            usuario.id,
            pid,
        )
        produto = s.get(Produto, pid)
        if produto and produto.aberta:
            notificacoes.notificar_documento(
                s, produto, enviado.filename, TIPOS_DOCUMENTO.get(tipo, tipo)
            )
    return RedirectResponse(f"/produtos/{pid}?ok=Documento+anexado.", status_code=303)
