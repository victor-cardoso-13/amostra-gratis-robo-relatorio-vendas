# Robô de relatório de vendas para restaurante

Todo dia, no horário marcado, o robô entra no sistema, gera o relatório de vendas do dia anterior, **confere o arquivo** e salva na pasta sincronizada como `Vendas_AAAA-MM-DD.xlsx`. Se algo falhar, ele avisa.

![Demonstração do robô](docs/demonstracao.gif)

[Ver em vídeo (37 segundos)](docs/demonstracao.mp4)

> **Isto é uma amostra.** O sistema do vídeo, "Comandaria", é fictício e foi criado só para esta demonstração, assim como os dados. Não tem relação com nenhum produto real. Num projeto de verdade, os passos de tela são adaptados ao sistema do cliente.

## O que ele resolve

| Situação | O que o robô faz |
|---|---|
| Dia normal | Baixa, confere data e total com a tela, renomeia e salva |
| Sistema fora do ar | Tenta 3 vezes, com espera crescente, e depois avisa |
| Senha trocada | Para na primeira tentativa, para não bloquear o usuário, e avisa |
| Arquivo com a data errada ou total diferente | Não salva e avisa |
| Dia sem vendas | Avisa, para alguém confirmar se a casa abriu |
| Computador ficou desligado | Na próxima execução, busca os dias que faltaram |
| Venda depois da meia-noite | Conta no dia anterior, até a hora de virada configurada |

O aviso é gravado em arquivo e pode ir por e-mail, com uma imagem da tela no momento do erro.

## Senha

Fica no Gerenciador de Credenciais do Windows, protegida pelo usuário do computador. Não aparece no código, na configuração, no log nem no alerta. A senha que está em `sistema_ficticio/` é de mentira e só abre a demonstração.

## Testar no seu computador

Precisa do Python 3.11 ou mais novo.

```bash
pip install -r requirements.txt
playwright install chromium
python demo.py --ver                  # dia normal, com o navegador visível
python demo.py --falha senha_trocada  # também: fora_do_ar, sem_vendas, data_errada
python -m pytest                      # 9 testes
```

Os arquivos aparecem em `saida/` e os avisos em `alertas/`. Para repetir a demonstração, apague a pasta `saida/`.

## Uso real no Windows

1. Copie `robo/config.exemplo.toml` para `config.toml` e ajuste endereço, usuário e pasta do Google Drive.
2. Guarde a senha: `python -m robo.cofre`
3. Agende: `.\agendamento\agendar.ps1 -Hora 06:30`

## Limites desta amostra

- Funciona com sistema que abre no navegador. Se o sistema for um programa instalado no Windows, a parte de tela é feita com Power Automate Desktop ou outra ferramenta para janelas. Conferência, nomes, repetição e alertas seguem a mesma lógica.
- O robô e os testes foram executados em Linux. O agendamento e o cofre do Windows precisam ser validados no computador do cliente.
- Se o sistema mudar de tela, o robô precisa de ajuste. Ele avisa quando não encontra o que espera.
