"""Técnico de Segurança responsável por cada área e áreas em que cada usuário pode decidir."""

import secrets
from sqlalchemy import select

from src.models import (
    AreaAprovador,
    email_do_tecnico,
    email_provisorio_tecnico,
    FLUXO_APROVACAO,
    par_valido,
    Produto,
    tecnico_da_area,
    TECNICOS_SEGURANCA,
    unidade_da_area,
    Usuario,
)
from src.security import gerar_hash
from src.services import notificacoes
from src.services.auditoria import registrar_log


# O acesso é pelo LDAP: a conta local nunca é usada para entrar. Por isso ela
# recebe uma senha aleatória que ninguém conhece, e não uma senha padrão.
def _senha_aleatoria() -> str:
    return secrets.token_urlsafe(24)


# ------------------------------------------- Técnico de Segurança da área
def tecnico_por_nome(sessao, nome: str | None) -> Usuario | None:
    """Usuário ativo com esse nome que responde pela área de Segurança."""
    nome = (nome or "").strip()
    if not nome:
        return None
    candidatos = list(
        sessao.scalars(
            select(Usuario).where(Usuario.nome == nome, Usuario.ativo.is_(True))
        ).unique()
    )
    for usuario in candidatos:
        if "SEGURANCA" in areas_do_usuario(sessao, usuario):
            return usuario
    return None


def resolver_tecnico(sessao, unidade: str | None, area: str | None,
                     escolhido: str | None = None) -> Usuario | None:
    """Quem, na Segurança, analisa uma solicitação desta unidade e área.

    Área com responsável fixo: vale sempre o da tabela, mesmo que o
    formulário traga outro nome (o campo é bloqueado na tela, e aqui o
    servidor não confia no que veio). Área sem responsável: vale o técnico
    escolhido pelo solicitante, que precisa ser um dos técnicos da lista.
    """
    fixo = tecnico_da_area(unidade, area)
    if fixo:
        return tecnico_por_nome(sessao, fixo)
    if escolhido in TECNICOS_SEGURANCA:
        return tecnico_por_nome(sessao, escolhido)
    return None


def garantir_tecnicos_seguranca(sessao) -> int:
    """Cria o login dos técnicos de Segurança que ainda não existem.

    E-mail corporativo real e senha padrão, com troca obrigatória no primeiro
    acesso. Idempotente: quem já existe (por e-mail ou por nome) só é
    vinculado à área de Segurança. Contas criadas antes com o e-mail provisório
    (nome.sobrenome) passam para o e-mail real, e a senha volta ao padrão se a
    pessoa ainda não a trocou.
    """
    criados = 0
    for nome in TECNICOS_SEGURANCA:
        email = email_do_tecnico(nome)
        usuario = sessao.scalar(select(Usuario).where(Usuario.email == email))
        if usuario is None:
            usuario = sessao.scalar(
                select(Usuario).where(Usuario.nome == nome, Usuario.ativo.is_(True))
            )
            if usuario is not None and usuario.email == email_provisorio_tecnico(nome):
                usuario.email = email
                if usuario.precisa_trocar_senha:
                    usuario.senha_hash = gerar_hash(_senha_aleatoria())
        if usuario is None:
            usuario = Usuario(
                nome=nome,
                email=email,
                senha_hash=gerar_hash(_senha_aleatoria()),
                papel="SEGURANCA",
                setor="Segurança do Trabalho",
                ativo=True,
                precisa_trocar_senha=False,
            )
            sessao.add(usuario)
            sessao.flush()
            criados += 1
        vinculo = sessao.scalar(
            select(AreaAprovador).where(
                AreaAprovador.area == "SEGURANCA", AreaAprovador.usuario_id == usuario.id
            )
        )
        if vinculo is None:
            sessao.add(AreaAprovador(area="SEGURANCA", usuario_id=usuario.id, ativo=True))
        elif not vinculo.ativo:
            vinculo.ativo = True
    sessao.flush()
    return criados


def visivel_na_fila(sessao, usuario: Usuario, produto: Produto) -> bool:
    """A solicitação aparece na tela de Aprovações para esta pessoa?

    Técnico de Segurança só enxerga as solicitações da sua área: as dos
    colegas não aparecem. Quem tem outra função de aprovação, o aprovador
    final e o administrador continuam vendo todas.
    """
    if usuario is None:
        return False
    if usuario.papel in ("ADMIN", "APROVADOR_FINAL"):
        return True
    if produto.solicitante_id == usuario.id:
        return True
    if not produto.tecnico_seguranca_id or produto.tecnico_seguranca_id == usuario.id:
        return True
    return any(a != "SEGURANCA" for a in areas_do_usuario(sessao, usuario))


def trocar_tecnico_seguranca(sessao, produto: Produto, novo: Usuario, autor: Usuario) -> Produto:
    """Passa a análise de Segurança para outro técnico (ausência, férias).

    Só vale enquanto a Segurança ainda não deu parecer. A troca fica no
    histórico e o novo técnico é avisado.
    """
    if "SEGURANCA" not in produto.areas_pendentes or not produto.aberta:
        raise ValueError("A Segurança já deu parecer: não há mais o que reatribuir.")
    if "SEGURANCA" not in areas_do_usuario(sessao, novo):
        raise ValueError("Escolha um técnico que responda pela Segurança.")
    anterior = produto.tecnico_seguranca
    if anterior and anterior.id == novo.id:
        return produto
    produto.tecnico_seguranca_id = novo.id
    sessao.flush()
    sessao.refresh(produto)
    registrar_log(
        sessao,
        "TECNICO_SEGURANCA_TROCADO",
        f"Técnico de Segurança alterado de {anterior.nome if anterior else 'ninguém definido'}"
        f" para {novo.nome}.",
        autor.id,
        produto.id,
    )
    notificacoes.notificar_etapa_pendente(sessao, produto, "SEGURANCA")
    return produto


def reavaliar_tecnico(sessao, produto: Produto, autor: Usuario) -> None:
    """Depois de editar a área do produto, confere se o técnico ainda é o certo.

    Só age enquanto a Segurança não deu parecer e quando a área tem
    responsável fixo; nas demais, a escolha feita no cadastro fica.
    """
    if not produto.seguranca_primeiro or "SEGURANCA" not in produto.areas_pendentes:
        return
    unidade = produto.unidade_da_solicitacao
    if not par_valido(unidade, produto.area_solicitante):
        unidade = unidade_da_area(produto.fabricas_nomes, produto.area_solicitante)
    produto.unidade_solicitante = unidade
    novo = resolver_tecnico(sessao, unidade, produto.area_solicitante)
    if novo and novo.id != produto.tecnico_seguranca_id:
        trocar_tecnico_seguranca(sessao, produto, novo, autor)


def areas_do_usuario(sessao, usuario: Usuario) -> list[str]:
    """Áreas pelas quais este usuário pode dar parecer.

    Vem da tabela de aprovadores (mantida na tela de Aprovações). O papel
    do cadastro continua valendo como atalho, para não quebrar bases
    antigas.

    O parecer de cada área é exclusivo de quem responde por ela: ninguém
    opina pela área de outro. **O administrador não é exceção** - ele
    administra o sistema, mas só assina parecer se estiver cadastrado como
    aprovador daquela área, como qualquer outro. Sem isso, o cargo de
    administrador seria um jeito de dar parecer químico sem ser o químico.

    Para quem administra os aprovadores, veja `areas_gerenciaveis()`, que é
    outra pergunta: "quem pode mexer na lista de aprovadores desta área?".
    """
    if not usuario:
        return []
    areas = set(
        sessao.scalars(
            select(AreaAprovador.area).where(
                AreaAprovador.usuario_id == usuario.id, AreaAprovador.ativo.is_(True)
            )
        )
    )
    if usuario.papel in dict(FLUXO_APROVACAO):
        areas.add(usuario.papel)
    return [chave for chave, _ in FLUXO_APROVACAO if chave in areas]


def areas_para_decidir(sessao, usuario: Usuario, produto: Produto) -> list[str]:
    """Etapas deste produto que o usuário pode decidir agora."""
    if produto.status not in ("PENDENTE", "EM_ANALISE"):
        return []
    return [
        area
        for area in areas_do_usuario(sessao, usuario)
        if produto.aguarda_usuario(area, usuario.id)
    ]


def pode_decidir(sessao, usuario: Usuario, produto: Produto) -> bool:
    """Há alguma etapa pendente que este usuário possa decidir?

    Vale para PENDENTE (ninguém decidiu ainda) e EM_ANALISE. Enquanto o
    produto está AGUARDANDO_CORRECAO a bola está com o solicitante.
    """
    return bool(areas_para_decidir(sessao, usuario, produto))
