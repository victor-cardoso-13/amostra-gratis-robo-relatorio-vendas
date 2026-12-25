"""Sistema de restaurante FICTÍCIO, só para a demonstração. Não tem relação com nenhum produto real.

Ele imita o que complica a vida de um robô: login, menu, filtro de data, relatório
que demora a carregar e nenhuma API. Falhas podem ser ligadas com a variável FALHA.
"""
import io
import os
import random
import time
from datetime import date, datetime, timedelta

from flask import Flask, abort, redirect, render_template, request, send_file, session, url_for
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

USUARIO, SENHA = "robo.relatorios", "senha-de-mentira"
CARDAPIO = [
    ("Chope pilsen 300 ml", "Bebidas", 12.9), ("Caipirinha de limão", "Bebidas", 24.0),
    ("Água com gás", "Bebidas", 7.5), ("Refrigerante lata", "Bebidas", 8.0),
    ("Porção de pastel", "Petiscos", 39.9), ("Bolinho de bacalhau", "Petiscos", 46.0),
    ("Batata rústica", "Petiscos", 34.0), ("Picanha na chapa", "Pratos", 98.0),
    ("Moqueca para dois", "Pratos", 129.0), ("Risoto de cogumelos", "Pratos", 62.0),
    ("Hambúrguer da casa", "Pratos", 44.0), ("Pudim", "Sobremesas", 18.0),
]


def vendas_do_dia(dia: date):
    """Mesma data, mesmas vendas: isso permite conferir o arquivo nos testes."""
    sorteio = random.Random(dia.toordinal())
    movimento = {4: 1.6, 5: 1.9, 6: 1.4}.get(dia.weekday(), 1.0)
    linhas = []
    for produto, categoria, preco in CARDAPIO:
        base = 38 if categoria == "Bebidas" else 14
        qtd = max(1, int(sorteio.gauss(base, base / 4) * movimento))
        linhas.append((produto, categoria, qtd, preco, round(qtd * preco, 2)))
    return linhas


def criar_app(falha: str | None = None) -> Flask:
    app = Flask(__name__)
    app.secret_key = "chave-de-demonstracao"
    app.config["FALHA"] = falha if falha is not None else os.getenv("FALHA", "")

    @app.template_filter("brl")
    def brl(v):
        return "R$ " + f"{v:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")

    @app.before_request
    def simular_queda():
        if app.config["FALHA"] == "fora_do_ar" and request.endpoint != "static":
            abort(503)

    @app.errorhandler(503)
    def fora(_):
        return render_template("fora.html"), 503

    @app.route("/", methods=["GET", "POST"])
    def login():
        erro = None
        if request.method == "POST":
            senha_ok = request.form["senha"] == SENHA and app.config["FALHA"] != "senha_trocada"
            if request.form["usuario"] == USUARIO and senha_ok:
                session["ok"] = True
                return redirect(url_for("inicio"))
            erro = "Usuário ou senha inválidos."
        return render_template("login.html", erro=erro)

    def exigir_login():
        if not session.get("ok"):
            abort(redirect(url_for("login")))

    @app.route("/inicio")
    def inicio():
        exigir_login()
        return render_template("inicio.html")

    @app.route("/relatorios/vendas")
    def relatorio():
        exigir_login()
        dia, linhas = None, []
        if request.args.get("data"):
            dia = datetime.strptime(request.args["data"], "%Y-%m-%d").date()
            time.sleep(0.6)
            linhas = [] if app.config["FALHA"] == "sem_vendas" else vendas_do_dia(dia)
        return render_template("relatorio.html", dia=dia, linhas=linhas, total=sum(l[4] for l in linhas),
                               ontem=date.today() - timedelta(days=1))

    @app.route("/relatorios/vendas/exportar")
    def exportar():
        exigir_login()
        dia = datetime.strptime(request.args["data"], "%Y-%m-%d").date()
        if app.config["FALHA"] == "data_errada":
            dia -= timedelta(days=1)
        wb = Workbook()
        ws = wb.active
        ws.title = "Vendas"
        ws.append(["Data", "Produto", "Categoria", "Quantidade", "Preço unitário", "Total"])
        for l in vendas_do_dia(dia):
            ws.append([dia, *l])
        for c in ws[1]:
            c.font, c.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="7A2E1D")
        for linha in ws.iter_rows(min_row=2):
            linha[0].number_format = "dd/mm/yyyy"
            linha[4].number_format = linha[5].number_format = "#,##0.00"
        for col, larg in zip("ABCDEF", (12, 26, 14, 12, 15, 13)):
            ws.column_dimensions[col].width = larg
        saida = io.BytesIO()
        wb.save(saida)
        saida.seek(0)
        return send_file(saida, as_attachment=True, download_name="relatorio.xlsx")

    return app


if __name__ == "__main__":
    print("Sistema fictício em http://127.0.0.1:5055  |  usuário:", USUARIO, "| senha:", SENHA)
    criar_app().run(port=5055)
