"""Listas, rótulos e regras fixas do domínio (status, áreas, unidades, prazos)."""

import calendar
import unicodedata
from datetime import date


# ---------------------------------------------------------------- Datas
def somar_meses(d: date, meses: int) -> date:
    """Soma meses a uma data respeitando o último dia do mês de destino."""
    total = d.month - 1 + meses
    ano = d.year + total // 12
    mes = total % 12 + 1
    dia = min(d.day, calendar.monthrange(ano, mes)[1])
    return date(ano, mes, dia)


PAPEIS = {
    "SOLICITANTE": "Solicitante",
    "MEIO_AMBIENTE": "Meio Ambiente",
    "SAUDE": "Saúde",
    "SEGURANCA": "Segurança",
    "QUIMICO_RESPONSAVEL": "Químico Responsável",
    "APROVADOR_FINAL": "Aprovador Final",
    "ADMIN": "Administrador",
}


AREAS_APROVACAO = [
    ("MEIO_AMBIENTE", "Meio Ambiente"),
    ("SAUDE", "Saúde"),
    ("SEGURANCA", "Segurança"),
    ("QUIMICO_RESPONSAVEL", "Químico Responsável"),
]


ETAPA_FINAL = "APROVADOR_FINAL"


# Lista completa (áreas + etapa final). Serve para rótulos e consultas.
FLUXO_APROVACAO = AREAS_APROVACAO + [(ETAPA_FINAL, "Aprovador Final")]


# Papéis que participam de alguma etapa de aprovação.
PAPEIS_APROVADORES = [chave for chave, _ in FLUXO_APROVACAO]


STATUS = {
    "RASCUNHO": "Rascunho",
    "PENDENTE": "Pendente",
    "EM_ANALISE": "Em análise",
    "AGUARDANDO_CORRECAO": "Aguardando correção",
    "APROVADO": "Aprovado",
    "REPROVADO": "Reprovado",
    "DESCONTINUADO": "Descontinuado",
}


# Uma solicitação está "aberta" enquanto não foi aprovada nem reprovada.
#   PENDENTE            - criada, nenhuma etapa decidida ainda
#   EM_ANALISE          - ao menos uma etapa já registrou parecer
#   AGUARDANDO_CORRECAO - devolvida ao solicitante; retoma na etapa que pediu
STATUS_ABERTOS = ("PENDENTE", "EM_ANALISE", "AGUARDANDO_CORRECAO")


# Motivos de reprovação sugeridos no formulário (o parecer segue obrigatório).
MOTIVOS_REPROVACAO = [
    "FDS desatualizada",
    "Informações incompletas",
    "Produto não aprovado para uso",
    "Pendências regulatórias",
    "Documentação insuficiente",
    "Outro motivo (descrever no parecer)",
]


CATEGORIAS = [
    "Ácido",
    "Base / Álcali",
    "Solvente",
    "Tinta / Revestimento",
    "Óleo / Lubrificante",
    "Gás",
    "Detergente / Limpeza",
    "Reagente de laboratório",
    "Aditivo de processo",
    "Outros",
]


TIPOS_DOCUMENTO = {
    "FDS": "FDS - Ficha de Dados de Segurança",
    "FICHA_EMERGENCIA": "Ficha de Emergência",
    "LAUDO": "Laudo / Análise",
    "CERTIFICADO": "Certificado / Licença",
    "OUTRO": "Outro documento",
}


# Documentos obrigatórios para submeter uma solicitacao
DOCUMENTOS_OBRIGATORIOS = ["FDS"]


ESTADOS_FISICOS = ["Sólido", "Líquido", "Gás"]


# Respostas objetivas: no formulário aparecem como lista suspensa, para
# ninguém digitar "sim", "SIM", "s" ou "afirmativo".
SIM_NAO = {"SIM": "Sim", "NAO": "Não"}


# Por quanto tempo o produto será usado na planta.
PRAZOS_UTILIZACAO = [
    "Uso Único",
    "Até 6 Meses",
    "Até 1 Ano",
    "Até 2 Anos",
    "Acima de 2 Anos",
    "Uso Contínuo",
]


# Unidade da quantidade prevista de consumo.
UNIDADES_CONSUMO = [
    "L/mês", "mL/mês", "kg/mês", "g/mês", "t/mês",
    "L/ano", "kg/ano", "un/mês", "un/ano",
]


# Unidades físicas da Tenaris onde um produto pode ser autorizado.
#
# Antes esta lista se chamava FABRICAS e misturava unidade com área: "COSE"
# e "MC SCON2" são áreas, não unidades. A conversão dos cadastros antigos
# está em migrar_fluxo.py.
#
# As colunas do banco continuam se chamando `fabrica` - renomear coluna em
# SQLite dá trabalho e não muda nada para quem usa. O que a pessoa lê na
# tela é "Unidade".
UNIDADES = [
    "Pinda",
    "MC",
    "RDO",
]


# Tipo de produto: categoria principal usada no cadastro e no filtro de FDS.
TIPOS_PRODUTO = [
    "Graxa e oleos Lubrificantes",
    "Combustíveis e derivados",
    "Tintas e revestimentos",
    "Solventes e diluentes",
    "Produtos de limpeza - áreas comuns",
    "Produtos de limpeza - áreas industrial",
    "Adesivos e selantes",
    "Produtos para soldagem",
    "Preparação de superfície",
    "Tratamento de água e efluentes",
    "Produtos de laboratório - ácidos, bases e sais",
    "Gases industriais e analíticos",
    "Produtos para construção civil",
]


# Área da planta responsável pela utilização do produto, dentro de cada
# unidade. "Qualidade" e "SUCH" existem em mais de uma unidade, por isso a
# área sozinha não identifica o lugar: o par unidade + área é que vale.
AREAS_POR_UNIDADE: dict[str, list[str]] = {
    "Pinda": [
        "Fábrica 4",
        "Manutenção F4",
        "Rev 6 - Externo",
        "Rev 10 - Interno",
        "Rev Concreto",
        "Rev 4",
        "Rev PPS",
        "Manutenção Rev",
        "MAOG - SCON",
        "MAOG - RCON",
        "MAOG - F1 - ERW",
        "MAOG - F6",
        "COSE",
        "COSE 4º Processo",
        "Manutenção MAOG",
        "SUCH",
        "Manutenção - Almoxarifado",
        "Manutenção - Oficina",
        "Manutenção - Oficina de veículos",
        "Manutenção - ETE",
        "Qualidade",
        "Restaurante e Limpeza",
    ],
    "MC": [
        "SCON 2",
        "Qualidade",
        "TCHB",
        "SUCH",
    ],
    "RDO": [
        "Rio das Ostras",
    ],
}


# Lista achatada, sem repetição, para validar e para filtrar.
AREAS_SOLICITANTES = list(
    dict.fromkeys(a for areas in AREAS_POR_UNIDADE.values() for a in areas)
)


def areas_da_unidade(unidade: str | None) -> list[str]:
    """Áreas válidas de uma unidade. Unidade desconhecida devolve lista vazia."""
    return list(AREAS_POR_UNIDADE.get(unidade or "", []))


def par_valido(unidade: str | None, area: str | None) -> bool:
    """A área pertence mesmo a essa unidade?"""
    return bool(area) and area in AREAS_POR_UNIDADE.get(unidade or "", [])


TECNICOS_SEGURANCA = [
    "Paulo Rocha",
    "Paulo Oliveira",
    "Manoel Messias",
    "Rafael Luz",
    "Claudio Santos",
    "Cesar Ranna",
    "Maicon Lima",
    "Antonio Santos",
    "Priscila Jele",
]


TECNICO_POR_AREA: dict[tuple[str, str], str | None] = {
    ("Pinda", "Fábrica 4"): "Rafael Luz",
    ("Pinda", "Manutenção F4"): "Rafael Luz",
    ("Pinda", "Rev 6 - Externo"): "Claudio Santos",
    ("Pinda", "Rev 10 - Interno"): "Claudio Santos",
    ("Pinda", "Rev Concreto"): "Claudio Santos",
    ("Pinda", "Rev 4"): "Claudio Santos",
    ("Pinda", "Rev PPS"): "Claudio Santos",
    ("Pinda", "Manutenção Rev"): "Claudio Santos",
    ("Pinda", "MAOG - SCON"): "Manoel Messias",
    ("Pinda", "MAOG - RCON"): "Manoel Messias",
    ("Pinda", "MAOG - F1 - ERW"): "Manoel Messias",
    ("Pinda", "MAOG - F6"): "Manoel Messias",
    ("Pinda", "COSE"): "Cesar Ranna",
    ("Pinda", "COSE 4º Processo"): "Cesar Ranna",
    ("Pinda", "Manutenção MAOG"): "Paulo Rocha",
    ("Pinda", "SUCH"): "Cesar Ranna",
    ("Pinda", "Manutenção - Almoxarifado"): "Paulo Oliveira",
    ("Pinda", "Manutenção - Oficina"): "Paulo Rocha",
    ("Pinda", "Manutenção - Oficina de veículos"): "Paulo Rocha",
    ("Pinda", "Manutenção - ETE"): "Paulo Rocha",
    ("Pinda", "Qualidade"): "Paulo Oliveira",
    ("Pinda", "Restaurante e Limpeza"): "Paulo Oliveira",
    ("MC", "SCON 2"): "Priscila Jele",
    ("MC", "Qualidade"): "Priscila Jele",
    ("MC", "TCHB"): "Priscila Jele",
    ("MC", "SUCH"): "Priscila Jele",
    # Sem responsável fixo: o solicitante escolhe na lista de técnicos.
    ("RDO", "Rio das Ostras"): None,
}


def tecnico_da_area(unidade: str | None, area: str | None) -> str | None:
    """Nome do técnico de Segurança da área, ou None se a escolha é manual."""
    return TECNICO_POR_AREA.get((unidade or "", area or ""))


def unidade_da_area(unidades: list[str], area: str | None) -> str | None:
    """Primeira das unidades em que a área existe (para dados antigos)."""
    return next((u for u in unidades if par_valido(u, area)), None)


# E-mails corporativos reais dos técnicos de Segurança.
EMAIL_TECNICO = {
    "Paulo Rocha": "phrocha@tenaris.com",
    "Paulo Oliveira": "poliveira@tenaris.com",
    "Manoel Messias": "mmsilva@tenaris.com",
    "Rafael Luz": "rcluz@tenaris.com",
    "Claudio Santos": "cfbcfs@tenaris.com",
    "Cesar Ranna": "ceranna@tenaris.com",
    "Maicon Lima": "mdlima@tenaris.com",
    "Antonio Santos": "amdossantos@tenaris.com",
    "Priscila Jele": "pdjele@tenaris.com",
}


def email_do_tecnico(nome: str) -> str:
    """E-mail corporativo do técnico (se não estiver na lista, nome.sobrenome)."""
    if nome in EMAIL_TECNICO:
        return EMAIL_TECNICO[nome]
    return email_provisorio_tecnico(nome)


def email_provisorio_tecnico(nome: str) -> str:
    """Padrão nome.sobrenome@tenaris.com (sem acento), usado antes dos e-mails reais."""
    import unicodedata

    texto = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode()
    return ".".join(texto.lower().split()) + "@tenaris.com"


# Classes de risco (um produto pode acumular várias).
# Como o produto é aplicado na planta. Padronizado para dar para filtrar
# depois ("me mostre tudo o que é aplicado por pulverização").
FORMAS_APLICACAO = [
    "Aplicação Manual",
    "Pulverização",
    "Imersão",
    "Dosagem Automática",
    "Circulação em Sistema Fechado",
    "Mistura ou Diluição",
    "Transferência",
    "Limpeza e Higienização",
    "Outros",
]


# EPIs que o aprovador de Segurança marca no parecer, conforme a seção 8 da
# FDS. Para incluir ou tirar um item, basta editar esta lista.
EPIS = [
    "Óculos de segurança",
    "Protetor facial",
    "Luva de segurança química",
    "Luva de raspa / vaqueta",
    "Respirador semifacial com filtro químico",
    "Respirador facial inteiro",
    "Máscara PFF2",
    "Avental de PVC",
    "Avental de raspa",
    "Macacão / vestimenta de proteção",
    "Bota de segurança impermeável",
    "Protetor auricular",
    "Creme de proteção para as mãos",
]


CLASSES_RISCO = [
    "Inflamável",
    "Corrosivo",
    "Tóxico",
    "Perigoso ao Meio Ambiente",
    "Comburente",
    "Irritante",
    "Nocivo",
    "Gás sob pressão",
]


# Órgãos que exercem controle legal sobre produtos químicos.
ORGAOS_CONTROLADORES = {
    "POLICIA_FEDERAL": "Polícia Federal",
    "POLICIA_CIVIL": "Polícia Civil",
    "EXERCITO": "Exército Brasileiro",
}


# Validade do produto (FDS e FDSR): 3 anos contados da APROVAÇÃO dentro do
# sistema, e não da data de revisão do PDF. O aviso de vencimento sai quando
# faltam 6 meses. Para renovar, o produto passa de novo pela aprovação, sem
# novo cadastro (ver servicos.renovar_aprovacao).
FDS_VALIDADE_ANOS = 3


FDS_ALERTA_MESES = 6


SITUACOES_FDS = {
    "VIGENTE": "Vigente",
    "PROXIMA": "Próxima do vencimento",
    "VENCIDA": "Vencida",
    "AGUARDANDO": "Aguardando aprovação",
    "SEM_FDS": "Sem FDS anexada",
}


# O filtro da tela não oferece "Sem FDS anexada": anexar a FDS é o passo 1 do
# cadastro, então nenhuma solicitação nova chega sem ela. O estado continua
# existindo para rotular registros antigos.
# Na tela de FDS os três estados usam os mesmos nomes dos cartões do topo
# (Produtos Aprovados / Pendentes / Reprovados), no filtro e na bolinha.
SITUACOES_FDS_TELA = {
    "VIGENTE": "Produtos Aprovados",
    "PROXIMA": "Produtos Pendentes",
    "VENCIDA": "Produtos Reprovados",
    "AGUARDANDO": "Aguardando aprovação",
    "SEM_FDS": "Sem FDS anexada",
}


SITUACOES_FDS_FILTRO = {
    chave: rotulo
    for chave, rotulo in SITUACOES_FDS_TELA.items()
    if chave not in ("SEM_FDS", "AGUARDANDO")
}


# Seções da biblioteca. A ordem aqui é a ordem exibida na tela.
SECOES_RECURSO = {
    "ETIQUETAS": "Etiquetas e identificação",
    "PROCEDIMENTOS": "Procedimentos e políticas",
    "FORMULARIOS": "Formulários e modelos",
    "NORMAS": "Normas e legislações",
    "TREINAMENTOS": "Materiais de treinamento",
    "LINKS": "Links úteis",
}


DESCRICAO_SECAO = {
    "ETIQUETAS": "Modelos padronizados de etiquetas GHS, armazenamento, "
                 "recipientes, resíduos perigosos e produtos controlados.",
    "PROCEDIMENTOS": "Procedimentos de manuseio, políticas de HSE e "
                     "instruções de trabalho da planta.",
    "FORMULARIOS": "Formulários e planilhas em branco para preenchimento "
                   "(requisições, checklists, inspeções).",
    "NORMAS": "Normas internas, legislação ambiental, requisitos de saúde, "
              "segurança, armazenamento e transporte.",
    "TREINAMENTOS": "Apresentações, guias rápidos, manuais do sistema, "
                    "vídeos e cartilhas de boas práticas.",
    "LINKS": "Atalhos para SharePoint HSE, Power BI, sistemas corporativos "
             "e sites de órgãos reguladores.",
}


ICONE_SECAO = {
    "ETIQUETAS": "▤",
    "PROCEDIMENTOS": "▣",
    "FORMULARIOS": "▦",
    "NORMAS": "§",
    "TREINAMENTOS": "▷",
    "LINKS": "↗",
}


TIPOS_MIDIA = {
    "ARQUIVO": "Arquivo para download",
    "LINK": "Link externo",
}


# Agrupamento das extensões usado no filtro "tipo de arquivo".
GRUPOS_ARQUIVO = {
    "PDF": ("pdf",),
    "WORD": ("doc", "docx", "rtf", "odt"),
    "EXCEL": ("xls", "xlsx", "xlsm", "csv", "ods"),
    "APRESENTACAO": ("ppt", "pptx", "odp"),
    "IMAGEM": ("png", "jpg", "jpeg", "gif", "bmp", "svg", "webp"),
    "VIDEO": ("mp4", "avi", "mkv", "mov", "wmv"),
    "COMPACTADO": ("zip", "rar", "7z"),
}


ROTULOS_GRUPO_ARQUIVO = {
    "PDF": "PDF",
    "WORD": "Word",
    "EXCEL": "Excel / planilha",
    "APRESENTACAO": "Apresentação",
    "IMAGEM": "Imagem",
    "VIDEO": "Vídeo",
    "COMPACTADO": "Arquivo compactado",
    "LINK": "Link externo",
    "OUTRO": "Outro formato",
}


def sem_acento(texto: str | None) -> str:
    """Texto em minúsculas e sem acentos, para a busca não depender de acentuação."""
    if not texto:
        return ""
    normalizado = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in normalizado if not unicodedata.combining(c)).lower()


def grupo_do_arquivo(nome_arquivo: str | None) -> str:
    """Classifica o arquivo pela extensão (PDF, WORD, EXCEL, ...)."""
    if not nome_arquivo or "." not in nome_arquivo:
        return "OUTRO"
    ext = nome_arquivo.rsplit(".", 1)[-1].strip().lower()
    for grupo, extensoes in GRUPOS_ARQUIVO.items():
        if ext in extensoes:
            return grupo
    return "OUTRO"


def _legivel(tamanho: int | None) -> str:
    tam = float(tamanho or 0)
    for unidade in ("B", "KB", "MB", "GB"):
        if tam < 1024 or unidade == "GB":
            return f"{tam:.0f} {unidade}" if unidade == "B" else f"{tam:.1f} {unidade}"
        tam /= 1024
    return f"{tam:.1f} GB"


# Perfis que mantêm os kits e os pontos de coleta.
PAPEIS_KIT = ("MEIO_AMBIENTE", "SEGURANCA", "ADMIN")


# Unidades usadas na quantidade de cada item do kit.
UNIDADES_ITEM = ["un", "par", "kg", "L", "m", "rolo", "caixa", "saco", "pacote"]
