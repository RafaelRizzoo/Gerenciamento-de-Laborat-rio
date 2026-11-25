"""Controllers: recebem a requisição, chamam os services e montam a resposta com as views.

Importar este pacote registra todas as rotas no `app` (ver src/web.py).
"""

from src.controllers import auth  # noqa: F401
from src.controllers import home  # noqa: F401
from src.controllers import solicitacoes  # noqa: F401
from src.controllers import aprovacoes  # noqa: F401
from src.controllers import produtos  # noqa: F401
from src.controllers import kit_ambiental  # noqa: F401
from src.controllers import produtos_controlados  # noqa: F401
from src.controllers import recursos  # noqa: F401
from src.controllers import historico  # noqa: F401
from src.controllers import produtos_gestao  # noqa: F401
from src.controllers import fds  # noqa: F401
from src.controllers import admin  # noqa: F401
from src.controllers import legado  # noqa: F401
