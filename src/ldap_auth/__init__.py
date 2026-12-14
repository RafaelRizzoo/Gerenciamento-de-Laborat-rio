# -*- coding: utf-8 -*-
"""Componentes de autenticação LDAP."""

from .ldap_auth import (
    LDAPAuthenticator,
    AuthenticationError,
    AuthenticationResult,
)

__all__ = [
    "LDAPAuthenticator",
    "AuthenticationError",
    "AuthenticationResult",
]