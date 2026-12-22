# -*- coding: utf-8 -*-
"""Autenticação corporativa via LDAP Tenaris, Confab e Global Catalog."""

import logging
import os
import ssl
from datetime import datetime
from enum import Enum

from dotenv import load_dotenv
from ldap3 import (
    ALL_ATTRIBUTES,
    SUBTREE,
    Connection,
    Server,
    Tls,
)
from ldap3.core.exceptions import (
    LDAPBindError,
    LDAPException,
    LDAPInvalidFilterError,
    LDAPSocketOpenError,
)
from ldap3.utils.conv import escape_filter_chars


load_dotenv()

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------
# Configuração Tenaris
# ---------------------------------------------------------------------

TS_LDAP_SERVER = os.getenv(
    "TS_LDAP_SERVER",
    "tenaris.techint.net",
)

TS_LDAP_PORT = int(
    os.getenv("TS_LDAP_PORT", "389")
)

TS_BIND_DN = os.getenv("TS_BIND_DN")
TS_BIND_PASSWORD = os.getenv("TS_BIND_PASSWORD")

TS_SEARCH_BASE = os.getenv(
    "TS_SEARCH_BASE",
    "OU=Brazil,OU=People,OU=Public,"
    "DC=tenaris,DC=techint,DC=net",
)

TS_USER_FILTER_TEMPLATE = os.getenv(
    "TS_USER_FILTER_TEMPLATE",
    "(&(objectCategory=Person)(sAMAccountName=%s))",
)

# ---------------------------------------------------------------------
# Configuração Confab9

# Endereço do servidor LDAP da Confab.
# Primeiro tenta obter o endereço configurado no arquivo .env.
# Se não existir, utiliza o servidor corporativo padrão.
CFB_LDAP_SERVER = os.getenv(
    "CFB_LDAP_SERVER",
    "confab.techint.net",
)

CFB_LDAP_PORT = int(
    os.getenv("CFB_LDAP_PORT", "389")
)

CFB_BIND_DN = os.getenv("CFB_BIND_DN")
CFB_BIND_PASSWORD = os.getenv("CFB_BIND_PASSWORD")

CFB_SEARCH_BASE = os.getenv(
    "CFB_SEARCH_BASE",
    "OU=Public,DC=confab,DC=techint,DC=net",
)

CFB_USER_FILTER_TEMPLATE = os.getenv(
    "CFB_USER_FILTER_TEMPLATE",
    "(&(objectCategory=Person)(sAMAccountName=%s))",
)


# ---------------------------------------------------------------------
# Configuração Global Catalog
# ---------------------------------------------------------------------

GC_SERVER = os.getenv(
    "GC_SERVER",
    "172.18.16.22",
)

GC_PORT = int(
    os.getenv("GC_PORT", "3269")
)

GC_USE_SSL = (
    os.getenv("GC_USE_SSL", "true").strip().lower()
    == "true"
)

GC_VALIDATE_CERTIFICATE = (
    os.getenv("GC_VALIDATE_CERTIFICATE", "true")
    .strip()
    .lower()
    == "true"
)


class AuthenticationResult(Enum):
    """Tipos possíveis de resultado da autenticação."""

    SUCCESS = "success"
    USER_NOT_FOUND = "user_not_found"
    INVALID_CREDENTIALS = "invalid_credentials"
    SERVICE_ACCOUNT_ERROR = "service_account_error"
    LDAP_CONNECTION_ERROR = "ldap_connection_error"
    INVALID_INPUT = "invalid_input"
    UNKNOWN_ERROR = "unknown_error"


class AuthenticationError:
    """Erro tratado retornado pela autenticação."""

    def __init__(
        self,
        result: AuthenticationResult,
        message: str,
        technical_details: str | None = None,
    ):
        self.result = result
        self.message = message
        self.technical_details = technical_details

    def __str__(self) -> str:
        return f"{self.result.value}: {self.message}"


class LDAPAuthenticator:
    """Autentica usuários corporativos nos diretórios configurados."""

    def __init__(self):
        self.logger = logging.getLogger(
            f"{__name__}.{self.__class__.__name__}"
        )

        self.ts_server = Server(
            TS_LDAP_SERVER,
            port=TS_LDAP_PORT,
            get_info=ALL_ATTRIBUTES,
        )

        self.cfb_server = Server(
            CFB_LDAP_SERVER,
            port=CFB_LDAP_PORT,
            get_info=ALL_ATTRIBUTES,
        )

    def _determine_authentication_strategy(
        self,
        username: str,
    ) -> str:
        """Escolhe o diretório de acordo com o formato do usuário."""

        username = (username or "").strip()
        username_upper = username.upper()

        if username_upper.startswith("CFB"):
            return "confab"

        if username.isdigit():
            return "tenaris"

        return "global_catalog"

    def _get_gc_server(self) -> Server:
        """Monta o servidor do Global Catalog."""

        certificate_mode = (
            ssl.CERT_REQUIRED
            if GC_VALIDATE_CERTIFICATE
            else ssl.CERT_NONE
        )

        tls_config = (
            Tls(validate=certificate_mode)
            if GC_USE_SSL
            else None
        )

        return Server(
            GC_SERVER,
            port=GC_PORT,
            use_ssl=GC_USE_SSL,
            tls=tls_config,
            get_info=ALL_ATTRIBUTES,
        )

    def _get_ldap_config(
        self,
        ldap_type: str,
    ) -> dict | None:
        """Retorna a configuração do LDAP selecionado."""

        if ldap_type == "tenaris":
            return {
                "server": self.ts_server,
                "bind_dn": TS_BIND_DN,
                "bind_password": TS_BIND_PASSWORD,
                "search_base": TS_SEARCH_BASE,
                "user_filter_template": TS_USER_FILTER_TEMPLATE,
                "server_name": TS_LDAP_SERVER,
                "port": TS_LDAP_PORT,
                "server_type": "tenaris",
            }

        if ldap_type == "confab":
            return {
                "server": self.cfb_server,
                "bind_dn": CFB_BIND_DN,
                "bind_password": CFB_BIND_PASSWORD,
                "search_base": CFB_SEARCH_BASE,
                "user_filter_template": CFB_USER_FILTER_TEMPLATE,
                "server_name": CFB_LDAP_SERVER,
                "port": CFB_LDAP_PORT,
                "server_type": "confab",
            }

        return None

    def _validate_connection_parameters(
        self,
        config: dict,
    ) -> AuthenticationError | None:
        """Valida as configurações necessárias para a conta de serviço."""

        missing_parameters = []

        if not config.get("bind_dn"):
            missing_parameters.append("BIND_DN")

        if not config.get("bind_password"):
            missing_parameters.append("BIND_PASSWORD")

        if not config.get("search_base"):
            missing_parameters.append("SEARCH_BASE")

        if not config.get("server_name"):
            missing_parameters.append("LDAP_SERVER")

        if not missing_parameters:
            return None

        technical_details = (
            "Configurações LDAP ausentes: "
            + ", ".join(missing_parameters)
        )

        self.logger.error(technical_details)

        return AuthenticationError(
            AuthenticationResult.SERVICE_ACCOUNT_ERROR,
            "A autenticação corporativa não está configurada.",
            technical_details,
        )

    @staticmethod
    def _get_attr_value(entry, attribute_name: str):
        """Extrai um atributo LDAP com segurança."""

        if not hasattr(entry, attribute_name):
            return None

        attribute = getattr(entry, attribute_name)

        if attribute is None:
            return None

        value = getattr(attribute, "value", attribute)

        if value in ("", None):
            return None

        return value

    def _build_user_info(
        self,
        entry,
        username: str,
        server_name: str,
        server_type: str,
    ) -> dict:
        """Transforma o resultado LDAP no formato usado pela aplicação."""

        account_name = (
            self._get_attr_value(entry, "sAMAccountName")
            or username.split("@")[0]
        )

        display_name = (
            self._get_attr_value(entry, "displayName")
            or self._get_attr_value(entry, "cn")
            or account_name
        )

        email = (
            self._get_attr_value(entry, "mail")
            or self._get_attr_value(entry, "userPrincipalName")
            or ""
        )

        groups = self._get_attr_value(entry, "memberOf") or []

        if not isinstance(groups, list):
            groups = [groups]

        return {
            "username": str(account_name),
            "display_name": str(display_name),
            "email": str(email).strip().lower(),
            "cn": str(
                self._get_attr_value(entry, "cn")
                or display_name
            ),
            "upn": str(
                self._get_attr_value(entry, "userPrincipalName") or ""
            ).strip().lower(),
            "dn": str(entry.entry_dn),
            "ldap_server": server_name,
            "server_type": server_type,
            "auth_method": "ldap",
            "given_name": self._get_attr_value(
                entry,
                "givenName",
            ),
            "surname": self._get_attr_value(entry, "sn"),
            "department": self._get_attr_value(
                entry,
                "department",
            ),
            "title": self._get_attr_value(entry, "title"),
            "company": self._get_attr_value(
                entry,
                "company",
            ),
            "phone": self._get_attr_value(
                entry,
                "telephoneNumber",
            ),
            "manager": self._get_attr_value(
                entry,
                "manager",
            ),
            "employee_id": self._get_attr_value(
                entry,
                "employeeID",
            ),
            "groups": groups,
            "matricula": str(account_name),
            "authenticated_at": datetime.now().isoformat(),
        }

    def _account_is_disabled(self, entry) -> bool:
        """Verifica o sinalizador ACCOUNTDISABLE do Active Directory."""

        value = self._get_attr_value(
            entry,
            "userAccountControl",
        )

        if value is None:
            return False

        try:
            return bool(int(value) & 0x2)
        except (TypeError, ValueError):
            return False

    def _interpret_bind_error(
        self,
        error: Exception,
    ) -> AuthenticationError:
        """Converte códigos conhecidos do Active Directory."""

        error_text = str(error)
        error_lower = error_text.lower()

        if (
            "data 52e" in error_lower
            or "invalidcredentials" in error_lower
        ):
            message = "Usuário ou senha corporativa inválidos."

        elif (
            "data 533" in error_lower
            or "accountdisabled" in error_lower
        ):
            message = "Sua conta corporativa está desabilitada."

        elif "data 775" in error_lower:
            message = "Sua conta corporativa está bloqueada."

        elif "data 532" in error_lower:
            message = "Sua senha corporativa está expirada."

        elif "data 773" in error_lower:
            message = (
                "Você precisa alterar sua senha corporativa "
                "antes de entrar."
            )

        elif "data 701" in error_lower:
            message = "Sua conta corporativa está expirada."

        else:
            message = "Não foi possível validar as credenciais."

        return AuthenticationError(
            AuthenticationResult.INVALID_CREDENTIALS,
            message,
            error_text,
        )

    def _authenticate_global_catalog(
        self,
        username: str,
        password: str,
    ):
        """Autentica diretamente no Global Catalog."""

        connection = None

        try:
            server = self._get_gc_server()

            connection = Connection(
                server,
                user=username,
                password=password,
                auto_bind=True,
            )

            safe_username = escape_filter_chars(username)

            if "@" in username:
                search_filter = (
                    f"(userPrincipalName={safe_username})"
                )
            else:
                search_filter = (
                    f"(sAMAccountName={safe_username})"
                )

            attributes = [
                "sAMAccountName",
                "userPrincipalName",
                "displayName",
                "givenName",
                "sn",
                "mail",
                "cn",
                "department",
                "title",
                "company",
                "telephoneNumber",
                "manager",
                "memberOf",
                "employeeID",
                "userAccountControl",
            ]

            found = connection.search(
                search_base="",
                search_filter=search_filter,
                search_scope=SUBTREE,
                attributes=attributes,
            )

            if not found or not connection.entries:
                return (
                    False,
                    AuthenticationError(
                        AuthenticationResult.USER_NOT_FOUND,
                        "Usuário corporativo não encontrado.",
                        f"Filtro utilizado: {search_filter}",
                    ),
                    None,
                )

            entry = connection.entries[0]

            if self._account_is_disabled(entry):
                return (
                    False,
                    AuthenticationError(
                        AuthenticationResult.INVALID_CREDENTIALS,
                        "Sua conta corporativa está desabilitada.",
                    ),
                    None,
                )

            user_info = self._build_user_info(
                entry,
                username,
                GC_SERVER,
                "global_catalog",
            )

            return True, None, user_info

        except LDAPBindError as error:
            return False, self._interpret_bind_error(error), None

        except LDAPSocketOpenError as error:
            return (
                False,
                AuthenticationError(
                    AuthenticationResult.LDAP_CONNECTION_ERROR,
                    "Não foi possível conectar ao servidor corporativo.",
                    str(error),
                ),
                None,
            )

        except LDAPException as error:
            return (
                False,
                AuthenticationError(
                    AuthenticationResult.LDAP_CONNECTION_ERROR,
                    "Ocorreu um erro na consulta corporativa.",
                    str(error),
                ),
                None,
            )

        except Exception as error:
            self.logger.exception(
                "Erro inesperado no Global Catalog."
            )

            return (
                False,
                AuthenticationError(
                    AuthenticationResult.UNKNOWN_ERROR,
                    "Ocorreu um erro inesperado na autenticação.",
                    str(error),
                ),
                None,
            )

        finally:
            if connection is not None and connection.bound:
                connection.unbind()

    def _find_ldap_user(
        self,
        username: str,
        config: dict,
    ):
        """Localiza o usuário usando a conta técnica."""

        connection = None

        try:
            connection = Connection(
                config["server"],
                user=config["bind_dn"],
                password=config["bind_password"],
                auto_bind=True,
            )

            safe_username = escape_filter_chars(username)

            search_filter = (
                config["user_filter_template"]
                % safe_username
            )

            attributes = [
                "sAMAccountName",
                "userPrincipalName",
                "displayName",
                "givenName",
                "sn",
                "mail",
                "cn",
                "department",
                "title",
                "company",
                "telephoneNumber",
                "manager",
                "memberOf",
                "employeeID",
                "userAccountControl",
            ]

            found = connection.search(
                search_base=config["search_base"],
                search_filter=search_filter,
                search_scope=SUBTREE,
                attributes=attributes,
            )

            if not found or not connection.entries:
                return AuthenticationError(
                    AuthenticationResult.USER_NOT_FOUND,
                    "Usuário corporativo não encontrado.",
                )

            entry = connection.entries[0]

            if self._account_is_disabled(entry):
                return AuthenticationError(
                    AuthenticationResult.INVALID_CREDENTIALS,
                    "Sua conta corporativa está desabilitada.",
                )

            return entry

        except LDAPBindError as error:
            return AuthenticationError(
                AuthenticationResult.SERVICE_ACCOUNT_ERROR,
                "Não foi possível consultar o diretório corporativo.",
                str(error),
            )

        except LDAPInvalidFilterError as error:
            return AuthenticationError(
                AuthenticationResult.UNKNOWN_ERROR,
                "A pesquisa LDAP está configurada incorretamente.",
                str(error),
            )

        except LDAPSocketOpenError as error:
            return AuthenticationError(
                AuthenticationResult.LDAP_CONNECTION_ERROR,
                "Não foi possível conectar ao servidor corporativo.",
                str(error),
            )

        except LDAPException as error:
            return AuthenticationError(
                AuthenticationResult.LDAP_CONNECTION_ERROR,
                "Ocorreu um erro na consulta corporativa.",
                str(error),
            )

        except Exception as error:
            self.logger.exception(
                "Erro inesperado durante a pesquisa LDAP."
            )

            return AuthenticationError(
                AuthenticationResult.UNKNOWN_ERROR,
                "Ocorreu um erro inesperado na autenticação.",
                str(error),
            )

        finally:
            if connection is not None and connection.bound:
                connection.unbind()

    def _authenticate_specific_ldap(
        self,
        username: str,
        password: str,
        ldap_type: str,
    ):
        """Pesquisa o usuário e valida a senha no LDAP selecionado."""

        config = self._get_ldap_config(ldap_type)

        if config is None:
            return (
                False,
                AuthenticationError(
                    AuthenticationResult.UNKNOWN_ERROR,
                    "Servidor de autenticação inválido.",
                ),
                None,
            )

        config_error = self._validate_connection_parameters(
            config
        )

        if config_error:
            return False, config_error, None

        entry = self._find_ldap_user(username, config)

        if isinstance(entry, AuthenticationError):
            return False, entry, None

        user_connection = None

        try:
            user_connection = Connection(
                config["server"],
                user=str(entry.entry_dn),
                password=password,
                auto_bind=True,
            )

            user_info = self._build_user_info(
                entry,
                username,
                config["server_name"],
                config["server_type"],
            )

            return True, None, user_info

        except LDAPBindError as error:
            return False, self._interpret_bind_error(error), None

        except LDAPSocketOpenError as error:
            return (
                False,
                AuthenticationError(
                    AuthenticationResult.LDAP_CONNECTION_ERROR,
                    "Não foi possível conectar ao servidor corporativo.",
                    str(error),
                ),
                None,
            )

        except LDAPException as error:
            return (
                False,
                AuthenticationError(
                    AuthenticationResult.LDAP_CONNECTION_ERROR,
                    "Ocorreu um erro durante a autenticação.",
                    str(error),
                ),
                None,
            )

        except Exception as error:
            self.logger.exception(
                "Erro inesperado durante o bind do usuário."
            )

            return (
                False,
                AuthenticationError(
                    AuthenticationResult.UNKNOWN_ERROR,
                    "Ocorreu um erro inesperado na autenticação.",
                    str(error),
                ),
                None,
            )

        finally:
            if (
                user_connection is not None
                and user_connection.bound
            ):
                user_connection.unbind()

    def authenticate(
        self,
        username: str,
        password: str,
    ):
        """Autentica e retorna (sucesso, erro, dados_do_usuario)."""

        username = (username or "").strip()
        password = password or ""

        if not username or not password:
            return (
                False,
                AuthenticationError(
                    AuthenticationResult.INVALID_INPUT,
                    "Informe o usuário e a senha corporativos.",
                ),
                None,
            )

        strategy = self._determine_authentication_strategy(
            username
        )

        self.logger.info(
            "Iniciando autenticação LDAP. Estratégia: %s",
            strategy,
        )

        if strategy == "tenaris":
            return self._authenticate_specific_ldap(
                username,
                password,
                "tenaris",
            )

        if strategy == "confab":
            return self._authenticate_specific_ldap(
                username,
                password,
                "confab",
            )

        return self._authenticate_global_catalog(
            username,
            password,
        )

    def search_people(
        self,
        term: str,
        limit: int = 10,
        connection_factory=None,
    ) -> tuple[list[dict], str | None]:
        """Procura pessoas ativas no diretório, para o cadastro de aprovadores.

        Devolve (resultados, aviso). Usa as contas técnicas (somente leitura)
        da Tenaris e da Confab; o diretório sem conta configurada é ignorado.
        Nenhuma senha de usuário passa por aqui.

        `connection_factory(config)` existe para os testes (ldap3 tem um
        servidor falso, MOCK_SYNC); em produção abre a conexão normal.
        """

        term = (term or "").strip()

        if len(term) < 3:
            return [], "Digite ao menos 3 letras para buscar."

        def default_factory(config: dict):
            return Connection(
                config["server"],
                user=config["bind_dn"],
                password=config["bind_password"],
                auto_bind=True,
            )

        factory = connection_factory or default_factory
        safe_term = escape_filter_chars(term)
        search_filter = (
            "(&(objectCategory=Person)(objectClass=user)(|"
            f"(sAMAccountName={safe_term}*)"
            f"(displayName=*{safe_term}*)"
            f"(cn=*{safe_term}*)"
            f"(mail={safe_term}*)"
            "))"
        )
        attributes = [
            "sAMAccountName",
            "displayName",
            "cn",
            "mail",
            "userPrincipalName",
            "department",
            "title",
            "userAccountControl",
        ]

        configured = 0
        failed = 0
        found_by_email: dict[str, dict] = {}

        for ldap_type in ("tenaris", "confab"):
            config = self._get_ldap_config(ldap_type)

            if (
                not config
                or not config.get("bind_dn")
                or not config.get("bind_password")
            ):
                continue

            configured += 1
            connection = None

            try:
                connection = factory(config)

                connection.search(
                    search_base=config["search_base"],
                    search_filter=search_filter,
                    search_scope=SUBTREE,
                    attributes=attributes,
                    size_limit=limit * 3,
                )

                for entry in connection.entries:
                    # Conta desabilitada não deve virar aprovadora.
                    if self._account_is_disabled(entry):
                        continue

                    email = str(
                        self._get_attr_value(entry, "mail")
                        or self._get_attr_value(entry, "userPrincipalName")
                        or ""
                    ).strip().lower()

                    # Sem e-mail não há como relacionar com o cadastro.
                    if "@" not in email:
                        continue

                    account = self._get_attr_value(entry, "sAMAccountName")
                    name = (
                        self._get_attr_value(entry, "displayName")
                        or self._get_attr_value(entry, "cn")
                        or account
                        or email
                    )

                    found_by_email.setdefault(
                        email,
                        {
                            "nome": str(name),
                            "email": email,
                            "usuario": str(account or ""),
                            "setor": str(
                                self._get_attr_value(entry, "department") or ""
                            ),
                            "cargo": str(
                                self._get_attr_value(entry, "title") or ""
                            ),
                            "diretorio": ldap_type,
                        },
                    )

            except LDAPException as error:
                failed += 1
                self.logger.warning(
                    "Busca LDAP falhou em %s: %s", ldap_type, error
                )

            except Exception:
                failed += 1
                self.logger.exception("Erro inesperado na busca LDAP.")

            finally:
                if connection is not None and connection.bound:
                    connection.unbind()

        if configured == 0:
            return [], (
                "A busca no diretório ainda não está configurada (faltam as "
                "contas técnicas da TI no .env). Digite os dados manualmente."
            )

        results = sorted(
            found_by_email.values(),
            key=lambda person: person["nome"].casefold(),
        )[:limit]

        warning = None

        if failed and not results:
            warning = (
                "Não foi possível consultar o diretório corporativo agora. "
                "Digite os dados manualmente."
            )
        elif failed:
            warning = "Um dos diretórios não respondeu: a lista pode estar incompleta."
        elif not results:
            warning = "Nenhuma pessoa ativa encontrada com esse nome."

        return results, warning

    def authenticate_legacy(
        self,
        username: str,
        password: str,
    ) -> bool:
        """Compatibilidade com códigos que esperam apenas True ou False."""

        success, _, _ = self.authenticate(username, password)
        return success

    def get_authentication_status_message(
        self,
        result: AuthenticationResult,
    ) -> str:
        """Mensagem amigável conforme o resultado."""

        messages = {
            AuthenticationResult.SUCCESS:
                "Autenticação realizada com sucesso.",
            AuthenticationResult.USER_NOT_FOUND:
                "Usuário corporativo não encontrado.",
            AuthenticationResult.INVALID_CREDENTIALS:
                "Usuário ou senha corporativa inválidos.",
            AuthenticationResult.SERVICE_ACCOUNT_ERROR:
                "A autenticação não está configurada corretamente.",
            AuthenticationResult.LDAP_CONNECTION_ERROR:
                "Não foi possível conectar ao servidor corporativo.",
            AuthenticationResult.INVALID_INPUT:
                "Informe o usuário e a senha corporativos.",
            AuthenticationResult.UNKNOWN_ERROR:
                "Ocorreu um erro inesperado na autenticação.",
        }

        return messages.get(
            result,
            "Não foi possível realizar a autenticação.",
        )