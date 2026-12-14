"""Ficha do produto: os mesmos campos, na mesma ordem e com os mesmos nomes do cadastro."""

from fasthtml.common import B, Div, H3, Span

from src.views import componentes as ui


def _secao(titulo: str, *itens):
    """Uma seção da ficha, igual a um bloco do formulário de cadastro."""
    return Div(
        H3(titulo, cls="ficha-secao"),
        Div(*itens, cls="ficha"),
        cls="ficha-bloco",
    )


def ficha_produto(produto, publico: bool = False):
    """Monta a ficha com as mesmas seções do cadastro (src/views/solicitacao.py).

    Se o cadastro ganhar ou perder um campo, a ficha acompanha: mexa nos dois
    juntos para que continuem iguais.
    """
    solicitante = produto.solicitante
    fds = produto.fds
    quantidade = (
        f"{produto.consumo_estimado} {produto.unidade or ''}".strip()
        if produto.consumo_estimado
        else None
    )

    secoes = [
        _secao(
            "Solicitante Tenaris",
            ui.item_ficha("Nome do solicitante", solicitante.nome if solicitante else None),
            # O e-mail só aparece para quem está logado.
            None
            if publico
            else ui.item_ficha(
                "E-mail do solicitante", solicitante.email if solicitante else None
            ),
        ),
        _secao(
            "Solicitante terceiro",
            ui.item_ficha("Nome do solicitante terceiro", produto.terceiro_nome),
            ui.item_ficha("Empresa", produto.terceiro_empresa),
            ui.item_ficha("Gestor Tenaris do contrato", produto.gestor_contrato),
            ui.item_ficha("E-mail do gestor", produto.gestor_email),
        ),
        _secao(
            "Identificação do produto",
            ui.item_ficha("Nome comercial", B(produto.nome_comercial)),
            ui.item_ficha("Nome do fabricante", produto.fabricante),
            ui.item_ficha("Número SAP", produto.numero_sap),
            ui.item_ficha(
                "Números CAS",
                Div(*[Span(c, cls="chip") for c in produto.cas_numeros], cls="chips")
                if produto.cas_numeros
                else None,
            ),
            ui.item_ficha("Tipo de produto", produto.tipo_produto),
            ui.item_ficha("Estado físico", produto.estado_fisico),
        ),
        _secao(
            "Uso na planta",
            ui.item_ficha("Unidade solicitante", produto.unidade_da_solicitacao),
            ui.item_ficha(
                "Área solicitante", produto.area_solicitante or produto.setor_solicitante
            ),
            ui.item_ficha(
                "Técnico de Segurança responsável",
                produto.tecnico_seguranca.nome if produto.tecnico_seguranca else None,
            ),
            ui.item_ficha("Finalidade de uso", produto.aplicacao, largo=True),
            ui.item_ficha("Forma de aplicação", produto.forma_aplicacao),
            ui.item_ficha("Prazo de utilização", produto.prazo_utilizacao),
            ui.item_ficha("Quantidade prevista", quantidade),
        ),
        _secao(
            "Classificação de risco e controle",
            ui.item_ficha(
                "Classe de risco",
                Div(*[Span(r, cls="chip risco") for r in produto.riscos_nomes],
                    cls="fds-etiquetas")
                if produto.riscos_nomes
                else None,
                largo=True,
            ),
            ui.item_ficha("Inflamável", produto.inflamavel_label),
            ui.item_ficha("Cancerígeno", produto.cancerigeno_label),
            ui.item_ficha("Ponto de fulgor", produto.ponto_fulgor),
            ui.item_ficha("Classificação GHS", produto.classificacao_ghs),
            ui.item_ficha("Número ONU", produto.onu_numero),
        ),
        _secao(
            "Documento e observações",
            ui.item_ficha("FDS anexada", fds.nome_arquivo if fds else None),
            ui.item_ficha(
                "Data de revisão da FDS",
                fds.data_revisao.strftime("%d/%m/%Y") if fds and fds.data_revisao else None,
            ),
            ui.item_ficha("Observações", produto.observacoes, largo=True),
        ),
    ]
    if produto.motivo_encerramento:
        secoes.append(
            Div(ui.item_ficha("Motivo do encerramento", produto.motivo_encerramento,
                              largo=True), cls="ficha")
        )
    return Div(*secoes, cls="ficha-produto")
