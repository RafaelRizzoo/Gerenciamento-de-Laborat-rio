"""Biblioteca de Recursos e Documentos."""

from typing import TYPE_CHECKING

from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    LargeBinary,
    Unicode,
    UnicodeText,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import Base
from src.models.constantes import (
    _legivel,
    grupo_do_arquivo,
    ICONE_SECAO,
    ROTULOS_GRUPO_ARQUIVO,
    SECOES_RECURSO,
    sem_acento,
)

if TYPE_CHECKING:  # só para os tipos escritos entre aspas
    from src.models.usuario import Usuario



class Recurso(Base):
    """Um item da biblioteca: documento, modelo, norma, treinamento ou link.

    O arquivo em si fica em `RecursoArquivo`, uma linha por versão, de modo
    que a revisão anterior continua disponível para consulta e auditoria.
    """

    __tablename__ = "recursos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    secao: Mapped[str] = mapped_column(Unicode(30), nullable=False, default="PROCEDIMENTOS")
    titulo: Mapped[str] = mapped_column(Unicode(200), nullable=False)
    codigo: Mapped[str | None] = mapped_column(Unicode(60), nullable=True)
    descricao: Mapped[str | None] = mapped_column(UnicodeText, nullable=True)
    palavras_chave: Mapped[str | None] = mapped_column(Unicode(400), nullable=True)

    tipo_midia: Mapped[str] = mapped_column(Unicode(20), nullable=False, default="ARQUIVO")
    url: Mapped[str | None] = mapped_column(Unicode(600), nullable=True)

    versao_atual: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    data_revisao: Mapped[date | None] = mapped_column(Date, nullable=True)
    proxima_revisao: Mapped[date | None] = mapped_column(Date, nullable=True)

    responsavel_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"), nullable=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, onupdate=datetime.now
    )
    ativo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    downloads: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    responsavel: Mapped["Usuario | None"] = relationship(lazy="joined")
    arquivos: Mapped[list["RecursoArquivo"]] = relationship(
        back_populates="recurso",
        cascade="all, delete-orphan",
        order_by="desc(RecursoArquivo.versao)",
        lazy="selectin",
    )

    # ------------------------------------------------------------ rótulos
    @property
    def secao_label(self) -> str:
        return SECOES_RECURSO.get(self.secao, self.secao)

    @property
    def icone(self) -> str:
        return ICONE_SECAO.get(self.secao, "▣")

    @property
    def e_link(self) -> bool:
        return self.tipo_midia == "LINK"

    @property
    def arquivo_atual(self) -> "RecursoArquivo | None":
        """Versão mais recente do arquivo (a lista já vem ordenada)."""
        return self.arquivos[0] if self.arquivos else None

    @property
    def versoes_anteriores(self) -> list["RecursoArquivo"]:
        return list(self.arquivos[1:])

    @property
    def grupo_arquivo(self) -> str:
        if self.e_link:
            return "LINK"
        atual = self.arquivo_atual
        return grupo_do_arquivo(atual.nome_arquivo) if atual else "OUTRO"

    @property
    def grupo_label(self) -> str:
        return ROTULOS_GRUPO_ARQUIVO.get(self.grupo_arquivo, self.grupo_arquivo)

    @property
    def extensao(self) -> str:
        if self.e_link:
            return "LINK"
        atual = self.arquivo_atual
        if not atual or "." not in atual.nome_arquivo:
            return "DOC"
        return atual.nome_arquivo.rsplit(".", 1)[-1].upper()[:4]

    @property
    def tamanho_legivel(self) -> str:
        atual = self.arquivo_atual
        return _legivel(atual.tamanho) if atual else "-"

    @property
    def destino(self) -> str:
        """Para onde o botão 'Abrir' aponta."""
        return self.url if self.e_link else f"/recursos/{self.id}/arquivo"

    @property
    def data_referencia(self) -> date:
        """Data usada nas ordenações e no filtro por período."""
        if self.data_revisao:
            return self.data_revisao
        return (self.atualizado_em or self.criado_em or datetime.now()).date()

    @property
    def revisao_vencida(self) -> bool:
        return bool(self.proxima_revisao and self.proxima_revisao < date.today())

    def texto_busca(self) -> str:
        partes = [self.titulo, self.codigo or "", self.descricao or "",
                  self.palavras_chave or "", self.secao_label]
        atual = self.arquivo_atual
        if atual:
            partes.append(atual.nome_arquivo)
        return sem_acento(" ".join(partes))


class RecursoArquivo(Base):
    """Uma versão do arquivo de um recurso. O conteúdo fica no banco."""

    __tablename__ = "recurso_arquivos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    recurso_id: Mapped[int] = mapped_column(ForeignKey("recursos.id"), nullable=False)
    versao: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    nome_arquivo: Mapped[str] = mapped_column(Unicode(255), nullable=False)
    content_type: Mapped[str | None] = mapped_column(Unicode(120), nullable=True)
    tamanho: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    conteudo: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    data_revisao: Mapped[date | None] = mapped_column(Date, nullable=True)
    notas: Mapped[str | None] = mapped_column(UnicodeText, nullable=True)
    enviado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"), nullable=True)
    enviado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    recurso: Mapped["Recurso"] = relationship(back_populates="arquivos")
    enviado_por: Mapped["Usuario | None"] = relationship(lazy="joined")

    @property
    def tamanho_legivel(self) -> str:
        return _legivel(self.tamanho)

    @property
    def extensao(self) -> str:
        if "." not in self.nome_arquivo:
            return "DOC"
        return self.nome_arquivo.rsplit(".", 1)[-1].upper()[:4]
