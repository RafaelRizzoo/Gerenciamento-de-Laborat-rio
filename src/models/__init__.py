"""Camada de dados (Model): tabelas do banco e regras fixas do domínio.

Tudo é reexportado aqui, então `from src.models import Produto` funciona."""

from src.models.base import (  # noqa: F401
    Base,
)
from src.models.constantes import (  # noqa: F401
    _legivel,
    AREAS_APROVACAO,
    areas_da_unidade,
    AREAS_POR_UNIDADE,
    AREAS_SOLICITANTES,
    CATEGORIAS,
    CLASSES_RISCO,
    DESCRICAO_SECAO,
    DOCUMENTOS_OBRIGATORIOS,
    email_do_tecnico,
    email_provisorio_tecnico,
    EMAIL_TECNICO,
    EPIS,
    ESTADOS_FISICOS,
    ETAPA_FINAL,
    FDS_ALERTA_MESES,
    FDS_VALIDADE_ANOS,
    FLUXO_APROVACAO,
    FORMAS_APLICACAO,
    grupo_do_arquivo,
    GRUPOS_ARQUIVO,
    ICONE_SECAO,
    MOTIVOS_REPROVACAO,
    ORGAOS_CONTROLADORES,
    PAPEIS,
    PAPEIS_APROVADORES,
    PAPEIS_KIT,
    par_valido,
    PRAZOS_UTILIZACAO,
    ROTULOS_GRUPO_ARQUIVO,
    SECOES_RECURSO,
    sem_acento,
    SIM_NAO,
    SITUACOES_FDS,
    SITUACOES_FDS_FILTRO,
    SITUACOES_FDS_TELA,
    somar_meses,
    STATUS,
    STATUS_ABERTOS,
    tecnico_da_area,
    TECNICO_POR_AREA,
    TECNICOS_SEGURANCA,
    TIPOS_DOCUMENTO,
    TIPOS_MIDIA,
    TIPOS_PRODUTO,
    unidade_da_area,
    UNIDADES,
    UNIDADES_CONSUMO,
    UNIDADES_ITEM,
)
from src.models.usuario import (  # noqa: F401
    AreaAprovador,
    Usuario,
)
from src.models.produto import (  # noqa: F401
    Aprovacao,
    ControleOrgao,
    Documento,
    Produto,
    ProdutoCAS,
    ProdutoEPI,
    ProdutoFabrica,
    ProdutoRisco,
)
from src.models.auditoria import (  # noqa: F401
    LogAuditoria,
    Notificacao,
)
from src.models.recurso import (  # noqa: F401
    Recurso,
    RecursoArquivo,
)
from src.models.fdsr import Fdsr  # noqa: F401
from src.models.kit import (  # noqa: F401
    ItemKit,
    KitAmbiental,
    PontoColetaKit,
)
