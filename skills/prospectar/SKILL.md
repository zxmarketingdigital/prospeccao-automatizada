---
name: prospectar
description: "Busca novos leads e executa disparos. Use quando o aluno digitar /prospectar"
model: haiku
effort: low
---

# /prospectar

Executa busca de novos leads via APIFY e dispara mensagens (WhatsApp + Email).

## Execucao

Use o Python do sistema: `python` no Windows, `python3` no macOS/Linux.
No Windows, defina `PYTHONUTF8=1` para evitar erro de acentuacao no console.

Rode os dois, nesta ordem (o motor nao aceita as duas flags juntas):

```bash
# macOS / Linux
python3 ~/.operacao-ia/scripts/prospecting_engine.py --search
python3 ~/.operacao-ia/scripts/prospecting_engine.py --send

# Windows (Git Bash)
PYTHONUTF8=1 python ~/.operacao-ia/scripts/prospecting_engine.py --search
PYTHONUTF8=1 python ~/.operacao-ia/scripts/prospecting_engine.py --send
```

Sem `--limit`, usa a quantidade de leads por rodada definida no perfil
(`leads_per_batch` em `~/.operacao-ia/config/prospecting_profile.json`), dividida entre
os segmentos do perfil.

## O que acontece

1. APIFY busca leads de cada segmento do perfil e descarta os de fora do estado (no Brasil) ou do pais escolhido (quantidade: `leads_per_batch` do perfil)
2. Copy personalizada e gerada para cada lead (com o link da agenda, se estiver configurado)
3. Mensagens enviadas via WhatsApp e Email com rate limiter ativo
4. Resultados registrados no banco de dados (prospects.db)
5. Dashboard atualizado automaticamente

## Observacoes

- Antes de cada follow-up o motor confere se o lead respondeu; quem respondeu nao recebe mais nada
- Link da agenda (opcional): campo `link_agenda` no `~/.operacao-ia/config/config.json`; vazio => a frase do link some
- Use `--limit N` para controlar quantos leads sao processados
- O rate limiter garante intervalos seguros entre disparos
- Para apenas buscar sem disparar: `--search`
- Para apenas disparar leads ja buscados: `--send`
- Para simular sem enviar: `--dry-run`
