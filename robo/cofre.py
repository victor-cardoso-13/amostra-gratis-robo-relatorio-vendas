"""Senha guardada no Gerenciador de Credenciais do Windows, nunca em arquivo.

Uso (uma única vez, no computador que roda o robô):  python -m robo.cofre
"""
import getpass
import sys

import keyring

SERVICO = "robo-relatorio-vendas"


def ler(conta: str) -> str:
    senha = keyring.get_password(SERVICO, conta)
    if not senha:
        raise RuntimeError(f"Senha de '{conta}' não encontrada. Rode: python -m robo.cofre {conta}")
    return senha


if __name__ == "__main__":
    conta = sys.argv[1] if len(sys.argv) > 1 else input("Usuário do sistema (ou e-mail do alerta): ")
    keyring.set_password(SERVICO, conta, getpass.getpass("Senha (não aparece na tela): "))
    print("Senha guardada no cofre do sistema.")
