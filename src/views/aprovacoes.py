"""Tabela de solicitações e gaveta de aprovadores."""

from fasthtml.common import (
    A,
    B,
    Br,
    Button,
    Div,
    Form,
    H2,
    Input,
    NotStr,
    P,
    Script,
    Span,
    Table,
    Tbody,
    Td,
    Th,
    Thead,
    Tr,
)

from src.models import FLUXO_APROVACAO, UNIDADES
from src.views import componentes as ui


# Busca no diretório corporativo: preenche nome e e-mail do formulário. Os
# textos vêm do servidor e entram na página só como texto (textContent).
_JS_BUSCA_LDAP = """
(function () {
  var caixa = document.getElementById('busca-ldap');
  var botao = document.getElementById('busca-ldap-btn');
  var saida = document.getElementById('busca-ldap-res');
  if (!caixa || !botao || !saida) return;
  var form = caixa.closest('.gaveta-painel').querySelector('form');

  function aviso(texto) {
    var p = document.createElement('p');
    p.className = 'pequeno texto-mudo';
    p.textContent = texto;
    saida.appendChild(p);
  }

  function escolher(pessoa) {
    form.querySelector('[name=nome]').value = pessoa.nome;
    form.querySelector('[name=email]').value = pessoa.email;
    saida.textContent = '';
    aviso('Dados de ' + pessoa.nome + ' preenchidos. Confira e clique em Salvar.');
  }

  function mostrar(dados) {
    saida.textContent = '';
    (dados.resultados || []).forEach(function (pessoa) {
      var item = document.createElement('button');
      item.type = 'button';
      item.className = 'busca-ldap-item';
      var nome = document.createElement('b');
      nome.textContent = pessoa.nome;
      var detalhe = document.createElement('span');
      detalhe.textContent = [pessoa.email, pessoa.setor || pessoa.cargo]
        .filter(Boolean).join(' · ');
      item.appendChild(nome);
      item.appendChild(detalhe);
      item.addEventListener('click', function () { escolher(pessoa); });
      saida.appendChild(item);
    });
    if (dados.aviso) aviso(dados.aviso);
  }

  function buscar() {
    var termo = caixa.value.trim();
    saida.textContent = '';
    if (termo.length < 3) { aviso('Digite ao menos 3 letras para buscar.'); return; }
    aviso('Buscando...');
    fetch('/aprovadores/buscar?q=' + encodeURIComponent(termo), { credentials: 'same-origin' })
      .then(function (resp) {
        return resp.json().then(function (corpo) { return { ok: resp.ok, corpo: corpo }; });
      })
      .then(function (r) {
        if (!r.ok) { saida.textContent = ''; aviso(r.corpo.erro || 'Não foi possível buscar.'); return; }
        mostrar(r.corpo);
      })
      .catch(function () { saida.textContent = ''; aviso('Não foi possível buscar agora. Digite os dados manualmente.'); });
  }

  botao.addEventListener('click', buscar);
  caixa.addEventListener('keydown', function (e) {
    if (e.key === 'Enter') { e.preventDefault(); buscar(); }
  });
})();
"""


def _gaveta_novo_aprovador(areas_geridas: list):
    """Painel lateral de cadastro — meia página, sem sair da tela de Aprovações."""
    if not areas_geridas:
        return None
    opcoes = [(a, dict(FLUXO_APROVACAO).get(a, a)) for a in areas_geridas]
    unica = opcoes[0] if len(opcoes) == 1 else None
    return Div(
        A(href="#", cls="gaveta-fundo", aria_label="Fechar"),
        Div(
            Div(
                H2("Novo aprovador", Br(),
                   Span(unica[1] if unica else "Escolha a área", cls="gaveta-sub")),
                A("✕", href="#", cls="gaveta-fechar", title="Fechar"),
                cls="gaveta-topo",
            ),
            P(
                "A pessoa passa a receber os avisos da área e pode registrar "
                "parecer. Se ela ainda não tiver cadastro aqui, o sistema cria "
                "o acesso. Ela entra com o usuário e a senha corporativos.",
                cls="pequeno texto-mudo",
            ),
            Div(
                Span("Buscar no diretório corporativo", cls="rot"),
                Div(
                    Input(type="search", id="busca-ldap", autocomplete="off",
                          placeholder="Nome, usuário ou e-mail (mín. 3 letras)"),
                    Button("Buscar", type="button", id="busca-ldap-btn",
                           cls="btn secundario"),
                    cls="busca-ldap-linha",
                ),
                Div(id="busca-ldap-res", cls="busca-ldap-res", aria_live="polite"),
                P("Escolha a pessoa para preencher nome e e-mail. Se a busca não "
                  "encontrar, digite os dados abaixo.",
                  cls="pequeno texto-mudo"),
                cls="campo busca-ldap",
            ),
            Form(
                (Input(type="hidden", name="area", value=unica[0]) if unica
                 else ui.campo("Área de aprovação", "area", opcoes=opcoes,
                               obrigatório=True)),
                ui.campo("Nome completo", "nome", obrigatório=True,
                         placeholder="Ex.: Luciana Oliveira"),
                ui.campo("E-mail corporativo", "email", tipo="email", obrigatório=True,
                         placeholder="nome.sobrenome@tenaris.com",
                         ajuda="É por ele que a pessoa entra no sistema: precisa ser igual ao e-mail do diretório."),
                ui.campo("Unidade", "setor", opcoes=UNIDADES,
                         ajuda="Opcional - só para saber de qual planta ela é."),
                Div(
                    Button("Salvar", cls="btn verde", type="submit"),
                    A("Cancelar", href="#", cls="btn secundario"),
                    cls="barra-acoes",
                ),
                method="post",
                action="/aprovadores/novo",
            ),
            Script(NotStr(_JS_BUSCA_LDAP)),
            cls="gaveta-painel",
        ),
        id="novo-aprovador",
        cls="gaveta",
    )


def _tabela_solicitacoes(produtos, areas_usuario, usuario_id=None):
    """Tabela do módulo de aprovações, com as colunas que o aprovador precisa."""
    if not produtos:
        return ui.vazio("Nenhuma solicitação encontrada com esses filtros.", "☑")
    areas_usuario = list(areas_usuario or [])
    linhas = []
    for p in produtos:
        minha = any(p.aguarda_usuario(area, usuario_id) for area in areas_usuario)
        linhas.append(
            Tr(
                Td(A(p.codigo_interno, href=f"/produtos/{p.id}"), cls="mono nowrap"),
                Td(
                    B(p.nome_comercial),
                    Br(),
                    Span(p.categoria or "sem categoria", cls="pequeno texto-mudo"),
                ),
                Td(p.fabricante),
                Td(p.solicitante.nome, Br(),
                   Span(p.setor_solicitante or "-", cls="pequeno texto-mudo")),
                Td(
                    Div(*[Span(n, cls="chip fabrica") for n in p.fabricas_nomes],
                        cls="fds-etiquetas")
                    if p.fabricas_nomes
                    else Span("-", cls="texto-mudo")
                ),
                Td(
                    p.criado_em.strftime("%d/%m/%Y"),
                    Br(),
                    Span(
                        f"{p.dias_em_aberto} dias em aberto" if p.aberta else "encerrada",
                        cls="pequeno texto-mudo",
                    ),
                    cls="nowrap",
                ),
                Td(
                    ui.badge(p.status),
                    Br(),
                    Span(
                        ", ".join(p.aguardando_labels) if p.aberta else "-",
                        cls="pequeno texto-mudo",
                    ),
                ),
                Td(
                    A("Analisar", href=f"/produtos/{p.id}", cls="btn pequeno")
                    if minha
                    else A("Abrir", href=f"/produtos/{p.id}", cls="btn pequeno secundario"),
                    cls="nowrap",
                ),
                cls="minha-etapa" if minha else None,
            )
        )
    return Div(
        Table(
            Thead(
                Tr(Th("Nº"), Th("Produto"), Th("Fabricante"), Th("Solicitante"),
                   Th("Unidade"), Th("Data"), Th("Status"), Th(""))
            ),
            Tbody(*linhas),
            cls="dados",
        ),
        style="overflow-x:auto",
    )
