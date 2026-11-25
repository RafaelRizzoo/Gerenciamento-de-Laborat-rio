"""
=====================================================================
 Gestão de Produtos Químicos - Tenaris
 Aplicação web em FastHTML (Python), organizada em MVC
 ---------------------------------------------------------------------
 Como executar:
     pip install -r requirements.txt
     python main.py
     Abrir http://127.0.0.1:5001

 Onde fica cada coisa:
     src/models/       Model       tabelas do banco e regras fixas do domínio
     src/views/        View        componentes e fragmentos de tela
     src/controllers/  Controller  rotas: recebem o pedido e montam a resposta
     src/services/     Services    regras de negócio
     src/web.py        cria o `app` e identifica quem está logado
=====================================================================
"""

from fasthtml.common import serve

from src import config, controllers, tarefas  # noqa: F401  (controllers registra as rotas)
from src.database import criar_tabelas, descricao_conexao
from src.web import app, rt  # noqa: F401

criar_tabelas()
tarefas.iniciar()

if __name__ == "__main__":
    print("=" * 62)
    print(f" {config.APP_EMPRESA} | {config.APP_NOME}")
    print(f" Banco: {descricao_conexao()}")
    print(f" SMTP : {'ativo - ' + config.SMTP_HOST if config.SMTP_ATIVO else 'não configurado'}")
    print(" URL  : http://127.0.0.1:5001")
    print("=" * 62)
    serve(port=5001, reload=False)
