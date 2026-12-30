#!/usr/bin/env python3
"""
Teste da prospeccao fora do Brasil.

A busca era fixa no Brasil e todo telefone ganhava o DDI 55: quem prospectava em
Portugal ficava com zero leads. Aqui o Apify e' simulado; nada sai para a rede e o
HOME real nao e' tocado.

    python3 tests/test_pais.py
"""

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
_HOME = tempfile.mkdtemp(prefix="prosp-test-pais-")
for _var in ("HOME", "USERPROFILE"):
    os.environ[_var] = _HOME
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO / "setup"))

import apify_scraper as scraper  # noqa: E402
import lib  # noqa: E402
import prospecting_engine as eng  # noqa: E402
import setup_apify  # noqa: E402
import setup_profile  # noqa: E402

falhas = []


def check(nome, condicao, detalhe=""):
    print(f"  {'OK  ' if condicao else 'FALHA'} {nome}{(' — ' + str(detalhe)) if detalhe and not condicao else ''}")
    if not condicao:
        falhas.append(nome)
        if os.environ.get("PYTEST_CURRENT_TEST"):
            raise AssertionError(f"{nome} {detalhe}".strip())


def _perfil(**campos):
    lib.save_profile(campos)
    eng._pais_do_perfil.cache_clear()


def _buscar(perfil, itens, via_main=False):
    """Roda a busca com o Apify simulado. Devolve (payload enviado, telefones gravados)."""
    for ext in ("", "-wal", "-shm"):
        p = Path(str(lib.PROSPECTS_DB_PATH) + ext)
        if p.exists():
            p.unlink()
    _perfil(**perfil)
    enviados = []

    def falso_http(method, url, body=None, token=""):
        if method == "POST":
            enviados.append(body)
            return {"data": {"id": "run1"}}
        if "/actor-runs/" in url:
            return {"data": {"status": "SUCCEEDED", "defaultDatasetId": "ds1"}}
        return itens

    original, scraper._http_json = scraper._http_json, falso_http
    argv, sys.argv = sys.argv, ["apify_scraper.py", "--segment", "restaurantes",
                                "--location", perfil["target_location"]]
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            if via_main:
                lib.save_config({"apify_api_token": "t"})
                scraper.main()
            else:
                scraper.run_search({"apify_api_token": "t"}, limit=5, segment="restaurantes")
    finally:
        scraper._http_json, sys.argv = original, argv
    fones = []
    if lib.PROSPECTS_DB_PATH.exists():
        conn = scraper.init_db(lib.PROSPECTS_DB_PATH)
        fones = sorted(r[0] for r in conn.execute("SELECT phone FROM prospects"))
        conn.close()
    return (enviados[0] if enviados else None), fones


def test_brasil_nao_muda():
    print("\nBrasil continua igual (perfil antigo, sem o campo country):")
    payload, fones = _buscar(
        {"target_location": "Fortaleza CE"},
        [{"title": "A", "phone": "(85) 99999-0001", "state": "Ceará", "countryCode": "BR"},
         {"title": "B", "phone": "+55 85 3222-1100", "state": "Ceará", "countryCode": "BR"},
         {"title": "C", "phone": "+55 11 99999-0002", "state": "São Paulo", "countryCode": "BR"}])
    check("payload do Apify e' o mesmo de antes", payload == {
        "searchStringsArray": ["restaurantes em Fortaleza CE"], "maxCrawledPlacesPerSearch": 5,
        "language": "pt-BR", "countryCode": "br"}, payload)
    check("telefones com 55 e filtro por estado", fones == ["558532221100", "5585999990001"], fones)
    check("sem DDI ganha 55", scraper.normalize_phone("85 99999-0001") == "5585999990001")
    check("numero curto demais e' descartado", scraper.normalize_phone("99999-0001") is None)


def test_portugal():
    print("\nPortugal:")
    itens = [{"title": "A", "phone": "+351 912 345 678", "countryCode": "PT", "state": "Lisboa"},
             {"title": "B", "phone": "213 456 789", "countryCode": "PT"},
             {"title": "C", "phoneUnformatted": "+351934567890"},
             {"title": "Vizinho", "phone": "+34 612 345 678", "countryCode": "ES"},
             {"title": "Brasil", "phone": "+55 93 99999-0001", "countryCode": "BR"}]
    esperado = ["351213456789", "351912345678", "351934567890"]
    for via_main in (False, True):
        payload, fones = _buscar({"target_location": "Santarém", "country": "PT"}, itens, via_main)
        origem = "linha de comando" if via_main else "motor"
        check(f"{origem}: busca em Portugal", payload["countryCode"] == "pt" and payload["language"] == "pt-PT"
              and payload["searchStringsArray"] == ["restaurantes em Santarém, Portugal"], payload)
        check(f"{origem}: grava so' leads de Portugal, com 351", fones == esperado, fones)
    for formato in ("+351 912 345 678", "00351 912345678", "351912345678", "912 345 678", "912345678"):
        check(f"aceita '{formato}'", scraper.normalize_phone(formato, "PT") == "351912345678")
    check("nao repete o pais na busca",
          scraper.build_query("cafes", "Porto, Portugal", "PT") == "cafes em Porto, Portugal")


def test_outros_paises():
    print("\nOutros paises:")
    casos = [("US", "(305) 123-4567", "13051234567"), ("US", "+1 305-123-4567", "13051234567"),
             ("ES", "+34 612 34 56 78", "34612345678"), ("GB", "020 7946 0958", "442079460958"),
             ("GB", "+44 (0)20 7946 0958", "442079460958"), ("FR", "06 12 34 56 78", "33612345678"),
             ("DE", "+49 30 123456", "4930123456"), ("DE", "4930123456", "4930123456"),
             ("IT", "+39 06 1234 5678", "390612345678"), ("IT", "393 123 4567", "393931234567"),
             ("AO", "923 456 789", "244923456789"), ("MZ", "+258 84 123 4567", "258841234567"),
             ("CV", "991 23 45", "2389912345"), ("PT", "12345", None), ("PT", "+34612345678", None)]
    for pais, bruto, esperado in casos:
        obtido = scraper.normalize_phone(bruto, pais)
        check(f"{pais} {bruto}", obtido == esperado, obtido)
    _, fones = _buscar({"target_location": "Philadelphia PA", "country": "US"},
                       [{"title": "A", "phone": "(215) 123-4567", "state": "Pennsylvania", "countryCode": "US"}])
    check("'Philadelphia PA' nao e' confundida com o Para", fones == ["12151234567"], fones)


def test_pais_do_perfil():
    print("\nPais do perfil:")
    for texto, esperado in (("", "BR"), (None, "BR"), ("Brasil", "BR"), ("portugal", "PT"), (" pt ", "PT"),
                            ("+351", "PT"), ("Suíça", "CH"), ("Moçambique", "MZ"), ("EUA", "US"), ("Narnia", "")):
        check(f"{texto!r} -> {esperado!r}", lib.resolve_country(texto) == esperado)
    payload, _ = _buscar({"target_location": "Lisboa", "country": "Narnia"}, [])
    check("pais desconhecido nao gasta busca nem cai no Brasil", payload is None)


def test_questionario_grava_o_pais():
    print("\nQuestionario da Etapa 1:")

    def responder(pais):
        fila = iter(["Agencia", "Nome", "restaurantes", "Lisboa", *pais, "sites", "500", "", "", "", "", ""])
        setup_profile.input = lambda _p="": next(fila)
        with contextlib.redirect_stdout(io.StringIO()) as saida:
            perfil = setup_profile.run_questionnaire()
            setup_profile.print_summary(perfil)
        return perfil, saida.getvalue()

    perfil, saida = responder(["Narnia", "Portugal"])
    check("pergunta de novo se nao conhece e grava PT", perfil["country"] == "PT")
    check("resumo mostra o pais", "Pais              : Portugal" in saida)
    check("Enter vale Brasil", responder([""])[0]["country"] == "BR")


def test_busca_de_teste_da_etapa_2():
    print("\nBusca de teste da Etapa 2:")
    enviados = []

    def falso_post(_url, payload, headers=None):
        enviados.append(payload)
        return {}
    original, setup_apify._json_post = setup_apify._json_post, falso_post
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            setup_apify.run_test_search("t", "x", "PT")
            setup_apify.run_test_search("t", "x")
    finally:
        setup_apify._json_post = original
    check("usa o pais do perfil", (enviados[0]["countryCode"], enviados[0]["language"]) == ("pt", "pt-PT"))
    check("sem pais continua Brasil", (enviados[1]["countryCode"], enviados[1]["language"]) == ("br", "pt-BR"))
    # so' com o que a Etapa 2 instala, o scraper precisa carregar
    with contextlib.redirect_stdout(io.StringIO()):
        setup_apify.install_scraper_script()
    r = subprocess.run([sys.executable, str(lib.SCRIPTS_DIR / "apify_scraper.py"), "--help"],
                       capture_output=True, text=True)
    check("scraper instalado roda sozinho", r.returncode == 0, r.stderr[-200:])


def test_resposta_do_lead_de_fora():
    print("\nReconhecer a resposta do lead:")
    for pais, gravado, digitado in (("PT", "351912345678", "912 345 678"), ("US", "13051234567", "(305) 123-4567"),
                                    ("ES", "34612345678", "+34 612 345 678"), ("CV", "2389912345", "9912345")):
        _perfil(country=pais)
        check(f"{pais}: consulta o numero gravado, sem 55", eng._phone_variants(gravado) == [gravado],
              eng._phone_variants(gravado))
        check(f"{pais}: --mark-responded aceita '{digitado}'", eng._phone_variants(digitado) == [gravado])
    check("lead do Brasil no banco de quem mudou de pais",
          set(eng._phone_variants("5585999990000")) == {"5585999990000", "558599990000"})
    _perfil()
    check("de volta ao Brasil, lead dos EUA nao ganha 55", eng._phone_variants("13051234567") == ["13051234567"])
    check("Brasil: celular sem DDI continua ganhando 55", eng._phone_variants("85999990000")[0] == "5585999990000")


def main():
    for fn in (test_brasil_nao_muda, test_portugal, test_outros_paises, test_pais_do_perfil,
               test_questionario_grava_o_pais, test_busca_de_teste_da_etapa_2, test_resposta_do_lead_de_fora):
        try:
            fn()
        except Exception as exc:
            check(f"{fn.__name__} rodou sem erro", False, f"{type(exc).__name__}: {exc}")
    print()
    if falhas:
        print(f"  {len(falhas)} verificacao(oes) FALHARAM: {falhas}")
        return 1
    print("  Tudo certo.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
