"""Cartões, filtros e formulário da biblioteca de Recursos e Documentos."""

from datetime import date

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
    Span,
)

from src import config, services as servicos
from src.models import ROTULOS_GRUPO_ARQUIVO, SECOES_RECURSO, TIPOS_MIDIA
from src.views import componentes as ui


def _icone_recurso(recurso):
    """Quadradinho colorido com a extensão do arquivo (ou 'LINK')."""
    grupo = recurso.grupo_arquivo
    cor = {
        "PDF": "pdf",
        "WORD": "word",
        "EXCEL": "excel",
        "APRESENTACAO": "slide",
        "IMAGEM": "imagem",
        "VIDEO": "video",
        "LINK": "link",
    }.get(grupo, "")
    return Div(recurso.extensao, cls=f"icone {cor}".strip())


def _chips_recurso(recurso):
    chips = [Span(recurso.secao_label, cls="chip tipo")]
    if recurso.codigo:
        chips.append(Span(recurso.codigo, cls="chip versao"))
    chips.append(Span(f"v{recurso.versao_atual}", cls="chip versao"))
    if recurso.revisao_vencida:
        chips.append(Span("revisão vencida", cls="chip controlado vencida"))
    if not recurso.ativo:
        chips.append(Span("arquivado", cls="chip"))
    return Div(*chips, cls="tags")


def _cartao_recurso(recurso):
    """Linha da lista da biblioteca."""
    if recurso.e_link:
        meta = f"Link externo • atualizado em {recurso.data_referencia.strftime('%d/%m/%Y')}"
    else:
        meta = (
            f"{recurso.grupo_label} • {recurso.tamanho_legivel} • "
            f"revisão {recurso.data_referencia.strftime('%d/%m/%Y')}"
        )
        if recurso.downloads:
            meta += f" • {recurso.downloads} download(s)"
    return Div(
        _icone_recurso(recurso),
        Div(
            A(B(recurso.titulo), href=f"/recursos/{recurso.id}", cls="nome"),
            Div(meta, cls="meta"),
            Div(recurso.descricao, cls="desc") if recurso.descricao else None,
            _chips_recurso(recurso),
            cls="info",
        ),
        Div(
            A(
                "Abrir" if recurso.e_link else "Baixar",
                href=recurso.destino,
                target="_blank" if recurso.e_link else None,
                rel="noopener" if recurso.e_link else None,
                cls="btn pequeno",
            ),
            A("Detalhes", href=f"/recursos/{recurso.id}", cls="btn pequeno secundario"),
            cls="acoes-doc",
        ),
        cls="doc recurso",
    )


def _filtros_recursos(q, secao, grupo, periodo, ordem, arquivados):
    grupos = [(g, ROTULOS_GRUPO_ARQUIVO.get(g, g)) for g in ROTULOS_GRUPO_ARQUIVO]
    return Form(
        Div(
            ui.campo("Pesquisar", "q", valor=q,
                     placeholder="nome do documento, palavra-chave, código..."),
            ui.campo("Categoria", "secao", valor=secao,
                     opcoes=[(k, v) for k, v in SECOES_RECURSO.items()]),
            ui.campo("Tipo de arquivo", "grupo", valor=grupo, opcoes=grupos),
            ui.campo("Atualização", "periodo", valor=periodo,
                     opcoes=[(k, v) for k, v in servicos.PERIODOS_RECURSO.items()]),
            ui.campo("Ordenar por", "ordem", valor=ordem,
                     opcoes=[(k, v) for k, v in servicos.ORDENACOES_RECURSO.items()]),
            Div(
                Button("Pesquisar", cls="btn", type="submit"),
                A("Limpar", href="/recursos", cls="btn secundario"),
                cls="acao",
            ),
            cls="filtros",
        ),
        Input(type="hidden", name="arquivados", value="1") if arquivados else None,
        method="get",
        action="/recursos",
    )


# --------------------------------------------------------- Publicação
def _form_recurso(recurso=None, erro: str = ""):
    """Formulário usado tanto para publicar quanto para editar."""
    novo = recurso is None
    valor = (lambda campo, padrao="": getattr(recurso, campo, padrao) or padrao) \
        if recurso else (lambda campo, padrao="": padrao)
    acao = "/recursos/novo" if novo else f"/recursos/{recurso.id}/editar"
    return Form(
        Fieldset(
            Legend("Identificação"),
            Div(
                ui.campo("Categoria", "secao", valor=valor("secao", "PROCEDIMENTOS"),
                         obrigatório=True,
                         opcoes=[(k, v) for k, v in SECOES_RECURSO.items()]),
                ui.campo("Tipo", "tipo_midia", valor=valor("tipo_midia", "ARQUIVO"),
                         obrigatório=True,
                         opcoes=[(k, v) for k, v in TIPOS_MIDIA.items()],
                         ajuda="Arquivo para download ou atalho para um sistema/site."),
                cls="linha-form",
            ),
            Div(
                ui.campo("Título", "titulo", valor=valor("titulo"), obrigatório=True,
                         placeholder="Ex.: Etiqueta GHS - recipiente de 5 L"),
                ui.campo("Código do documento", "codigo", valor=valor("codigo"),
                         placeholder="Ex.: PR-HSE-012", ajuda="Opcional."),
                cls="linha-form",
            ),
            ui.campo("Descrição", "descricao", valor=valor("descricao"), linhas=2,
                     ajuda="Explique em uma ou duas linhas para que serve o documento."),
            ui.campo("Palavras-chave", "palavras_chave", valor=valor("palavras_chave"),
                     placeholder="etiqueta, GHS, rotulagem, armazenamento",
                     ajuda="Separadas por vírgula. Usadas na pesquisa."),
            cls="secao",
        ),
        Fieldset(
            Legend("Conteúdo"),
            ui.campo("Endereço (URL)", "url", valor=valor("url"),
                     placeholder="https://...",
                     ajuda="Preencha apenas quando o tipo for 'Link externo'."),
            Label(
                Span("Arquivo", cls="rot"),
                Input(type="file", name="arquivo"),
                Span(
                    "Obrigatório para documentos. "
                    + ("Deixe em branco para manter o arquivo atual."
                       if not novo else f"Até {config.MAX_UPLOAD_MB} MB."),
                    cls="ajuda",
                ),
                cls="campo",
            )
            if novo
            else None,
            cls="secao",
        ),
        Fieldset(
            Legend("Controle de versão"),
            Div(
                ui.campo("Data da revisão", "data_revisao", "date",
                         (recurso.data_revisao.isoformat()
                          if recurso and recurso.data_revisao else date.today().isoformat())),
                ui.campo("Próxima revisão prevista", "proxima_revisao", "date",
                         (recurso.proxima_revisao.isoformat()
                          if recurso and recurso.proxima_revisao else ""),
                         ajuda="Opcional. O sistema avisa quando a data passar."),
                cls="linha-form",
            ),
            cls="secao",
        ),
        Div(
            Button("Publicar" if novo else "Salvar alterações", cls="btn verde",
                   type="submit"),
            A("Cancelar", href="/recursos" if novo else f"/recursos/{recurso.id}",
              cls="btn secundario"),
            cls="barra-acoes",
        ),
        method="post",
        action=acao,
        enctype="multipart/form-data",
    )
