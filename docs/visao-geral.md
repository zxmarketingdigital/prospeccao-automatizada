# Prospeccao Automatizada — Visao Geral do Sistema

## O que faz

Prospecta automaticamente empresas locais pelo Google Maps via APIFY,
pontua os leads por relevancia, gera copies personalizadas e dispara
sequencias de mensagens por WhatsApp e email respeitando limites diarios.

---

## Como funciona

    APIFY Scraper
      |
      v
    Score & Filtro         (pontua por segmento, localizacao, dados)
      |
      v
    Copy Generator         (gera mensagem personalizada por lead)
      |
      v
    Conferencia de resposta (Evolution: quem respondeu sai da sequencia)
      |
      v
    Rate Limiter           (controla limite diario: 30 WA / 200 email)
      |
      v
    Dispatcher
      |-- Evolution API -> WhatsApp
      |-- Resend API    -> Email

---

## Fluxo diario automatizado

    08:00  O agendador aciona prospecting_engine.py --daily
           1. busca novos leads e pontua
           2. confere na Evolution quem respondeu (marca 'respondeu', para a sequencia)
           3. gera as copies (com {{link_agenda}} se configurado) e dispara dentro do rate limit
           4. atualiza o dashboard HTML
           5. registra o log em ~/.operacao-ia/logs/prospecting/

Quem respondeu nunca recebe follow-up. Na duvida (Evolution fora do ar) o follow-up
daquele lead espera a proxima rodada. Comandos manuais: --check-replies, --mark-responded.
Link de agenda opcional: campo link_agenda (config.json ou perfil) ou variavel LINK_AGENDA;
vazio/invalido => a frase com {{link_agenda}} some.

---

## Arquivos principais

| Arquivo                                          | Papel                          |
|--------------------------------------------------|--------------------------------|
| ~/.operacao-ia/scripts/prospecting_engine.py    | Motor principal (orquestra)    |
| ~/.operacao-ia/scripts/apify_scraper.py         | Coleta leads via APIFY         |
| ~/.operacao-ia/scripts/rate_limiter.py          | Controle de limites de disparo |
| ~/.operacao-ia/scripts/copy_generator.py        | Geracao de copies              |
| ~/.operacao-ia/data/prospects.db                | Banco SQLite de prospects      |
| ~/.operacao-ia/data/rate_limits.json            | Contadores diarios             |
| ~/.operacao-ia/prospecting/templates/*.json     | Sequencias de 7 mensagens      |
| ~/.operacao-ia/prospecting/dashboards/*.html    | Dashboard de acompanhamento    |
| ~/.operacao-ia/config/prospecting_profile.json  | Perfil: agencia, segmentos     |
| ~/.operacao-ia/config/config.json               | Chaves de API e configuracoes  |
