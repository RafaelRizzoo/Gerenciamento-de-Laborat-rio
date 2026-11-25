"""Log de auditoria e geração de código interno."""

from datetime import datetime

from sqlalchemy import func, select

from src.models import LogAuditoria, Produto


# ------------------------------------------------------------ Auditoria
def registrar_log(
    sessao,
    acao: str,
    detalhe: str = "",
    usuario_id=None,
    produto_id=None,
    status_anterior: str | None = None,
    status_novo: str | None = None,
):
    """Registra uma ação. Quando o status muda, guarda de onde para onde."""
    sessao.add(
        LogAuditoria(
            acao=acao,
            detalhe=detalhe,
            usuario_id=usuario_id,
            produto_id=produto_id,
            status_anterior=status_anterior,
            status_novo=status_novo,
        )
    )


# ------------------------------------------------------------- Códigos
def proximo_codigo(sessao) -> str:
    """Gera o proximo codigo interno no formato PQ-AAAA-0001."""
    ano = datetime.now().year
    prefixo = f"PQ-{ano}-"
    total = sessao.scalar(
        select(func.count(Produto.id)).where(Produto.codigo_interno.like(f"{prefixo}%"))
    )
    return f"{prefixo}{(total or 0) + 1:04d}"
