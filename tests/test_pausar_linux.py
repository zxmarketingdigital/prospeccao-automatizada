"""Roda os comandos de Linux das skills pausar/retomar contra um crontab falso.
Nunca toca no cron real: o `crontab` do PATH e um script que le e grava num arquivo temporario.

    python3 tests/test_pausar_linux.py
"""
import os
import re
import subprocess
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ORIGINAL = (
    "MAILTO=eu\n"
    "0 3 * * * /usr/bin/backup.sh\n"
    "0 5 * * * python3 /home/a/.operacao-ia/scripts/prospecting_engine.py --data-export\n"
    "0 8 * * * python3 /home/a/.operacao-ia/scripts/prospecting_engine.py --daily\n"
    "*/30 * * * * python3 /home/a/.operacao-ia/scripts/prospecting_engine.py --dashboard\n"
    "#0 9 * * * python3 /home/a/.operacao-ia/scripts/prospecting_engine.py --daily\n"
)


def comando(skill):
    texto = (RAIZ / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")
    return re.search(r"### Linux\n.*?```bash\n(.*?)```", texto, re.S).group(1)


def rodar(cmd, casa, tabela):
    env = {**os.environ, "HOME": str(casa), "TABELA": str(tabela), "PATH": f"{casa}/bin:{os.environ['PATH']}"}
    return subprocess.run(["bash", "-c", cmd], env=env, capture_output=True, timeout=20).returncode


def main():
    pausar, retomar = comando("pausar-prospeccao"), comando("retomar-prospeccao")
    with tempfile.TemporaryDirectory() as d:
        casa = Path(d)
        (casa / "bin").mkdir()
        (casa / ".operacao-ia").mkdir()
        falso = casa / "bin" / "crontab"
        falso.write_text(
            '#!/bin/sh\nif [ "$1" = "-l" ]; then [ -n "$FALHA" ] && exit 1; cat "$TABELA"; '
            'else cat > "$TABELA.novo" && mv "$TABELA.novo" "$TABELA"; fi\n'
        )
        falso.chmod(0o755)
        tabela = casa / "tabela"
        tabela.write_text(ORIGINAL)

        assert rodar(pausar, casa, tabela) == 0, "o comando falhou"
        pausado = tabela.read_text()
        ativas = [l for l in pausado.splitlines() if re.search("--(daily|dashboard)", l) and not l.startswith("#")]
        assert ativas == [], f"continuou ativo: {ativas}"
        assert "\n0 3 * * * /usr/bin/backup.sh\n" in pausado, "mexeu em outra tarefa do aluno"
        assert "\n0 5 * * * python3" in pausado, "pausou outra tarefa do mesmo programa"

        assert rodar(pausar, casa, tabela) == 0, "o comando falhou"
        assert tabela.read_text() == pausado, "pausar duas vezes mudou o cron"

        assert rodar(retomar, casa, tabela) == 0, "o comando falhou"
        assert tabela.read_text() == ORIGINAL, "retomar nao voltou ao estado original"

        assert rodar("export FALHA=1\n" + pausar, casa, tabela) != 0
        assert tabela.read_text() == ORIGINAL, "leitura do cron falhou e o agendamento foi perdido"
    print("OK: pausar e retomar no Linux")


if __name__ == "__main__":
    main()
