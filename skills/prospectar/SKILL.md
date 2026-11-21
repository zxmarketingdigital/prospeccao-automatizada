---
name: prospectar
description: "Busca novos leads e executa disparos. Use quando o aluno digitar /prospectar"
model: haiku
effort: low
---

# /prospectar

Executa busca de novos leads via APIFY e dispara mensagens (WhatsApp + Email).

## Execucao

Rode os dois, nesta ordem (o motor nao aceita as duas flags juntas):

```bash
python3 ~/.operacao-ia/scripts/prospecting_engine.py --search --limit 20
python3 ~/.operacao-ia/scripts/prospecting_engine.py --send --limit 20
```

## O que acontece

1. APIFY busca leads qualificados no mercado (limite: 20 por execucao)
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
