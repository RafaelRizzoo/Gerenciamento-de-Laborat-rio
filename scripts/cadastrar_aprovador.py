"""Cadastra um aprovador (ou administrador) direto no banco, sem usar a tela.

Serve para o começo: enquanto a TI não libera as contas técnicas do LDAP,
ninguém consegue entrar para cadastrar os aprovadores pela tela. A conta criada
aqui não tem senha utilizável: a pessoa entra com o usuário e a senha
corporativos, e o e-mail informado precisa ser igual ao do diretório.

Uso (uma linha só no PowerShell):
    .venv\\Scripts\\python.exe -m scripts.cadastrar_aprovador --area MEIO_AMBIENTE --nome "Nome Sobrenome" --email nome.sobrenome@tenaris.com
    .venv\\Scripts\\python.exe -m scripts.cadastrar_aprovador --admin --nome "Nome Sobrenome" --email nome.sobrenome@tenaris.com

Áreas: MEIO_AMBIENTE, SAUDE, SEGURANCA, QUIMICO_RESPONSAVEL, APROVADOR_FINAL.
Repetir o comando para a mesma pessoa é seguro: ela só é vinculada de novo.
"""

from __future__ import annotations

import argparse
import sys

from sqlalchemy import select

from src import services as servicos
from src.database import criar_tabelas, db_session
from src.models import FLUXO_APROVACAO, Usuario


def executar(args) -> int:
    areas = [chave for chave, _ in FLUXO_APROVACAO]
    if not args.admin and args.area not in areas:
        print("Informe --area com uma de: " + ", ".join(areas) + " (ou use --admin).")
        return 1

    criar_tabelas()
    with db_session() as s:
        try:
            if args.admin:
                email = args.email.strip().lower()
                existente = s.scalar(select(Usuario).where(Usuario.email == email))
                if existente:
                    existente.ativo = True
                    servicos.definir_papel(s, existente, "ADMIN", None)
                    pessoa = existente
                else:
                    pessoa = servicos.criar_usuario(
                        s, args.nome, args.email, "ADMIN", args.setor, None
                    )
                print(f"{pessoa.nome} <{pessoa.email}> agora é administrador.")
            else:
                pessoa, _ = servicos.criar_aprovador(
                    s, args.area, args.nome, args.email, args.setor, None
                )
                rotulo = dict(FLUXO_APROVACAO)[args.area]
                print(f"{pessoa.nome} <{pessoa.email}> agora aprova por {rotulo}.")
        except ValueError as exc:
            print(f"Não foi possível cadastrar: {exc}")
            return 1
    print("Ela entra com o usuário e a senha corporativos (LDAP).")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--nome", required=True)
    ap.add_argument("--email", required=True)
    ap.add_argument("--area", help="área de aprovação (veja a lista no topo do arquivo)")
    ap.add_argument("--admin", action="store_true", help="cadastra como administrador")
    ap.add_argument("--setor", default=None)
    sys.exit(executar(ap.parse_args()))
