"""Kit Ambiental: kits, itens e pontos de coleta."""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    LargeBinary,
    Unicode,
    UnicodeText,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import Base

if TYPE_CHECKING:  # só para os tipos escritos entre aspas
    from src.models.produto import Produto
    from src.models.usuario import Usuario



class KitAmbiental(Base):
    """Um tipo de kit (Kit A, Kit B, ...).

    A composição é definida por TIPO e vale para toda a Tenaris: as
    fábricas apenas informam quantos kits têm e onde eles ficam.
    """

    __tablename__ = "kits_ambientais"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    codigo: Mapped[str] = mapped_column(Unicode(20), nullable=False, unique=True)
    nome: Mapped[str] = mapped_column(Unicode(120), nullable=False)
    utilidade: Mapped[str | None] = mapped_column(UnicodeText, nullable=True)
    quando_usar: Mapped[str | None] = mapped_column(UnicodeText, nullable=True)
    ordem: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    ativo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, onupdate=datetime.now
    )
    atualizado_por_id: Mapped[int | None] = mapped_column(
        ForeignKey("usuarios.id"), nullable=True
    )

    atualizado_por: Mapped["Usuario | None"] = relationship(lazy="joined")
    itens: Mapped[list["ItemKit"]] = relationship(
        back_populates="kit",
        cascade="all, delete-orphan",
        order_by="ItemKit.ordem, ItemKit.id",
        lazy="selectin",
    )
    pontos: Mapped[list["PontoColetaKit"]] = relationship(
        back_populates="kit",
        cascade="all, delete-orphan",
        order_by="PontoColetaKit.fabrica, PontoColetaKit.local",
        lazy="selectin",
    )

    @property
    def itens_ativos(self) -> list["ItemKit"]:
        return [i for i in self.itens if i.ativo]

    @property
    def pontos_ativos(self) -> list["PontoColetaKit"]:
        return [p for p in self.pontos if p.ativo]

    @property
    def fabricas(self) -> list[str]:
        """Fábricas que têm pelo menos um kit deste tipo."""
        vistas = []
        for ponto in self.pontos_ativos:
            if ponto.fabrica not in vistas:
                vistas.append(ponto.fabrica)
        return vistas

    @property
    def sem_composicao(self) -> bool:
        return not self.itens_ativos


class ItemKit(Base):
    """Um item que compõe o kit, com quantidade, utilidade e foto."""

    __tablename__ = "kit_itens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    kit_id: Mapped[int] = mapped_column(ForeignKey("kits_ambientais.id"), nullable=False)
    nome: Mapped[str] = mapped_column(Unicode(160), nullable=False)
    utilidade: Mapped[str | None] = mapped_column(UnicodeText, nullable=True)
    quantidade: Mapped[str | None] = mapped_column(Unicode(30), nullable=True)
    unidade: Mapped[str | None] = mapped_column(Unicode(20), nullable=True)
    # Quando o item é um produto químico já cadastrado, o vínculo dá
    # acesso direto à FDS dele.
    produto_id: Mapped[int | None] = mapped_column(ForeignKey("produtos.id"), nullable=True)
    foto: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    foto_tipo: Mapped[str | None] = mapped_column(Unicode(60), nullable=True)
    ordem: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    ativo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    kit: Mapped["KitAmbiental"] = relationship(back_populates="itens")
    produto: Mapped["Produto | None"] = relationship(lazy="joined")

    @property
    def tem_foto(self) -> bool:
        return bool(self.foto)

    @property
    def quantidade_label(self) -> str:
        if not self.quantidade:
            return "-"
        return f"{self.quantidade} {self.unidade or ''}".strip()


class PontoColetaKit(Base):
    """Onde um kit de determinado tipo pode ser encontrado."""

    __tablename__ = "kit_pontos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    kit_id: Mapped[int] = mapped_column(ForeignKey("kits_ambientais.id"), nullable=False)
    fabrica: Mapped[str] = mapped_column(Unicode(60), nullable=False)
    local: Mapped[str] = mapped_column(Unicode(200), nullable=False)
    responsavel: Mapped[str | None] = mapped_column(Unicode(120), nullable=True)
    ramal: Mapped[str | None] = mapped_column(Unicode(40), nullable=True)
    observacoes: Mapped[str | None] = mapped_column(UnicodeText, nullable=True)
    ativo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    kit: Mapped["KitAmbiental"] = relationship(back_populates="pontos")

    @property
    def contato(self) -> str | None:
        if self.responsavel and self.ramal:
            return f"{self.responsavel} - ramal {self.ramal}"
        return self.responsavel or (f"Ramal {self.ramal}" if self.ramal else None)
