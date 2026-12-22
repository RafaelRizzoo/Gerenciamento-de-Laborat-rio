"""Acesso pelo LDAP: cadastro automático no primeiro login e fila de classificação.

O LDAP só prova quem a pessoa é. O que ela pode fazer é decidido aqui, no banco.
Quem entra pela primeira vez é cadastrado sozinho, com o menor privilégio
(Solicitante, sem área), e fica numa fila para o administrador classificar. Até
lá não ganha acesso à área de aprovação.
"""

import secrets
from datetime import datetime

from sqlalchemy import func, select

from src import config
from src.models import FLUXO_APROVACAO, Usuario
from src.security import gerar_hash
from src.services import notificacoes
from src.services.aprovadores import adicionar_aprovador, definir_papel
from src.services.auditoria import registrar_log


def dominio_permitido(email: str) -> bool:
    """O e-mail é de um domínio autorizado a se cadastrar sozinho? Lista vazia
    no .env significa qualquer conta autenticada no diretório."""
    dominios = config.LDAP_AUTOCADASTRO_DOMINIOS
    if not dominios:
        return True
    return email.rsplit("@", 1)[-1].strip().lower() in dominios


def chave_de_rede(dados_ldap: dict) -> str:
    """Identificador estável da pessoa no diretório. O UPN é único na floresta;
    sem ele, o usuário de rede junto com o servidor que respondeu."""
    upn = str(dados_ldap.get("upn") or "").strip().lower()
    if upn:
        return upn
    usuario = str(dados_ldap.get("username") or "").strip().lower()
    servidor = str(dados_ldap.get("ldap_server") or "").strip().lower()
    return f"{usuario}@{servidor}" if usuario else ""


def localizar_ou_cadastrar(sessao, dados_ldap: dict) -> tuple[Usuario | None, bool, str | None]:
    """Acha a pessoa no banco (por e-mail e, se mudou, pela chave de rede) ou a
    cadastra. Devolve (usuário, foi_criado, motivo_da_recusa).

    O e-mail vem primeiro porque é o que o administrador cadastra. A chave de
    rede só vale depois de gravada num login que casou pelo e-mail, e cobre o
    caso do e-mail ter mudado (por exemplo, .com para .com.br).
    """
    email = str(dados_ldap.get("email") or "").strip().lower()
    chave = chave_de_rede(dados_ldap)

    usuario = sessao.scalar(
        select(Usuario).where(func.lower(func.trim(Usuario.email)) == email)
    )
    if usuario is None and chave:
        usuario = sessao.scalar(
            select(Usuario).where(func.lower(Usuario.login_rede) == chave)
        )
        if usuario is not None:
            livre = sessao.scalar(
                select(Usuario.id).where(
                    func.lower(func.trim(Usuario.email)) == email,
                    Usuario.id != usuario.id,
                )
            )
            if livre is None:
                registrar_log(
                    sessao,
                    "EMAIL_ATUALIZADO",
                    f"{usuario.email} -> {email} (pessoa reconhecida pelo usuário de rede).",
                    usuario.id,
                )
                usuario.email = email

    if usuario is not None:
        if chave and not usuario.login_rede:
            usuario.login_rede = chave
        return usuario, False, None

    if not config.LDAP_AUTOCADASTRO:
        return None, False, "desligado"
    if not dominio_permitido(email):
        return None, False, "dominio"

    nome = str(dados_ldap.get("display_name") or "").strip() or email.split("@")[0]
    setor = str(dados_ldap.get("department") or "").strip() or None
    usuario = Usuario(
        nome=nome,
        email=email,
        senha_hash=gerar_hash(secrets.token_urlsafe(32)),
        papel="SOLICITANTE",
        setor=setor,
        ativo=True,
        precisa_trocar_senha=False,
        login_rede=chave or None,
        autocadastro_em=datetime.now(),
    )
    sessao.add(usuario)
    sessao.flush()
    registrar_log(
        sessao,
        "USUARIO_AUTOCADASTRADO",
        f"{usuario.nome} <{usuario.email}> entrou pela primeira vez e aguarda "
        "classificação.",
        usuario.id,
    )
    notificacoes.notificar_novo_acesso(sessao, usuario)
    return usuario, True, None


def aguardando_classificacao(sessao) -> list[Usuario]:
    """Quem se cadastrou sozinho e o administrador ainda não classificou."""
    return list(
        sessao.scalars(
            select(Usuario)
            .where(
                Usuario.autocadastro_em.is_not(None),
                Usuario.classificado_em.is_(None),
                Usuario.ativo.is_(True),
            )
            .order_by(Usuario.autocadastro_em)
        )
    )


def liberar_acesso(sessao, usuario: Usuario, papel: str, autor=None) -> Usuario:
    """Dá a quem aguardava o papel escolhido: aprovador de uma área, ou
    administrador."""
    if papel == "ADMIN":
        definir_papel(sessao, usuario, "ADMIN", autor)
    elif papel in dict(FLUXO_APROVACAO):
        adicionar_aprovador(sessao, papel, usuario, autor)
    else:
        raise ValueError("Escolha uma área de aprovação ou administrador.")
    usuario.ativo = True
    if usuario.autocadastro_em and not usuario.classificado_em:
        usuario.classificado_em = datetime.now()
    sessao.flush()
    registrar_log(
        sessao,
        "ACESSO_LIBERADO",
        f"{usuario.nome} <{usuario.email}> liberado como {papel}.",
        autor.id if autor else None,
    )
    return usuario


def dispensar_acesso(sessao, usuario: Usuario, autor=None) -> Usuario:
    """Recusa o acesso de quem se cadastrou sozinho: a conta fica desativada."""
    usuario.ativo = False
    if usuario.autocadastro_em and not usuario.classificado_em:
        usuario.classificado_em = datetime.now()
    sessao.flush()
    registrar_log(
        sessao,
        "ACESSO_DISPENSADO",
        f"{usuario.nome} <{usuario.email}> teve o acesso dispensado.",
        autor.id if autor else None,
    )
    return usuario
