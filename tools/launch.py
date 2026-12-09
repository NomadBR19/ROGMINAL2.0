"""Prepare the local game environment, then launch ROGMINAL from its sources."""

import os
from pathlib import Path
import subprocess
import sys
import venv


ROOT = Path(__file__).resolve().parents[1]
ENV = ROOT / 'build' / 'launcher-venv'


def launch(args):
    if sys.version_info < (3, 11):
        print('ROGMINAL nécessite Python 3.11 ou plus récent.', file=sys.stderr)
        return 1
    python = ENV / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
    requirements = ROOT / 'requirements.txt'
    stamp = ENV / 'installed-requirements.txt'
    try:
        # A partial environment must retry dependency installation on next launch.
        if not python.is_file():
            stamp.unlink(missing_ok=True)
            print('Préparation de ROGMINAL (premier lancement)…', flush=True)
            venv.EnvBuilder(with_pip=True).create(ENV)
        wanted = requirements.read_bytes()
        if not stamp.is_file() or stamp.read_bytes() != wanted:
            subprocess.run(
                [str(python), '-m', 'pip', 'install', '-r', str(requirements)],
                cwd=ROOT, check=True,
            )
            stamp.write_bytes(wanted)
        return subprocess.call([str(python), str(ROOT / 'main.py'), *args], cwd=ROOT)
    except (OSError, subprocess.SubprocessError) as exc:
        print(f'Impossible de lancer ROGMINAL : {exc}', file=sys.stderr)
        print('Vérifiez la connexion Internet au premier lancement.', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(launch(sys.argv[1:]))
