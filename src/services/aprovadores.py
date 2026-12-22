"""Aprovadores por área e senhas provisórias."""

import secrets
from datetime import datetime

from sqlalchemy import func, select

from src.models import AreaAprovador, FLUXO_APROVACAO, PAPEIS, Usuario
from src.security import gerar_hash
from src.services import notificacoes
from src.services.auditoria import registrar_log
from src.services.tecnicos import areas_do_usuario


def aprovadores_da_area(sessao, area: str) -> list[Usuario]:
    """Pessoas cadastradas para aprovar por esta área."""
    vinculos = sessao.scalars(
        select(AreaAprovador)
        .where(AreaAprovador.area == area, AreaAprovador.ativo.is_(True))
        .order_by(AreaAprovador.id)
    ).unique()
    pessoas = [v.usuario for v in vinculos if v.usuario and v.usuario.ativo]
    # Compatibilidade: quem tem o papel da área e ainda não foi vinculado.
    for usuario in sessao.scalars(
        select(Usuario).where(Usuario.papel == area, Usuario.ativo.is_(True))
    ):
        if usuario.id not in {p.id for p in pessoas}:
            pessoas.append(usuario)
    return pessoas


def mapa_aprovadores(sessao) -> dict[str, list[Usuario]]:
    """Dicionário {área: [pessoas]} para a tela de gestão."""
    return {chave: aprovadores_da_area(sessao, chave) for chave, _ in FLUXO_APROVACAO}


def areas_gerenciaveis(sessao, usuario: Usuario) -> list[str]:
    """Áreas em que esta pessoa pode incluir ou remover aprovadores.

    Admin e Aprovador Final cuidam de todas. Um aprovador cuida apenas da
    própria área: quem responde por Meio Ambiente só mexe em Meio Ambiente.
    """
    if usuario is None or not usuario.ativo:
        return []
    if usuario.papel in ("ADMIN", "APROVADOR_FINAL"):
        return [chave for chave, _ in FLUXO_APROVACAO]
    return [a for a in areas_do_usuario(sessao, usuario) if a in dict(FLUXO_APROVACAO)]


def pode_gerenciar_area(sessao, usuario: Usuario, area: str) -> bool:
    return area in areas_gerenciaveis(sessao, usuario)


def definir_senha(sessao, usuario: Usuario, nova: str) -> Usuario:
    """Troca a senha e tira a marca de senha provisória."""
    usuario.senha_hash = gerar_hash(nova)
    usuario.precisa_trocar_senha = False
    sessao.flush()
    registrar_log(sessao, "SENHA_ALTERADA", "Senha alterada pelo próprio usuário.",
                  usuario.id)
    return usuario


def criar_aprovador(sessao, area: str, nome: str, email: str,
                    setor: str | None = None, autor=None) -> tuple[Usuario, str | None]:
    """Cadastra a pessoa e já a vincula à área.

    Devolve (usuário, None). O acesso é sempre o corporativo (LDAP), então
    nenhuma senha provisória é gerada. A conta local recebe um hash aleatório
    só para cumprir o campo obrigatório, e ninguém consegue entrar com ele.
    """
    email = (email or "").strip().lower()
    nome = (nome or "").strip()
    if not nome or "@" not in email:
        raise ValueError("Informe o nome e um e-mail válido.")
    if area not in dict(FLUXO_APROVACAO):
        raise ValueError("Área de aprovação inválida.")

    existente = sessao.scalar(select(Usuario).where(Usuario.email == email))
    if existente:
        usuario = existente
        usuario.ativo = True
        if setor and not usuario.setor:
            usuario.setor = setor
    else:
        usuario = Usuario(
            nome=nome,
            email=email,
            senha_hash=gerar_hash(secrets.token_urlsafe(32)),
            papel=area,
            setor=setor or None,
            ativo=True,
            precisa_trocar_senha=False,
        )
        sessao.add(usuario)
        sessao.flush()
        registrar_log(
            sessao,
            "USUARIO_CRIADO",
            f"{usuario.nome} <{usuario.email}> cadastrado como aprovador de "
            f"{dict(FLUXO_APROVACAO).get(area, area)}.",
            autor.id if autor else None,
        )

    adicionar_aprovador(sessao, area, usuario, autor=autor)
    notificacoes.notificar_novo_aprovador(sessao, usuario, area)
    return usuario, None


def _marcar_classificado(usuario: Usuario) -> None:
    """Quem se cadastrou sozinho sai da fila quando o administrador age."""
    if usuario.autocadastro_em and not usuario.classificado_em:
        usuario.classificado_em = datetime.now()


def _admins_ativos(sessao) -> int:
    return sessao.scalar(
        select(func.count(Usuario.id)).where(
            Usuario.papel == "ADMIN", Usuario.ativo.is_(True)
        )
    ) or 0


def definir_ativo(sessao, usuario: Usuario, ativo: bool, autor=None) -> Usuario:
    """Ativa ou desativa o acesso. Desativado, a pessoa perde a sessão na
    próxima página e não consegue entrar de novo, mesmo com o LDAP valendo."""
    if not ativo and autor is not None and usuario.id == autor.id:
        raise ValueError("Você não pode desativar o seu próprio acesso.")
    if (
        not ativo
        and usuario.ativo
        and usuario.papel == "ADMIN"
        and _admins_ativos(sessao) <= 1
    ):
        raise ValueError(
            "Este é o último administrador ativo. Cadastre outro antes de desativá-lo."
        )
    if bool(usuario.ativo) == ativo:
        return usuario
    usuario.ativo = ativo
    if not ativo:
        _marcar_classificado(usuario)
    sessao.flush()
    registrar_log(
        sessao,
        "USUARIO_ATIVADO" if ativo else "USUARIO_DESATIVADO",
        f"{usuario.nome} <{usuario.email}> {'ativado' if ativo else 'desativado'}.",
        autor.id if autor else None,
    )
    return usuario


def definir_papel(sessao, usuario: Usuario, papel: str, autor=None) -> Usuario:
    """Troca o papel. Os vínculos com as áreas de aprovação não mudam: para
    tirar o acesso de alguém, o caminho é desativar."""
    if papel not in PAPEIS:
        raise ValueError("Papel inválido.")
    if papel == usuario.papel:
        return usuario
    if usuario.papel == "ADMIN" and papel != "ADMIN":
        if autor is not None and usuario.id == autor.id:
            raise ValueError("Você não pode retirar o seu próprio perfil de administrador.")
        if usuario.ativo and _admins_ativos(sessao) <= 1:
            raise ValueError(
                "Este é o último administrador ativo. Cadastre outro antes de trocar o papel."
            )
    anterior = usuario.papel
    usuario.papel = papel
    if papel != "SOLICITANTE":
        _marcar_classificado(usuario)
    sessao.flush()
    registrar_log(
        sessao,
        "PAPEL_ALTERADO",
        f"{usuario.nome} <{usuario.email}>: {PAPEIS.get(anterior, anterior)} "
        f"-> {PAPEIS.get(papel, papel)}.",
        autor.id if autor else None,
    )
    return usuario


def criar_usuario(sessao, nome: str, email: str, papel: str,
                  setor: str | None = None, autor=None) -> Usuario:
    """Cadastra uma conta local sem senha utilizável: o acesso é pelo LDAP."""
    nome = (nome or "").strip()
    email = (email or "").strip().lower()
    if not nome or "@" not in email:
        raise ValueError("Informe o nome completo e um e-mail válido.")
    if papel not in PAPEIS:
        raise ValueError("Papel inválido.")
    if sessao.scalar(select(Usuario).where(Usuario.email == email)):
        raise ValueError("Já existe um usuário com esse e-mail.")
    usuario = Usuario(
        nome=nome,
        email=email,
        senha_hash=gerar_hash(secrets.token_urlsafe(32)),
        papel=papel,
        setor=(setor or "").strip() or None,
        ativo=True,
        precisa_trocar_senha=False,
    )
    sessao.add(usuario)
    sessao.flush()
    registrar_log(
        sessao,
        "USUARIO_CRIADO",
        f"{usuario.nome} <{usuario.email}> cadastrado como {PAPEIS.get(papel, papel)}.",
        autor.id if autor else None,
    )
    return usuario


def adicionar_aprovador(sessao, area: str, usuario: Usuario, autor=None) -> AreaAprovador:
    """Vincula uma pessoa a uma área (idempotente)."""
    vinculo = sessao.scalar(
        select(AreaAprovador).where(
            AreaAprovador.area == area, AreaAprovador.usuario_id == usuario.id
        )
    )
    if vinculo:
        vinculo.ativo = True
    else:
        vinculo = AreaAprovador(area=area, usuario_id=usuario.id, ativo=True)
        sessao.add(vinculo)
    # Quem só era solicitante passa a ter o papel da área, para os acessos.
    if usuario.papel == "SOLICITANTE":
        usuario.papel = area
    _marcar_classificado(usuario)
    sessao.flush()
    registrar_log(
        sessao,
        "APROVADOR_ADICIONADO",
        f"{usuario.nome} passou a aprovar por {dict(FLUXO_APROVACAO).get(area, area)}.",
        autor.id if autor else None,
    )
    return vinculo


def remover_aprovador(sessao, area: str, usuario_id: int, autor=None) -> None:
    """Desvincula a pessoa da área (o usuário continua existindo)."""
    usuario = sessao.get(Usuario, usuario_id)
    vinculo = sessao.scalar(
        select(AreaAprovador).where(
            AreaAprovador.area == area, AreaAprovador.usuario_id == usuario_id
        )
    )
    if vinculo:
        vinculo.ativo = False
    if usuario and usuario.papel == area:
        # Sem o vínculo, o papel deixaria a pessoa aprovando assim mesmo.
        usuario.papel = "SOLICITANTE"
    sessao.flush()
    registrar_log(
        sessao,
        "APROVADOR_REMOVIDO",
        f"{usuario.nome if usuario else usuario_id} deixou de aprovar por "
        f"{dict(FLUXO_APROVACAO).get(area, area)}.",
        autor.id if autor else None,
    )


def sincronizar_aprovadores(sessao) -> int:
    """Cria os vínculos a partir dos papéis já cadastrados (uma vez)."""
    criados = 0
    for area, _ in FLUXO_APROVACAO:
        for usuario in sessao.scalars(
            select(Usuario).where(Usuario.papel == area, Usuario.ativo.is_(True))
        ):
            existente = sessao.scalar(
                select(AreaAprovador).where(
                    AreaAprovador.area == area, AreaAprovador.usuario_id == usuario.id
                )
            )
            if not existente:
                sessao.add(AreaAprovador(area=area, usuario_id=usuario.id, ativo=True))
                criados += 1
    sessao.flush()
    return criados
