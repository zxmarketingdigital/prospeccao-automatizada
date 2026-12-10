---
name: pausar-prospeccao
description: "Pausa a automacao diaria de prospeccao. Use quando o aluno digitar /pausar-prospeccao"
model: haiku
effort: low
---

# /pausar-prospeccao

Pausa a automacao diaria de prospeccao (busca + disparos automaticos).

## Execucao

### macOS

```bash
launchctl unload ~/Library/LaunchAgents/com.operacao-ia.prospecting-daily.plist
launchctl unload ~/Library/LaunchAgents/com.operacao-ia.prospecting-dashboard-refresh.plist
```

### Windows

Desativa (nao apaga) as tarefas, mantendo todas as configuracoes:

```bash
schtasks //change //tn "OperacaoIA-Prospecting-Daily" //disable
schtasks //change //tn "OperacaoIA-Dashboard-Refresh" //disable
```

(No Git Bash as barras dos parametros sao duplas `//`; no cmd/PowerShell use `/`.)

Para confirmar: `schtasks //query //tn "OperacaoIA-Prospecting-Daily"` deve mostrar "Desabilitado"/"Disabled".

## O que acontece

- A automacao diaria das 08:00 e suspensa
- O refresh do dashboard de 30 em 30 minutos tambem e pausado
- Nenhum lead novo sera buscado ou contatado enquanto pausado
- Os dados existentes no banco sao preservados

## Observacoes

- Use `/retomar-prospeccao` para reativar a automacao
- Voce ainda pode executar o motor manualmente a qualquer momento:
  `python3 ~/.operacao-ia/scripts/prospecting_engine.py --daily`
- Util quando voce vai viajar ou quer pausar os disparos temporariamente
