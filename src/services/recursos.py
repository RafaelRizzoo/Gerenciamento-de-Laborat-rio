"""Biblioteca de Recursos e Documentos: publicação, versões e busca."""

from datetime import date, datetime, timedelta

from sqlalchemy import select

from src.models import Recurso, RecursoArquivo, SECOES_RECURSO, sem_acento
from src.services.auditoria import registrar_log


# Perfis autorizados a publicar, revisar e arquivar documentos da biblioteca.
PAPEIS_BIBLIOTECA = (
    "SAUDE",
    "SEGURANCA",
    "MEIO_AMBIENTE",
    "QUIMICO_RESPONSAVEL",
    "ADMIN",
)


PERIODOS_RECURSO = {
    "30": "Últimos 30 dias",
    "90": "Últimos 90 dias",
    "365": "Últimos 12 meses",
}


ORDENACOES_RECURSO = {
    "recentes": "Atualizados primeiro",
    "titulo": "Ordem alfabética",
    "baixados": "Mais baixados",
}


def pode_publicar(usuario) -> bool:
    return bool(usuario) and usuario.papel in PAPEIS_BIBLIOTECA


def criar_recurso(sessao, dados: dict, autor, arquivo: dict | None = None) -> Recurso:
    """Cria um item da biblioteca. `arquivo` é obrigatório quando não é link."""
    recurso = Recurso(
        secao=dados.get("secao") or "PROCEDIMENTOS",
        titulo=dados["titulo"],
        codigo=dados.get("codigo") or None,
        descricao=dados.get("descricao") or None,
        palavras_chave=dados.get("palavras_chave") or None,
        tipo_midia=dados.get("tipo_midia") or "ARQUIVO",
        url=dados.get("url") or None,
        versao_atual=1,
        data_revisao=dados.get("data_revisao"),
        proxima_revisao=dados.get("proxima_revisao"),
        responsavel_id=autor.id if autor else None,
    )
    sessao.add(recurso)
    sessao.flush()

    if arquivo:
        sessao.add(
            RecursoArquivo(
                recurso_id=recurso.id,
                versao=1,
                nome_arquivo=arquivo["nome"],
                content_type=arquivo.get("content_type"),
                tamanho=len(arquivo["conteudo"]),
                conteudo=arquivo["conteudo"],
                data_revisao=dados.get("data_revisao"),
                notas=dados.get("notas") or "Versão inicial.",
                enviado_por_id=autor.id if autor else None,
            )
        )
    sessao.flush()
    registrar_log(
        sessao,
        "RECURSO_PUBLICADO",
        f"{SECOES_RECURSO.get(recurso.secao, recurso.secao)}: {recurso.titulo}",
        autor.id if autor else None,
    )
    return recurso


def atualizar_recurso(sessao, recurso: Recurso, dados: dict, autor) -> Recurso:
    """Altera os metadados (não mexe no arquivo nem na versão)."""
    recurso.secao = dados.get("secao") or recurso.secao
    recurso.titulo = dados.get("titulo") or recurso.titulo
    recurso.codigo = dados.get("codigo") or None
    recurso.descricao = dados.get("descricao") or None
    recurso.palavras_chave = dados.get("palavras_chave") or None
    if recurso.e_link:
        recurso.url = dados.get("url") or recurso.url
    recurso.data_revisao = dados.get("data_revisao") or recurso.data_revisao
    recurso.proxima_revisao = dados.get("proxima_revisao")
    recurso.atualizado_em = datetime.now()
    sessao.flush()
    registrar_log(
        sessao,
        "RECURSO_EDITADO",
        f"Dados de '{recurso.titulo}' atualizados.",
        autor.id if autor else None,
    )
    return recurso


def publicar_versao(sessao, recurso: Recurso, arquivo: dict, autor,
                    data_revisao=None, notas: str | None = None) -> Recurso:
    """Sobe uma nova versão do arquivo, preservando as anteriores."""
    nova = (recurso.versao_atual or 0) + 1
    sessao.add(
        RecursoArquivo(
            recurso_id=recurso.id,
            versao=nova,
            nome_arquivo=arquivo["nome"],
            content_type=arquivo.get("content_type"),
            tamanho=len(arquivo["conteudo"]),
            conteudo=arquivo["conteudo"],
            data_revisao=data_revisao,
            notas=notas or None,
            enviado_por_id=autor.id if autor else None,
        )
    )
    recurso.versao_atual = nova
    recurso.data_revisao = data_revisao or date.today()
    recurso.responsavel_id = autor.id if autor else recurso.responsavel_id
    recurso.atualizado_em = datetime.now()
    sessao.flush()
    registrar_log(
        sessao,
        "RECURSO_NOVA_VERSAO",
        f"'{recurso.titulo}' atualizado para a versão {nova}."
        + (f" Alterações: {notas}" if notas else ""),
        autor.id if autor else None,
    )
    sessao.refresh(recurso)
    return recurso


def arquivar_recurso(sessao, recurso: Recurso, autor, ativo: bool = False) -> Recurso:
    recurso.ativo = ativo
    recurso.atualizado_em = datetime.now()
    sessao.flush()
    registrar_log(
        sessao,
        "RECURSO_RESTAURADO" if ativo else "RECURSO_ARQUIVADO",
        f"'{recurso.titulo}'",
        autor.id if autor else None,
    )
    return recurso


def registrar_download(sessao, recurso: Recurso) -> None:
    recurso.downloads = (recurso.downloads or 0) + 1
    sessao.flush()


def buscar_recursos(
    sessao,
    termo: str = "",
    secao: str = "",
    grupo: str = "",
    periodo: str = "",
    ordem: str = "recentes",
    incluir_arquivados: bool = False,
) -> list[Recurso]:
    """Busca por texto livre, seção, tipo de arquivo e período de atualização."""
    consulta = select(Recurso)
    if not incluir_arquivados:
        consulta = consulta.where(Recurso.ativo.is_(True))
    if secao in SECOES_RECURSO:
        consulta = consulta.where(Recurso.secao == secao)
    itens = list(sessao.scalars(consulta).unique())

    if termo:
        alvo = sem_acento(termo.strip())
        itens = [r for r in itens if alvo in r.texto_busca()]
    if grupo:
        itens = [r for r in itens if r.grupo_arquivo == grupo]
    if periodo and periodo.isdigit():
        limite = date.today() - timedelta(days=int(periodo))
        itens = [r for r in itens if r.data_referencia >= limite]

    if ordem == "titulo":
        itens.sort(key=lambda r: r.titulo.lower())
    elif ordem == "baixados":
        itens.sort(key=lambda r: (-(r.downloads or 0), r.titulo.lower()))
    else:
        itens.sort(key=lambda r: r.data_referencia, reverse=True)
    return itens


def indicadores_recursos(sessao) -> dict:
    """Números da biblioteca: total, por seção e revisões vencidas."""
    itens = list(sessao.scalars(select(Recurso).where(Recurso.ativo.is_(True))).unique())
    por_secao = {chave: 0 for chave in SECOES_RECURSO}
    for r in itens:
        por_secao[r.secao] = por_secao.get(r.secao, 0) + 1
    return {
        "total": len(itens),
        "por_secao": por_secao,
        "links": sum(1 for r in itens if r.e_link),
        "arquivos": sum(1 for r in itens if not r.e_link),
        "downloads": sum(r.downloads or 0 for r in itens),
        "revisao_vencida": [r for r in itens if r.revisao_vencida],
        "grupos": sorted({r.grupo_arquivo for r in itens}),
    }
