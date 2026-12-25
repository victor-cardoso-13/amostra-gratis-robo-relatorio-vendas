"""Robô que baixa o relatório de vendas do dia anterior.

Uso:  python -m robo.robo                     busca ontem e os dias que faltarem
      python -m robo.robo --data 2026-12-17   busca uma data específica
"""
import argparse
import logging
import shutil
import sys
import tempfile
import time
import tomllib
from datetime import date, datetime, timedelta
from pathlib import Path

from openpyxl import load_workbook
from playwright.sync_api import Error as ErroNavegador
from playwright.sync_api import Page, sync_playwright

from robo import cofre
from robo.alerta import avisar

log = logging.getLogger("robo")


class FalhaTemporaria(Exception):
    """Vale tentar de novo: sistema fora do ar, lentidão, queda de internet."""


class FalhaDefinitiva(Exception):
    """Não adianta repetir: senha recusada ou arquivo que não confere."""


def dia_fechado(agora: datetime, hora_virada: int) -> date:
    """Último dia de movimento já encerrado. Às 2h da manhã o bar ainda está no dia anterior."""
    return (agora - timedelta(hours=hora_virada)).date() - timedelta(days=1)


def nome_arquivo(dia: date) -> str:
    return f"Vendas_{dia:%Y-%m-%d}.xlsx"


def dias_pendentes(pasta: Path, ultimo: date, quantos: int) -> list[date]:
    dias = [ultimo - timedelta(days=n) for n in range(max(1, quantos))]
    return sorted(d for d in dias if not (pasta / nome_arquivo(d)).exists())


def conferir(arquivo: Path, dia: date, total_na_tela: float) -> int:
    """Só aceita o arquivo se a data e o total baterem com o que apareceu na tela."""
    linhas = list(load_workbook(arquivo, read_only=True).active.iter_rows(min_row=2, values_only=True))
    if not linhas:
        raise FalhaDefinitiva("O arquivo veio vazio.")
    datas = {l[0].date() if isinstance(l[0], datetime) else l[0] for l in linhas}
    if datas != {dia}:
        raise FalhaDefinitiva(f"O arquivo é de outra data: {', '.join(f'{d:%d/%m/%Y}' for d in sorted(datas))}.")
    total = sum(l[5] for l in linhas)
    if abs(total - total_na_tela) > 0.01:
        raise FalhaDefinitiva(f"Total do arquivo ({total:.2f}) diferente da tela ({total_na_tela:.2f}).")
    return len(linhas)


def entrar(page: Page, url: str, usuario: str, senha: str) -> None:
    log.info("Abrindo o sistema")
    resposta = page.goto(url)
    if resposta and resposta.status >= 500:
        raise FalhaTemporaria("O sistema está fora do ar.")
    log.info("Fazendo login")
    page.get_by_label("Usuário").fill(usuario)
    page.get_by_label("Senha").fill(senha)
    page.get_by_role("button", name="Entrar").click()
    if page.get_by_role("alert").count():
        raise FalhaDefinitiva("Login recusado. Parei na primeira tentativa para não bloquear o usuário.")


def baixar(page: Page, dia: date, pasta: Path) -> Path:
    log.info("Gerando o relatório de %s", f"{dia:%d/%m/%Y}")
    page.get_by_role("link", name="Relatórios").click()
    page.get_by_label("Data do movimento").fill(dia.isoformat())
    page.get_by_role("button", name="Gerar relatório").click()
    if page.get_by_text("Nenhuma venda encontrada").count():
        raise FalhaDefinitiva("O sistema não mostrou vendas nesse dia. Confirme se a casa abriu.")
    total = float(page.locator("#total").get_attribute("data-valor"))
    log.info("Baixando o Excel")
    with page.expect_download() as espera:
        page.get_by_role("link", name="Exportar Excel").click()
    with tempfile.TemporaryDirectory() as tmp:
        temporario = Path(tmp) / "relatorio.xlsx"
        espera.value.save_as(temporario)
        qtd = conferir(temporario, dia, total)
        log.info("Conferido: %s produtos, data e total corretos", qtd)
        # Copia com outro nome e só então renomeia: o Drive nunca sincroniza um arquivo pela metade.
        destino, parcial = pasta / nome_arquivo(dia), pasta / f".{nome_arquivo(dia)}.parcial"
        shutil.copyfile(temporario, parcial)
        parcial.replace(destino)
    log.info("Salvo na pasta: %s", destino.name)
    return destino


def executar(cfg: dict, senha: str, dias: list[date], *, navegador=None, preparar=None, dormir=time.sleep) -> list[Path]:
    """`navegador` e `preparar` existem para os testes e para a gravação do vídeo."""
    pasta = Path(cfg["relatorio"]["pasta"])
    pasta.mkdir(parents=True, exist_ok=True)
    salvos, exe = [], cfg["execucao"]
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=not exe["mostrar_navegador"], **(navegador or {}))
        try:
            for dia in dias:
                for tentativa in range(1, exe["tentativas"] + 1):
                    contexto = browser.new_context(accept_downloads=True, locale="pt-BR", **(preparar or {}))
                    page = contexto.new_page()
                    page.set_default_timeout(20_000)
                    try:
                        entrar(page, cfg["sistema"]["url"], cfg["sistema"]["usuario"], senha)
                        salvos.append(baixar(page, dia, pasta))
                        break
                    except (FalhaTemporaria, FalhaDefinitiva, ErroNavegador) as erro:
                        log.warning("Tentativa %s de %s falhou: %s", tentativa, exe["tentativas"], str(erro).splitlines()[0])
                        if isinstance(erro, FalhaDefinitiva) or tentativa == exe["tentativas"]:
                            tela = _fotografar(page, pasta.parent / "alertas", dia)
                            raise FalhaDefinitiva(f"Relatório de {dia:%d/%m/%Y} não foi baixado. {erro}") from _com_tela(erro, tela)
                    finally:
                        contexto.close()
                    dormir(exe["espera_segundos"] * 2 ** (tentativa - 1))
        finally:
            browser.close()
    return salvos


def _fotografar(page: Page, pasta: Path, dia: date) -> Path | None:
    try:
        pasta.mkdir(parents=True, exist_ok=True)
        tela = pasta / f"tela_{dia:%Y-%m-%d}.png"
        page.screenshot(path=tela)
        return tela
    except ErroNavegador:
        return None


def _com_tela(erro: Exception, tela: Path | None) -> Exception:
    erro.tela = tela
    return erro


def rodar(cfg: dict, senha: str, dia: date | None = None, **opcoes) -> int:
    pasta = Path(cfg["relatorio"]["pasta"])
    dias = [dia] if dia else dias_pendentes(
        pasta, dia_fechado(datetime.now(), cfg["relatorio"]["hora_virada"]), cfg["relatorio"]["dias_para_recuperar"])
    if not dias:
        log.info("Nada a fazer: os relatórios já estão na pasta.")
        return 0
    try:
        executar(cfg, senha, dias, **opcoes)
        log.info("Concluído")
        return 0
    except Exception as erro:  # qualquer falha precisa virar aviso, nunca silêncio
        senha_email = cofre.ler(cfg["alerta"]["remetente"]) if cfg["alerta"]["servidor"] else None
        avisar("Robô de vendas: precisa de atenção", str(erro), cfg["alerta"], pasta.parent / "alertas",
               getattr(erro.__cause__, "tela", None), senha_email)
        log.error("Alerta gerado: %s", erro)
        return 1


def main() -> int:
    args = argparse.ArgumentParser(description="Baixa o relatório de vendas do dia anterior.")
    args.add_argument("--data", type=date.fromisoformat, help="AAAA-MM-DD")
    args.add_argument("--config", default="config.toml")
    op = args.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(message)s", datefmt="%d/%m/%Y %H:%M:%S",
                        handlers=[logging.StreamHandler(), logging.FileHandler("robo.log", encoding="utf-8")])
    cfg = tomllib.loads(Path(op.config).read_text(encoding="utf-8"))
    return rodar(cfg, cofre.ler(cfg["sistema"]["usuario"]), op.data)


if __name__ == "__main__":
    sys.exit(main())
