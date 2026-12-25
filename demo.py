"""Liga o sistema fictício e roda o robô de ponta a ponta. Uso: python demo.py [--ver] [--falha fora_do_ar]"""
import argparse
import logging
import sys
import threading
import tomllib
from pathlib import Path

from werkzeug.serving import make_server

from robo.robo import rodar
from sistema_ficticio.app import SENHA, criar_app

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--ver", action="store_true", help="mostra o navegador trabalhando")
    p.add_argument("--falha", default="", choices=["", "fora_do_ar", "senha_trocada", "sem_vendas", "data_errada"])
    op = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(message)s", datefmt="%H:%M:%S")
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    servidor = make_server("127.0.0.1", 0, criar_app(op.falha), threaded=True)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    cfg = tomllib.loads(Path("robo/config.exemplo.toml").read_text(encoding="utf-8"))
    cfg["sistema"]["url"] = f"http://127.0.0.1:{servidor.server_port}"
    cfg["execucao"].update(espera_segundos=1, mostrar_navegador=op.ver)
    sys.exit(rodar(cfg, SENHA))  # senha fictícia; no uso real ela vem do cofre do Windows
