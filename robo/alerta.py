"""Avisa quando algo dá errado: sempre grava em arquivo e, se configurado, envia e-mail."""
import smtplib
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path


def avisar(titulo: str, texto: str, cfg: dict, pasta: Path, tela: Path | None = None, senha: str | None = None) -> Path:
    pasta.mkdir(parents=True, exist_ok=True)
    arquivo = pasta / f"ALERTA_{datetime.now():%Y-%m-%d_%H%M%S}.txt"
    arquivo.write_text(f"{titulo}\n\n{texto}\n", encoding="utf-8")
    if cfg.get("servidor"):
        msg = EmailMessage()
        msg["Subject"], msg["From"], msg["To"] = titulo, cfg["remetente"], cfg["destinatario"]
        msg.set_content(texto)
        if tela and tela.exists():
            msg.add_attachment(tela.read_bytes(), maintype="image", subtype="png", filename=tela.name)
        with smtplib.SMTP(cfg["servidor"], cfg["porta"], timeout=30) as smtp:
            if senha:
                smtp.starttls()
                smtp.login(cfg["remetente"], senha)
            smtp.send_message(msg)
    return arquivo
