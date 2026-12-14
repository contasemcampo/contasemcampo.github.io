"""Desenha os gráficos do site como SVG, sem dependências externas.

Os gráficos são gerados na compilação e chegam ao navegador prontos: nenhum
arquivo de dados é publicado. Cada SVG traz só a geometria (linhas, pontos,
barras), os nomes dos clubes e os rótulos dos eixos. Os valores exatos não
aparecem em texto; as coordenadas são arredondadas para o pixel inteiro.

As cores não ficam aqui: cada elemento recebe uma classe ``obs-g-*`` e o estilo
vem de ``theme/base.scss`` (claro e escuro). Para mudar cor, espessura ou
tamanho de letra, edite o tema; para mudar o desenho, edite este arquivo.

Três desenhos:

* :func:`linhas` — todos os clubes de um indicador, ano a ano, em cinza. A
  página do Compare destaca até quatro clubes trocando classes, sem dados.
* :func:`ranking` — barras de todos os clubes num ano.
* :func:`serie` — a série de um clube, na escala dele, para as páginas de clube.
"""

from __future__ import annotations

import math
from html import escape

# Tamanhos em unidades do viewBox. "largo" para telas a partir de 600 px de
# largura do gráfico; "estreito" para celulares.
TAMANHOS = {
    "largo": {"w": 900, "h": 360, "esq": 86, "dir": 130, "topo": 14, "base": 30, "rank_esq": 140},
    "estreito": {"w": 440, "h": 300, "esq": 66, "dir": 92, "topo": 12, "base": 28, "rank_esq": 112},
}
MINI = {"w": 340, "h": 180, "esq": 74, "dir": 14, "topo": 8, "base": 24}
ALTURA_BARRA = 22
# Altura de cada barra do ranking do Compare, por tamanho. O ranking tem todos
# os clubes do ano (às vezes mais de 70) e ficava alto demais com 22.
ALTURA_BARRA_RANKING = {"largo": 15, "estreito": 18}


def numero_local(x: float, casas: int, lang: str) -> str:
    """Escreve um número com separadores do idioma e até ``casas`` decimais.

    Zeros finais da parte decimal são removidos (1,50 vira 1,5).
    """
    s = f"{x:,.{casas}f}"
    if casas:
        s = s.rstrip("0").rstrip(".")
    if lang == "pt":
        s = s.replace(",", "\x00").replace(".", ",").replace("\x00", ".")
    return "0" if s in ("-0", "") else s


def rotulo_eixo(v: float, formato: str, lang: str) -> str:
    """Formata um valor de marcação do eixo, no mesmo padrão do site."""
    pt = lang == "pt"
    if formato in ("rs", "rs_ponto"):
        # Sinal antes da moeda: "-R$ 20 mi", não "R$ -20 mi".
        texto = numero_local(abs(v), 1, lang)
        sinal = "-" if v < 0 and texto != "0" else ""
        return sinal + ("R$ " if pt else "BRL ") + texto + (" mi" if pt else " m")
    if formato == "fracao":
        return numero_local(v * 100, 1, lang) + "%"
    if formato == "pct":
        return numero_local(v, 1, lang) + "%"
    if formato in ("x", "num"):
        return numero_local(v, 2, lang)
    if formato in ("pessoas", "inteiro"):
        return numero_local(v, 0, lang)
    return numero_local(v, 2, lang)


def marcas(lo: float, hi: float, n: int = 5) -> list[float]:
    """Escolhe valores "redondos" para as marcações de um eixo (como o d3.ticks).

    Args:
        lo: menor valor do domínio.
        hi: maior valor do domínio.
        n: quantidade aproximada de marcações desejada.

    Returns:
        Lista crescente de marcações dentro de [lo, hi].
    """
    if hi == lo:
        hi = lo + 1
    passo_bruto = (hi - lo) / max(n, 1)
    potencia = 10 ** math.floor(math.log10(passo_bruto))
    erro = passo_bruto / potencia
    passo = potencia * (10 if erro >= 7.07 else 5 if erro >= 3.16 else 2 if erro >= 1.41 else 1)
    inicio = math.ceil(lo / passo)
    fim = math.floor(hi / passo)
    return [round(i * passo, 10) for i in range(inicio, fim + 1)]


def dominio_redondo(lo: float, hi: float, n: int = 5) -> tuple[float, float]:
    """Amplia [lo, hi] até as marcações redondas mais próximas (como o ``nice``)."""
    if hi == lo:
        lo, hi = lo - 1, hi + 1
    m = marcas(lo, hi, n)
    passo = (m[1] - m[0]) if len(m) > 1 else 1
    return math.floor(lo / passo) * passo, math.ceil(hi / passo) * passo


class Escala:
    """Escala linear de um domínio para um intervalo de pixels."""

    def __init__(self, d0: float, d1: float, r0: float, r1: float):
        """Guarda os extremos do domínio (d0, d1) e do intervalo (r0, r1)."""
        self.d0, self.d1, self.r0, self.r1 = d0, d1, r0, r1

    def __call__(self, v: float) -> int:
        """Converte um valor em pixel inteiro."""
        if self.d1 == self.d0:
            return round((self.r0 + self.r1) / 2)
        return round(self.r0 + (v - self.d0) / (self.d1 - self.d0) * (self.r1 - self.r0))


def _abre_svg(w: int, h: int, classe: str, rotulo: str) -> str:
    """Abre o elemento <svg> com viewBox, classe e descrição acessível."""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" class="obs-grafico {classe}" '
            f'role="img" aria-label="{escape(rotulo)}" style="max-width:{w}px">')


def _eixo_y(y: Escala, ticks: list[float], x0: int, x1: int, formato: str, lang: str) -> list[str]:
    """Linhas de grade horizontais e rótulos do eixo vertical."""
    partes = []
    for t in ticks:
        py = y(t)
        partes.append(f'<line class="obs-g-grade" x1="{x0}" x2="{x1}" y1="{py}" y2="{py}"/>')
        partes.append(f'<text class="obs-g-eixo" x="{x0 - 6}" y="{py}" dy="0.32em" text-anchor="end">'
                      f'{escape(rotulo_eixo(t, formato, lang))}</text>')
    return partes


def _eixo_x_anos(x: Escala, anos: list[int], y_base: int) -> list[str]:
    """Rótulos dos anos embaixo do gráfico."""
    return [f'<text class="obs-g-eixo" x="{x(a)}" y="{y_base + 18}" text-anchor="middle">{a}</text>' for a in anos]


def _caminho(pts: list[tuple[int, int] | None]) -> str:
    """Monta o atributo ``d`` de uma linha que se interrompe onde falta valor."""
    d, novo = [], True
    for p in pts:
        if p is None:
            novo = True
            continue
        d.append(f"{'M' if novo else 'L'}{p[0]},{p[1]}")
        novo = False
    return "".join(d)


def linhas(series: list[dict], anos: list[int], formato: str, lang: str, rotulo: str,
           menor_melhor: bool = False, tamanho: str = "largo") -> str:
    """Desenha todos os clubes de um indicador, um grupo SVG por clube.

    Cada grupo tem ``data-clube`` (slug), um ``<title>`` com o nome (aparece ao
    passar o mouse), a linha, os pontos e o nome no fim da linha. Por padrão o
    tema mostra só a linha, em cinza; o Compare marca ``data-slot`` (1 a 4) nos
    clubes escolhidos, e o tema os pinta e mostra pontos e nome.

    Args:
        series: ``[{"slug", "nome", "pontos": {ano: (valor, saf)}}]``.
        anos: anos do eixo horizontal, em ordem.
        formato: formato do indicador (``rs``, ``fracao``...).
        lang: "pt" ou "en".
        rotulo: nome do indicador, para a descrição acessível.
        menor_melhor: inverte o eixo vertical (menor valor no alto).
        tamanho: "largo" ou "estreito".

    Returns:
        O SVG como texto.
    """
    t = TAMANHOS[tamanho]
    w, h = t["w"], t["h"]
    valores = [v for s in series for v, _ in s["pontos"].values()] + [0.0]
    lo, hi = dominio_redondo(min(valores), max(valores))
    x = Escala(anos[0], anos[-1], t["esq"] + 12, w - t["dir"] - 12)
    y = Escala(lo, hi, t["topo"], h - t["base"]) if menor_melhor else Escala(lo, hi, h - t["base"], t["topo"])
    partes = [_abre_svg(w, h, "obs-g-linhas", rotulo)]
    partes += _eixo_y(y, marcas(lo, hi), t["esq"], w - t["dir"], formato, lang)
    partes.append(f'<line class="obs-g-zero" x1="{t["esq"]}" x2="{w - t["dir"]}" y1="{y(0)}" y2="{y(0)}"/>')
    partes += _eixo_x_anos(x, anos, h - t["base"])
    for s in series:
        pts = [(x(a), y(s["pontos"][a][0])) if a in s["pontos"] else None for a in anos]
        circulos = "".join(
            f'<circle class="obs-g-ponto{" saf" if s["pontos"][a][1] else ""}" cx="{x(a)}" cy="{y(s["pontos"][a][0])}" r="4.5"/>'
            for a in anos if a in s["pontos"])
        ultimo = max(s["pontos"])
        partes.append(
            f'<g class="obs-g-clube" data-clube="{escape(s["slug"])}"><title>{escape(s["nome"])}</title>'
            f'<path class="obs-g-linha" d="{_caminho(pts)}"/>'
            f'<g class="obs-g-pontos">{circulos}</g>'
            f'<text class="obs-g-nome" x="{x(ultimo) + 10}" y="{y(s["pontos"][ultimo][0])}" data-y="{y(s["pontos"][ultimo][0])}" dy="0.32em">'
            f'{escape(s["nome"])}</text></g>')
    partes.append("</svg>")
    return "".join(partes)


def ranking(barras: list[dict], formato: str, lang: str, rotulo: str,
            tamanho: str = "largo") -> str:
    """Desenha as barras de todos os clubes num ano, na ordem recebida.

    Cada barra fica num grupo com ``data-clube`` e ``<title>`` com o nome; o
    Compare marca ``data-slot`` nos clubes escolhidos para pintá-los.

    Args:
        barras: ``[{"slug", "nome", "valor"}]`` já ordenadas.
        formato: formato do indicador.
        lang: "pt" ou "en".
        rotulo: título para a descrição acessível.
        tamanho: "largo" ou "estreito".

    Returns:
        O SVG como texto.
    """
    t = TAMANHOS[tamanho]
    w = t["w"]
    alt = ALTURA_BARRA_RANKING[tamanho]
    # Marcações do eixo em cima e embaixo: o ranking pode rolar dentro da
    # página, e a escala fica visível de saída.
    esq, dir_, topo, base = t["rank_esq"], 24, 26, 30
    h = max(160, len(barras) * alt + topo + base)
    valores = [b["valor"] for b in barras] + [0.0]
    lo, hi = dominio_redondo(min(valores), max(valores))
    x = Escala(lo, hi, esq, w - dir_)
    partes = [_abre_svg(w, h, "obs-g-ranking", rotulo)]
    for tk in marcas(lo, hi, 5 if tamanho == "largo" else 3):
        px = x(tk)
        texto = escape(rotulo_eixo(tk, formato, lang))
        partes.append(f'<line class="obs-g-grade" x1="{px}" x2="{px}" y1="{topo}" y2="{h - base}"/>')
        partes.append(f'<text class="obs-g-eixo" x="{px}" y="{topo - 9}" text-anchor="middle">{texto}</text>')
        partes.append(f'<text class="obs-g-eixo" x="{px}" y="{h - base + 18}" text-anchor="middle">{texto}</text>')
    x0 = x(0)
    for i, b in enumerate(barras):
        y0 = topo + i * alt
        xv = x(b["valor"])
        partes.append(
            f'<g class="obs-g-barra" data-clube="{escape(b["slug"])}"><title>{escape(b["nome"])}</title>'
            f'<rect x="{min(x0, xv)}" y="{y0 + 1}" width="{max(abs(xv - x0), 1)}" height="{alt - 2}"/>'
            f'<text class="obs-g-eixo" x="{esq - 6}" y="{y0 + alt // 2}" dy="0.32em" text-anchor="end">'
            f'{escape(b["nome"])}</text></g>')
    partes.append(f'<line class="obs-g-zero" x1="{x0}" x2="{x0}" y1="{topo}" y2="{h - base}"/>')
    partes.append("</svg>")
    return "".join(partes)


def serie(pontos: dict[int, tuple[float, bool]], anos: list[int], formato: str, lang: str,
          rotulo: str) -> str:
    """Desenha a série de um clube num indicador, na escala do próprio clube.

    Usado nos minigráficos das páginas de clube: área clara, linha, pontos
    (cheio quando a entidade era SAF). Sem valores em texto além do eixo.

    Args:
        pontos: ``{ano: (valor, saf)}`` só com os anos que têm valor.
        anos: todos os anos do clube, para o eixo horizontal.
        formato: formato do indicador.
        lang: "pt" ou "en".
        rotulo: descrição acessível (indicador e clube).

    Returns:
        O SVG como texto.
    """
    m = MINI
    w, h = m["w"], m["h"]
    valores = [v for v, _ in pontos.values()] + [0.0]
    lo, hi = dominio_redondo(min(valores), max(valores), 4)
    if len(anos) == 1:
        x = Escala(0, 1, m["esq"], w - m["dir"])
        xa = lambda a: x(0.5)  # noqa: E731 - um ano só fica no meio
    else:
        x = Escala(anos[0], anos[-1], m["esq"] + 10, w - m["dir"] - 10)
        xa = x
    y = Escala(lo, hi, h - m["base"], m["topo"])
    partes = [_abre_svg(w, h, "obs-g-mini", rotulo)]
    partes += _eixo_y(y, marcas(lo, hi, 4), m["esq"], w - m["dir"], formato, lang)
    partes.append(f'<line class="obs-g-zero" x1="{m["esq"]}" x2="{w - m["dir"]}" y1="{y(0)}" y2="{y(0)}"/>')
    partes += [f'<text class="obs-g-eixo" x="{xa(a)}" y="{h - m["base"] + 16}" text-anchor="middle">{a}</text>' for a in anos]
    pts = [(xa(a), y(pontos[a][0])) if a in pontos else None for a in anos]
    # Área: um polígono por trecho contínuo, fechado na linha do zero
    trecho: list[tuple[int, int]] = []
    for p in pts + [None]:
        if p is not None:
            trecho.append(p)
            continue
        if len(trecho) > 1:
            d = f"M{trecho[0][0]},{y(0)}" + "".join(f"L{a},{b}" for a, b in trecho) + f"L{trecho[-1][0]},{y(0)}Z"
            partes.append(f'<path class="obs-g-area" d="{d}"/>')
        trecho = []
    partes.append(f'<path class="obs-g-serie" d="{_caminho(pts)}"/>')
    partes += [f'<circle class="obs-g-ponto{" saf" if pontos[a][1] else ""}" cx="{xa(a)}" cy="{y(pontos[a][0])}" r="3.5"/>'
               for a in anos if a in pontos]
    partes.append("</svg>")
    return "".join(partes)
