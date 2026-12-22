"""Regras de negócio. Os controllers chamam estas funções em vez de falar direto com o banco.

Tudo é reexportado aqui, então `servicos.criar_solicitacao(...)` funciona
(`from src import services as servicos`)."""

from src.services.auditoria import (  # noqa: F401
    proximo_codigo,
    registrar_log,
)
from src.services.tecnicos import (  # noqa: F401
    areas_do_usuario,
    areas_para_decidir,
    garantir_tecnicos_seguranca,
    pode_decidir,
    reavaliar_tecnico,
    resolver_tecnico,
    tecnico_por_nome,
    trocar_tecnico_seguranca,
    visivel_na_fila,
)
from src.services.solicitacoes import (  # noqa: F401
    aplicar_cas,
    aplicar_controles,
    aplicar_epis,
    aplicar_fabricas,
    aplicar_riscos,
    atualizar_ficha,
    contar_pendencias,
    criar_solicitacao,
    descontinuar,
    observacoes,
    obter_ou_criar_solicitante,
    produto_duplicado,
    reativar,
    registrar_decisao,
    registrar_observacao,
    solicitacoes_pendentes_de,
)
from src.services.consultas import (  # noqa: F401
    buscar_produtos,
    filtrar_por_situacao_fds,
    indicadores,
    resumo_fds,
    solicitantes_com_fds,
)
from src.services.recursos import (  # noqa: F401
    arquivar_recurso,
    atualizar_recurso,
    buscar_recursos,
    criar_recurso,
    indicadores_recursos,
    ORDENACOES_RECURSO,
    PAPEIS_BIBLIOTECA,
    PERIODOS_RECURSO,
    pode_publicar,
    publicar_versao,
    registrar_download,
)
from src.services.aprovadores import (  # noqa: F401
    adicionar_aprovador,
    aprovadores_da_area,
    areas_gerenciaveis,
    criar_aprovador,
    criar_usuario,
    definir_ativo,
    definir_papel,
    definir_senha,
    mapa_aprovadores,
    pode_gerenciar_area,
    remover_aprovador,
    sincronizar_aprovadores,
)
from src.services.lembretes import (  # noqa: F401
    DIAS_LEMBRETE,
    enviar_lembretes,
    solicitacoes_atrasadas,
)
from src.services.validade import (  # noqa: F401
    enviar_avisos_vencimento,
    PAPEIS_RENOVACAO,
    pode_renovar,
    produtos_a_vencer,
    renovar_aprovacao,
)
from src.services.acessos import (  # noqa: F401
    aguardando_classificacao,
    dispensar_acesso,
    liberar_acesso,
    localizar_ou_cadastrar,
)
from src.services.fdsr import (  # noqa: F401
    enviar_avisos_vencimento_fdsr,
    enviar_fdsr,
    fdsr_a_vencer,
    listar_fdsr,
    pode_enviar_fdsr,
    remover_fdsr,
)
from src.services.kits import (  # noqa: F401
    adicionar_item,
    adicionar_ponto,
    arquivar_kit,
    atualizar_item,
    atualizar_kit,
    criar_kit,
    listar_kits,
    obter_kit,
    pode_editar_kit,
    pontos_por_fabrica,
    remover_item,
    remover_ponto,
    resumo_kits,
)
