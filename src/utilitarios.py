"""Funções pequenas para ler e converter o que chega dos formulários."""

import re
from datetime import date
from urllib.parse import quote

from src.models import ORGAOS_CONTROLADORES


def _msg(url: str, chave: str, texto: str) -> str:
    """Monta URL com mensagem devidamente codificada (acentos e espaços)."""
    sep = "&" if "?" in url else "?"
    return f"{url}{sep}{chave}={quote(texto)}"


def _data(valor) -> date | None:
    """Converte o texto de um <input type=date> (AAAA-MM-DD) em date."""
    if not valor or not isinstance(valor, str):
        return None
    try:
        return date.fromisoformat(valor.strip())
    except ValueError:
        return None


# Formato de um número CAS: 2 a 7 dígitos, hífen, 2 dígitos, hífen, 1 dígito.
_CAS_FORMATO = re.compile(r"\d{2,7}-\d{2}-\d")


def _ler_cas(texto) -> list[str]:
    """Lê o campo de números CAS: um por linha, sem repetir.

    Aceita também vírgula e ponto-e-vírgula como separador, porque é o que
    sai quando alguém copia a lista da FDS numa linha só.
    """
    if not texto or not isinstance(texto, str):
        return []
    bruto = texto.replace(",", "\n").replace(";", "\n")
    numeros: list[str] = []
    for linha in bruto.splitlines():
        numero = linha.strip()
        if numero and numero not in numeros:
            numeros.append(numero)
    return numeros


def _ler_controles(form) -> list[dict]:
    """Monta a lista de órgãos controladores marcados no formulário."""
    marcados = [v for v in form.getlist("orgaos") if v in ORGAOS_CONTROLADORES]
    return [
        {
            "orgao": chave,
            "numero_licenca": form.get(f"licenca_{chave}") or None,
            "validade_licenca": _data(form.get(f"validade_{chave}")),
        }
        for chave in marcados
    ]
