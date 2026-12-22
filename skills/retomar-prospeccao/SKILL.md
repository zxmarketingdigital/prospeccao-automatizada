---
name: retomar-prospeccao
description: "Retoma a automacao diaria de prospeccao. Use quando o aluno digitar /retomar-prospeccao"
model: haiku
effort: low
---

# /retomar-prospeccao

Reativa a automacao diaria de prospeccao apos uma pausa.

## Execucao

### macOS

```bash
launchctl load ~/Library/LaunchAgents/com.operacao-ia.prospecting-daily.plist
launchctl load ~/Library/LaunchAgents/com.operacao-ia.prospecting-dashboard-refresh.plist
```

### Windows

```bash
schtasks //change //tn "OperacaoIA-Prospecting-Daily" //enable
schtasks //change //tn "OperacaoIA-Dashboard-Refresh" //enable
```

(No Git Bash as barras dos parametros sao duplas `//`; no cmd/PowerShell use `/`.)

Se a tarefa nao existir (erro "nao foi possivel encontrar"), recrie rodando o setup da
automacao a partir da pasta do repositorio:
`PYTHONUTF8=1 python setup/setup_automation.py`

### Linux

Tira o `#PAUSADO` das linhas da prospeccao no cron, sem mexer no resto. Guarda uma copia em `~/.operacao-ia/crontab-antes-de-retomar.txt`:

```bash
crontab -l > ~/.operacao-ia/crontab-antes-de-retomar.txt && \
  sed -E '/prospecting_engine\.py --(daily|dashboard)( |$)/s/^#PAUSADO //' ~/.operacao-ia/crontab-antes-de-retomar.txt | crontab -
```

Se `crontab -l` nao mostrar nenhuma linha com `prospecting_engine.py`, o agendamento ainda nao foi criado: rode
`python3 setup/setup_automation.py` na pasta do repositorio e cole no `crontab -e` as duas linhas que ele mostrar.

## O que acontece

- A automacao diaria das 08:00 e reativada
- O refresh do dashboard de 30 em 30 minutos volta a funcionar
- Na proxima execucao agendada (ou assim que o PC ligar, se estiver desligado as 08:00), o motor busca novos leads e dispara
- Tudo funciona como antes da pausa

## Verificar se esta ativo

### macOS

```bash
launchctl list | grep operacao-ia
```

### Windows

```cmd
schtasks /query /tn "OperacaoIA-Prospecting-Daily"
```

### Linux

```bash
crontab -l | grep prospecting_engine
```

As linhas nao podem comecar com `#`.

## Observacoes

- Use `/pausar-prospeccao` para suspender a automacao novamente
- Se os plists nao existirem (macOS), re-execute: `python3 prospeccao-automatizada/setup/setup_automation.py`
- Para executar imediatamente sem esperar o horario agendado:
  `python3 ~/.operacao-ia/scripts/prospecting_engine.py --daily`
