"""Gera os gráficos do Compare e os trechos de página que antes liam dados/.

Roda depois de ``gerar_clubes.py`` (no ``construir.sh`` e no ``pre-render``).
Lê ``dados/`` — que existe só durante a compilação e **não é publicado** — e
escreve:

* ``graficos/<lang>/linhas/<campo>-<tamanho>.svg`` — todos os clubes de um
  indicador, ano a ano (o Compare destaca até quatro).
* ``graficos/<lang>/ranking/<campo>-<ano>-<tamanho>.svg`` — barras de todos
  os clubes num ano.
* ``_gerado/compare-<lang>.qmd`` — o Compare: o contêiner, o script e um
  índice **sem valores** (temas, indicadores, anos, nomes de clubes, ordem do
  ranking, avisos de comparabilidade e análises relacionadas).
* ``_gerado/editorias-<lang>.qmd`` — a linha de editorias da página Análises,
  com link só para as que já têm texto.
* ``_gerado/indicadores-<lang>.qmd``, ``_gerado/versao-<lang>.qmd`` e
  ``_gerado/erratas-<lang>.qmd`` — tabelas de "Como analisamos" e "Correções".

``graficos/`` vai para o site; ``_gerado/`` só é incluído nas páginas.
"""

from __future__ import annotations

import csv
import json
import base64
import shutil
import sys
from html import escape
from pathlib import Path
from urllib.parse import quote

# Permite importar os módulos vizinhos mesmo com python3 -I
sys.path.insert(0, str(Path(__file__).resolve().parent))

import svg_graficos as sg
from gerar_clubes import indice_analises

RAIZ = Path(__file__).resolve().parents[1]
DADOS = RAIZ / "dados"
GRAFICOS = RAIZ / "graficos"
GERADO = RAIZ / "_gerado"
TAMANHOS = ("largo", "estreito")

# Caminho da raiz do site até a página do Compare de cada idioma
PREFIXO = {"pt": "", "en": "../"}


def ler_csv(nome: str) -> list[dict]:
    """Lê um CSV de ``dados/`` como lista de dicionários de texto."""
    with (DADOS / nome).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def numero(v: str | None) -> float | None:
    """Converte o texto de uma célula em número, ou None se vazio."""
    if v is None or str(v).strip() == "":
        return None
    try:
        return float(v)
    except ValueError:
        return None


def json_em_html(obj: object) -> str:
    """Serializa para JSON seguro dentro de ``<script type="application/json">``."""
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def bloco_html(html: str) -> str:
    """Envolve HTML num bloco cru do Quarto."""
    return "```{=html}\n" + html + "\n```\n"


def avisos_do_clube(linhas: list[dict]) -> list[str]:
    """Lista os avisos de comparabilidade que valem para um clube (sem valores)."""
    av = []
    if any(str(l.get("exercicio_parcial", "")).startswith("S") for l in linhas):
        av.append("parcial")
    if any("comparativ" in str(l.get("fonte_exercicio", "")).lower() for l in linhas):
        av.append("comparativo")
    if any(l.get("tem_ressalva") == "S" for l in linhas):
        av.append("ressalva")
    if any(l.get("tem_decisao") == "S" for l in linhas):
        av.append("decisao")
    return av


def gerar(lang: str, painel: list[dict], inds: list[dict], clubes: list[dict],
          versao: dict, analises: list[dict]) -> dict:
    """Gera os SVGs de um idioma e devolve o índice do Compare.

    Args:
        lang: "pt" ou "en".
        painel: linhas de ``painel.csv``.
        inds: linhas de ``indicadores.csv``, já na ordem de tema e indicador.
        clubes: conteúdo de ``clubes.json``.
        versao: conteúdo de ``versao.json``.
        analises: índice das análises publicadas.

    Returns:
        O índice que a página do Compare recebe (sem nenhum valor numérico).
    """
    pt = lang == "pt"
    info = {c["clube"]: c for c in clubes}
    por_clube: dict[str, list[dict]] = {}
    for l in painel:
        if l["clube"] in info:
            por_clube.setdefault(l["clube"], []).append(l)
    nome = lambda c: info[c]["nome"]  # noqa: E731
    slug = lambda c: info[c]["slug"]  # noqa: E731
    pasta = GRAFICOS / lang
    temas: dict[str, dict] = {}

    for ind in inds:
        campo, formato = ind["campo"], ind["formato"]
        menor = ind.get("menor_melhor") == "S"
        rot = ind["rotulo_pt"] if pt else ind["rotulo_en"]
        series = []
        for clube, linhas in por_clube.items():
            pts = {int(l["ano"]): (numero(l[campo]), numero(l.get("saf_validada")) == 1)
                   for l in linhas if numero(l.get(campo)) is not None}
            if pts:
                series.append({"slug": slug(clube), "nome": nome(clube), "pontos": pts})
        if not series:
            continue
        anos = sorted({a for s in series for a in s["pontos"]})
        anos_eixo = list(range(anos[0], anos[-1] + 1))
        for tam in TAMANHOS:
            destino = pasta / "linhas" / f"{campo}-{tam}.svg"
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_text(sg.linhas(series, anos_eixo, formato, lang, rot, menor, tam), encoding="utf-8")

        ordem_ranking = {}
        for ano in anos:
            barras = [{"slug": s["slug"], "nome": s["nome"], "valor": s["pontos"][ano][0]}
                      for s in series if ano in s["pontos"]]
            barras.sort(key=lambda b: (b["valor"] if menor else -b["valor"], b["nome"]))
            ordem_ranking[str(ano)] = [b["slug"] for b in barras]
            titulo = f"{rot}, {ano}"
            for tam in TAMANHOS:
                destino = pasta / "ranking" / f"{campo}-{ano}-{tam}.svg"
                destino.parent.mkdir(parents=True, exist_ok=True)
                destino.write_text(sg.ranking(barras, formato, lang, titulo, tam), encoding="utf-8")

        n_clubes = len(series)
        n_exerc = sum(len(s["pontos"]) for s in series)
        cobertura = (f"Publicado por {n_clubes} clubes em {n_exerc} exercícios." if pt
                     else f"Published by {n_clubes} clubs in {n_exerc} financial years.")
        tema = temas.setdefault(ind["tema"], {
            "id": ind["tema"], "rotulo": ind["tema_pt"] if pt else ind["tema_en"],
            "pergunta": ind["pergunta_pt"] if pt else ind["pergunta_en"], "itens": []})
        tema["itens"].append({
            "campo": campo, "rotulo": rot,
            "descricao": ind["descricao_pt"] if pt else ind["description_en"],
            "cobertura": cobertura, "anos": sorted(anos, reverse=True),
            "clubes": sorted(s["slug"] for s in series), "ranking": ordem_ranking,
        })

    lista_clubes = sorted(
        ({"slug": slug(c), "nome": nome(c),
          "regimes": sorted({l.get("regime_entidade") for l in ls if l.get("regime_entidade")}),
          "avisos": avisos_do_clube(ls)} for c, ls in por_clube.items()),
        key=lambda c: c["nome"].lower())
    return {
        "lang": lang,
        "graficos": f"{PREFIXO[lang]}graficos/{lang}/",
        "versao": versao.get("versao", ""), "data": versao.get("data", ""),
        "temas": list(temas.values()),
        "clubes": lista_clubes,
        "analises": [{"href": a["href"], "title": a["title"], "date": a["date"], "temas": a["temas"]}
                     for a in analises if a["lang"] == lang],
    }


def pagina_compare(indice: dict) -> str:
    """Trecho incluído em compare.qmd / en/compare.qmd."""
    lang = indice["lang"]
    script = f"{PREFIXO[lang]}assets/compare.js"
    sem_js = ("O comparador precisa de JavaScript para trocar os gráficos." if lang == "pt"
              else "The comparison tool needs JavaScript to switch charts.")
    return bloco_html(
        f'<div class="obs-painel" id="obs-compare" data-lang="{lang}"><noscript><p class="obs-aviso">{sem_js}</p></noscript></div>\n'
        f'<script type="application/json" id="obs-compare-dados">{json_em_html(indice)}</script>\n'
        f'<script src="{script}" defer></script>')


def tabela(cab: list[str], linhas: list[list[str]], classe: str = "") -> str:
    """Monta uma tabela HTML com a classe ``obs-tabela`` do tema."""
    th = "".join(f"<th>{escape(c)}</th>" for c in cab)
    corpo = "".join("<tr>" + "".join(f"<td>{escape(v)}</td>" for v in l) + "</tr>" for l in linhas)
    return f'<table class="obs-tabela obs-tabela-texto {classe}"><thead><tr>{th}</tr></thead><tbody>{corpo}</tbody></table>'


# Editorias da página Análises, na ordem em que aparecem (português, inglês).
# Os nomes têm de ser os mesmos usados em `categories:` nos posts.
EDITORIAS = [
    ("Contas dos clubes", "Club accounts"),
    ("SAFs e controle", "SAFs and ownership"),
    ("Dinheiro do jogo", "Money in the game"),
    ("Mercado de atletas", "Player market"),
    ("Dívidas e financiamento", "Debt and financing"),
    ("Entenda as contas", "Understanding the books"),
]


def categoria_codificada(nome: str) -> str:
    """Codifica uma editoria como o Quarto faz: btoa(encodeURIComponent(nome))."""
    return base64.b64encode(quote(nome, safe="-_.!~*'()").encode("ascii")).decode("ascii")


def linha_editorias(lang: str, analises: list[dict]) -> str:
    """Linha "Editorias:" da página Análises, com link para cada editoria que já tem texto.

    O link filtra a lista da própria página (mesma ação de clicar na editoria
    na coluna lateral do Quarto). Editoria sem texto no idioma fica sem link,
    para não levar a uma lista vazia.
    """
    pt = lang == "pt"
    usadas = {c for a in analises if a["lang"] == lang for c in a["categories"]}
    partes = []
    for nome_pt, nome_en in EDITORIAS:
        nome = nome_pt if pt else nome_en
        if nome in usadas:
            partes.append(
                f'<a href="#category={quote(nome, safe="")}" class="obs-editoria" '
                f'onclick="if (window.quartoListingCategory) {{ window.quartoListingCategory(\'{categoria_codificada(nome)}\'); return false; }}">'
                f'{escape(nome)}</a>')
        else:
            partes.append(f'<span class="obs-editoria-vazia">{escape(nome)}</span>')
    rotulo = "Editorias:" if pt else "Sections:"
    return bloco_html(f'<p class="obs-editorias obs-ui"><strong>{rotulo}</strong> ' + " · ".join(partes) + "</p>")


def main() -> None:
    """Gera SVGs e trechos de página nos dois idiomas."""
    if not (DADOS / "painel.csv").exists():
        raise SystemExit("dados/painel.csv não existe; rode construir.sh ou copie data/site do repositório de dados.")
    painel = ler_csv("painel.csv")
    inds = sorted(ler_csv("indicadores.csv"), key=lambda d: (int(d["tema_ordem"]), int(d["ordem_tema"])))
    clubes = json.loads((DADOS / "clubes.json").read_text(encoding="utf-8"))
    versao = json.loads((DADOS / "versao.json").read_text(encoding="utf-8"))
    erratas = ler_csv("erratas.csv") if (DADOS / "erratas.csv").exists() else []
    analises = indice_analises()

    if GRAFICOS.exists():
        shutil.rmtree(GRAFICOS)
    GERADO.mkdir(exist_ok=True)

    for lang in ("pt", "en"):
        pt = lang == "pt"
        indice = gerar(lang, painel, inds, clubes, versao, analises)
        (GERADO / f"compare-{lang}.qmd").write_text(pagina_compare(indice), encoding="utf-8")
        (GERADO / f"editorias-{lang}.qmd").write_text(linha_editorias(lang, analises), encoding="utf-8")

        (GERADO / f"indicadores-{lang}.qmd").write_text(bloco_html(tabela(
            ["Tema", "Indicador", "Definição"] if pt else ["Theme", "Indicator", "Definition"],
            [[d["tema_pt"], d["rotulo_pt"], d["descricao_pt"]] if pt else [d["tema_en"], d["rotulo_en"], d["description_en"]]
             for d in inds])), encoding="utf-8")

        doi = versao.get("doi") or ""
        if pt:
            v = f'Versão atual: <strong>{escape(versao["versao"])}</strong>, de {escape(versao["data"])}.'
            v += f' DOI do depósito: <a href="https://doi.org/{escape(doi)}">{escape(doi)}</a>.' if doi else ""
        else:
            v = f'Current version: <strong>{escape(versao["versao"])}</strong>, {escape(versao["data"])}.'
            v += f' Deposit DOI: <a href="https://doi.org/{escape(doi)}">{escape(doi)}</a>.' if doi else ""
        (GERADO / f"versao-{lang}.qmd").write_text(bloco_html(f'<p class="obs-ui">{v}</p>'), encoding="utf-8")

        if erratas:
            conteudo = tabela(
                ["Versão", "Tabela", "Clube e ano", "Campo", "Antes", "Depois", "Motivo"] if pt
                else ["Version", "Table", "Club and year", "Field", "Before", "After", "Reason"],
                [[e["versao"], e["tabela"], e["clube_ano"], e["campo"], e["antes"], e["depois"],
                  e["motivo_pt"] if pt else e["reason_en"]] for e in erratas])
        else:
            conteudo = (f'<p class="obs-vazio">Nenhuma correção publicada até o momento. Base {escape(versao["versao"])}, de {escape(versao["data"])}.</p>'
                        if pt else
                        f'<p class="obs-vazio">No corrections published so far. Dataset {escape(versao["versao"])}, {escape(versao["data"])}.</p>')
        (GERADO / f"erratas-{lang}.qmd").write_text(bloco_html(conteudo), encoding="utf-8")

    n = sum(1 for _ in GRAFICOS.rglob("*.svg"))
    print(f"graficos/: {n} SVGs; _gerado/: trechos do Compare, editorias, indicadores, versão e erratas")


if __name__ == "__main__":
    main()
