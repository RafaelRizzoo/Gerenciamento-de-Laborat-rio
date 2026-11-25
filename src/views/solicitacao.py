"""Formulário de cadastro de produto (nova solicitação)."""

import json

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
    NotStr,
    Option,
    P,
    Script,
    Select,
    Span,
)

from src.models import (
    AREAS_POR_UNIDADE,
    CLASSES_RISCO,
    ESTADOS_FISICOS,
    FORMAS_APLICACAO,
    PRAZOS_UTILIZACAO,
    SIM_NAO,
    tecnico_da_area,
    TECNICO_POR_AREA,
    TECNICOS_SEGURANCA,
    TIPOS_PRODUTO,
    UNIDADES,
    UNIDADES_CONSUMO,
)
from src.views import componentes as ui


def _campo_tecnico_seguranca(unidade: str, area: str, escolhido: str = ""):
    """Técnico de Segurança responsável, definido pela unidade e pela área.

    Com responsável fixo, o campo vem preenchido e bloqueado. Sem (hoje só
    Rio das Ostras), o solicitante escolhe na lista. A tela acompanha a
    escolha de unidade e área sem recarregar; o servidor, de qualquer forma,
    refaz a conta no envio e não confia no que o navegador mandou.
    """
    fixo = tecnico_da_area(unidade, area)
    conhecido = (unidade or "", area or "") in TECNICO_POR_AREA
    if fixo:
        estado, valor = "fixo", fixo
    elif conhecido:
        estado, valor = "manual", escolhido
    else:
        estado, valor = "vazio", ""

    mapa = {f"{u}|{a}": (n or "") for (u, a), n in TECNICO_POR_AREA.items()}
    script = (
        "(function(){var m=" + json.dumps(mapa, ensure_ascii=False) + ";"
        "var u=document.querySelector('[name=unidade_solicitante]'),"
        "a=document.querySelector('[name=area_solicitante]'),"
        "s=document.getElementById('tecnico-seguranca');"
        "if(!u||!a||!s)return;"
        "function ajuda(e){['vazio','fixo','manual'].forEach(function(x){"
        "var el=document.getElementById('ajuda-tec-'+x);"
        "if(el)el.style.display=(x===e)?'':'none';});}"
        "function atualizar(){var k=u.value+'|'+a.value,e='vazio',n='';"
        "if(u.value&&a.value&&(k in m)){n=m[k];e=n?'fixo':'manual';}"
        "s.disabled=(e!=='manual');s.required=(e==='manual');"
        "if(e==='fixo')s.value=n;else if(e==='vazio')s.value='';"
        "ajuda(e);}"
        "u.addEventListener('change',atualizar);"
        "a.addEventListener('change',atualizar);atualizar();})();"
    )
    ajudas = {
        "vazio": "Definido pela unidade e pela área escolhidas acima.",
        "fixo": "Responsável pela área escolhida. Não pode ser alterado.",
        "manual": "Esta área não tem responsável definido. Escolha o técnico de Segurança.",
    }
    return Div(
        Label(
            Span("Técnico de Segurança responsável", Span(" *", cls="obr"), cls="rot"),
            Select(
                Option("Selecione...", value="", selected=not valor),
                *[Option(n, value=n, selected=(n == valor)) for n in TECNICOS_SEGURANCA],
                id="tecnico-seguranca", name="tecnico_seguranca",
                disabled=(estado in ("fixo", "vazio")),
                required=(estado == "manual"),
            ),
            *[
                Span(texto, id=f"ajuda-tec-{chave}", cls="ajuda",
                     style=None if chave == estado else "display:none")
                for chave, texto in ajudas.items()
            ],
            cls="campo",
        ),
        Script(NotStr(script)),
    )


def _formulario_solicitacao(usuario, token, nome_arquivo, dados, preenchidos,
                            aviso=None, erro=None):
    """Passo 2: formulário com o que a FDS forneceu, para conferir e completar."""

    def auto(campo: str) -> str | None:
        return "Preenchido pela FDS - confira." if campo in preenchidos else None

    riscos_marcados = set(dados.get("riscos") or [])
    duplicado = dados.get("_duplicado")

    formulario = Form(
        Input(type="hidden", name="token", value=token),
        # Depois de ver o aviso de duplicidade, reenviar confirma que é outro produto.
        Input(type="hidden", name="confirmar_duplicado", value="1") if duplicado else None,
        # Quem está pedindo. Aparece sempre, logado ou não: vem preenchido
        # com os dados de quem entrou, e dá para trocar quando alguém cadastra
        # em nome de um colega que não tem acesso ao sistema.
        Fieldset(
            Legend("Solicitante Tenaris"),
            P(
                "Quem está pedindo o produto. Recebe os avisos de aprovação."
                if usuario is not None else
                "Você não está identificado no sistema. Informe seu nome e e-mail "
                "corporativo para acompanhar a solicitação e receber os avisos de "
                "aprovação.",
                cls="texto-mudo",
            ),
            Div(
                ui.campo(
                    "Nome do solicitante", "solicitante_nome",
                    valor=dados.get("solicitante_nome", "")
                    or (usuario.nome if usuario else ""),
                    ajuda="Troque se estiver cadastrando para outra pessoa."
                    if usuario is not None else None,
                ),
                ui.campo(
                    "E-mail do solicitante", "solicitante_email", "email",
                    dados.get("solicitante_email", "")
                    or (usuario.email if usuario else ""),
                ),
                cls="linha-form",
            ),
            cls="secao",
        ),
        Fieldset(
            Legend("Solicitante terceiro"),
            P(
                "Preencha apenas quando a solicitação vier de uma empresa "
                "terceira. Em branco, vale o solicitante Tenaris acima.",
                cls="texto-mudo",
            ),
            Div(
                ui.campo("Nome do solicitante terceiro", "terceiro_nome",
                         valor=dados.get("terceiro_nome", ""),
                         placeholder="Ex.: João Pereira"),
                ui.campo("Empresa", "terceiro_empresa",
                         valor=dados.get("terceiro_empresa", ""),
                         placeholder="Ex.: Construtora Alfa"),
                cls="linha-form",
            ),
            Div(
                ui.campo("Gestor Tenaris do contrato", "gestor_contrato",
                         valor=dados.get("gestor_contrato", ""),
                         ajuda="Quem responde pelo contrato dessa empresa."),
                ui.campo("E-mail do gestor", "gestor_email", tipo="email",
                         valor=dados.get("gestor_email", ""),
                         placeholder="nome.sobrenome@tenaris.com"),
                cls="linha-form",
            ),
            cls="secao",
        ),
        Fieldset(
            Legend("Identificação do produto"),
            Div(
                ui.campo("Nome comercial", "nome_comercial",
                         valor=dados.get("nome_comercial", ""), obrigatório=True,
                         ajuda=auto("nome_comercial")),
                ui.campo("Nome do fabricante", "fabricante",
                         valor=dados.get("fabricante", ""), obrigatório=True,
                         ajuda=auto("fabricante")),
                cls="linha-form",
            ),
            # CAS (campo alto) de um lado, tipo e estado físico empilhados do
            # outro: as duas colunas ficam com a mesma altura, sem vão.
            Div(
                ui.campo(
                    "Números CAS", "numero_cas",
                    valor=dados.get("numero_cas", ""), linhas=5, obrigatório=True,
                    placeholder="67-64-1",
                    ajuda="Um número por linha. "
                          + (auto("numero_cas") or "Ex.: 67-64-1"),
                ),
                Div(
                    ui.campo("Tipo de produto", "tipo_produto",
                             valor=dados.get("tipo_produto", ""), opcoes=TIPOS_PRODUTO,
                             obrigatório=True, ajuda=auto("tipo_produto")),
                    ui.campo("Estado físico", "estado_fisico",
                             valor=dados.get("estado_fisico", ""), opcoes=ESTADOS_FISICOS,
                             obrigatório=True, ajuda=auto("estado_fisico")),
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
                         valor=dados.get("unidade_solicitante", ""),
                         opcoes=UNIDADES, obrigatório=True,
                         ajuda="Onde o produto será utilizado."),
                ui.campo("Área solicitante", "area_solicitante",
                         valor=dados.get("area_solicitante", ""),
                         grupos=AREAS_POR_UNIDADE, obrigatório=True,
                         ajuda="Escolha uma área da unidade selecionada."),
                _campo_tecnico_seguranca(
                    dados.get("unidade_solicitante", ""),
                    dados.get("area_solicitante", ""),
                    dados.get("tecnico_seguranca", ""),
                ),
                cls="linha-form linha-tres",
            ),
            Div(
                ui.campo(
                    "Finalidade de uso", "aplicacao", valor=dados.get("aplicacao", ""),
                    linhas=5, obrigatório=True,
                    ajuda="Onde e como o produto será aplicado no processo.",
                ),
                Div(
                    ui.campo("Forma de aplicação", "forma_aplicacao",
                             valor=dados.get("forma_aplicacao", ""),
                             opcoes=FORMAS_APLICACAO, obrigatório=True,
                             ajuda="Como o produto é aplicado no processo."),
                    ui.campo("Prazo de utilização", "prazo_utilizacao",
                             valor=dados.get("prazo_utilizacao", ""), obrigatório=True,
                             opcoes=PRAZOS_UTILIZACAO),
                    cls="coluna-form",
                ),
                cls="linha-dupla",
            ),
            Div(
                ui.campo("Quantidade prevista", "consumo_estimado",
                         valor=dados.get("consumo_estimado", ""), obrigatório=True,
                         placeholder="Ex.: 200",
                         ajuda="Consumo em condições máximas."),
                ui.campo("Unidade de medida", "unidade",
                         valor=dados.get("unidade", ""), obrigatório=True,
                         opcoes=UNIDADES_CONSUMO),
                cls="linha-dupla",
            ),
            # Funcionários expostos e função dos expostos saíram daqui: quem
            # avalia exposição ocupacional é a área de Saúde, no parecer.
            cls="secao",
        ),
        Fieldset(
            Legend("Classificação de risco e controle"),
            Div(
                Span("Classe de risco", Span(" *", cls="obr"), cls="rot"),
                Div(
                    *[
                        Label(
                            Input(type="checkbox", name="riscos", value=classe,
                                  checked=(classe in riscos_marcados)),
                            Span(classe),
                            cls="caixa-marcar",
                        )
                        for classe in CLASSES_RISCO
                    ],
                    cls="grupo-marcar",
                ),
                Span(
                    "Marcadas conforme as frases de perigo encontradas na FDS. "
                    "Ajuste se necessário."
                    if "riscos" in preenchidos
                    else "Marque as classes que constam na Seção 2 da FDS.",
                    cls="ajuda",
                ),
                cls="campo",
            ),
            Div(
                ui.campo("Inflamável", "inflamavel",
                         valor=dados.get("inflamavel", ""), obrigatório=True,
                         opcoes=[(k, v) for k, v in SIM_NAO.items()],
                         ajuda=auto("inflamavel") or "Seção 2 da FDS."),
                ui.campo("Cancerígeno", "cancerigeno",
                         valor=dados.get("cancerigeno", ""), obrigatório=True,
                         opcoes=[(k, v) for k, v in SIM_NAO.items()],
                         ajuda="Produto com agentes cancerígenos? Seção 11 da FDS."),
                ui.campo("Ponto de fulgor", "ponto_fulgor",
                         valor=dados.get("ponto_fulgor", ""),
                         placeholder="Ex.: 32 °C",
                         ajuda=auto("ponto_fulgor")
                               or "Obrigatório quando o produto for inflamável "
                                  "(seção 9 da FDS)."),
                cls="linha-form",
            ),
            Div(
                ui.campo("Classificação GHS", "classificacao_ghs",
                         valor=dados.get("classificacao_ghs", ""), obrigatório=True,
                         ajuda=auto("classificacao_ghs")),
                ui.campo("Número ONU", "onu_numero", valor=dados.get("onu_numero", ""),
                         ajuda=auto("onu_numero") or "Deixe vazio se não aplicável."),
                cls="linha-form",
            ),
            cls="secao",
        ),
        Fieldset(
            Legend("Documento e observações"),
            Div(
                Div(
                    Span("FDS anexada", cls="rot"),
                    Div(
                        Span("PDF", cls="icone fds"),
                        Span(B(nome_arquivo), cls="nome"),
                        cls="doc anexado",
                    ),
                    cls="campo",
                ),
                ui.campo("Data de revisão da FDS", "data_revisao_fds", tipo="date",
                         valor=dados.get("data_revisao_fds", ""), obrigatório=True,
                         ajuda=auto("data_revisao_fds")
                         or "Consta na ficha."),
                cls="linha-form",
            ),
            ui.campo("Observações", "observacoes", valor=dados.get("observacoes", ""),
                     linhas=3, obrigatório=True,
                     ajuda="Informações complementares para os aprovadores."),
            cls="secao",
        ),
        Div(
            Button("Enviar para aprovação", cls="btn verde", type="submit"),
            A("Trocar a FDS", href="/solicitacoes/nova", cls="btn secundario"),
            cls="barra-acoes",
        ),
        method="post",
        action="/solicitacoes/nova",
    )

    resumo_leitura = (
        ui.alerta(
            Span(
                B(f"{len(preenchidos)} campo(s) preenchidos pela FDS. "),
                "Confira os valores antes de enviar - a leitura automática é uma "
                "sugestão, não substitui a conferência.",
            ),
            "sucesso",
        )
        if preenchidos
        else None
    )

    return ui.pagina(
        "Nova solicitação de produto químico",
        Div(
            Div(
                Div(Span("✓", cls="num"), Span("Anexar a FDS"), cls="etapa-form feita"),
                Div(Span("2", cls="num"), Span("Conferir e completar"),
                    cls="etapa-form atual"),
                Div(Span("3", cls="num"), Span("Enviar para aprovação"), cls="etapa-form"),
                cls="passos-form",
            ),
            cls="card",
        ),
        ui.alerta(erro, "erro") if erro else None,
        ui.alerta(aviso, "aviso") if aviso else None,
        ui.alerta(
            Span(
                B("Produto possivelmente já cadastrado: "),
                A(duplicado, href=dados.get("_duplicado_url", "#")),
                ". Verifique antes de enviar para não duplicar o cadastro.",
            ),
            "aviso",
        )
        if duplicado
        else None,
        resumo_leitura,
        Div(
            Div(
                H2("Passo 2 de 3 - conferir e completar"),
                Span("Todos os campos são obrigatórios", cls="direita"),
                cls="card-titulo",
            ),
            formulario,
            cls="card",
        ),
        usuario=usuario,
        subtitulo="Campos marcados como preenchidos pela FDS devem ser conferidos",
    )
