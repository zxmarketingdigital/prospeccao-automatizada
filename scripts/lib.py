#!/usr/bin/env python3
"""
Utilitarios compartilhados da Prospeccao Automatizada.
Paths e helpers de prospeccao.
"""

import json
import platform
import re
import unicodedata
from datetime import datetime
from pathlib import Path


PLATFORM = platform.system()  # "Darwin", "Windows", "Linux"

BASE_DIR = Path.home() / ".operacao-ia"
CONFIG_PATH = BASE_DIR / "config" / "config.json"
CHECKPOINT_PATH = BASE_DIR / "config" / "week3_checkpoint.json"
DATA_DIR = BASE_DIR / "data"
LOGS_DIR = BASE_DIR / "logs"
SCRIPTS_DIR = BASE_DIR / "scripts"
MISSION_CONTROL_DIR = BASE_DIR / "mission-control"
HEARTBEAT_DIR = LOGS_DIR / "heartbeat"

# Prospecting paths
PROSPECTING_DIR = BASE_DIR / "prospecting"
PROSPECTING_LEADS_DIR = PROSPECTING_DIR / "leads"
PROSPECTING_CAMPAIGNS_DIR = PROSPECTING_DIR / "campaigns"
PROSPECTING_DASHBOARDS_DIR = PROSPECTING_DIR / "dashboards"
PROSPECTING_TEMPLATES_DIR = PROSPECTING_DIR / "templates"
PROSPECTING_LOGS_DIR = LOGS_DIR / "prospecting"
PROSPECTING_PROFILE_PATH = BASE_DIR / "config" / "prospecting_profile.json"
PROSPECTS_DB_PATH = DATA_DIR / "prospects.db"
LEADS_JSON_PATH = PROSPECTING_DASHBOARDS_DIR / "leads.json"
DASHBOARD_HTML_PATH = PROSPECTING_DASHBOARDS_DIR / "prospecting-dashboard.html"
RATE_LIMITS_PATH = DATA_DIR / "rate_limits.json"


def now_iso():
    return datetime.now().isoformat(timespec="seconds")


def ensure_structure():
    for path in [
        DATA_DIR, LOGS_DIR, SCRIPTS_DIR, MISSION_CONTROL_DIR, HEARTBEAT_DIR,
        PROSPECTING_DIR, PROSPECTING_LEADS_DIR, PROSPECTING_CAMPAIGNS_DIR,
        PROSPECTING_DASHBOARDS_DIR, PROSPECTING_TEMPLATES_DIR, PROSPECTING_LOGS_DIR,
        BASE_DIR / "config",
    ]:
        path.mkdir(parents=True, exist_ok=True)


def load_config():
    if not CONFIG_PATH.exists():
        raise FileNotFoundError("config.json nao encontrado em ~/.operacao-ia/config/")
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def save_config(config):
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")


def load_checkpoint():
    if not CHECKPOINT_PATH.exists():
        return {"steps": {}, "updated_at": None}
    try:
        return json.loads(CHECKPOINT_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {"steps": {}, "updated_at": None}


def save_checkpoint(checkpoint):
    CHECKPOINT_PATH.parent.mkdir(parents=True, exist_ok=True)
    checkpoint["updated_at"] = now_iso()
    CHECKPOINT_PATH.write_text(json.dumps(checkpoint, ensure_ascii=False, indent=2), encoding="utf-8")


def mark_checkpoint(step, status, detail=""):
    checkpoint = load_checkpoint()
    checkpoint.setdefault("steps", {})
    checkpoint["steps"][step] = {
        "status": status,
        "detail": detail,
        "updated_at": now_iso(),
    }
    save_checkpoint(checkpoint)


def load_profile():
    if not PROSPECTING_PROFILE_PATH.exists():
        return {}
    try:
        return json.loads(PROSPECTING_PROFILE_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_profile(profile):
    PROSPECTING_PROFILE_PATH.parent.mkdir(parents=True, exist_ok=True)
    PROSPECTING_PROFILE_PATH.write_text(
        json.dumps(profile, ensure_ascii=False, indent=2), encoding="utf-8"
    )


# ---------------------------------------------------------------------------
# Pais da prospeccao
# ---------------------------------------------------------------------------

DEFAULT_COUNTRY = "BR"

# ddi: codigo internacional | digitos: (min, max) do numero nacional, sem o ddi
# tronco: prefixo que so' existe na discagem interna (020... no Reino Unido = +44 20...)
# idioma: idioma dos resultados do Google Maps no Apify
# nomes: formas aceitas no questionario, sem acento e em minusculas
#
# Mexico e Argentina ficaram de fora: o WhatsApp usa um digito a mais nos celulares de la',
# e sem tratar isso a resposta do lead nao seria reconhecida.
COUNTRIES = {
    "BR": {"nome": "Brasil", "ddi": "55", "digitos": (10, 11), "tronco": "0", "idioma": "pt-BR", "nomes": ("brazil",)},
    "PT": {"nome": "Portugal", "ddi": "351", "digitos": (9, 9), "tronco": "", "idioma": "pt-PT", "nomes": ()},
    "AO": {"nome": "Angola", "ddi": "244", "digitos": (9, 9), "tronco": "", "idioma": "pt-PT", "nomes": ()},
    "MZ": {"nome": "Mocambique", "ddi": "258", "digitos": (8, 9), "tronco": "", "idioma": "pt-PT", "nomes": ("mozambique",)},
    "CV": {"nome": "Cabo Verde", "ddi": "238", "digitos": (7, 7), "tronco": "", "idioma": "pt-PT", "nomes": ("cape verde",)},
    "ES": {"nome": "Espanha", "ddi": "34", "digitos": (9, 9), "tronco": "", "idioma": "es", "nomes": ("spain", "espana")},
    "US": {"nome": "Estados Unidos", "ddi": "1", "digitos": (10, 10), "tronco": "", "idioma": "en", "nomes": ("eua", "usa", "united states")},
    "CA": {"nome": "Canada", "ddi": "1", "digitos": (10, 10), "tronco": "", "idioma": "en", "nomes": ()},
    "GB": {"nome": "Reino Unido", "ddi": "44", "digitos": (9, 10), "tronco": "0", "idioma": "en", "nomes": ("uk", "inglaterra", "united kingdom", "england", "escocia", "pais de gales")},
    "IE": {"nome": "Irlanda", "ddi": "353", "digitos": (7, 9), "tronco": "0", "idioma": "en", "nomes": ("ireland",)},
    "FR": {"nome": "Franca", "ddi": "33", "digitos": (9, 9), "tronco": "0", "idioma": "fr", "nomes": ("france",)},
    "DE": {"nome": "Alemanha", "ddi": "49", "digitos": (6, 11), "tronco": "0", "idioma": "de", "nomes": ("germany", "deutschland")},
    "IT": {"nome": "Italia", "ddi": "39", "digitos": (9, 11), "tronco": "", "idioma": "it", "nomes": ("italy",)},
    "CH": {"nome": "Suica", "ddi": "41", "digitos": (9, 9), "tronco": "0", "idioma": "de", "nomes": ("switzerland",)},
    "LU": {"nome": "Luxemburgo", "ddi": "352", "digitos": (6, 9), "tronco": "", "idioma": "fr", "nomes": ("luxembourg",)},
    "BE": {"nome": "Belgica", "ddi": "32", "digitos": (8, 9), "tronco": "0", "idioma": "fr", "nomes": ("belgium",)},
    "NL": {"nome": "Holanda", "ddi": "31", "digitos": (9, 9), "tronco": "0", "idioma": "nl", "nomes": ("paises baixos", "netherlands")},
}


def strip_accents(text):
    """Minusculas e sem acento, para comparar nomes."""
    return "".join(
        c for c in unicodedata.normalize("NFKD", text or "") if not unicodedata.combining(c)
    ).lower()


def resolve_country(value):
    """'Portugal', 'pt', '+351' -> 'PT'. Vazio -> 'BR'. Pais desconhecido -> ''."""
    texto = strip_accents(str(value or "")).strip()
    if not texto:
        return DEFAULT_COUNTRY
    if texto.upper() in COUNTRIES:
        return texto.upper()
    for codigo, pais in COUNTRIES.items():
        if texto == pais["nome"].lower() or texto in pais["nomes"] or texto.lstrip("+") == pais["ddi"]:
            return codigo
    return ""


def profile_country(profile):
    """Pais do perfil do aluno. Perfil sem o campo (instalacoes antigas) = Brasil."""
    return resolve_country((profile or {}).get("country"))


def countries_label():
    return ", ".join(p["nome"] for p in COUNTRIES.values())


def normalize_intl_phone(raw, country):
    """Telefone so' com digitos e com o DDI do pais, ou None se nao for um numero de la'."""
    texto = str(raw or "").strip()
    digitos = re.sub(r"\D", "", texto)
    pais = COUNTRIES.get(country)
    if not digitos or not pais:
        return None
    ddi, tronco = pais["ddi"], pais["tronco"]
    minimo, maximo = pais["digitos"]

    def nacional(numero):
        if tronco and numero.startswith(tronco):
            numero = numero[len(tronco):]
        return numero if minimo <= len(numero) <= maximo else None

    internacional = texto.startswith("+")
    if digitos.startswith("00"):
        internacional, digitos = True, digitos[2:]
    if digitos.startswith(ddi):
        resto = nacional(digitos[len(ddi):])
        if resto:
            return ddi + resto
    if internacional:
        return None  # numero de outro pais
    resto = nacional(digitos)
    return ddi + resto if resto else None


def open_in_browser(filepath):
    """Abre arquivo no browser de forma cross-platform."""
    import subprocess
    path_str = str(filepath)
    if PLATFORM == "Darwin":
        subprocess.run(["open", path_str])
    elif PLATFORM == "Windows":
        subprocess.run(["start", path_str], shell=True)
    else:
        subprocess.run(["xdg-open", path_str])


def mask_phone(phone):
    """Mascara telefone: 5585***689"""
    if len(phone) >= 10:
        return phone[:4] + "***" + phone[-3:]
    return phone


def latest_heartbeat_snapshot():
    snapshots = {}
    for layer_name in ["watchdog", "heartbeat", "last_resort"]:
        path = HEARTBEAT_DIR / f"{layer_name}.json"
        if not path.exists():
            snapshots[layer_name] = None
            continue
        try:
            snapshots[layer_name] = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            snapshots[layer_name] = None
    return snapshots
