"""Confere que o site compilado não entrega nenhum arquivo de dados.

Roda no fim do ``construir.sh``, depois de renderizar português e inglês. A
compilação falha (código de saída 1) se encontrar em ``_site/``:

* a pasta ``dados/`` ou qualquer arquivo de planilha ou banco
  (``.csv``, ``.tsv``, ``.parquet``, ``.sqlite``, ``.xlsx``...);
* um ``.json`` fora da lista do que o próprio Quarto gera (busca e listagens);
* uma página que ainda peça ``painel.csv``, ``indicadores.csv``,
  ``clubes.json`` ou outro arquivo da base.

Também confere a imagem de prévia dos links compartilhados (WhatsApp, X):
toda página com ``og:title`` precisa de ``og:image`` e ``twitter:card``, e a
imagem tem de existir em ``_site/``. A aba da capa não pode repetir o nome do
site.

Se um dia for preciso publicar um arquivo novo de propósito, acrescente-o em
``PERMITIDOS`` e explique o motivo no commit.
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "_site"
PROIBIDAS = {".csv", ".tsv", ".parquet", ".sqlite", ".db", ".xlsx", ".xls", ".feather", ".arrow"}
# JSON que o Quarto gera sozinho (índice de busca e listagens de posts)
PERMITIDOS = {"search.json", "listings.json"}
SITE_URL = "https://contasemcampo.github.io/"
NOME = "Contas em Campo"
META = re.compile(r'<meta\s+(?:property|name)="(og:image|og:title|twitter:card)"\s+content="([^"]*)"')
TITULO = re.compile(r"<title>(.*?)</title>", re.S)
CITACOES = re.compile(r"(painel|indicadores|modulos|modulos_campos|erratas)\.csv|clubes\.json|versao\.json|analises\.json")


def conferir_previas() -> tuple[list[str], int]:
    """Confere imagem de prévia e título da capa; devolve problemas e páginas com prévia."""
    problemas, com_previa = [], 0
    for arq in SITE.rglob("*.html"):
        rel = arq.relative_to(SITE)
        html = arq.read_text(encoding="utf-8", errors="ignore")
        meta = dict(META.findall(html))
        if "og:title" not in meta:
            continue
        img = meta.get("og:image", "")
        if not img:
            problemas.append(f"{rel} sem og:image")
        elif not img.startswith(SITE_URL) or not (SITE / img.removeprefix(SITE_URL)).is_file():
            problemas.append(f"{rel}: og:image {img} não está em _site/")
        else:
            com_previa += 1
        if "twitter:card" not in meta:
            problemas.append(f"{rel} sem twitter:card")
    for capa in ("index.html", "en/index.html"):
        achado = TITULO.search((SITE / capa).read_text(encoding="utf-8", errors="ignore"))
        if achado and achado.group(1).count(NOME) > 1:
            problemas.append(f"aba de {capa} repete o nome do site: {achado.group(1).strip()}")
    return problemas, com_previa


def main() -> int:
    """Varre ``_site/`` e devolve 0 se estiver limpo, 1 se achar algo."""
    if not SITE.exists():
        print("conferir_site: _site/ não existe; rode quarto render antes.", file=sys.stderr)
        return 1
    problemas = []
    if (SITE / "dados").exists() or (SITE / "en" / "dados").exists():
        problemas.append("pasta dados/ publicada")
    for arq in SITE.rglob("*"):
        if not arq.is_file():
            continue
        rel = arq.relative_to(SITE)
        if arq.suffix.lower() in PROIBIDAS:
            problemas.append(f"arquivo de dados: {rel}")
        elif arq.suffix.lower() == ".json" and arq.name not in PERMITIDOS:
            problemas.append(f"JSON inesperado: {rel}")
        elif arq.suffix.lower() in (".html", ".js"):
            achado = CITACOES.search(arq.read_text(encoding="utf-8", errors="ignore"))
            if achado:
                problemas.append(f"{rel} cita {achado.group(0)}")
    if problemas:
        print("conferir_site: o site entregaria dados. Corrija antes de publicar:", file=sys.stderr)
        for p in problemas:
            avisar(p)
        return 1
    problemas, com_previa = conferir_previas()
    if problemas:
        print("conferir_site: prévias dos links com problema. Corrija antes de publicar:", file=sys.stderr)
        for p in problemas[:30]:
            avisar(p)
        return 1
    n_svg = sum(1 for _ in (SITE / "graficos").rglob("*.svg")) if (SITE / "graficos").exists() else 0
    print(f"conferir_site: nenhum arquivo de dados em _site/ ({n_svg} gráficos SVG); "
          f"{com_previa} páginas com imagem de prévia.")
    return 0


def avisar(problema: str) -> None:
    """Escreve o problema; no GitHub Actions, também como anotação de erro."""
    prefixo = "::error::" if os.environ.get("GITHUB_ACTIONS") else "  - "
    print(f"{prefixo}{problema}", file=sys.stderr)


if __name__ == "__main__":
    sys.exit(main())
