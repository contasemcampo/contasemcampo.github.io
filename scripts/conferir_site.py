"""Confere que o site compilado não entrega nenhum arquivo de dados.

Roda no fim do ``construir.sh``, depois de renderizar português e inglês. A
compilação falha (código de saída 1) se encontrar em ``_site/``:

* a pasta ``dados/`` ou qualquer arquivo de planilha ou banco
  (``.csv``, ``.tsv``, ``.parquet``, ``.sqlite``, ``.xlsx``...);
* um ``.json`` fora da lista do que o próprio Quarto gera (busca e listagens);
* uma página que ainda peça ``painel.csv``, ``indicadores.csv``,
  ``clubes.json`` ou outro arquivo da base.

Se um dia for preciso publicar um arquivo novo de propósito, acrescente-o em
``PERMITIDOS`` e explique o motivo no commit.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "_site"
PROIBIDAS = {".csv", ".tsv", ".parquet", ".sqlite", ".db", ".xlsx", ".xls", ".feather", ".arrow"}
# JSON que o Quarto gera sozinho (índice de busca e listagens de posts)
PERMITIDOS = {"search.json", "listings.json"}
CITACOES = re.compile(r"(painel|indicadores|modulos|modulos_campos|erratas)\.csv|clubes\.json|versao\.json|analises\.json")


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
            print(f"  - {p}", file=sys.stderr)
        return 1
    n_svg = sum(1 for _ in (SITE / "graficos").rglob("*.svg")) if (SITE / "graficos").exists() else 0
    print(f"conferir_site: nenhum arquivo de dados em _site/ ({n_svg} gráficos SVG).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
