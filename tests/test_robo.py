import threading
import tomllib
from datetime import date, datetime
from pathlib import Path

import pytest
from openpyxl import load_workbook
from werkzeug.serving import make_server

from robo import robo
from sistema_ficticio.app import SENHA, criar_app, vendas_do_dia

DIA = date(2026, 12, 17)


@pytest.fixture
def ambiente(tmp_path):
    ligados = []

    def ligar(falha=""):
        srv = make_server("127.0.0.1", 0, criar_app(falha), threaded=True)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        ligados.append(srv)
        cfg = tomllib.loads(Path("robo/config.exemplo.toml").read_text(encoding="utf-8"))
        cfg["sistema"]["url"] = f"http://127.0.0.1:{srv.server_port}"
        cfg["relatorio"]["pasta"] = str(tmp_path / "drive")
        return srv.app, cfg, tmp_path

    yield ligar
    for s in ligados:
        s.shutdown()


def alertas(raiz):
    return [a.read_text(encoding="utf-8") for a in (raiz / "alertas").glob("ALERTA_*.txt")]


def test_baixa_renomeia_e_confere(ambiente):
    _, cfg, raiz = ambiente()
    assert robo.rodar(cfg, SENHA, DIA) == 0
    arquivos = [a.name for a in (raiz / "drive").iterdir()]
    assert arquivos == ["Vendas_2026-12-17.xlsx"]
    ws = load_workbook(raiz / "drive" / arquivos[0]).active
    assert sum(l[5] for l in ws.iter_rows(min_row=2, values_only=True)) == pytest.approx(sum(v[4] for v in vendas_do_dia(DIA)))


def test_sistema_fora_do_ar_tenta_tres_vezes_e_avisa(ambiente):
    _, cfg, raiz = ambiente("fora_do_ar")
    esperas = []
    assert robo.rodar(cfg, SENHA, DIA, dormir=esperas.append) == 1
    assert esperas == [60, 120]
    assert "fora do ar" in alertas(raiz)[0]


def test_sistema_volta_e_o_robo_se_recupera(ambiente):
    app, cfg, raiz = ambiente("fora_do_ar")
    assert robo.rodar(cfg, SENHA, DIA, dormir=lambda s: app.config.update(FALHA="")) == 0
    assert (raiz / "drive" / "Vendas_2026-12-17.xlsx").exists()


@pytest.mark.parametrize("falha,trecho", [
    ("senha_trocada", "Login recusado"), ("sem_vendas", "não mostrou vendas"), ("data_errada", "outra data")])
def test_falhas_definitivas_nao_repetem_nem_salvam(ambiente, falha, trecho):
    _, cfg, raiz = ambiente(falha)
    esperas = []
    assert robo.rodar(cfg, SENHA, DIA, dormir=esperas.append) == 1
    assert esperas == [] and trecho in alertas(raiz)[0]
    assert list((raiz / "drive").iterdir()) == []


def test_venda_de_madrugada_pertence_ao_dia_anterior():
    assert robo.dia_fechado(datetime(2026, 12, 18, 6, 0), 5) == date(2026, 12, 17)
    assert robo.dia_fechado(datetime(2026, 12, 18, 2, 0), 5) == date(2026, 12, 16)
    assert robo.dia_fechado(datetime(2027, 1, 1, 6, 0), 5) == date(2026, 12, 31)


def test_recupera_so_os_dias_que_faltam(tmp_path):
    (tmp_path / "Vendas_2026-12-16.xlsx").touch()
    assert robo.dias_pendentes(tmp_path, DIA, 3) == [date(2026, 12, 15), DIA]


def test_senha_nunca_aparece_em_log_ou_alerta(ambiente, caplog):
    _, cfg, raiz = ambiente("senha_trocada")
    caplog.set_level("DEBUG")
    robo.rodar(cfg, SENHA, DIA)
    assert SENHA not in caplog.text and SENHA not in "".join(alertas(raiz))
