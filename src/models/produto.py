"""Produto químico, seus vínculos, aprovações e documentos."""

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
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import Base
from src.models.constantes import (
    ETAPA_FINAL,
    FDS_ALERTA_MESES,
    FDS_VALIDADE_ANOS,
    FLUXO_APROVACAO,
    ORGAOS_CONTROLADORES,
    SIM_NAO,
    SITUACOES_FDS,
    somar_meses,
    STATUS,
    STATUS_ABERTOS,
    TIPOS_DOCUMENTO,
    unidade_da_area,
)

if TYPE_CHECKING:  # só para os tipos escritos entre aspas
    from src.models.usuario import Usuario



class Produto(Base):
    """Uma solicitacao de cadastro de produto químico (e o produto em si)."""

    __tablename__ = "produtos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    codigo_interno: Mapped[str] = mapped_column(Unicode(40), nullable=False, unique=True)

    # Identificação
    nome_comercial: Mapped[str] = mapped_column(Unicode(180), nullable=False)
    nome_tecnico: Mapped[str | None] = mapped_column(Unicode(180), nullable=True)
    fabricante: Mapped[str] = mapped_column(Unicode(180), nullable=False)
    fornecedor: Mapped[str | None] = mapped_column(Unicode(180), nullable=True)
    categoria: Mapped[str | None] = mapped_column(Unicode(80), nullable=True)
    tipo_produto: Mapped[str | None] = mapped_column(Unicode(40), nullable=True)
    numero_cas: Mapped[str | None] = mapped_column(Unicode(60), nullable=True)
    composicao: Mapped[str | None] = mapped_column(UnicodeText, nullable=True)
    estado_fisico: Mapped[str | None] = mapped_column(Unicode(40), nullable=True)
    # Código do produto no SAP. Não entra no cadastro: o aprovador preenche
    # na ficha, antes ou depois do parecer.
    numero_sap: Mapped[str | None] = mapped_column(Unicode(40), nullable=True)

    # Uso na planta
    setor_solicitante: Mapped[str | None] = mapped_column(Unicode(120), nullable=True)
    area_solicitante: Mapped[str | None] = mapped_column(Unicode(60), nullable=True)
    prazo_utilizacao: Mapped[str | None] = mapped_column(Unicode(80), nullable=True)
    aplicacao: Mapped[str | None] = mapped_column(UnicodeText, nullable=True)
    # Por que a planta precisa deste produto (pergunta pedida pela Tenaris).
    forma_aplicacao: Mapped[str | None] = mapped_column(Unicode(60), nullable=True)
    necessidade_uso: Mapped[str | None] = mapped_column(UnicodeText, nullable=True)
    motivo_desenvolvimento: Mapped[str | None] = mapped_column(UnicodeText, nullable=True)
    # Exposição dos colaboradores - usado por Saúde e Segurança na análise.
    funcionarios_expostos: Mapped[int | None] = mapped_column(Integer, nullable=True)
    funcoes_expostas: Mapped[str | None] = mapped_column(UnicodeText, nullable=True)
    # Quem pediu, quando a solicitação vem de empresa terceira. O gestor é
    # a pessoa da Tenaris que responde pelo contrato dessa empresa.
    solicitante_terceiro: Mapped[str | None] = mapped_column(Unicode(160), nullable=True)
    terceiro_nome: Mapped[str | None] = mapped_column(Unicode(160), nullable=True)
    terceiro_empresa: Mapped[str | None] = mapped_column(Unicode(160), nullable=True)
    gestor_contrato: Mapped[str | None] = mapped_column(Unicode(160), nullable=True)
    gestor_email: Mapped[str | None] = mapped_column(Unicode(180), nullable=True)
    processo: Mapped[str | None] = mapped_column(Unicode(180), nullable=True)
    consumo_estimado: Mapped[str | None] = mapped_column(Unicode(60), nullable=True)
    unidade: Mapped[str | None] = mapped_column(Unicode(20), nullable=True)
    # Onde o produto será usado (unidade da planta) e quem, na Segurança, é
    # responsável por essa área. `seguranca_primeiro` (nome histórico) marca
    # as solicitações com técnico definido na abertura. Não cria ordem: todas
    # as áreas analisam ao mesmo tempo, só o Aprovador Final espera.
    unidade_solicitante: Mapped[str | None] = mapped_column(Unicode(20), nullable=True)
    tecnico_seguranca_id: Mapped[int | None] = mapped_column(
        ForeignKey("usuarios.id"), nullable=True
    )
    seguranca_primeiro: Mapped[bool | None] = mapped_column(
        Boolean, nullable=True, default=False
    )
    local_armazenamento: Mapped[str | None] = mapped_column(Unicode(120), nullable=True)

    # Segurança / meio ambiente
    classificacao_ghs: Mapped[str | None] = mapped_column(Unicode(255), nullable=True)
    inflamavel: Mapped[str | None] = mapped_column(Unicode(10), nullable=True)
    cancerigeno: Mapped[str | None] = mapped_column(Unicode(10), nullable=True)
    ponto_fulgor: Mapped[str | None] = mapped_column(Unicode(60), nullable=True)
    onu_numero: Mapped[str | None] = mapped_column(Unicode(30), nullable=True)
    epi_recomendado: Mapped[str | None] = mapped_column(UnicodeText, nullable=True)
    restricoes_uso: Mapped[str | None] = mapped_column(UnicodeText, nullable=True)
    observacoes: Mapped[str | None] = mapped_column(UnicodeText, nullable=True)

    # Controle
    status: Mapped[str] = mapped_column(Unicode(30), nullable=False, default="EM_ANALISE")
    etapa_atual: Mapped[str | None] = mapped_column(Unicode(40), nullable=True)
    solicitante_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), nullable=False)
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, onupdate=datetime.now
    )
    concluido_em: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    motivo_encerramento: Mapped[str | None] = mapped_column(UnicodeText, nullable=True)
    # O que o aprovador pediu para corrigir (limpo quando o solicitante reenvia).
    pendencia: Mapped[str | None] = mapped_column(UnicodeText, nullable=True)
    # Última vez que o sistema cobrou os aprovadores pendentes por e-mail.
    ultimo_lembrete_em: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # Validade: a contagem dos 3 anos começa na aprovação final. Em renovação
    # o produto volta ao fluxo de aprovação (status PENDENTE) mas continua
    # consultável até vencer, e `aprovado_em` guarda a aprovação anterior.
    aprovado_em: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    em_renovacao: Mapped[bool | None] = mapped_column(Boolean, nullable=True, default=False)
    # Quando o aviso de "faltam 6 meses" foi enviado (uma vez por aprovação).
    aviso_vencimento_em: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    solicitante: Mapped["Usuario"] = relationship(
        lazy="joined", foreign_keys="Produto.solicitante_id"
    )
    tecnico_seguranca: Mapped["Usuario | None"] = relationship(
        lazy="joined", foreign_keys="Produto.tecnico_seguranca_id"
    )
    aprovacoes: Mapped[list["Aprovacao"]] = relationship(
        back_populates="produto",
        cascade="all, delete-orphan",
        order_by="Aprovacao.ordem",
        lazy="selectin",
    )
    documentos: Mapped[list["Documento"]] = relationship(
        back_populates="produto",
        cascade="all, delete-orphan",
        order_by="Documento.id",
        lazy="selectin",
    )
    fabricas: Mapped[list["ProdutoFabrica"]] = relationship(
        back_populates="produto",
        cascade="all, delete-orphan",
        order_by="ProdutoFabrica.fabrica",
        lazy="selectin",
    )
    controles: Mapped[list["ControleOrgao"]] = relationship(
        back_populates="produto",
        cascade="all, delete-orphan",
        order_by="ControleOrgao.orgao",
        lazy="selectin",
    )
    riscos: Mapped[list["ProdutoRisco"]] = relationship(
        back_populates="produto",
        cascade="all, delete-orphan",
        order_by="ProdutoRisco.classe",
        lazy="selectin",
    )
    epis: Mapped[list["ProdutoEPI"]] = relationship(
        back_populates="produto",
        cascade="all, delete-orphan",
        order_by="ProdutoEPI.id",
        lazy="selectin",
    )
    cas: Mapped[list["ProdutoCAS"]] = relationship(
        back_populates="produto",
        cascade="all, delete-orphan",
        order_by="ProdutoCAS.id",
        lazy="selectin",
    )

    @property
    def cas_numeros(self) -> list[str]:
        """Todos os números CAS do produto, na ordem em que foram informados.

        A FDS costuma trazer um CAS por substância da composição, então um
        produto tem vários. O campo antigo `numero_cas`, de um valor só,
        continua gravado e serve de reserva para cadastros que ainda não
        passaram pela conversão.
        """
        lista = [c.numero for c in self.cas if c.numero]
        if not lista and self.numero_cas:
            return [self.numero_cas]
        return lista

    @property
    def cas_label(self) -> str:
        return ", ".join(self.cas_numeros) or ""

    @property
    def status_label(self) -> str:
        return STATUS.get(self.status, self.status)

    @property
    def inflamavel_label(self) -> str | None:
        return SIM_NAO.get(self.inflamavel) if self.inflamavel else None

    @property
    def cancerigeno_label(self) -> str | None:
        return SIM_NAO.get(self.cancerigeno) if self.cancerigeno else None

    @property
    def expostos_label(self) -> str | None:
        if self.funcionarios_expostos is None:
            return None
        return f"{self.funcionarios_expostos} colaborador(es)"

    @property
    def etapa_label(self) -> str | None:
        """Texto curto de quem a solicitação está esperando."""
        if not self.aberta:
            return None
        pendentes = self.areas_pendentes
        if not pendentes:
            return None
        if pendentes == [ETAPA_FINAL]:
            return "Aprovador Final"
        nomes = [dict(FLUXO_APROVACAO).get(e, e) for e in pendentes if e != ETAPA_FINAL]
        if len(nomes) == 1:
            return nomes[0]
        return f"{len(nomes)} áreas"

    @property
    def areas_pendentes(self) -> list[str]:
        """Etapas que ainda não registraram parecer."""
        return [a.etapa for a in self.aprovacoes if a.decisao == "PENDENTE"]

    @property
    def areas_pendentes_labels(self) -> list[str]:
        return [dict(FLUXO_APROVACAO).get(e, e) for e in self.areas_pendentes]

    @property
    def aguardando_labels(self) -> list[str]:
        """Quem a solicitação espera agora, com o nome do técnico na Segurança."""
        rotulos = dict(FLUXO_APROVACAO)
        saida = []
        for etapa in self.areas_pendentes:
            if not self.aguarda(etapa):
                continue
            rotulo = rotulos.get(etapa, etapa)
            if etapa == "SEGURANCA" and self.tecnico_seguranca:
                rotulo = f"{rotulo} ({self.tecnico_seguranca.nome})"
            saida.append(rotulo)
        return saida

    @property
    def areas_concluidas(self) -> bool:
        """Todas as áreas (menos o Aprovador Final) já decidiram?"""
        return not [e for e in self.areas_pendentes if e != ETAPA_FINAL]

    def aguarda(self, area: str) -> bool:
        """A solicitação depende do parecer desta área AGORA?

        As quatro áreas analisam em paralelo, cada uma independe das outras.
        O Aprovador Final só entra quando todas tiverem concluído.
        """
        if self.status not in STATUS_ABERTOS:
            return False
        pendentes = self.areas_pendentes
        if area == ETAPA_FINAL:
            return ETAPA_FINAL in pendentes and self.areas_concluidas
        if area not in pendentes:
            return False
        return True

    def aguarda_usuario(self, area: str, usuario_id: int | None) -> bool:
        """Como `aguarda`, mas a etapa de Segurança só vale para o técnico
        escolhido para esta solicitação (quando há um)."""
        if not self.aguarda(area):
            return False
        if (
            area == "SEGURANCA"
            and self.tecnico_seguranca_id
            and self.tecnico_seguranca_id != usuario_id
        ):
            return False
        return True

    @property
    def unidade_da_solicitacao(self) -> str | None:
        """Unidade em que o produto será usado (cadastros antigos: a primeira
        unidade em que a área existe)."""
        if self.unidade_solicitante:
            return self.unidade_solicitante
        return unidade_da_area(self.fabricas_nomes, self.area_solicitante)

    @property
    def aberta(self) -> bool:
        return self.status in STATUS_ABERTOS

    @property
    def aguardando_correcao(self) -> bool:
        return self.status == "AGUARDANDO_CORRECAO"

    @property
    def dias_em_aberto(self) -> int | None:
        if not self.aberta or not self.criado_em:
            return None
        return (datetime.now() - self.criado_em).days

    # ------------------------------------------------------------ Fábricas
    @property
    def fabricas_nomes(self) -> list[str]:
        return [f.fabrica for f in self.fabricas]

    @property
    def riscos_nomes(self) -> list[str]:
        return [r.classe for r in self.riscos]

    @property
    def epis_nomes(self) -> list[str]:
        """EPIs que a área de Segurança marcou como obrigatórios."""
        return [e.epi for e in self.epis]

    @property
    def terceiro_label(self) -> str | None:
        """Solicitante terceiro em uma linha, para a ficha e os e-mails."""
        partes = [p for p in (self.terceiro_nome, self.terceiro_empresa) if p]
        return " - ".join(partes) or self.solicitante_terceiro or None

    # ------------------------------------------------- Controle regulatório
    @property
    def controlado(self) -> bool:
        """Derivado: é controlado quando há ao menos um órgão vinculado."""
        return bool(self.controles)

    @property
    def orgaos_nomes(self) -> list[str]:
        return [c.orgao_label for c in self.controles]

    @property
    def licenca_vencida(self) -> bool:
        return any(c.vencida for c in self.controles)

    # ------------------------------------------------------------- FDS
    @property
    def fds_versoes(self) -> list["Documento"]:
        """Todas as FDS do produto, da mais recente para a mais antiga."""
        docs = [d for d in self.documentos if d.tipo == "FDS"]
        return sorted(
            docs,
            key=lambda d: (d.versao or 0, d.enviado_em or datetime.min),
            reverse=True,
        )

    @property
    def fds(self) -> "Documento | None":
        """A FDS vigente: a versão mais recente anexada."""
        versoes = self.fds_versoes
        return versoes[0] if versoes else None

    @property
    def data_aprovacao(self) -> date | None:
        """Quando a contagem da validade começou: a aprovação final dentro do
        sistema. Em registros antigos, sem a data gravada, vale o fechamento."""
        if self.aprovado_em:
            return self.aprovado_em.date()
        if self.status == "APROVADO" and self.concluido_em:
            return self.concluido_em.date()
        return None

    @property
    def fds_vencimento(self) -> date | None:
        base = self.data_aprovacao
        return somar_meses(base, FDS_VALIDADE_ANOS * 12) if base else None

    @property
    def fds_dias_restantes(self) -> int | None:
        venc = self.fds_vencimento
        return (venc - date.today()).days if venc else None

    @property
    def fds_situacao(self) -> str:
        """VIGENTE | PROXIMA | VENCIDA | AGUARDANDO | SEM_FDS"""
        if self.fds is None:
            return "SEM_FDS"
        venc = self.fds_vencimento
        if venc is None:
            return "AGUARDANDO"
        hoje = date.today()
        if venc < hoje:
            return "VENCIDA"
        if venc <= somar_meses(hoje, FDS_ALERTA_MESES):
            return "PROXIMA"
        return "VIGENTE"

    @property
    def disponivel_publico(self) -> bool:
        """Aparece na consulta aberta: aprovado, ou em renovação (a aprovação
        anterior continua valendo para consulta enquanto a nova não sai)."""
        return self.status == "APROVADO" or bool(self.em_renovacao)

    @property
    def pode_renovar(self) -> bool:
        """A renovação abre quando faltam 6 meses ou menos, ou já venceu."""
        return (
            self.status == "APROVADO"
            and not self.em_renovacao
            and self.fds_situacao in ("PROXIMA", "VENCIDA")
        )

    @property
    def fds_situacao_label(self) -> str:
        return SITUACOES_FDS.get(self.fds_situacao, self.fds_situacao)

    @property
    def progresso(self) -> tuple[int, int]:
        """(etapas decididas, total de etapas)."""
        total = len(self.aprovacoes) or len(FLUXO_APROVACAO)
        feitas = sum(1 for a in self.aprovacoes if a.decisao != "PENDENTE")
        return feitas, total


class ProdutoFabrica(Base):
    """Unidade / instalação em que o produto está autorizado.

    Um produto pode estar liberado em várias fábricas ao mesmo tempo.
    """

    __tablename__ = "produto_fabricas"
    __table_args__ = (
        UniqueConstraint("produto_id", "fabrica", name="uq_produto_fabrica"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"), nullable=False)
    fabrica: Mapped[str] = mapped_column(Unicode(60), nullable=False)

    produto: Mapped["Produto"] = relationship(back_populates="fabricas")


class ProdutoRisco(Base):
    """Classe de risco do produto (inflamável, corrosivo, tóxico...).

    É lista porque a FDS normalmente traz mais de uma para o mesmo produto.
    """

    __tablename__ = "produto_riscos"
    __table_args__ = (
        UniqueConstraint("produto_id", "classe", name="uq_produto_risco"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"), nullable=False)
    classe: Mapped[str] = mapped_column(Unicode(60), nullable=False)

    produto: Mapped["Produto"] = relationship(back_populates="riscos")


class ProdutoEPI(Base):
    """EPI que a área de Segurança marcou como obrigatório para o produto.

    Diferente de `epi_recomendado`, que é o texto copiado da FDS: aqui é a
    decisão do técnico de Segurança, tomada ao dar o parecer.
    """

    __tablename__ = "produto_epis"
    __table_args__ = (
        UniqueConstraint("produto_id", "epi", name="uq_produto_epi"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"), nullable=False)
    epi: Mapped[str] = mapped_column(Unicode(80), nullable=False)

    produto: Mapped["Produto"] = relationship(back_populates="epis")


class ProdutoCAS(Base):
    """Um número CAS da composição do produto.

    A FDS traz um CAS por substância (seção 3), então um produto tem vários.
    Antes existia um campo único `numero_cas` no produto, que continua lá
    para não perder o que já estava cadastrado.
    """

    __tablename__ = "produto_cas"
    __table_args__ = (
        UniqueConstraint("produto_id", "numero", name="uq_produto_cas"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"), nullable=False)
    numero: Mapped[str] = mapped_column(Unicode(40), nullable=False)

    produto: Mapped["Produto"] = relationship(back_populates="cas")


class ControleOrgao(Base):
    """Vínculo do produto com um órgão que exerce controle legal sobre ele.

    O mesmo produto pode responder a mais de um órgão (por exemplo, Polícia
    Federal e Exército), cada um com a sua própria licença e validade.
    """

    __tablename__ = "controles_orgao"
    __table_args__ = (
        UniqueConstraint("produto_id", "orgao", name="uq_produto_orgao"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"), nullable=False)
    orgao: Mapped[str] = mapped_column(Unicode(40), nullable=False)
    numero_licenca: Mapped[str | None] = mapped_column(Unicode(80), nullable=True)
    validade_licenca: Mapped[date | None] = mapped_column(Date, nullable=True)
    observacao: Mapped[str | None] = mapped_column(UnicodeText, nullable=True)

    produto: Mapped["Produto"] = relationship(back_populates="controles")

    @property
    def orgao_label(self) -> str:
        return ORGAOS_CONTROLADORES.get(self.orgao, self.orgao)

    @property
    def vencida(self) -> bool:
        return bool(self.validade_licenca and self.validade_licenca < date.today())

    @property
    def dias_restantes(self) -> int | None:
        if not self.validade_licenca:
            return None
        return (self.validade_licenca - date.today()).days


class Aprovacao(Base):
    """Uma etapa do fluxo de aprovacao de um produto."""

    __tablename__ = "aprovacoes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"), nullable=False)
    etapa: Mapped[str] = mapped_column(Unicode(40), nullable=False)
    ordem: Mapped[int] = mapped_column(Integer, nullable=False)
    decisao: Mapped[str] = mapped_column(Unicode(20), nullable=False, default="PENDENTE")
    parecer: Mapped[str | None] = mapped_column(UnicodeText, nullable=True)
    aprovador_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"), nullable=True)
    decidido_em: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    produto: Mapped["Produto"] = relationship(back_populates="aprovacoes")
    aprovador: Mapped["Usuario | None"] = relationship(lazy="joined")

    @property
    def etapa_label(self) -> str:
        return dict(FLUXO_APROVACAO).get(self.etapa, self.etapa)


class Documento(Base):
    """Arquivo anexado ao produto. O conteudo fica no próprio banco."""

    __tablename__ = "documentos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id"), nullable=False)
    tipo: Mapped[str] = mapped_column(Unicode(30), nullable=False, default="OUTRO")
    nome_arquivo: Mapped[str] = mapped_column(Unicode(255), nullable=False)
    content_type: Mapped[str | None] = mapped_column(Unicode(120), nullable=True)
    tamanho: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    conteudo: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    versao: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    data_revisao: Mapped[date | None] = mapped_column(Date, nullable=True)
    enviado_por_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"), nullable=True)
    enviado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    produto: Mapped["Produto"] = relationship(back_populates="documentos")

    @property
    def tipo_label(self) -> str:
        return TIPOS_DOCUMENTO.get(self.tipo, self.tipo)

    @property
    def data_base(self) -> date:
        """Data que conta para a validade: a revisão informada ou, na falta
        dela, a data em que o arquivo foi anexado."""
        if self.data_revisao:
            return self.data_revisao
        return self.enviado_em.date() if self.enviado_em else date.today()

    @property
    def vencimento(self) -> date:
        return somar_meses(self.data_base, FDS_VALIDADE_ANOS * 12)

    @property
    def tamanho_legivel(self) -> str:
        tam = float(self.tamanho or 0)
        for unidade in ("B", "KB", "MB", "GB"):
            if tam < 1024 or unidade == "GB":
                return f"{tam:.0f} {unidade}" if unidade == "B" else f"{tam:.1f} {unidade}"
            tam /= 1024
        return f"{tam:.1f} GB"
