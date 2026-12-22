"""Usuários e aprovadores por área."""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Unicode, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import Base
from src.models.constantes import FLUXO_APROVACAO, PAPEIS


class Usuario(Base):
    __tablename__ = "usuarios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nome: Mapped[str] = mapped_column(Unicode(120), nullable=False)
    email: Mapped[str] = mapped_column(Unicode(180), nullable=False, unique=True)
    senha_hash: Mapped[str] = mapped_column(Unicode(255), nullable=False)
    papel: Mapped[str] = mapped_column(Unicode(40), nullable=False, default="SOLICITANTE")
    setor: Mapped[str | None] = mapped_column(Unicode(120), nullable=True)
    ativo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    # Quem entra com senha provisória é obrigado a trocar no primeiro acesso.
    precisa_trocar_senha: Mapped[bool | None] = mapped_column(
        Boolean, nullable=True, default=False
    )
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    # Identificador da pessoa no diretório corporativo (UPN). Guardado no
    # primeiro login e usado para reconhecê-la se o e-mail mudar.
    login_rede: Mapped[str | None] = mapped_column(Unicode(180), nullable=True)
    # Quando a pessoa se cadastrou sozinha e quando o administrador a classificou.
    autocadastro_em: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    classificado_em: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    ultimo_login_em: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    @property
    def papel_label(self) -> str:
        return PAPEIS.get(self.papel, self.papel)

    @property
    def iniciais(self) -> str:
        partes = [p for p in self.nome.split() if p]
        if not partes:
            return "?"
        if len(partes) == 1:
            return partes[0][:2].upper()
        return (partes[0][0] + partes[-1][0]).upper()


class AreaAprovador(Base):
    """Quem aprova por cada área.

    Substitui a regra antiga de "um papel = um aprovador": a área pode ter
    várias pessoas e a lista é mantida pela tela de Aprovações, sem mexer
    no código. Basta UMA delas registrar o parecer para a área concluir.
    """

    __tablename__ = "area_aprovadores"
    __table_args__ = (UniqueConstraint("area", "usuario_id", name="uq_area_usuario"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    area: Mapped[str] = mapped_column(Unicode(40), nullable=False)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), nullable=False)
    ativo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    usuario: Mapped["Usuario"] = relationship(lazy="joined")

    @property
    def area_label(self) -> str:
        return dict(FLUXO_APROVACAO).get(self.area, self.area)
