"""Envio de notificacoes por e-mail.

Se o SMTP não estiver configurado no .env, a mensagem NAO e' descartada:
ela fica gravada na tabela `notificacoes` (visivel em /notificacoes),
que funciona como caixa de saida para conferencia durante os testes.
"""

import smtplib
from datetime import datetime
from email.message import EmailMessage

from src import config
from src.models import (
    FDS_VALIDADE_ANOS,
    AREAS_APROVACAO,
    FLUXO_APROVACAO,
    AreaAprovador,
    Fdsr,
    Notificacao,
    Produto,
    Usuario,
)


def _enviar_smtp(destinatario: str, assunto: str, corpo: str) -> str | None:
    """Retorna None em caso de sucesso ou a mensagem de erro."""
    if not config.SMTP_ATIVO:
        return "SMTP não configurado (.env) - mensagem apenas registrada."
    try:
        msg = EmailMessage()
        msg["Subject"] = assunto
        msg["From"] = config.SMTP_FROM
        msg["To"] = destinatario
        msg.set_content(corpo)
        with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=20) as servidor:
            if config.SMTP_TLS:
                servidor.starttls()
            if config.SMTP_USER:
                servidor.login(config.SMTP_USER, config.SMTP_PASSWORD)
            servidor.send_message(msg)
        return None
    except Exception as exc:  # pragma: no cover
        return f"{type(exc).__name__}: {exc}"


def notificar(sessao, destinatario: str, assunto: str, corpo: str, produto_id: int | None = None):
    """Registra e tenta enviar uma notificacao."""
    if not destinatario:
        return None
    erro = _enviar_smtp(destinatario, assunto, corpo)
    registro = Notificacao(
        produto_id=produto_id,
        destinatario=destinatario,
        assunto=assunto,
        corpo=corpo,
        enviado=erro is None,
        erro=erro,
    )
    sessao.add(registro)
    return registro


def _url_produto(produto: Produto) -> str:
    return f"/produtos/{produto.id}"


def destinatarios_da_area(sessao, area: str) -> list[Usuario]:
    """Quem recebe e-mail por uma área.

    Usa a lista mantida na tela de Aprovações e, por compatibilidade,
    também quem tem o papel da área no cadastro de usuários.
    """
    pessoas: dict[int, Usuario] = {}
    vinculos = sessao.query(AreaAprovador).filter(
        AreaAprovador.area == area, AreaAprovador.ativo.is_(True)
    ).all()
    for vinculo in vinculos:
        if vinculo.usuario and vinculo.usuario.ativo:
            pessoas[vinculo.usuario.id] = vinculo.usuario
    for usuario in sessao.query(Usuario).filter(
        Usuario.papel == area, Usuario.ativo.is_(True)
    ).all():
        pessoas[usuario.id] = usuario
    return list(pessoas.values())


def destinatarios_da_etapa(sessao, produto: Produto, etapa: str) -> list[Usuario]:
    """Quem recebe o aviso de uma etapa DESTE produto.

    Na Segurança, quando há técnico responsável definido, o aviso vai só para
    ele: os demais técnicos nem ficam sabendo da solicitação.
    """
    if etapa == "SEGURANCA" and produto.tecnico_seguranca and produto.tecnico_seguranca.ativo:
        return [produto.tecnico_seguranca]
    return destinatarios_da_area(sessao, etapa)


def _resumo_produto(produto: Produto) -> str:
    return (
        f"Produto:     {produto.nome_comercial}\n"
        f"Código:      {produto.codigo_interno}\n"
        f"Fabricante:  {produto.fabricante}\n"
        f"Solicitante: {produto.solicitante.nome}\n"
    )


def notificar_etapa_pendente(sessao, produto: Produto, etapa: str):
    """Avisa os responsaveis pela etapa que existe uma análise pendente."""
    rotulo = dict(FLUXO_APROVACAO).get(etapa, etapa)
    responsaveis = destinatarios_da_etapa(sessao, produto, etapa)
    assunto = f"[Produtos Químicos] Análise pendente - {produto.nome_comercial}"
    for usuario in responsaveis:
        corpo = (
            f"Olá {usuario.nome},\n\n"
            f"Existe uma solicitação de cadastro de produto químico aguardando a análise "
            f"de {rotulo}.\n\n"
            f"Produto:   {produto.nome_comercial}\n"
            f"Código:    {produto.codigo_interno}\n"
            f"Fabricante:{produto.fabricante}\n"
            f"Solicitante: {produto.solicitante.nome}\n\n"
            f"Acesse o sistema para registrar seu parecer: {_url_produto(produto)}\n\n"
            f"-- {config.APP_EMPRESA} | {config.APP_NOME}"
        )
        notificar(sessao, usuario.email, assunto, corpo, produto.id)


def notificar_envio(sessao, produto: Produto):
    """Solicitação enviada: avisa as quatro áreas de uma vez (na Segurança,
    só o técnico responsável) e confirma o envio ao solicitante."""
    for area, _rotulo in AREAS_APROVACAO:
        notificar_etapa_pendente(sessao, produto, area)
    areas = ", ".join(rotulo for _, rotulo in AREAS_APROVACAO)
    tecnico = produto.tecnico_seguranca
    detalhe = f" (na Segurança, com {tecnico.nome})" if tecnico else ""
    andamento = (
        f"Sua solicitação foi enviada para aprovação e já está com as áreas "
        f"{areas}{detalhe}, que analisam em paralelo. Concluídas as quatro, a "
        f"solicitação segue para o Aprovador Final."
    )

    assunto = f"[Produtos Químicos] Solicitação enviada - {produto.nome_comercial}"
    corpo = (
        f"Olá {produto.solicitante.nome},\n\n"
        f"{andamento}\n\n"
        f"{_resumo_produto(produto)}\n"
        f"Acompanhe por aqui: {_url_produto(produto)}\n\n"
        f"-- {config.APP_EMPRESA} | {config.APP_NOME}"
    )
    notificar(sessao, produto.solicitante.email, assunto, corpo, produto.id)


def notificar_lembrete(sessao, produto: Produto):
    """Cobrança periódica: vai para as áreas que ainda não deram parecer e
    para o solicitante, com uma cópia do que está faltando."""
    pendentes = [a for a in produto.areas_pendentes if produto.aguarda(a)]
    if not pendentes:
        pendentes = produto.areas_pendentes
    faltando = ", ".join(dict(FLUXO_APROVACAO).get(a, a) for a in pendentes) or "-"
    dias = (datetime.now() - produto.criado_em).days if produto.criado_em else 0

    assunto = f"[Produtos Químicos] Lembrete: análise pendente há {dias} dia(s) - {produto.nome_comercial}"
    for area in pendentes:
        rotulo = dict(FLUXO_APROVACAO).get(area, area)
        for usuario in destinatarios_da_etapa(sessao, produto, area):
            corpo = (
                f"Olá {usuario.nome},\n\n"
                f"A solicitação abaixo está aguardando o parecer de {rotulo} há "
                f"{dias} dia(s).\n\n"
                f"{_resumo_produto(produto)}"
                f"Situação:    {produto.status_label}\n"
                f"Aguardando:  {faltando}\n\n"
                f"Registre seu parecer em: {_url_produto(produto)}\n\n"
                f"Este lembrete se repete a cada 7 dias enquanto a solicitação "
                f"não for concluída.\n\n"
                f"-- {config.APP_EMPRESA} | {config.APP_NOME}"
            )
            notificar(sessao, usuario.email, assunto, corpo, produto.id)

    corpo_solicitante = (
        f"Olá {produto.solicitante.nome},\n\n"
        f"Sua solicitação do produto {produto.nome_comercial} "
        f"({produto.codigo_interno}) continua em análise há {dias} dia(s).\n\n"
        f"Aguardando: {faltando}\n"
        f"Situação:   {produto.status_label}\n\n"
        f"As áreas pendentes foram cobradas automaticamente nesta data.\n"
        f"Acompanhe por aqui: {_url_produto(produto)}\n\n"
        f"-- {config.APP_EMPRESA} | {config.APP_NOME}"
    )
    notificar(sessao, produto.solicitante.email, assunto, corpo_solicitante, produto.id)


def notificar_decisao(sessao, produto: Produto, etapa: str, decisao: str, parecer: str | None):
    """Avisa o solicitante sobre a decisao de uma etapa."""
    rotulo = dict(FLUXO_APROVACAO).get(etapa, etapa)
    palavra = "aprovada" if decisao == "APROVADO" else "reprovada"
    assunto = f"[Produtos Químicos] Etapa {rotulo} {palavra} - {produto.nome_comercial}"
    corpo = (
        f"Olá {produto.solicitante.nome},\n\n"
        f"A etapa '{rotulo}' da solicitação do produto {produto.nome_comercial} "
        f"({produto.codigo_interno}) foi {palavra}.\n\n"
        f"Parecer: {parecer or '(sem parecer registrado)'}\n"
        f"Situação atual da solicitação: {produto.status_label}\n\n"
        f"Detalhes: {_url_produto(produto)}\n\n"
        f"-- {config.APP_EMPRESA} | {config.APP_NOME}"
    )
    notificar(sessao, produto.solicitante.email, assunto, corpo, produto.id)


def notificar_conclusao(sessao, produto: Produto):
    """Avisa o solicitante que o fluxo terminou.

    Num produto aprovado o aviso carrega o EPI obrigatório definido pela área
    de Segurança: é a informação que quem vai manusear precisa ter em mãos.
    """
    assunto = (
        f"[Produtos Químicos] Produto {produto.status_label.upper()} - {produto.nome_comercial}"
    )
    epis = produto.epis_nomes
    bloco_epi = ""
    if produto.status == "APROVADO" and epis:
        itens = "\n".join(f"  - {e}" for e in epis)
        bloco_epi = (
            "EPI OBRIGATÓRIO (definido pela área de Segurança):\n"
            f"{itens}\n\n"
        )
    corpo = (
        f"Olá {produto.solicitante.nome},\n\n"
        f"O fluxo de aprovação do produto {produto.nome_comercial} "
        f"({produto.codigo_interno}) foi concluído com a situação: {produto.status_label}.\n\n"
        f"{bloco_epi}"
        f"Detalhes e pareceres: {_url_produto(produto)}\n\n"
        f"-- {config.APP_EMPRESA} | {config.APP_NOME}"
    )
    notificar(sessao, produto.solicitante.email, assunto, corpo, produto.id)


def _data_br(d) -> str:
    return d.strftime("%d/%m/%Y") if d else "-"


def notificar_vencimento(sessao, produto: Produto):
    """Aviso de que a aprovação do produto está para vencer (faltam 6 meses
    ou menos). Vai para o solicitante e, quando há, para o gestor do contrato,
    explicando que o próximo passo é passar pela aprovação de novo."""
    venc = produto.fds_vencimento
    dias = produto.fds_dias_restantes
    vencido = dias is not None and dias < 0
    if vencido:
        situacao = f"venceu em {_data_br(venc)} (há {abs(dias)} dia(s))"
    else:
        situacao = f"vence em {_data_br(venc)} (faltam {dias} dia(s))"

    assunto = (
        f"[Produtos Químicos] Aprovação {'vencida' if vencido else 'perto de vencer'}"
        f" - {produto.nome_comercial}"
    )

    destinos: dict[str, str] = {}
    if produto.solicitante and produto.solicitante.email:
        destinos[produto.solicitante.email.strip().lower()] = produto.solicitante.nome
    gestor = (produto.gestor_email or "").strip()
    if gestor:
        destinos.setdefault(gestor.lower(), produto.gestor_contrato or gestor)

    for email, nome in destinos.items():
        corpo = (
            f"Olá {nome},\n\n"
            f"A aprovação do produto abaixo {situacao}. A validade é de "
            f"{FDS_VALIDADE_ANOS} anos, contados da aprovação no sistema.\n\n"
            f"{_resumo_produto(produto)}"
            f"Aprovado em: {_data_br(produto.data_aprovacao)}\n"
            f"Vencimento:  {_data_br(venc)}\n\n"
            f"O QUE FAZER:\n"
            f"  1. Abra o produto no sistema: {_url_produto(produto)}\n"
            f"  2. Clique em \"Renovar aprovação\". Não é preciso cadastrar o "
            f"produto de novo nem alterar nenhum campo.\n"
            f"  3. As áreas (Segurança, Meio Ambiente, Saúde e Químico "
            f"Responsável) analisam de novo e, concluídas as quatro, o "
            f"Aprovador Final fecha a aprovação. A nova validade passa a contar "
            f"desse momento.\n\n"
            f"Enquanto a renovação não for concluída, o produto continua "
            f"consultável com a aprovação atual. Depois do vencimento, ele "
            f"aparece como vencido.\n\n"
            f"-- {config.APP_EMPRESA} | {config.APP_NOME}"
        )
        notificar(sessao, email, assunto, corpo, produto.id)


def notificar_renovacao(sessao, produto: Produto, autor: Usuario):
    """Renovação iniciada: chama as áreas de novo e avisa o solicitante."""
    for area, _rotulo in AREAS_APROVACAO:
        notificar_etapa_pendente(sessao, produto, area)
    assunto = f"[Produtos Químicos] Renovação iniciada - {produto.nome_comercial}"
    corpo = (
        f"Olá {produto.solicitante.nome},\n\n"
        f"{autor.nome} pediu a renovação da aprovação do produto "
        f"{produto.nome_comercial} ({produto.codigo_interno}). As áreas vão "
        f"analisar de novo, em paralelo; concluídas as quatro, o Aprovador "
        f"Final fecha a aprovação.\n\n"
        f"Enquanto isso o produto segue consultável com a aprovação atual "
        f"(vence em {_data_br(produto.fds_vencimento)}).\n\n"
        f"Acompanhe por aqui: {_url_produto(produto)}\n\n"
        f"-- {config.APP_EMPRESA} | {config.APP_NOME}"
    )
    notificar(sessao, produto.solicitante.email, assunto, corpo, produto.id)


def notificar_vencimento_fdsr(sessao, fdsr: Fdsr):
    """Aviso de que a FDSR está a 6 meses (ou menos) de vencer. Vai para quem
    a enviou e explica como renovar: enviar o PDF atualizado."""
    dias = fdsr.dias_restantes
    vencida = dias < 0
    if vencida:
        situacao = f"venceu em {_data_br(fdsr.vencimento)} (há {abs(dias)} dia(s))"
    else:
        situacao = f"vence em {_data_br(fdsr.vencimento)} (faltam {dias} dia(s))"

    assunto = (
        f"[Produtos Químicos] FDSR {'vencida' if vencida else 'perto de vencer'}"
        f" - {fdsr.nome_residuo}"
    )
    corpo = (
        f"Olá {fdsr.enviado_por.nome},\n\n"
        f"A FDSR abaixo {situacao}. A validade é de {FDS_VALIDADE_ANOS} anos, "
        f"contados do envio no sistema.\n\n"
        f"Resíduo:  {fdsr.nome_residuo}\n"
        f"Unidade:  {fdsr.unidade}\n"
        f"Enviada em: {_data_br(fdsr.enviado_em.date())}\n"
        f"Vencimento: {_data_br(fdsr.vencimento)}\n\n"
        f"O QUE FAZER:\n"
        f"  1. Abra a página FDSR: /fdsr?fabrica={fdsr.unidade}\n"
        f"  2. Na caixa \"Enviar FDSR\", informe o mesmo nome de resíduo e a "
        f"mesma unidade e anexe o PDF atualizado.\n"
        f"  3. A nova versão substitui a antiga, e a validade de "
        f"{FDS_VALIDADE_ANOS} anos passa a contar desse novo envio.\n\n"
        f"-- {config.APP_EMPRESA} | {config.APP_NOME}"
    )
    notificar(sessao, fdsr.enviado_por.email, assunto, corpo)


def notificar_novo_acesso(sessao, usuario: Usuario):
    """Avisa os administradores de que alguém entrou pela primeira vez e
    aguarda classificação."""
    administradores = sessao.query(Usuario).filter(
        Usuario.papel == "ADMIN", Usuario.ativo.is_(True)
    ).all()
    assunto = f"[Produtos Químicos] Novo acesso aguardando liberação - {usuario.nome}"
    for admin in administradores:
        corpo = (
            f"Olá {admin.nome},\n\n"
            f"{usuario.nome} <{usuario.email}> entrou no sistema pela primeira "
            f"vez com o usuário corporativo e aguarda a sua classificação.\n\n"
            f"Setor no diretório: {usuario.setor or 'não informado'}\n\n"
            f"Enquanto você não liberar, a pessoa não acessa a Área de "
            f"Aprovação. Para classificar, abra Usuários e escolha a área de "
            f"aprovação (ou dispense o acesso): /usuarios\n\n"
            f"-- {config.APP_EMPRESA} | {config.APP_NOME}"
        )
        notificar(sessao, admin.email, assunto, corpo)


def notificar_novo_aprovador(sessao, usuario: Usuario, area: str):
    """Avisa a pessoa que ela passou a responder por uma área de aprovação.

    O acesso é o mesmo usuário e senha corporativos de sempre (LDAP). Nenhuma
    senha vai na mensagem.
    """
    rotulo = dict(FLUXO_APROVACAO).get(area, area)
    assunto = f"[Produtos Químicos] Você é aprovador(a) de {rotulo}"
    meio = (
        "Para entrar, use o seu usuário e a sua senha corporativos, os mesmos "
        "que você usa na rede. As solicitações desta área passam a aparecer "
        "para você em Aprovações."
    )
    corpo = (
        f"Olá {usuario.nome},\n\n"
        f"Você passou a responder pela área de {rotulo} no sistema de Gestão de "
        f"Produtos Químicos.\n\n"
        f"{meio}\n\n"
        f"A partir de agora você recebe um aviso a cada solicitação que depende "
        f"do seu parecer, e uma cobrança a cada 7 dias enquanto ela estiver "
        f"parada.\n\n"
        f"Acesse em: /aprovacoes\n\n"
        f"-- {config.APP_EMPRESA} | {config.APP_NOME}"
    )
    return notificar(sessao, usuario.email, assunto, corpo)
