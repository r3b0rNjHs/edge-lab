"""Siguiente número libre de sección de RESULTS.md, mirando main Y las ramas abiertas del investigador (23-12-2026).

Uso:  python research/siguiente_seccion.py

El 23-12 cuatro PR del investigador chocaron con main porque se numeró en main sin mirar sus ramas (§63, §66, §74-76
repetidas). Úsalo antes de escribir una sección nueva, desde main o desde una rama del investigador.
"""
from __future__ import annotations

import re
import subprocess


def git(*a: str) -> str:
    return subprocess.run(["git", *a], capture_output=True, text=True, check=False).stdout


def sections(text: str) -> set[int]:
    return {int(n) for n in re.findall(r"^## (\d+)[a-z]?\.", text, flags=re.M)}


def main() -> None:
    # refspecs explícitos: en algunas copias el remoto no tiene refspec por defecto y origin/main se queda viejo
    git("fetch", "-q", "origin", "+refs/heads/main:refs/remotes/origin/main",
        "+refs/heads/investigador/*:refs/remotes/origin/investigador/*")
    refs = ["origin/main"] + [r.strip() for r in git("for-each-ref", "--format=%(refname:short)",
                                                      "refs/remotes/origin/investigador/").splitlines() if r.strip()]
    main_secs = sections(git("show", "origin/main:research/RESULTS.md"))
    top, where = max(main_secs), {}
    for r in refs[1:]:
        if subprocess.run(["git", "merge-base", "--is-ancestor", r, "origin/main"]).returncode == 0:  # ya fusionada
            continue
        extra = sections(git("show", f"{r}:research/RESULTS.md")) - main_secs
        if extra:
            where[r] = sorted(extra)
            top = max(top, *extra)
    print(f"main llega a §{max(main_secs)}")
    for r, s in where.items():
        print(f"  {r} (sin fusionar) usa {', '.join('§%d' % n for n in s)}")
    print(f"Siguiente libre: §{top + 1}")


if __name__ == "__main__":
    main()
