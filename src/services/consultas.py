"""Consultas de produtos, indicadores e situação das FDS."""

from datetime import date, datetime, time

from sqlalchemy import func, select

from src.models import (
    ControleOrgao,
    Documento,
    FLUXO_APROVACAO,
    Produto,
    ProdutoCAS,
    ProdutoFabrica,
    STATUS_ABERTOS,
    Usuario,
)


def filtrar_por_situacao_fds(produtos: list, situacao: str) -> list:
    """A situação da FDS é calculada a partir da data de revisão, então o
    filtro acontece em Python e não no SQL."""
    if not situacao:
        return produtos
    return [p for p in produtos if p.fds_situacao == situacao]


def resumo_fds(produtos: list) -> dict:
    """Contagem por situação, para o cabeçalho da página de FDS."""
    resumo = {chave: 0 for chave in ("VIGENTE", "PROXIMA", "VENCIDA", "SEM_FDS")}
    for p in produtos:
        resumo[p.fds_situacao] = resumo.get(p.fds_situacao, 0) + 1
    return resumo


def indicadores(sessao) -> dict:
    """Números do dashboard."""
    por_status = dict(
        sessao.execute(select(Produto.status, func.count(Produto.id)).group_by(Produto.status)).all()
    )
    por_categoria = sessao.execute(
        select(Produto.categoria, func.count(Produto.id))
        .group_by(Produto.categoria)
        .order_by(func.count(Produto.id).desc())
    ).all()
    # Pendências por área: como as áreas analisam em paralelo, a contagem
    # vem das etapas ainda sem parecer, e não de uma "etapa atual".
    abertos = list(
        sessao.scalars(
            select(Produto).where(Produto.status.in_(("PENDENTE", "EM_ANALISE")))
        ).unique()
    )
    contagem = {chave: 0 for chave, _ in FLUXO_APROVACAO}
    for produto in abertos:
        for area in produto.areas_pendentes:
            if produto.aguarda(area):
                contagem[area] = contagem.get(area, 0) + 1
    por_etapa = [(chave, contagem.get(chave, 0)) for chave, _ in FLUXO_APROVACAO]
    por_fabricante = sessao.execute(
        select(Produto.fabricante, func.count(Produto.id))
        .group_by(Produto.fabricante)
        .order_by(func.count(Produto.id).desc())
        .limit(6)
    ).all()
    total_docs = sessao.scalar(select(func.count(Documento.id))) or 0
    total_fds = sessao.scalar(select(func.count(Documento.id)).where(Documento.tipo == "FDS")) or 0
    sem_fds = (
        sessao.scalar(
            select(func.count(Produto.id)).where(
                ~Produto.documentos.any(Documento.tipo == "FDS")
            )
        )
        or 0
    )
    return {
        "total": sum(por_status.values()),
        "por_status": por_status,
        "abertas": sum(por_status.get(s, 0) for s in STATUS_ABERTOS),
        "por_categoria": [(c or "Não informada", n) for c, n in por_categoria],
        "por_etapa": [
            (dict(FLUXO_APROVACAO).get(e, e or "-"), n) for e, n in por_etapa if n
        ],
        "por_fabricante": [(f or "-", n) for f, n in por_fabricante],
        "total_documentos": total_docs,
        "total_fds": total_fds,
        "sem_fds": sem_fds,
    }


def solicitantes_com_fds(sessao) -> list[tuple[str, str]]:
    """Quem pediu o cadastro dos produtos que aparecem na consulta de FDS,
    como (id, nome), em ordem alfabética."""
    linhas = sessao.execute(
        select(Usuario.id, Usuario.nome)
        .join(Produto, Produto.solicitante_id == Usuario.id)
        .where((Produto.status == "APROVADO") | (Produto.em_renovacao.is_(True)))
        .distinct()
    ).all()
    return sorted(((str(i), n) for i, n in linhas), key=lambda x: x[1].casefold())


def buscar_produtos(
    sessao,
    termo: str = "",
    status: str = "",
    categoria: str = "",
    somente_aprovados: bool = False,
    somente_com_fds: bool = False,
    fabrica: str = "",
    area: str = "",
    tipo_produto: str = "",
    orgao: str = "",
    solicitante_id: int | None = None,
    data_de: date | None = None,
    data_ate: date | None = None,
    somente_abertas: bool = False,
    limite: int | None = 200,
    fabricante: str = "",
):
    consulta = select(Produto)
    if fabricante:
        consulta = consulta.where(Produto.fabricante == fabricante)
    if termo:
        like = f"%{termo.strip()}%"
        consulta = consulta.where(
            Produto.nome_comercial.like(like)
            | Produto.nome_tecnico.like(like)
            | Produto.fabricante.like(like)
            | Produto.fornecedor.like(like)
            | Produto.codigo_interno.like(like)
            | Produto.categoria.like(like)
            | Produto.numero_cas.like(like)
            | Produto.cas.any(ProdutoCAS.numero.like(like))
        )
    if status:
        consulta = consulta.where(Produto.status == status)
    if categoria:
        consulta = consulta.where(Produto.categoria == categoria)
    if fabrica:
        consulta = consulta.where(Produto.fabricas.any(ProdutoFabrica.fabrica == fabrica))
    if area:
        consulta = consulta.where(Produto.area_solicitante == area)
    if tipo_produto:
        consulta = consulta.where(Produto.tipo_produto == tipo_produto)
    if orgao == "QUALQUER":
        consulta = consulta.where(Produto.controles.any())
    elif orgao:
        consulta = consulta.where(Produto.controles.any(ControleOrgao.orgao == orgao))
    if somente_abertas:
        consulta = consulta.where(Produto.status.in_(STATUS_ABERTOS))
    if solicitante_id:
        consulta = consulta.where(Produto.solicitante_id == solicitante_id)
    if data_de:
        consulta = consulta.where(Produto.criado_em >= datetime.combine(data_de, time.min))
    if data_ate:
        consulta = consulta.where(Produto.criado_em <= datetime.combine(data_ate, time.max))
    if somente_aprovados:
        # Em renovação, a aprovação anterior segue valendo para consulta.
        consulta = consulta.where(
            (Produto.status == "APROVADO") | (Produto.em_renovacao.is_(True))
        )
    if somente_com_fds:
        consulta = consulta.where(Produto.documentos.any(Documento.tipo == "FDS"))
    consulta = consulta.order_by(Produto.atualizado_em.desc())
    if limite:
        consulta = consulta.limit(limite)
    return list(sessao.scalars(consulta).unique())
