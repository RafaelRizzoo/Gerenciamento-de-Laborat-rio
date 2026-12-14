"""Solicitações: criação, ficha, parecer das áreas e situação do produto."""

import secrets
from datetime import datetime

from sqlalchemy import select

from src.models import (
    Aprovacao,
    ControleOrgao,
    Documento,
    EPIS,
    ETAPA_FINAL,
    FLUXO_APROVACAO,
    LogAuditoria,
    ORGAOS_CONTROLADORES,
    Produto,
    ProdutoCAS,
    ProdutoEPI,
    ProdutoFabrica,
    ProdutoRisco,
    unidade_da_area,
    Usuario,
)
from src.security import gerar_hash
from src.services import notificacoes
from src.services.auditoria import proximo_codigo, registrar_log
from src.services.tecnicos import (
    areas_do_usuario,
    areas_para_decidir,
    reavaliar_tecnico,
    resolver_tecnico,
)


# --------------------------------------------------------- Solicitação
def criar_solicitacao(sessao, dados: dict, solicitante: Usuario, arquivos: list[dict]) -> Produto:
    """Cria o produto, as 4 etapas de aprovacao, anexa documentos e notifica."""
    produto = Produto(
        codigo_interno=dados.get("codigo_interno") or proximo_codigo(sessao),
        nome_comercial=dados["nome_comercial"],
        nome_tecnico=dados.get("nome_tecnico"),
        fabricante=dados["fabricante"],
        categoria=dados.get("categoria"),
        tipo_produto=dados.get("tipo_produto"),
        numero_cas=dados.get("numero_cas"),
        composicao=dados.get("composicao"),
        estado_fisico=dados.get("estado_fisico"),
        setor_solicitante=dados.get("setor_solicitante") or solicitante.setor,
        area_solicitante=dados.get("area_solicitante"),
        prazo_utilizacao=dados.get("prazo_utilizacao"),
        aplicacao=dados.get("aplicacao"),
        forma_aplicacao=dados.get("forma_aplicacao"),
        necessidade_uso=dados.get("necessidade_uso"),
        funcionarios_expostos=dados.get("funcionarios_expostos"),
        funcoes_expostas=dados.get("funcoes_expostas"),
        terceiro_nome=dados.get("terceiro_nome"),
        terceiro_empresa=dados.get("terceiro_empresa"),
        gestor_contrato=dados.get("gestor_contrato"),
        gestor_email=dados.get("gestor_email"),
        processo=dados.get("processo"),
        consumo_estimado=dados.get("consumo_estimado"),
        unidade=dados.get("unidade"),
        local_armazenamento=dados.get("local_armazenamento"),
        classificacao_ghs=dados.get("classificacao_ghs"),
        inflamavel=dados.get("inflamavel"),
        cancerigeno=dados.get("cancerigeno"),
        ponto_fulgor=dados.get("ponto_fulgor"),
        onu_numero=dados.get("onu_numero"),
        epi_recomendado=dados.get("epi_recomendado"),
        restricoes_uso=dados.get("restricoes_uso"),
        observacoes=dados.get("observacoes"),
        status="PENDENTE",
        etapa_atual=None,
        solicitante_id=solicitante.id,
        seguranca_primeiro=dados.get("seguranca_primeiro", True),
    )
    # Unidade onde o produto será usado e técnico de Segurança responsável.
    # Quando o formulário não traz a unidade (cargas de exemplo), ela sai da
    # área, olhando as unidades autorizadas.
    produto.unidade_solicitante = dados.get("unidade_solicitante") or unidade_da_area(
        dados.get("fabricas") or [], dados.get("area_solicitante")
    )
    tecnico = resolver_tecnico(
        sessao, produto.unidade_solicitante, dados.get("area_solicitante"),
        dados.get("tecnico_seguranca"),
    )
    produto.tecnico_seguranca_id = tecnico.id if tecnico else None
    sessao.add(produto)
    sessao.flush()

    aplicar_fabricas(sessao, produto, dados.get("fabricas") or [])
    aplicar_controles(sessao, produto, dados.get("controles") or [])
    aplicar_riscos(sessao, produto, dados.get("riscos") or [])
    if dados.get("cas") is not None:
        aplicar_cas(sessao, produto, dados.get("cas") or [])

    for ordem, (etapa, _rotulo) in enumerate(FLUXO_APROVACAO, start=1):
        sessao.add(
            Aprovacao(produto_id=produto.id, etapa=etapa, ordem=ordem, decisao="PENDENTE")
        )

    for arq in arquivos:
        sessao.add(
            Documento(
                produto_id=produto.id,
                tipo=arq["tipo"],
                nome_arquivo=arq["nome"],
                content_type=arq.get("content_type"),
                tamanho=len(arq["conteudo"]),
                conteudo=arq["conteudo"],
                data_revisao=arq.get("data_revisao"),
                enviado_por_id=solicitante.id,
            )
        )

    sessao.flush()
    registrar_log(
        sessao,
        "SOLICITACAO_CRIADA",
        f"Produto {produto.nome_comercial} ({produto.codigo_interno}) enviado para análise.",
        solicitante.id,
        produto.id,
        status_novo="PENDENTE",
    )
    sessao.refresh(produto)
    notificacoes.notificar_envio(sessao, produto)
    return produto


def obter_ou_criar_solicitante(sessao, nome: str | None, email: str | None) -> Usuario:
    """Solicitante de um cadastro feito sem login.

    Se o e-mail já existe, reaproveita a pessoa; senão cria um usuário
    Solicitante com senha aleatória (ele não precisa de login para
    cadastrar, mas passa a receber os avisos do fluxo).
    """
    email = (email or "").strip().lower()
    nome = (nome or "").strip() or (email.split("@")[0] if email else "Solicitante")
    usuario = sessao.scalar(select(Usuario).where(Usuario.email == email)) if email else None
    if usuario:
        if not usuario.nome:
            usuario.nome = nome
        return usuario
    usuario = Usuario(
        nome=nome,
        email=email or f"solicitante{int(datetime.now().timestamp())}@local",
        senha_hash=gerar_hash(secrets.token_urlsafe(16)),
        papel="SOLICITANTE",
        ativo=True,
    )
    sessao.add(usuario)
    sessao.flush()
    registrar_log(
        sessao,
        "SOLICITANTE_REGISTRADO",
        f"{usuario.nome} <{usuario.email}> cadastrado ao enviar uma solicitação sem login.",
        usuario.id,
    )
    return usuario


def aplicar_fabricas(sessao, produto: Produto, fabricas: list[str]) -> None:
    """Deixa a lista de fábricas do produto exatamente igual à informada."""
    desejadas = {f.strip() for f in fabricas if f and f.strip()}
    atuais = {f.fabrica: f for f in produto.fabricas}
    for nome, registro in atuais.items():
        if nome not in desejadas:
            sessao.delete(registro)
    for nome in desejadas - set(atuais):
        sessao.add(ProdutoFabrica(produto_id=produto.id, fabrica=nome))
    sessao.flush()


def aplicar_riscos(sessao, produto: Produto, classes: list[str]) -> None:
    """Deixa as classes de risco do produto exatamente iguais às informadas."""
    desejadas = {c.strip() for c in classes if c and c.strip()}
    atuais = {r.classe: r for r in produto.riscos}
    for classe, registro in atuais.items():
        if classe not in desejadas:
            sessao.delete(registro)
    for classe in desejadas - set(atuais):
        sessao.add(ProdutoRisco(produto_id=produto.id, classe=classe))
    sessao.flush()


def aplicar_epis(sessao, produto: Produto, epis: list[str]) -> None:
    """Deixa os EPIs obrigatórios do produto exatamente iguais aos informados.

    Só a área de Segurança mexe nisto, ao registrar o parecer.
    """
    permitidos = set(EPIS)
    desejados = {e.strip() for e in epis if e and e.strip() in permitidos}
    atuais = {e.epi: e for e in produto.epis}
    for epi, registro in atuais.items():
        if epi not in desejados:
            sessao.delete(registro)
    for epi in desejados - set(atuais):
        sessao.add(ProdutoEPI(produto_id=produto.id, epi=epi))
    sessao.flush()


def aplicar_cas(sessao, produto: Produto, numeros: list[str]) -> None:
    """Deixa os números CAS do produto exatamente iguais aos informados.

    A ordem informada é preservada, e repetidos são ignorados: a FDS às
    vezes repete o mesmo CAS em faixas de concentração diferentes.
    """
    desejados: list[str] = []
    for bruto in numeros or []:
        numero = (bruto or "").strip()
        if numero and numero not in desejados:
            desejados.append(numero)

    atuais = {c.numero: c for c in produto.cas}
    for numero, registro in atuais.items():
        if numero not in desejados:
            sessao.delete(registro)
    sessao.flush()
    for numero in desejados:
        if numero not in atuais:
            sessao.add(ProdutoCAS(produto_id=produto.id, numero=numero))
    sessao.flush()
    # O campo antigo acompanha o primeiro da lista, para a busca e os
    # relatórios que ainda olham para ele continuarem funcionando.
    produto.numero_cas = desejados[0] if desejados else None
    sessao.flush()


def produto_duplicado(sessao, nome_comercial: str, fabricante: str) -> Produto | None:
    """Já existe cadastro com o mesmo nome comercial e fabricante?

    Compara sem diferenciar maiúsculas nem espaços extras. Produtos reprovados
    não contam: o solicitante pode tentar de novo com dados corrigidos.
    """
    nome = " ".join((nome_comercial or "").split()).lower()
    fab = " ".join((fabricante or "").split()).lower()
    if not nome:
        return None
    candidatos = sessao.scalars(
        select(Produto).where(Produto.status != "REPROVADO")
    ).unique()
    for p in candidatos:
        if (
            " ".join((p.nome_comercial or "").split()).lower() == nome
            and " ".join((p.fabricante or "").split()).lower() == fab
        ):
            return p
    return None


def aplicar_controles(sessao, produto: Produto, controles: list[dict]) -> None:
    """Sincroniza os órgãos controladores do produto.

    `controles` = [{"orgao": "POLICIA_FEDERAL", "numero_licenca": "...",
                    "validade_licenca": date|None, "observacao": "..."}]
    """
    validos = [c for c in controles if c.get("orgao") in ORGAOS_CONTROLADORES]
    desejados = {c["orgao"]: c for c in validos}
    atuais = {c.orgao: c for c in produto.controles}

    for orgao, registro in atuais.items():
        if orgao not in desejados:
            sessao.delete(registro)

    for orgao, dados in desejados.items():
        registro = atuais.get(orgao)
        if registro is None:
            registro = ControleOrgao(produto_id=produto.id, orgao=orgao)
            sessao.add(registro)
        registro.numero_licenca = (dados.get("numero_licenca") or "").strip() or None
        registro.validade_licenca = dados.get("validade_licenca")
        registro.observacao = (dados.get("observacao") or "").strip() or None
    sessao.flush()


def atualizar_ficha(sessao, produto: Produto, dados: dict, usuario: Usuario) -> Produto:
    """Atualiza os dados de identificação, aplicação e controle regulatório."""
    campos = (
        "nome_comercial", "fabricante", "unidade_solicitante",
        "nome_tecnico", "categoria", "tipo_produto", "numero_sap",
        "composicao", "estado_fisico", "aplicacao", "processo",
        "necessidade_uso", "forma_aplicacao",
        "terceiro_nome", "terceiro_empresa", "gestor_contrato", "gestor_email",
        "funcionarios_expostos", "funcoes_expostas",
        "area_solicitante", "prazo_utilizacao", "consumo_estimado", "unidade",
        "local_armazenamento", "classificacao_ghs", "onu_numero",
        "inflamavel", "cancerigeno", "ponto_fulgor",
        "epi_recomendado", "restricoes_uso", "observacoes",
    )
    alterados = []
    for campo in campos:
        if campo not in dados:
            continue
        novo = dados[campo]
        if isinstance(novo, str):
            novo = novo.strip() or None
        if getattr(produto, campo) != novo:
            setattr(produto, campo, novo)
            alterados.append(campo)

    if "cas" in dados:
        antes = list(produto.cas_numeros)
        aplicar_cas(sessao, produto, dados["cas"])
        if antes != list(produto.cas_numeros):
            alterados.append("números CAS")

    if "fabricas" in dados:
        antes = set(produto.fabricas_nomes)
        aplicar_fabricas(sessao, produto, dados["fabricas"])
        if antes != set(produto.fabricas_nomes):
            alterados.append("unidades")

    if "riscos" in dados:
        antes = set(produto.riscos_nomes)
        aplicar_riscos(sessao, produto, dados["riscos"])
        if antes != set(produto.riscos_nomes):
            alterados.append("classes de risco")

    if "controles" in dados:
        antes = set(c.orgao for c in produto.controles)
        aplicar_controles(sessao, produto, dados["controles"])
        if antes != set(c.orgao for c in produto.controles):
            alterados.append("órgãos controladores")
        else:
            alterados.append("licenças")

    produto.atualizado_em = datetime.now()
    sessao.flush()
    if (
        "area_solicitante" in alterados
        or "unidade_solicitante" in alterados
        or "unidades" in alterados
    ):
        sessao.refresh(produto)
        reavaliar_tecnico(sessao, produto, usuario)
    registrar_log(
        sessao,
        "FICHA_ATUALIZADA",
        "Campos alterados: " + (", ".join(alterados) if alterados else "nenhum"),
        usuario.id,
        produto.id,
    )
    return produto


def registrar_decisao(
    sessao, produto: Produto, usuario: Usuario, decisao: str, parecer: str,
    area: str | None = None, epis: list[str] | None = None,
    expostos: dict | None = None,
) -> Produto:
    """Registra o parecer de UMA área e reavalia a situação do produto.

    Não existe ordem entre as áreas: cada uma decide quando quiser. O
    Aprovador Final só é acionado quando as demais concluírem, e é ele
    quem fecha a aprovação.
    """
    permitidas = areas_para_decidir(sessao, usuario, produto)
    if area is None:
        area = permitidas[0] if len(permitidas) == 1 else None
    if area is None or area not in permitidas:
        raise ValueError("Etapa de aprovação inválida para este usuário.")

    # Os EPIs obrigatórios são decisão da área de Segurança.
    if epis is not None and area == "SEGURANCA":
        aplicar_epis(sessao, produto, epis)

    # Quantos e quais funcionários ficam expostos é avaliação da área de
    # Saúde: o solicitante não tem como saber, e era por isso que estes dois
    # campos viviam em branco no cadastro.
    if expostos is not None and area == "SAUDE":
        if "funcionarios_expostos" in expostos:
            produto.funcionarios_expostos = expostos["funcionarios_expostos"]
        if "funcoes_expostas" in expostos:
            produto.funcoes_expostas = (expostos["funcoes_expostas"] or "").strip() or None
        sessao.flush()

    aprovacao = next((a for a in produto.aprovacoes if a.etapa == area), None)
    if aprovacao is None:
        raise ValueError("Etapa de aprovação não encontrada para este produto.")

    etapa = area
    status_antes = produto.status
    aprovacao.decisao = decisao
    aprovacao.parecer = parecer or None
    aprovacao.aprovador_id = usuario.id
    aprovacao.decidido_em = datetime.now()
    sessao.flush()

    if decisao == "REPROVADO":
        # Uma reprovação encerra o processo, venha de qual área vier.
        produto.status = "REPROVADO"
        produto.etapa_atual = None
        produto.concluido_em = datetime.now()
        produto.em_renovacao = False
    elif etapa == ETAPA_FINAL:
        produto.status = "APROVADO"
        produto.etapa_atual = None
        produto.concluido_em = datetime.now()
        # A validade (3 anos) começa a contar agora, na aprovação final.
        produto.aprovado_em = produto.concluido_em
        produto.em_renovacao = False
        produto.aviso_vencimento_em = None
    else:
        produto.status = "EM_ANALISE"
        # Concluídas as áreas, a bola passa para o Aprovador Final.
        produto.etapa_atual = ETAPA_FINAL if produto.areas_concluidas else None

    produto.pendencia = None
    produto.atualizado_em = datetime.now()
    sessao.flush()

    registrar_log(
        sessao,
        f"ETAPA_{decisao}",
        f"Etapa {dict(FLUXO_APROVACAO).get(etapa, etapa)} - {decisao.lower()} por {usuario.nome}."
        + (f" Parecer: {parecer}" if parecer else ""),
        usuario.id,
        produto.id,
        status_anterior=status_antes,
        status_novo=produto.status,
    )

    notificacoes.notificar_decisao(sessao, produto, etapa, decisao, parecer)
    if produto.status in ("APROVADO", "REPROVADO"):
        notificacoes.notificar_conclusao(sessao, produto)
    elif produto.etapa_atual == ETAPA_FINAL:
        # Só agora o Aprovador Final é chamado.
        notificacoes.notificar_etapa_pendente(sessao, produto, ETAPA_FINAL)
    return produto


def registrar_observacao(sessao, produto: Produto, usuario: Usuario, texto: str) -> Produto:
    """Observação de análise: fica no histórico e não altera o status."""
    registrar_log(
        sessao,
        "OBSERVACAO",
        texto,
        usuario.id,
        produto.id,
    )
    produto.atualizado_em = datetime.now()
    sessao.flush()
    return produto


def observacoes(sessao, produto_id: int) -> list:
    """Observações registradas pelos aprovadores, da mais recente para a mais antiga."""
    return list(
        sessao.scalars(
            select(LogAuditoria)
            .where(LogAuditoria.produto_id == produto_id, LogAuditoria.acao == "OBSERVACAO")
            .order_by(LogAuditoria.criado_em.desc())
        ).unique()
    )


def descontinuar(sessao, produto: Produto, usuario: Usuario, motivo: str) -> Produto:
    produto.status = "DESCONTINUADO"
    produto.etapa_atual = None
    produto.motivo_encerramento = motivo
    produto.atualizado_em = datetime.now()
    produto.concluido_em = datetime.now()
    sessao.flush()
    registrar_log(
        sessao,
        "PRODUTO_DESCONTINUADO",
        f"Produto {produto.codigo_interno} descontinuado. Motivo: {motivo}",
        usuario.id,
        produto.id,
    )
    notificacoes.notificar_conclusao(sessao, produto)
    return produto


def reativar(sessao, produto: Produto, usuario: Usuario) -> Produto:
    produto.status = "APROVADO"
    produto.motivo_encerramento = None
    produto.atualizado_em = datetime.now()
    sessao.flush()
    registrar_log(
        sessao,
        "PRODUTO_REATIVADO",
        f"Produto {produto.codigo_interno} reativado.",
        usuario.id,
        produto.id,
    )
    return produto


# ------------------------------------------------------------ Consultas
def solicitacoes_pendentes_de(sessao, usuario: Usuario) -> list[Produto]:
    """Solicitações que dependem de um parecer deste usuário agora."""
    areas = areas_do_usuario(sessao, usuario)
    if not areas:
        return []
    abertas = list(
        sessao.scalars(
            select(Produto)
            .where(Produto.status.in_(("PENDENTE", "EM_ANALISE")))
            .order_by(Produto.criado_em)
        ).unique()
    )
    return [p for p in abertas if any(p.aguarda_usuario(a, usuario.id) for a in areas)]


def contar_pendencias(sessao, usuario: Usuario) -> int:
    """Quantas solicitações aguardam a análise deste usuario."""
    return len(solicitacoes_pendentes_de(sessao, usuario))
