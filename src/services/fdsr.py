"""FDSR: envio, substituição, remoção e aviso de vencimento."""

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import defer

from src.models import Fdsr, UNIDADES, Usuario
from src.services import notificacoes
from src.services.aprovadores import areas_gerenciaveis
from src.services.auditoria import registrar_log


def pode_enviar_fdsr(sessao, usuario: Usuario | None) -> bool:
    """Só aprovadores (e administradores) enviam FDSR: quem gerencia alguma
    área de aprovação."""
    return bool(usuario) and bool(areas_gerenciaveis(sessao, usuario))


def listar_fdsr(sessao, unidade: str = "") -> list[Fdsr]:
    # A lista não precisa dos bytes do PDF: só o download carrega o arquivo.
    consulta = select(Fdsr).options(defer(Fdsr.conteudo)).where(Fdsr.ativo.is_(True))
    if unidade:
        consulta = consulta.where(Fdsr.unidade == unidade)
    consulta = consulta.order_by(func.lower(Fdsr.nome_residuo), Fdsr.unidade)
    return list(sessao.scalars(consulta).unique())


def enviar_fdsr(sessao, nome_residuo: str, unidade: str, arquivo: dict,
                autor: Usuario) -> Fdsr:
    """Registra o PDF. Se já existe FDSR ativa do mesmo resíduo na mesma
    unidade, a nova versão a substitui (a antiga fica guardada, inativa)."""
    nome_residuo = " ".join((nome_residuo or "").split())
    if not nome_residuo:
        raise ValueError("Informe o nome do resíduo.")
    if unidade not in UNIDADES:
        raise ValueError("Escolha a unidade.")
    conteudo = arquivo["conteudo"]
    if not conteudo[:5].startswith(b"%PDF"):
        raise ValueError("O arquivo não é um PDF válido. Anexe a FDSR em PDF.")

    anteriores = [
        f for f in listar_fdsr(sessao, unidade)
        if f.nome_residuo.casefold() == nome_residuo.casefold()
    ]
    for antiga in anteriores:
        antiga.ativo = False

    fdsr = Fdsr(
        nome_residuo=nome_residuo,
        unidade=unidade,
        nome_arquivo=arquivo["nome"],
        content_type=arquivo.get("content_type") or "application/pdf",
        tamanho=len(conteudo),
        conteudo=conteudo,
        enviado_por_id=autor.id,
    )
    sessao.add(fdsr)
    sessao.flush()
    registrar_log(
        sessao,
        "FDSR_ENVIADA",
        f"FDSR \"{nome_residuo}\" ({unidade}) enviada por {autor.nome}."
        + (f" Substitui {len(anteriores)} versão(ões) anterior(es)." if anteriores else ""),
        autor.id,
    )
    return fdsr


def remover_fdsr(sessao, fdsr: Fdsr, autor: Usuario) -> None:
    """Tira da lista (fica guardada como inativa, para auditoria)."""
    fdsr.ativo = False
    sessao.flush()
    registrar_log(
        sessao,
        "FDSR_REMOVIDA",
        f"FDSR \"{fdsr.nome_residuo}\" ({fdsr.unidade}) removida por {autor.nome}.",
        autor.id,
    )


def fdsr_a_vencer(sessao) -> list[Fdsr]:
    """FDSR ativas que entraram na janela de 6 meses (ou já venceram) e ainda
    não receberam o aviso."""
    return [
        f for f in listar_fdsr(sessao)
        if f.situacao in ("PROXIMA", "VENCIDA") and f.aviso_vencimento_em is None
    ]


def enviar_avisos_vencimento_fdsr(sessao) -> int:
    """E-mail para quem enviou cada FDSR a 6 meses (ou menos) de vencer. Sai
    uma vez por FDSR. Retorna quantas foram avisadas."""
    enviados = 0
    for fdsr in fdsr_a_vencer(sessao):
        notificacoes.notificar_vencimento_fdsr(sessao, fdsr)
        fdsr.aviso_vencimento_em = datetime.now()
        registrar_log(
            sessao,
            "AVISO_VENCIMENTO_FDSR",
            f"Aviso de vencimento da FDSR \"{fdsr.nome_residuo}\" ({fdsr.unidade}) "
            f"enviado a {fdsr.enviado_por.email} "
            f"(vence em {fdsr.vencimento.strftime('%d/%m/%Y')}).",
            None,
        )
        enviados += 1
    sessao.flush()
    return enviados
