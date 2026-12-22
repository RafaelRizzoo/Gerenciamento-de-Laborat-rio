"""FDSR: Ficha com Dados de Segurança de Resíduos Químicos (ABNT NBR 16725)."""

from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    LargeBinary,
    Unicode,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import Base
from src.models.constantes import (
    FDS_ALERTA_MESES,
    FDS_VALIDADE_ANOS,
    SITUACOES_FDS,
    somar_meses,
)
from src.models.usuario import Usuario


class Fdsr(Base):
    """Um PDF de FDSR enviado por um aprovador.

    Cadastro simples: nome do resíduo, unidade e o arquivo. A validade é de 3
    anos contados do envio, e o aviso de vencimento sai aos 6 meses. Uma nova
    versão do mesmo resíduo na mesma unidade substitui a anterior, que fica
    guardada como inativa.
    """

    __tablename__ = "fdsr"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nome_residuo: Mapped[str] = mapped_column(Unicode(180), nullable=False)
    unidade: Mapped[str] = mapped_column(Unicode(20), nullable=False)
    nome_arquivo: Mapped[str] = mapped_column(Unicode(255), nullable=False)
    content_type: Mapped[str | None] = mapped_column(Unicode(120), nullable=True)
    tamanho: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    conteudo: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    enviado_por_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), nullable=False)
    enviado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    ativo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    # Quando o aviso de "faltam 6 meses" foi enviado (uma vez por FDSR).
    aviso_vencimento_em: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    enviado_por: Mapped["Usuario"] = relationship(lazy="joined")

    @property
    def vencimento(self) -> date:
        return somar_meses(self.enviado_em.date(), FDS_VALIDADE_ANOS * 12)

    @property
    def dias_restantes(self) -> int:
        return (self.vencimento - date.today()).days

    @property
    def situacao(self) -> str:
        """VIGENTE | PROXIMA | VENCIDA"""
        hoje = date.today()
        if self.vencimento < hoje:
            return "VENCIDA"
        if self.vencimento <= somar_meses(hoje, FDS_ALERTA_MESES):
            return "PROXIMA"
        return "VIGENTE"

    @property
    def situacao_label(self) -> str:
        return SITUACOES_FDS.get(self.situacao, self.situacao)
