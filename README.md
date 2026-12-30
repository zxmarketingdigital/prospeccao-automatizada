# Prospecção Automatizada com Claude Code e Codex

Uma máquina de prospecção rodando sozinha: o APIFY busca leads do seu nicho no Google Maps, um dashboard mostra o score e a temperatura de cada lead, e os disparos saem automáticos — WhatsApp (30/dia, com rate-limiter anti-bloqueio) e e-mail (200/dia) numa sequência de 7 dias, tudo disparando sozinho às 8h toda manhã.

## Antes de começar

- Claude Code ou Codex instalado (o setup funciona igual nos dois)
- GitHub CLI (`gh`)
- Python 3.9+
- Mac, Windows ou Linux (o agendamento diário é configurado automaticamente pro seu sistema: LaunchAgent no Mac, Agendador de Tarefas no Windows; no Linux o setup te entrega o comando de cron pronto pra copiar)
- Docker (Docker Desktop no Mac e no Windows, Docker Engine no Linux): usado para instalar a Evolution API, a ponte do WhatsApp. Se faltar, a Etapa 3 mostra o passo a passo
- Contas e chaves que o próprio setup te ensina a criar no caminho: APIFY (busca de leads) e Resend (e-mail). O WhatsApp conecta por QR Code, sem chave externa

## Instalação

```bash
gh repo clone zxmarketingdigital/prospeccao-automatizada
cd prospeccao-automatizada
claude    # Claude Code (lê o CLAUDE.md)
codex     # ou Codex (lê o AGENTS.md)
```

Ao abrir, a ferramenta vai aguardar você digitar **`INICIAR SETUP`** para começar.

A partir daí o setup é guiado — 9 etapas, cada uma com explicação, execução e validação. Você não precisa digitar nenhum comando no terminal.

## O que o setup instala

- **Motor de prospecção** que busca e qualifica leads
- **Scraper APIFY** do Google Maps por nicho, no Brasil ou fora (Portugal, Angola, Espanha, Estados Unidos e outros): você escolhe o país na Etapa 1
- **Evolution API** no seu computador, com seu WhatsApp conectado por QR Code
- **Rate-limiter anti-bloqueio** (30 WhatsApp/dia, 200 e-mails/dia)
- **Gerador de mensagens personalizadas** por segmento
- **Dashboard** com score e temperatura de cada lead
- **Automação diária às 8h**
- **Detecção de resposta**: quem responde no WhatsApp sai da sequência e não recebe follow-up (resposta por e-mail você marca com `--mark-responded`)
- **Link da sua agenda** (opcional) nas mensagens de abordagem
- **Banco dos prospects** + 7 templates por sequência

## Comandos do dia a dia

| Comando | O que faz |
|---|---|
| `/prospectar` | Busca leads novos e dispara agora |
| `/leads` | Abre o dashboard de prospecção |
| `/pausar-prospeccao` | Pausa a automação diária |
| `/retomar-prospeccao` | Retoma a automação diária |

No Codex, que não tem esses atalhos, rode o comando equivalente: `python3 ~/.operacao-ia/scripts/prospecting_engine.py --search --limit 20` e depois `... --send --limit 20` (prospectar), `... --dashboard` (leads).

## Quem respondeu sai da sequência

Antes de cada follow-up o motor consulta a sua Evolution API: se o lead mandou mensagem depois do primeiro contato, ele é marcado como `respondeu` e não recebe mais nada. A rotina diária (`--daily`) faz essa conferência sozinha; para fazer na hora:

```bash
python3 ~/.operacao-ia/scripts/prospecting_engine.py --check-replies            # confere e marca
python3 ~/.operacao-ia/scripts/prospecting_engine.py --check-replies --dry-run  # só mostra, não grava
python3 ~/.operacao-ia/scripts/prospecting_engine.py --mark-responded 5585999990000  # marcar à mão (com o código do país)
```

Na dúvida o motor não envia: se a Evolution estiver fora do ar na hora, o follow-up daquele lead espera a próxima rodada. Sem a Evolution configurada (só e-mail), o motor avisa e você marca quem respondeu com `--mark-responded`. A conferência vê respostas que chegam pelo número do próprio WhatsApp conectado; contatos que o WhatsApp esconde atrás de um identificador sem telefone (`@lid`) precisam ser marcados à mão.

## Link da sua agenda (opcional)

Informe o link do seu Google Calendar, Cal.com ou similar na Etapa 1 (pergunta opcional), ou depois no `~/.operacao-ia/config/config.json`:

```json
{ "link_agenda": "https://cal.com/seu-nome/30min" }
```

(também vale a variável de ambiente `LINK_AGENDA`). As mensagens padrão de abordagem e follow-up (dias 1, 4 e 6) trazem um convite para marcar horário com o seu link. Em templates seus, use `{{link_agenda}}` no fim de uma frase só dele. Se o link estiver vazio ou inválido, essa frase some por inteiro: a mensagem nunca sai com link quebrado.

## Estrutura

```
prospeccao-automatizada/
├── CLAUDE.md          Roteiro que o Claude Code segue durante o setup
├── AGENTS.md          O mesmo roteiro para o Codex
├── setup/             Os scripts das etapas do setup (inclui o instalador da Evolution API)
├── scripts/           Motor de prospecção, scraper, rate limiter, gerador de copy
├── skills/            As 4 skills do dia a dia
├── tests/             Testes que rodam sem rede (`python3 tests/test_resposta_agenda.py`)
├── sql/               Schema opcional para sincronizar os prospects na nuvem
└── docs/              Visão geral do sistema
```

Tudo o que o setup gera fica em `~/.operacao-ia/` — configurações, leads, templates, dashboard e logs.

---

Ao final você tem uma máquina de prospecção no piloto automático — enchendo a sua agenda de conversas qualificadas todo dia, sem prospectar na mão.
