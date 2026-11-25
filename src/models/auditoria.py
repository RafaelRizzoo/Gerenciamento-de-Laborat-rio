"""Log de auditoria e notificações."""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Unicode, UnicodeText
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import Base
from src.models.constantes import STATUS

if TYPE_CHECKING:  # só para os tipos escritos entre aspas
    from src.models.produto import Produto
    from src.models.usuario import Usuario



class LogAuditoria(Base):
    """Rastreabilidade: toda alteracao relevante gera um registro aqui."""

    __tablename__ = "log_auditoria"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    produto_id: Mapped[int | None] = mapped_column(ForeignKey("produtos.id"), nullable=True)
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"), nullable=True)
    acao: Mapped[str] = mapped_column(Unicode(80), nullable=False)
    detalhe: Mapped[str | None] = mapped_column(UnicodeText, nullable=True)
    status_anterior: Mapped[str | None] = mapped_column(Unicode(30), nullable=True)
    status_novo: Mapped[str | None] = mapped_column(Unicode(30), nullable=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    @property
    def status_anterior_label(self) -> str | None:
        return STATUS.get(self.status_anterior, self.status_anterior)

    @property
    def status_novo_label(self) -> str | None:
        return STATUS.get(self.status_novo, self.status_novo)

    @property
    def e_observacao(self) -> bool:
        return self.acao == "OBSERVACAO"

    usuario: Mapped["Usuario | None"] = relationship(lazy="joined")
    produto: Mapped["Produto | None"] = relationship(lazy="joined")


class Notificacao(Base):
    """Caixa de saída de e-mails: registro de tudo que o sistema notificou."""

    __tablename__ = "notificacoes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    produto_id: Mapped[int | None] = mapped_column(ForeignKey("produtos.id"), nullable=True)
    destinatario: Mapped[str] = mapped_column(Unicode(255), nullable=False)
    assunto: Mapped[str] = mapped_column(Unicode(255), nullable=False)
    corpo: Mapped[str] = mapped_column(UnicodeText, nullable=False)
    enviado: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    erro: Mapped[str | None] = mapped_column(UnicodeText, nullable=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    produto: Mapped["Produto | None"] = relationship(lazy="joined")
