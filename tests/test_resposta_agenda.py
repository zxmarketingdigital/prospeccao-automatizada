#!/usr/bin/env python3
"""
Teste de regressao — resposta do lead (B1) e link de agenda (B2).

B1: quem responde pelo WhatsApp (Evolution) e' marcado como 'respondeu' e sai da
    sequencia. Nunca recebe follow-up. Na duvida (Evolution fora do ar), nao envia.
B2: {{link_agenda}} so' vira link quando o aluno configurou um link valido;
    vazio/invalido => a frase some e o texto fica igual ao original.

Roda sem rede (a Evolution e a Resend sao simuladas) e sem tocar no HOME real:

    python3 tests/test_resposta_agenda.py
"""

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

# HOME descartavel ANTES de importar o motor: lib.py resolve ~/.operacao-ia no import.
_HOME = tempfile.mkdtemp(prefix="prosp-test-home-")
for _var in ("HOME", "USERPROFILE"):
    os.environ[_var] = _HOME
os.environ.pop("LINK_AGENDA", None)
sys.path.insert(0, str(REPO / "scripts"))

falhas = []


def check(nome, condicao, detalhe=""):
    marca = "OK  " if condicao else "FALHA"
    print(f"  {marca} {nome}{(' — ' + detalhe) if detalhe else ''}")
    if not condicao:
        falhas.append(nome)
        if os.environ.get("PYTEST_CURRENT_TEST"):
            # sob pytest, verificacao que falha tem que reprovar o teste (senao a suite fica cega)
            raise AssertionError(f"{nome} {detalhe}".strip())


# ---------------------------------------------------------------------------
# Ambiente simulado
# ---------------------------------------------------------------------------

EVO_CFG = {"evolution_api_url": "http://evo.local", "evolution_instance": "inst", "evolution_api_key": "k"}


class Rede:
    """Substitui engine._http_post: registra chamadas e devolve o roteiro de cada telefone."""

    def __init__(self):
        self.respostas = {}   # digitos do JID -> lista de registros (mensagens) ou int (status HTTP de erro)
        self.enviados = []    # (numero, texto) de sendText
        self.emails = []      # payloads da Resend
        self.consultas = []   # digitos consultados em findMessages

    def __call__(self, url, payload, headers):
        if "/chat/findMessages/" in url:
            if getattr(self, "find_handler", None):
                return self.find_handler(payload)
            jid = payload["where"]["key"]["remoteJid"]
            digitos = jid.split("@")[0]
            self.consultas.append(digitos)
            val = self.respostas.get(digitos, [])
            if isinstance(val, int):
                return val, {"error": "simulado"}
            return 200, {"messages": {"total": len(val), "pages": 1, "currentPage": 1, "records": val}}
        if "/message/sendText/" in url:
            self.enviados.append((payload["number"], payload["text"]))
            return 201, {"ok": True}
        if "resend.com" in url:
            self.emails.append(payload)
            return 200, {"id": "x"}
        raise AssertionError(f"chamada de rede inesperada: {url}")


def _ts(dias_atras=0.0):
    return (datetime.now() - timedelta(days=dias_atras)).replace(microsecond=0)


def _msg(numero, de_mim=False, dias_atras=1.0, jid_sufixo="@s.whatsapp.net"):
    return {
        "key": {"remoteJid": f"{numero}{jid_sufixo}", "fromMe": de_mim, "id": "ABC"},
        "messageTimestamp": int(_ts(dias_atras).timestamp()),
        "message": {"conversation": "oi"},
    }


def _novo_motor():
    import prospecting_engine as eng
    rede = Rede()
    eng._http_post = rede
    eng.can_send = lambda **_k: True
    eng.record_send = lambda **_k: None
    eng.get_delay = lambda **_k: 0
    eng.time.sleep = lambda *_a: None
    eng.open_in_browser = lambda *_a, **_k: None
    return eng, rede


def _limpar_banco(eng):
    if eng.PROSPECTS_DB_PATH.exists():
        eng.PROSPECTS_DB_PATH.unlink()
    for ext in ("-wal", "-shm"):
        p = Path(str(eng.PROSPECTS_DB_PATH) + ext)
        if p.exists():
            p.unlink()


def _inserir(eng, nome, phone, step=1, email="", channel="whatsapp", responded=0, status=None, enviado_ha=2.0):
    conn = eng._get_conn()
    cols = {"business_name": nome, "phone": phone, "email": email, "segment": "geral",
            "location": "Fortaleza", "score": 7.0, "price": "R$3.990", "channel": channel,
            "current_step": step, "responded": responded}
    if step >= 1:
        ts = _ts(enviado_ha).isoformat(timespec="seconds")
        cols["step1_sent_at"] = ts
        cols["last_sent_at"] = ts
    cols["status"] = status or ("Em Sequencia" if step >= 1 else "novo")
    nomes = ",".join(cols)
    marcas = ",".join("?" for _ in cols)
    conn.execute(f"INSERT INTO prospects ({nomes}) VALUES ({marcas})", tuple(cols.values()))
    conn.commit()
    conn.close()


def _linha(eng, phone):
    conn = eng._get_conn()
    row = conn.execute("SELECT * FROM prospects WHERE phone = ?", (phone,)).fetchone()
    conn.close()
    return row


def _calado(fn, *a, **k):
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*a, **k)


# ---------------------------------------------------------------------------
# B1 — resposta do lead
# ---------------------------------------------------------------------------

def test_b1_detecta_resposta_e_para_sequencia():
    print("\nB1 — detectar resposta e parar a sequencia:")
    eng, rede = _novo_motor()
    _limpar_banco(eng)
    _inserir(eng, "Respondeu SA", "5585999990001")
    _inserir(eng, "Silencio SA", "5585999990002")
    _inserir(eng, "Antes do contato SA", "5585999990003")
    _inserir(eng, "So eu falei SA", "5585999990004")
    _inserir(eng, "Outro chat SA", "5585999990005")
    _inserir(eng, "Grupo SA", "5585999990006")
    rede.respostas = {
        "5585999990001": [_msg("5585999990001", de_mim=False, dias_atras=1)],
        "5585999990003": [_msg("5585999990003", de_mim=False, dias_atras=30)],   # antes do 1o envio
        "5585999990004": [_msg("5585999990004", de_mim=True, dias_atras=1)],     # fui eu quem falou
        # servidor que ignora o filtro e devolve mensagem de OUTRO numero:
        "5585999990005": [_msg("5585999990099", de_mim=False, dias_atras=1)],
        "5585999990006": [_msg("5585999990006", de_mim=False, dias_atras=1, jid_sufixo="@g.us")],
    }

    novos = _calado(eng.action_check_replies, EVO_CFG, True)
    check("dry-run acha o respondedor mas nao grava", novos == 1 and _linha(eng, "5585999990001")["responded"] == 0)

    novos = _calado(eng.action_check_replies, EVO_CFG, False)
    check("check-replies nao envia nada (so grava no banco local)", rede.enviados == [] and rede.emails == [])
    a = _linha(eng, "5585999990001")
    check("quem respondeu vira 'respondeu' (responded=1)", novos == 1 and a["responded"] == 1 and a["status"] == "respondeu")
    check("responded_at preenchido", bool(a["responded_at"]))
    check("quem nao respondeu continua na sequencia", _linha(eng, "5585999990002")["responded"] == 0)
    check("mensagem anterior ao 1o contato nao conta", _linha(eng, "5585999990003")["responded"] == 0)
    check("mensagem enviada por mim nao conta", _linha(eng, "5585999990004")["responded"] == 0)
    check("mensagem de outro numero (filtro ignorado pelo servidor) nao conta", _linha(eng, "5585999990005")["responded"] == 0)
    check("mensagem de grupo nao conta", _linha(eng, "5585999990006")["responded"] == 0)

    pendentes = {r["phone"] for r in eng._get_pending_prospects(eng._get_conn(), 50)}
    check("respondedor sai da fila de envio", "5585999990001" not in pendentes and "5585999990002" in pendentes)


def test_b1_nunca_envia_follow_up_para_quem_respondeu():
    print("\nB1 — nunca mandar follow-up para quem respondeu:")
    eng, rede = _novo_motor()
    _limpar_banco(eng)
    _inserir(eng, "Respondeu SA", "5585999990001")      # ainda 'Em Sequencia' no banco
    _inserir(eng, "Silencio SA", "5585999990002")
    _inserir(eng, "Ja marcado SA", "5585999990007", responded=1, status="respondeu")
    rede.respostas = {"5585999990001": [_msg("5585999990001", dias_atras=1)]}

    _calado(eng.action_send, EVO_CFG, False, 20)
    destinos = [n for n, _t in rede.enviados]
    check("follow-up NAO vai para quem respondeu", "5585999990001" not in destinos)
    check("follow-up vai para quem nao respondeu", "5585999990002" in destinos)
    check("lead ja marcado como respondeu nem e' consultado", "5585999990007" not in rede.consultas
          and "5585999990007" not in destinos)
    a = _linha(eng, "5585999990001")
    check("o envio detectou e gravou a resposta", a["responded"] == 1 and a["status"] == "respondeu")
    check("step do respondedor nao avancou", a["current_step"] == 1)
    check("step de quem nao respondeu avancou", _linha(eng, "5585999990002")["current_step"] == 2)


def test_b1_na_duvida_nao_envia():
    print("\nB1 — Evolution fora do ar: na duvida, nao envia follow-up:")
    eng, rede = _novo_motor()
    _limpar_banco(eng)
    _inserir(eng, "Duvida SA", "5585999990008")
    rede.respostas = {"5585999990008": 500}
    _calado(eng.action_send, EVO_CFG, False, 20)
    check("nenhuma mensagem enviada", rede.enviados == [])
    check("step nao avancou", _linha(eng, "5585999990008")["current_step"] == 1)
    check("lead nao foi marcado como respondeu", _linha(eng, "5585999990008")["responded"] == 0)


def test_b1_duvida_por_falha_de_transporte_paginacao_e_grupo():
    print("\nB1 — timeout, historico longo e grupo: na duvida, nao envia:")
    eng, rede = _novo_motor()
    _limpar_banco(eng)
    _inserir(eng, "Timeout SA", "5585999990011")

    # _http_post real converte timeout/conexao recusada em status 0
    rede.find_handler = lambda _payload: (0, {"error": "timeout simulado"})
    try:
        _calado(eng.action_send, EVO_CFG, False, 20)
        ok = True
    except Exception:
        ok = False
    check("excecao de rede na checagem nao derruba o envio", ok)
    check("timeout: nada enviado, step igual, nao marcado", rede.enviados == []
          and _linha(eng, "5585999990011")["current_step"] == 1 and _linha(eng, "5585999990011")["responded"] == 0)

    # historico maior que o limite de paginas, sem achar o lead: nao da' para afirmar "nao respondeu"
    def _muitas_paginas(payload):
        pg = payload["page"]
        return 200, {"messages": {"total": 9999, "pages": 99, "currentPage": pg,
                                  "records": [_msg("5585999990099", dias_atras=1)]}}
    rede.find_handler = _muitas_paginas
    _calado(eng.action_send, EVO_CFG, False, 20)
    check("paginacao estourou: follow-up nao sai", rede.enviados == [] and _linha(eng, "5585999990011")["current_step"] == 1)

    # lista simples cheia (possivelmente cortada pelo servidor) sem o lead dentro
    rede.find_handler = lambda _p: (200, [_msg("5585999990099", dias_atras=1) for _ in range(eng.REPLY_PAGE_SIZE)])
    _calado(eng.action_send, EVO_CFG, False, 20)
    check("lista cheia sem paginacao: follow-up nao sai", rede.enviados == [])

    # paginacao invalida vira "nao deu para saber", nao excecao
    rede.find_handler = lambda _p: (200, {"messages": {"records": [], "currentPage": "x", "pages": "y"}})
    _calado(eng.action_send, EVO_CFG, False, 20)
    check("paginacao invalida: follow-up nao sai", rede.enviados == [])

    # resposta vazia/estranha, pagina vazia no meio do caminho: nao da' para afirmar "nao respondeu"
    for corpo in ({}, {"messages": {}}):
        rede.find_handler = lambda _p, c=corpo: (200, c)
        _calado(eng.action_send, EVO_CFG, False, 20)
        check(f"resposta vazia {corpo!r}: follow-up nao sai", rede.enviados == [])
    rede.find_handler = lambda p: (200, {"messages": {"total": 30, "pages": 3, "currentPage": p["page"], "records": []}})
    _calado(eng.action_send, EVO_CFG, False, 20)
    check("pagina vazia antes do fim: follow-up nao sai", rede.enviados == [])

    # horario ilegivel de mensagem recebida do numero conta como resposta (formato Long do protobuf funciona)
    ilegivel = _msg("5585999990011", dias_atras=1)
    ilegivel["messageTimestamp"] = "??"
    rede.find_handler = lambda _p: (200, {"messages": {"total": 1, "pages": 1, "currentPage": 1, "records": [ilegivel]}})
    _calado(eng.action_check_replies, EVO_CFG, True)
    _calado(eng.action_send, EVO_CFG, False, 20)
    check("horario ilegivel: follow-up nao sai e o lead vira 'respondeu'", rede.enviados == []
          and _linha(eng, "5585999990011")["responded"] == 1 and _linha(eng, "5585999990011")["current_step"] == 1)
    conn = eng._get_conn()
    conn.execute("UPDATE prospects SET responded = 0, status = 'Em Sequencia' WHERE phone = '5585999990011'")
    conn.commit()
    conn.close()
    long_ts = _msg("5585999990011", dias_atras=1)
    long_ts["messageTimestamp"] = {"low": int(_ts(1).timestamp()), "high": 0, "unsigned": False}
    check("timestamp no formato Long e' lido", eng._is_inbound_from(long_ts, {"5585999990011"}, _ts(2).timestamp()))

    # servidor que nao avanca a pagina (currentPage fixo) nao pode prender o motor num loop
    chamadas = []
    def _preso(p):
        chamadas.append(p["page"])
        return 200, {"messages": {"total": 150, "pages": 3, "currentPage": 1,
                                  "records": [_msg("5585999990099", dias_atras=1) for _ in range(50)]}}
    rede.find_handler = _preso
    _calado(eng.action_send, EVO_CFG, False, 20)
    check("pagina que nao avanca: termina, sem follow-up", rede.enviados == [] and len(chamadas) <= 4)

    # lead de canal e-mail COM telefone e Evolution configurada: respondeu no WhatsApp => e-mail nao sai
    _inserir(eng, "Email com fone SA", "5585999990013", email="x@example.com", channel="email")
    rede.find_handler = lambda p: (200, {"messages": {"total": 1, "pages": 1, "currentPage": 1,
                                                       "records": [_msg("5585999990013", dias_atras=1)]}}) \
        if "5585999990013" in p["where"]["key"]["remoteJid"] else (200, {"messages": {"records": []}})
    _calado(eng.action_send, {**EVO_CFG, "resend_api_key": "example-resend-key"}, False, 20)
    check("canal e-mail com telefone: quem respondeu no WhatsApp nao recebe e-mail",
          rede.emails == [] and _linha(eng, "5585999990013")["responded"] == 1)

    # mensagem de grupo com o numero do lead em senderPn nao e' resposta individual
    grupo = _msg("5585999990011", dias_atras=1, jid_sufixo="@g.us")
    grupo["key"]["remoteJid"] = "120363000000000000@g.us"
    grupo["key"]["senderPn"] = "5585999990011@s.whatsapp.net"
    rede.find_handler = lambda _p: (200, {"messages": {"total": 1, "pages": 1, "currentPage": 1, "records": [grupo]}})
    _calado(eng.action_check_replies, EVO_CFG, False)
    check("mensagem de grupo (senderPn) nao marca respondeu", _linha(eng, "5585999990011")["responded"] == 0)

    # telefone gravado com mascara e' encontrado na hora de marcar
    _inserir(eng, "Mascara SA", "+55 (85) 99999-0012")
    rede.find_handler = lambda p: (200, {"messages": {"total": 1, "pages": 1, "currentPage": 1,
                                                       "records": [_msg("5585999990012", dias_atras=1)]}}) \
        if "5585999990012" in p["where"]["key"]["remoteJid"] else (200, {"messages": {"records": []}})
    _calado(eng.action_check_replies, EVO_CFG, False)
    check("telefone com mascara no banco tambem e' marcado", _linha(eng, "+55 (85) 99999-0012")["responded"] == 1)


def test_b1_primeiro_contato_nao_depende_da_evolution_para_checar():
    print("\nB1 — primeiro contato e Evolution nao configurada:")
    eng, rede = _novo_motor()
    _limpar_banco(eng)
    _inserir(eng, "Novo SA", "5585999990009", step=0)
    _calado(eng.action_send, EVO_CFG, False, 20)
    check("1o contato nao consulta respostas (ninguem respondeu ainda)", rede.consultas == [])
    check("1o contato e' enviado", [n for n, _ in rede.enviados] == ["5585999990009"])

    # aluno so' com e-mail (sem Evolution): nada e' bloqueado
    _limpar_banco(eng)
    rede.enviados.clear()
    _inserir(eng, "Email SA", "5585999990010", step=1, email="a@b.com", channel="email")
    cfg_email = {"resend_api_key": "re_x", "resend_from": "onboarding@resend.dev"}
    _calado(eng.action_send, cfg_email, False, 20)
    check("sem Evolution configurada o follow-up por e-mail segue", len(rede.emails) == 1)
    check("e nao tenta consultar a Evolution", rede.consultas == [])
    check("check-replies sem Evolution nao quebra e nao marca nada", _calado(eng.action_check_replies, cfg_email, False) == 0)


def test_b1_variante_do_nono_digito():
    print("\nB1 — numero BR com/sem o 9o digito:")
    eng, rede = _novo_motor()
    _limpar_banco(eng)
    _inserir(eng, "Nove SA", "5585999990011")
    rede.respostas = {"558599990011": [_msg("558599990011", dias_atras=1)]}   # JID sem o 9
    novos = _calado(eng.action_check_replies, EVO_CFG, False)
    check("resposta vinda do JID sem o 9 e' reconhecida", novos == 1 and _linha(eng, "5585999990011")["responded"] == 1)
    _limpar_banco(eng)
    _inserir(eng, "Sem DDI SA", "85999990014")
    check("lead gravado sem DDI e' achado ao marcar respondeu", eng._mark_responded(eng._get_conn(), "5585999990014"))
    check("telefone sem DDI 55 ganha a variante com DDI", "5585999990000" in eng._phone_variants("85999990000"))
    import copy_generator as _cg
    check("business_name so com espacos nao derruba a mensagem",
          bool(_cg.get_message("geral", 1, "whatsapp", {"business_name": "   ", "link_agenda": ""})))


def test_b1_marcar_manual_e_dashboard():
    print("\nB1 — --mark-responded e dashboard:")
    eng, _rede = _novo_motor()
    _limpar_banco(eng)
    _inserir(eng, "Manual SA", "5585999990012")
    _calado(eng.action_mark_responded, "+55 (85) 99999-0012")
    m = _linha(eng, "5585999990012")
    check("telefone com mascara tambem marca", m["responded"] == 1 and m["status"] == "respondeu")
    _calado(eng.action_dashboard, {})
    leads = json.loads(eng.LEADS_JSON_PATH.read_text(encoding="utf-8"))
    check("painel conta 'Respondeu' com o mesmo rotulo do seletor",
          [l["status"] for l in leads if l["phone"] == "5585999990012"] == ["Respondeu"])


def test_b1_banco_criado_pelo_scraper_e_migrado():
    print("\nB1 — banco criado pelo apify_scraper (sem status/last_sent_at):")
    eng, rede = _novo_motor()
    _limpar_banco(eng)
    import sqlite3
    conn = eng.apify_init_db(eng.PROSPECTS_DB_PATH)
    conn.execute("INSERT INTO prospects (business_name, phone, segment, score) VALUES ('Cru SA','5585999990013','geral',5)")
    conn.commit()
    conn.close()
    novo = eng._get_conn()
    cols = {r[1] for r in novo.execute("PRAGMA table_info(prospects)").fetchall()}
    novo.close()
    check("colunas status e last_sent_at existem", {"status", "last_sent_at"} <= cols)
    _calado(eng.action_send, EVO_CFG, False, 20)
    check("o envio roda sem 'no such column'", [n for n, _ in rede.enviados] == ["5585999990013"])
    # segunda rodada no dia seguinte: o lead 'Em Sequencia' continua elegivel
    conn = eng._get_conn()
    ontem = _ts(2).isoformat(timespec="seconds")
    conn.execute("UPDATE prospects SET last_sent_at = ?, step1_sent_at = ?", (ontem, ontem))
    conn.commit()
    conn.close()
    rede.enviados.clear()
    _calado(eng.action_send, EVO_CFG, False, 20)
    check("lead 'Em Sequencia' recebe o passo seguinte", len(rede.enviados) == 1)


def test_b1_revisao_fila_canal_email_e_dry_run():
    print("\nB1 — telefone sem digitos nao trava a fila, canal e-mail nao cai no WhatsApp, --dry-run honesto:")
    eng, rede = _novo_motor()
    _limpar_banco(eng)
    _inserir(eng, "Lixo SA", "N/A", email="a@b.com", channel="email")
    _inserir(eng, "Valido SA", "5585999990021")
    _calado(eng.action_send, {**EVO_CFG, "resend_api_key": "example-resend-key"}, False, 20)
    check("lead com telefone 'N/A' nao e' consultado nem trava os outros",
          "N/A" not in rede.consultas and "5585999990021" in [n for n, _t in rede.enviados])
    check("lead com telefone lixo e e-mail segue por e-mail", len(rede.emails) == 1)

    eng, rede = _novo_motor()
    _limpar_banco(eng)
    _inserir(eng, "SoEmail SA", "5585999990022", email="", channel="email")
    _calado(eng.action_send, EVO_CFG, False, 20)
    check("canal e-mail sem e-mail NAO vira mensagem fria de WhatsApp", rede.enviados == [])
    check("step nao avancou", _linha(eng, "5585999990022")["current_step"] == 1)

    eng, rede = _novo_motor()
    chamadas = []
    eng.action_search = lambda *_a, **_k: chamadas.append("search")
    _calado(eng.action_daily, EVO_CFG, True, 20)
    check("--daily --dry-run nao roda a busca (Apify/gravacao)", chamadas == [])
    for flags in (["--search", "--dry-run"], ["--mark-responded", "5585999990001", "--dry-run"], ["--dashboard", "--dry-run"]):
        proc = subprocess.run([sys.executable, str(REPO / "scripts" / "prospecting_engine.py"), *flags],
                              capture_output=True, text=True, env={**os.environ, "HOME": _HOME, "USERPROFILE": _HOME})
        check(f"{' '.join(flags[:1])} com --dry-run e' recusado", proc.returncode == 2 and "--dry-run" in proc.stderr)


def test_b1_ddd_55_sem_ddi():
    print("\nB1 — numero do DDD 55 (RS) gravado sem DDI:")
    eng, rede = _novo_motor()
    check("11 digitos com DDD 55 ganham o DDI", "5555999887766" in eng._phone_variants("(55) 99988-7766"))
    check("10 digitos com DDD 55 ganham o DDI", "555532221100" in eng._phone_variants("55 3222-1100"))
    check("numero com DDI continua igual", eng._phone_variants("5585999990000")[0] == "5585999990000")
    check("12 digitos iniciados em 55 nao ganham DDI duplo", all(not v.startswith("5555") for v in eng._phone_variants("558588887777")))
    _limpar_banco(eng)
    _inserir(eng, "RS SA", "55999887766")
    rede.respostas = {"5555999887766": [_msg("5555999887766", dias_atras=1)]}
    novos = _calado(eng.action_check_replies, EVO_CFG, False)
    check("resposta de lead do DDD 55 sem DDI e' detectada", novos == 1 and _linha(eng, "55999887766")["responded"] == 1)


def test_b1_cli():
    print("\nB1 — linha de comando:")
    proc = subprocess.run([sys.executable, str(REPO / "scripts" / "prospecting_engine.py"), "--help"],
                          capture_output=True, text=True, env={**os.environ, "HOME": _HOME, "USERPROFILE": _HOME})
    check("--check-replies existe no motor", proc.returncode == 0 and "--check-replies" in proc.stdout)


# ---------------------------------------------------------------------------
# B2 — link de agenda
# ---------------------------------------------------------------------------

def test_b2_normalizacao():
    print("\nB2 — link de agenda valido ou nada:")
    import copy_generator as cg
    check("https valido passa", cg.normalize_link_agenda("https://cal.com/ana/30min") == "https://cal.com/ana/30min")
    check("sem esquema ganha https", cg.normalize_link_agenda("cal.com/ana/30min") == "https://cal.com/ana/30min")
    check("espacos nas pontas sao ignorados", cg.normalize_link_agenda("  https://cal.com/a  ") == "https://cal.com/a")
    for ruim in ("", "   ", None, "agendar comigo", "ftp://x.com/a", "javascript:alert(1)", "https://semponto",
                 "https://x.com/{a}", 'https://x.com/"a"', 123,
                 "mailto:contato@empresa.com", "http:/cal.com/x", "https://user@cal.com/x", "https://semponto/a.b",
                 ".cal.com/x", "cal..com/x", "https://cal.c/x", "https://-cal.com/x",
                 "https://cal.com/a\nb", "https://cal.com/a\tb", "https://cal.com/a\x00b", "https://cal.com/a\rb"):
        check(f"invalido vira vazio: {ruim!r}", cg.normalize_link_agenda(ruim) == "")
    check("host:porta sem esquema passa", cg.normalize_link_agenda("cal.com:443/ana") == "https://cal.com:443/ana")
    os.environ.pop("LINK_AGENDA", None)
    check("get_link_agenda le config", cg.get_link_agenda({"link_agenda": "cal.com/a"}, {}) == "https://cal.com/a")
    check("get_link_agenda aceita a chave LINK_AGENDA", cg.get_link_agenda({"LINK_AGENDA": "cal.com/b"}, {}) == "https://cal.com/b")
    check("get_link_agenda cai no perfil", cg.get_link_agenda({}, {"link_agenda": "cal.com/c"}) == "https://cal.com/c")
    check("config invalida cai no perfil valido", cg.get_link_agenda({"link_agenda": "lixo"}, {"link_agenda": "cal.com/c"}) == "https://cal.com/c")
    check("sem nada configurado devolve vazio", cg.get_link_agenda({}, {}) == "")
    os.environ["LINK_AGENDA"] = "https://env.example.com/x"
    check("variavel de ambiente LINK_AGENDA vale", cg.get_link_agenda({}, {}) == "https://env.example.com/x")
    os.environ.pop("LINK_AGENDA", None)


def test_b2_templates_padrao():
    print("\nB2 — templates padrao com e sem link:")
    import copy_generator as cg
    lead = {"business_name": "Padaria Sol", "sender_name": "Ana", "agency_name": "Ana Digital"}
    com = {**lead, "link_agenda": "cal.com/ana/30min"}
    todos_vazios_limpos = True
    algum_com_link = False
    detalhe = []
    for canal in ("whatsapp", "email"):
        for dia in range(1, 8):
            vazio = cg.get_message("generico", dia, canal, {**lead, "link_agenda": ""})
            sem_chave = cg.get_message("generico", dia, canal, lead)
            cheio = cg.get_message("generico", dia, canal, com)
            if "{{" in vazio or "link_agenda" in vazio or "https://" in vazio or vazio != sem_chave:
                todos_vazios_limpos = False
                detalhe.append(f"{canal}/{dia}")
            if "https://cal.com/ana/30min" in cheio:
                algum_com_link = True
            if "{" in cheio or "}" in cheio:
                todos_vazios_limpos = False
                detalhe.append(f"{canal}/{dia} com placeholder solto")
    check("link vazio: nenhum placeholder, nenhum link, nenhuma frase quebrada", todos_vazios_limpos, ", ".join(detalhe))
    check("link configurado aparece nos templates", algum_com_link)
    d1 = cg.get_message("generico", 1, "whatsapp", {**lead, "link_agenda": ""})
    check("sem link o texto nao termina com dois-pontos solto", ": \n" not in d1 and ":\n" not in d1 and "\n\n\n" not in d1)


def test_b2_template_do_aluno_e_geracao():
    print("\nB2 — template do aluno ({{link_agenda}}) e arquivo gerado:")
    import copy_generator as cg
    tdir = cg.PROSPECTING_TEMPLATES_DIR
    tdir.mkdir(parents=True, exist_ok=True)
    (tdir / "clinica.json").write_text(json.dumps({
        "whatsapp": {"1": "Oi {first_name}! Posso ajudar a {business_name}.\n"
                          "Quer marcar uma conversa? Use minha agenda: {{link_agenda}}\n"
                          "Abraco, {sender_name}"},
        "email": {}, "email_subjects": {},
    }), encoding="utf-8")
    base = {"business_name": "Clinica Vida", "sender_name": "Ana"}
    vazio = cg.get_message("clinica", 1, "whatsapp", {**base, "link_agenda": ""})
    cheio = cg.get_message("clinica", 1, "whatsapp", {**base, "link_agenda": "https://cal.com/ana"})
    check("link vazio: so' a frase do link some (as outras ficam)",
          vazio == "Oi Clinica! Posso ajudar a Clinica Vida.\nQuer marcar uma conversa?\nAbraco, Ana", repr(vazio))
    check("link preenchido: aparece no lugar certo", "agenda: https://cal.com/ana\n" in cheio)
    unica = cg._fill_placeholders("Marque aqui: {{link_agenda}}", {"link_agenda": ""})
    check("mensagem que so' tinha a frase do link fica vazia, sem erro", unica == "")

    gerado = cg.generate_templates("generico", {"sender_name": "Ana", "agency_name": "Ana Digital"})
    texto = json.dumps(gerado, ensure_ascii=False)
    check("arquivo gerado em disco preserva {{link_agenda}}", "{{link_agenda}}" in texto)
    check("e preserva {business_name} para o envio", "{business_name}" in texto)
    (tdir / "gerado.json").write_text(texto, encoding="utf-8")
    sem = cg.get_message("gerado", 1, "whatsapp", {"business_name": "Padaria Sol", "link_agenda": ""})
    com = cg.get_message("gerado", 1, "whatsapp", {"business_name": "Padaria Sol", "link_agenda": "cal.com/ana"})
    check("template gerado: sem link a frase some", "{{" not in sem and "cal.com" not in sem and "Padaria Sol" in sem)
    check("template gerado: com link o link entra", "https://cal.com/ana" in com)


def test_b2_envio_usa_o_link_configurado():
    print("\nB2 — o envio usa o link da configuracao:")
    eng, rede = _novo_motor()
    _limpar_banco(eng)
    _inserir(eng, "Novo SA", "5585999990020", step=0)
    _calado(eng.action_send, {**EVO_CFG, "link_agenda": "cal.com/ana/30min"}, False, 20)
    check("mensagem enviada contem o link", len(rede.enviados) == 1 and "https://cal.com/ana/30min" in rede.enviados[0][1])

    _limpar_banco(eng)
    rede.enviados.clear()
    _inserir(eng, "Novo SA", "5585999990021", step=0)
    _calado(eng.action_send, {**EVO_CFG, "link_agenda": ""}, False, 20)
    texto = rede.enviados[0][1] if rede.enviados else ""
    check("sem link a mensagem sai sem placeholder nem link", texto != "" and "{" not in texto and "http" not in texto)

    _limpar_banco(eng)
    rede.enviados.clear()
    _inserir(eng, "Novo SA", "5585999990022", step=0)
    _calado(eng.action_send, {**EVO_CFG, "link_agenda": "isso nao e link"}, False, 20)
    texto = rede.enviados[0][1] if rede.enviados else ""
    check("link invalido nunca vira link quebrado", texto != "" and "isso nao" not in texto and "{" not in texto)


# ---------------------------------------------------------------------------
# B3 — AGENTS.md
# ---------------------------------------------------------------------------

def test_b3_agents_md():
    print("\nB3 — AGENTS.md na raiz:")
    path = REPO / "AGENTS.md"
    check("AGENTS.md existe", path.exists())
    if not path.exists():
        return
    txt = path.read_text(encoding="utf-8")
    low = txt.lower()
    check("fala de Codex", "codex" in low)
    check("aponta o primeiro comando do setup", "setup/setup_base_s3.py" in txt)
    check("cobre as etapas do setup", all(s in txt for s in (
        "setup_profile.py", "setup_apify.py", "setup_channels.py", "setup_copy.py",
        "setup_prospecting_crm.py", "setup_campaign_engine.py", "setup_automation.py",
        "setup_audit.py", "setup_final_s3.py")))
    check("explica resposta do lead e link de agenda", "--check-replies" in txt and "link_agenda" in txt)
    check("nao exclui sistema operacional ('seu Mac')", "seu mac" not in low)
    check("sem segredo/chave embutida", not any(t in txt for t in ("sk-", "re_live", "apify_api_", "AKIA")))


def main():
    print("=" * 62)
    print("  Teste — resposta do lead (B1), link de agenda (B2), AGENTS.md (B3)")
    print("=" * 62)
    for fn in (test_b1_detecta_resposta_e_para_sequencia,
               test_b1_nunca_envia_follow_up_para_quem_respondeu,
               test_b1_na_duvida_nao_envia,
               test_b1_duvida_por_falha_de_transporte_paginacao_e_grupo,
               test_b1_primeiro_contato_nao_depende_da_evolution_para_checar,
               test_b1_variante_do_nono_digito,
               test_b1_marcar_manual_e_dashboard,
               test_b1_banco_criado_pelo_scraper_e_migrado,
               test_b1_revisao_fila_canal_email_e_dry_run,
               test_b1_ddd_55_sem_ddi,
               test_b1_cli,
               test_b2_normalizacao,
               test_b2_templates_padrao,
               test_b2_template_do_aluno_e_geracao,
               test_b2_envio_usa_o_link_configurado,
               test_b3_agents_md):
        try:
            fn()
        except Exception as exc:  # recurso ausente (ex.: feature nao existe) = falha, nao traceback
            check(f"{fn.__name__} rodou sem erro", False, f"{type(exc).__name__}: {exc}")
    print()
    if falhas:
        print(f"  {len(falhas)} verificacao(oes) FALHARAM:")
        for f in falhas:
            print(f"    - {f}")
        return 1
    print("  Tudo certo.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
