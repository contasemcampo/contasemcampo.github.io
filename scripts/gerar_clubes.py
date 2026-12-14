"""Gera as páginas de clubes (PT e EN) e o índice de análises, antes do render.

Lê ``dados/`` (recorte público gravado pelo exportador do repositório de
dados) e escreve:

* ``clubes/<slug>/index.qmd`` e ``en/clubs/<slug>/index.qmd`` — uma página
  por clube, com o retrato financeiro do último exercício, a evolução, as
  análises relacionadas, as fontes e o que ainda falta coletar.
* ``clubes/index.qmd`` e ``en/clubs/index.qmd`` — a grade de clubes.
* ``dados/analises.json`` — título, data, editoria, clubes e temas de cada
  análise publicada (só para conferência; não é publicado).

Os minigráficos da seção "Evolução" são SVG desenhados por
``svg_graficos.serie`` e embutidos no HTML; nenhum dado vai ao navegador.

Um texto editorial opcional por clube, escrito à mão, entra de
``clubes/_textos/<slug>.md`` (PT) e ``en/clubs/_texts/<slug>.md`` (EN).

Roda sozinho no ``construir.sh`` e como ``pre-render`` do Quarto; não recebe
argumentos. Todos os números da página vêm de ``dados/``; nenhum é digitado.
"""

from __future__ import annotations

import csv
import html
import json
import unicodedata
import math
import re
import shutil
import sys
from pathlib import Path
from urllib.parse import quote

# Permite importar os módulos vizinhos mesmo com python3 -I
sys.path.insert(0, str(Path(__file__).resolve().parent))

import svg_graficos

RAIZ = Path(__file__).resolve().parents[1]
DADOS = RAIZ / "dados"

# Campos do retrato financeiro, na ordem em que aparecem.
RETRATO = ["receita_rec", "lucro_liquido", "patrimonio_liq",
           "divida_identificada_total", "caixa_final", "pessoal"]

# Indicadores que já estão no Compare e entram numa tabela própria na página
# do clube, com a fórmula de ``indicadores.csv`` logo abaixo.
INDICADORES_CLUBE = ["intensidade_pessoal", "liquidez_corrente", "alavancagem_financeira"]

# Situações de ``reapresentacao_status`` em que o balanço do ano seguinte
# trouxe valores diferentes para o ano (reapresentados, com ou sem aviso, ou
# reclassificados sem divulgação). A página mostra sempre o valor original.
REAPRESENTADO = {"reapresentado_declarado", "reapresentado_parcialmente_declarado",
                 "reclassificacao_nao_divulgada"}

ISSUES_NOVA = "https://github.com/contasemcampo/contasemcampo.github.io/issues/new?title="

TXT = {
    "pt": {
        "pasta": "clubes", "posts": "analises/posts", "textos": "clubes/_textos",
        "compare": "../../compare.html", "como": "../../como-analisamos.html",
        "indice_titulo": "Clubes", "indice_desc": "Um retrato financeiro por clube, com os números publicados nos balanços.",
        "indice_intro": "Cada página reúne o que o clube publicou: receitas, resultado, patrimônio, dívidas e caixa, ano a ano, com as ressalvas que valem para cada número.",
        "saf": "SAF", "associacao": "associação", "ltda": "limitada", "sa_comum": "S.A.",
        "entidade_titulo": "Quem publica o balanço",
        "entidade_saf_desde": lambda a: f"SAF desde {a}",
        "entidade_assoc": "Associação (clube sem dono)",
        "divisoes": "Divisões disputadas",
        "retrato": lambda ano: f"Retrato de {ano}",
        "retrato_nota": "Último exercício publicado. Valores em R$ milhões nominais, arredondados para o milhão mais próximo.",
        "evolucao": "Evolução",
        "evolucao_nota": "Ponto cheio: a entidade que publicou era SAF. Ponto vazado: associação ou outra forma jurídica.",
        "tabela": "Ano a ano",
        "analises": "Análises sobre o clube", "sem_analises": "Ainda não há análise publicada sobre este clube.",
        "fontes": "Fontes e limitações",
        "col": {"ano": "Ano", "entidade": "Entidade", "divisao": "Divisão", "auditor": "Auditor",
                "ressalva": "Limitação", "fonte": "Fonte", "parcial": "Ano parcial", "decisao": "Ajuste"},
        "limitacao_retrato": "limitação da fonte registrada",
        "cobertura": lambda faixa: f"Na base: {faixa}",
        "cobertura_falta": lambda anos: ("falta " if len(anos) == 1 else "faltam ") + ", ".join(map(str, anos)),
        "erro_link": "Achou um número errado nesta página?",
        "erro_acao": "Avise",
        "erro_titulo": lambda n: f"Página do clube: {n}",
        "falta_titulo": lambda n: f"Demonstração que falta: {n}",
        "reapres_nota": "† O balanço do ano seguinte reapresentou ou reclassificou valores deste ano. A tabela mostra os valores publicados originalmente.",
        "reapres_rotulo": "valores reapresentados ou reclassificados no balanço seguinte",
        "indicadores": "Indicadores",
        "campo": "Em campo",
        "campo_intro": "Como o clube terminou a divisão que disputou em cada ano.",
        "campo_col": {"ano": "Ano", "divisao": "Divisão", "posicao": "Posição", "pontos": "Pontos",
                      "publico": "Público médio em casa"},
        "campo_div": {"A": "Série A", "B": "Série B", "C": "Série C", "D": "Série D"},
        "campo_sem_publico": "sem público",
        "campo_nota": "Posição final e pontos na Série A ou B do ano. Traço quer dizer que o dado ainda não está na base, como nas Séries C e D.",
        "campo_nota_publico": "Público médio em casa: média de pagantes em todos os jogos em casa na Série A, segundo o Transfermarkt; só há dado para a Série A de 2020 a 2024. Em 2020 os jogos foram sem público; em 2021 a média mistura jogos com e sem torcida; em 2024 a fonte cobre só parte da temporada.",
        "rolagem": lambda titulo: f"{titulo} (role para o lado para ver todas as colunas)",
        "sim": "sim", "nao": "não", "nd": "não identificado",
        "fontes_nota": "Fonte: de onde os valores do ano foram lidos — o balanço do próprio ano, a coluna comparativa do balanço seguinte ou uma publicação resumida. Limitação: a base registrou alguma limitação da fonte que atinge o ano (por exemplo, o balanço seguinte ainda não foi lido para conferir reapresentações); não é a opinião do auditor. Ajuste: algum valor passou por decisão metodológica registrada.",
        "falta": "O que ainda falta",
        "falta_txt": lambda anos: f"O clube disputou Série A, B, C ou D em {', '.join(map(str, anos))}, mas não localizamos demonstrações financeiras desses exercícios. Se você souber onde estão,",
        "falta_acao": "avise",
        "falta_nada": "Todos os exercícios em que o clube disputou Série A, B, C ou D estão na base.",
        "paralela": "A outra entidade do clube",
        "paralela_intro": {
            "associacao_remanescente": "O futebol passou para a SAF, mas a associação continua existindo e publicando o próprio balanço — em geral é nela que fica a dívida antiga. Os números acima são os da SAF; estes são os da associação.",
            "associacao_pre_conversao": "No período anterior à conversão, a associação publicava as próprias demonstrações. Os números acima são os da entidade que representa o clube no ano; estes são os da associação.",
            "associacao_que_disputou_saf_principal": "Neste ano a associação é que disputou o campeonato, enquanto a SAF assina as demonstrações usadas acima. Estes são os números da associação.",
        },
        "paralela_col": {"ano": "Ano", "entidade": "Entidade", "receita": "Receita comparável",
                         "divida": "Dívida identificada", "pl": "Patrimônio líquido"},
        "paralela_nota": "Não some estes valores aos de cima: são entidades diferentes, e parte das operações aparece nas duas.",
        "alem": "Além do balanço",
        "alem_intro": "O que as notas explicativas contam sobre o futebol feminino e sobre as operações com atletas.",
        "alem_col": {"ano": "Ano", "fem": "Futebol feminino", "rec": "Receitas com atletas listadas",
                     "aq": "Aquisições listadas"},
        "fem_valor": {"nao_cita": "não cita", "cita": "cita", "cita_com_numeros": "cita, com números"},
        "operacoes": lambda n: f"{n} operação" if n == 1 else f"{n} operações",
        "alem_nota_fem": "Futebol feminino: se as demonstrações do ano mencionam o futebol feminino e se trazem algum número dele. Não mostramos os valores, porque poucos clubes os divulgam e de forma pouco comparável.",
        "alem_nota_tr": lambda n: (f"Receitas e aquisições listadas: soma das linhas que o clube detalhou por atleta nas notas, só quando ela confere com o total impresso do próprio clube, admitida a diferença de arredondamento (até R$ 2 mil). Apenas {n} clubes publicam essas listas, e uma lista pode faltar num ano em que a outra existe. A coluna usada varia (valor bruto, líquido ou consolidado), por isso a comparação entre clubes pede cuidado. "
                                   "Não é o mesmo número da receita com atletas da demonstração do resultado."),
        "comparar": lambda n: f"Comparar {n} com outros clubes",
        "como_link": "Como analisamos",
        "versao": lambda v, d: f"Base {v}, atualizada em {d}.",
        "avisar": "https://github.com/contasemcampo/contasemcampo.github.io/issues",
        "fonte_comparativa": "coluna comparativa do balanço seguinte",
        "fonte_propria": "balanço do próprio ano",
        "fonte_resumida": "publicação resumida",
        "fonte_curta": {"comparativa": "comparativa", "propria": "do ano", "resumida": "resumida"},
        "moeda": "R$", "mi": "mi",
    },
    "en": {
        "pasta": "en/clubs", "posts": "en/analyses/posts", "textos": "en/clubs/_texts",
        "compare": "../../compare.html", "como": "../../how-we-analyse.html",
        "indice_titulo": "Clubs", "indice_desc": "A financial portrait of each club, from the figures published in its statements.",
        "indice_intro": "Each page gathers what the club published: revenue, results, equity, debt and cash, year by year, with the caveats that apply to each figure.",
        "saf": "SAF", "associacao": "association", "ltda": "limited company", "sa_comum": "corporation",
        "entidade_titulo": "Who publishes the statements",
        "entidade_saf_desde": lambda a: f"SAF since {a}",
        "entidade_assoc": "Member-owned association",
        "divisoes": "Divisions played",
        "retrato": lambda ano: f"Snapshot of {ano}",
        "retrato_nota": "Latest published financial year. Values in nominal BRL millions, rounded to the nearest million.",
        "evolucao": "Over time",
        "evolucao_nota": "Filled dot: the reporting entity was an SAF. Hollow dot: association or other legal form.",
        "tabela": "Year by year",
        "analises": "Analyses about the club", "sem_analises": "No analysis published about this club yet.",
        "fontes": "Sources and limitations",
        "col": {"ano": "Year", "entidade": "Entity", "divisao": "Division", "auditor": "Auditor",
                "ressalva": "Limitation", "fonte": "Source", "parcial": "Partial year", "decisao": "Adjusted"},
        "limitacao_retrato": "source limitation recorded",
        "cobertura": lambda faixa: f"In the dataset: {faixa}",
        "cobertura_falta": lambda anos: "missing " + ", ".join(map(str, anos)),
        "erro_link": "Found a wrong figure on this page?",
        "erro_acao": "Tell us",
        "erro_titulo": lambda n: f"Club page: {n}",
        "falta_titulo": lambda n: f"Missing statement: {n}",
        "reapres_nota": "† The following year's statements restated or reclassified figures for this year. The table shows the figures as originally published.",
        "reapres_rotulo": "figures restated or reclassified in the following year's statements",
        "indicadores": "Ratios",
        "campo": "On the pitch",
        "campo_intro": "Where the club finished in the division it played each year.",
        "campo_col": {"ano": "Year", "divisao": "Division", "posicao": "Position", "pontos": "Points",
                      "publico": "Average home attendance"},
        "campo_div": {"A": "Série A", "B": "Série B", "C": "Série C", "D": "Série D"},
        "campo_sem_publico": "no crowds",
        "campo_nota": "Final position and points in that year's Série A or B. A dash means the figure is not yet in the dataset, as with Série C and D.",
        "campo_nota_publico": "Average home attendance: average paying crowd across all home matches in Série A, according to Transfermarkt; there is data only for Série A from 2020 to 2024. In 2020 matches were played without crowds; in 2021 the average mixes matches with and without fans; in 2024 the source covers only part of the season.",
        "rolagem": lambda titulo: f"{titulo} (scroll sideways to see every column)",
        "sim": "yes", "nao": "no", "nd": "not identified",
        "fontes_nota": "Source: where the year's figures were read from — the year's own statement, the comparative column of the next statement, or a summary publication. Limitation: the dataset records a source limitation affecting the year (for example, the next statement has not yet been read to check for restatements); it is not the auditor's opinion. Adjusted: at least one value went through a recorded methodological decision.",
        "falta": "What is still missing",
        "falta_txt": lambda anos: f"The club played Série A, B, C or D in {', '.join(map(str, anos))}, but we have not located financial statements for those years. If you know where they are,",
        "falta_acao": "let us know",
        "falta_nada": "Every year in which the club played Série A, B, C or D is in the dataset.",
        "paralela": "The club's other entity",
        "paralela_intro": {
            "associacao_remanescente": "Football moved to the SAF, but the association still exists and publishes its own statements — the historic debt usually stays there. The figures above are the SAF's; these are the association's.",
            "associacao_pre_conversao": "Before the conversion, the association published its own statements. The figures above are those of the entity representing the club that year; these are the association's.",
            "associacao_que_disputou_saf_principal": "This year the association played the championship while the SAF signs the statements used above. These are the association's figures.",
        },
        "paralela_col": {"ano": "Year", "entidade": "Entity", "receita": "Comparable revenue",
                         "divida": "Identified debt", "pl": "Equity"},
        "paralela_nota": "Do not add these to the figures above: they are different entities, and some operations appear in both.",
        "alem": "Beyond the balance sheet",
        "alem_intro": "What the notes say about women's football and about player transactions.",
        "alem_col": {"ano": "Year", "fem": "Women's football", "rec": "Player revenue listed",
                     "aq": "Acquisitions listed"},
        "fem_valor": {"nao_cita": "not mentioned", "cita": "mentioned", "cita_com_numeros": "mentioned, with figures"},
        "operacoes": lambda n: f"{n} operation" if n == 1 else f"{n} operations",
        "alem_nota_fem": "Women's football: whether the year's statements mention women's football and whether they give any figure for it. We do not show the amounts, because few clubs disclose them and they are hard to compare.",
        "alem_nota_tr": lambda n: (f"Player revenue and acquisitions listed: sum of the lines the club detailed player by player in the notes, only when it matches the club\'s own printed total, allowing for rounding (up to BRL 2 thousand). Only {n} clubs publish these lists, and one list may be missing in a year where the other exists. The column used varies (gross, net or consolidated), so compare clubs with care. "
                                   "This is not the same figure as player-trading revenue in the income statement."),
        "comparar": lambda n: f"Compare {n} with other clubs",
        "como_link": "How we analyse",
        "versao": lambda v, d: f"Dataset {v}, updated {d}.",
        "avisar": "https://github.com/contasemcampo/contasemcampo.github.io/issues",
        "fonte_comparativa": "comparative column of the next statement",
        "fonte_propria": "the year's own statement",
        "fonte_resumida": "summary publication",
        "fonte_curta": {"comparativa": "comparative", "propria": "own year", "resumida": "summary"},
        "moeda": "BRL", "mi": "m",
    },
}


def ler_csv(nome: str) -> list[dict]:
    """Lê um CSV de ``dados/`` como lista de dicionários de texto."""
    with (DADOS / nome).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def numero(v: str) -> float | None:
    """Converte o texto de uma célula em número, ou None se vazio."""
    if v is None or v.strip() == "":
        return None
    try:
        return float(v)
    except ValueError:
        return None


def fmt(v: float | None, formato: str, lang: str) -> str:
    """Formata um valor como o painel faz (R$ mi, %, x), no idioma pedido."""
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "—"
    t = TXT[lang]
    def n(x: float, casas: int) -> str:
        s = f"{x:,.{casas}f}"
        if lang == "pt":
            s = s.replace(",", "\x00").replace(".", ",").replace("\x00", ".")
        return s.rstrip("0").rstrip(",." if casas else "") if casas else s
    if formato == "fracao":
        return n(v * 100, 1) + "%"
    if formato == "pct":
        return n(v, 1) + "%"
    if formato in ("x", "num"):
        return n(v, 2)
    if formato in ("pessoas", "inteiro"):
        return n(v, 0)
    # Valores em R$ milhões inteiros, arredondados meio para cima
    # (79,4 -> 79; 0,5 -> 1). Sinal antes da moeda: "-R$ 79 mi".
    # Valor diferente de zero que arredonda para zero vira "< R$ 1 mi"
    # (ou "> -R$ 1 mi", se negativo), para não parecer zero de verdade.
    inteiro = math.floor(abs(v) + 0.5)
    if inteiro == 0 and v != 0:
        return (f"&gt; -{t['moeda']} 1 {t['mi']}" if v < 0
                else f"&lt; {t['moeda']} 1 {t['mi']}")
    sinal = "-" if v < 0 and inteiro > 0 else ""
    return f"{sinal}{t['moeda']} {n(inteiro, 0)} {t['mi']}"


def rolagem(tabela: str, rotulo: str) -> str:
    """Envolve uma tabela num contêiner que rola para o lado em telas estreitas.

    Sem isso, tabelas largas empurram a página inteira para fora da tela no
    celular. O contêiner recebe foco pelo teclado e um rótulo para leitores de
    tela, como pedem as regras de acessibilidade para regiões roláveis.
    """
    return (f'<div class="obs-tabela-rolagem" role="region" tabindex="0" '
            f'aria-label="{html.escape(rotulo, quote=True)}">{tabela}</div>')


def link_issue(titulo: str) -> str:
    """Endereço para abrir um aviso no GitHub com o título já preenchido."""
    return ISSUES_NOVA + quote(titulo)


def front_matter(arquivo: Path) -> dict:
    """Lê o front matter YAML simples de um .qmd (campos e listas em linha)."""
    texto = arquivo.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---", texto, re.S)
    meta: dict = {}
    if not m:
        return meta
    for linha in m.group(1).splitlines():
        mm = re.match(r"^(\w[\w-]*):\s*(.*)$", linha)
        if not mm:
            continue
        chave, valor = mm.group(1), mm.group(2).strip()
        if valor.startswith("[") and valor.endswith("]"):
            meta[chave] = [x.strip().strip('"').strip("'") for x in valor[1:-1].split(",") if x.strip()]
        else:
            meta[chave] = valor.strip('"').strip("'")
    return meta


def indice_analises() -> list[dict]:
    """Varre os posts das duas línguas e devolve os metadados de cada um."""
    itens = []
    for lang in ("pt", "en"):
        pasta = RAIZ / TXT[lang]["posts"]
        for qmd in sorted(pasta.glob("*/index.qmd")):
            meta = front_matter(qmd)
            if not meta.get("title") or meta.get("draft") == "true":
                continue
            itens.append({
                "lang": lang,
                # Relativo à raiz do idioma (en/ para o inglês)
                "href": f"{TXT[lang]['posts'].removeprefix('en/')}/{qmd.parent.name}/index.html",
                "title": meta["title"], "description": meta.get("description", ""),
                "date": meta.get("date", ""), "categories": meta.get("categories", []),
                "clubes": meta.get("clubes", []), "temas": meta.get("temas", []),
                "base": meta.get("base", ""),
            })
    return itens


MESES = {
    "pt": ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
           "agosto", "setembro", "outubro", "novembro", "dezembro"],
    "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
}


def data_legivel(iso: str, lang: str) -> str:
    """Escreve uma data AAAA-MM-DD como no resto do site.

    Português por extenso ("13 de dezembro de 2026"), como nas listas de
    análises; inglês abreviado ("Dec 13, 2026"), como no Compare. Se o texto
    não for uma data nesse formato, devolve-o como veio.
    """
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", str(iso).strip())
    if not m or not 1 <= int(m.group(2)) <= 12:
        return str(iso)
    ano, mes, dia = int(m.group(1)), MESES[lang][int(m.group(2)) - 1], int(m.group(3))
    return f"{dia} de {mes} de {ano}" if lang == "pt" else f"{mes} {dia}, {ano}"


def cor_texto(hexa: str) -> str:
    """Escolhe branco ou quase-preto para o texto sobre a cor de fundo do medalhão."""
    h = hexa.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    return "#0d0d0d" if lum > 0.55 else "#ffffff"


def periodo(anos: list[int], lang: str) -> str:
    """Escreve o intervalo e a contagem de exercícios, com singular e plural."""
    n = len(anos)
    faixa = f"{anos[0]}" if anos[0] == anos[-1] else f"{anos[0]}–{anos[-1]}"
    if lang == "pt":
        return f"{faixa} · {n} exercício{'s' if n != 1 else ''}"
    return f"{faixa} · {n} year{'s' if n != 1 else ''}"


def regime_legivel(regime: str | None, lang: str) -> str:
    """Traduz o código do regime da entidade para texto."""
    if not regime:
        return TXT[lang]["nd"]
    return TXT[lang].get(regime, regime)


def ordinal(n: int, lang: str) -> str:
    """Escreve a posição como ordinal: 8º em português, 8th em inglês."""
    if lang == "pt":
        return f"{n}º"
    sufixo = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{sufixo}"


def bloco_campo(linhas: list[dict], lang: str) -> str:
    """Monta a seção "Em campo": divisão, posição, pontos e público por ano.

    Usa só campos que já estão no ``painel.csv`` do site
    (``posicao_na_divisao``, ``pontos_divisao`` e ``publico_medio_mandante``).
    Série C e D ainda não têm posição e pontos na base e aparecem com traço.
    A coluna de público só entra se o clube tiver algum ano com o dado.

    Args:
        linhas: linhas do painel do clube, em ordem de ano.
        lang: "pt" ou "en".

    Returns:
        Markdown da seção, ou texto vazio se o clube não tiver posição nem pontos.
    """
    t = TXT[lang]
    col = t["campo_col"]
    tem = lambda campo: any(numero(l.get(campo, "")) is not None for l in linhas)
    if not (tem("posicao_na_divisao") or tem("pontos_divisao")):
        return ""
    tem_pub = tem("publico_medio_mandante")
    cab = (f"<th>{col['ano']}</th><th>{col['divisao']}</th>"
           f"<th>{col['posicao']}</th><th>{col['pontos']}</th>")
    if tem_pub:
        cab += f"<th>{col['publico']}</th>"
    corpo = ""
    for l in linhas:
        div = t["campo_div"].get(l.get("divisao_disputada") or "", "—")
        pos = numero(l.get("posicao_na_divisao", ""))
        pts = numero(l.get("pontos_divisao", ""))
        cels = (f"<th>{l['ano']}</th><td>{div}</td>"
                f"<td>{ordinal(int(pos), lang) if pos is not None else '—'}</td>"
                f"<td>{fmt(pts, 'inteiro', lang)}</td>")
        if tem_pub:
            pub = numero(l.get("publico_medio_mandante", ""))
            cels += f"<td>{t['campo_sem_publico'] if pub == 0 else fmt(pub, 'pessoas', lang)}</td>"
        corpo += f"<tr>{cels}</tr>"
    notas = t["campo_nota"] + (" " + t["campo_nota_publico"] if tem_pub else "")
    tabela = rolagem(f'<table class="obs-tabela"><thead><tr>{cab}</tr></thead>'
                     f'<tbody>{corpo}</tbody></table>', t["rolagem"](t["campo"]))
    return f'''
## {t["campo"]}

{t["campo_intro"]}

```{{=html}}
{tabela}
<p class="obs-indicador-nota">{notas}</p>
```
'''


def bloco_alem(mods: list[dict], n_clubes_tr: int, lang: str) -> str:
    """Monta a seção "Além do balanço": feminino e transferências por ano.

    Só mostra agregados (decisão da fase B): a situação do futebol feminino nas
    demonstrações e, para os clubes que publicam listas por atleta, o número de
    operações e a soma listada. Sem atleta, contraparte ou valor do feminino.

    Args:
        mods: linhas de ``modulos.csv`` do clube, em ordem de ano.
        n_clubes_tr: quantos clubes têm listas de transferências no site.
        lang: "pt" ou "en".

    Returns:
        Markdown da seção, ou texto vazio se o clube não tiver nada.
    """
    if not mods:
        return ""
    t = TXT[lang]
    col = t["alem_col"]
    tem_tr = any(numero(m.get(k, "")) is not None for m in mods
                 for k in ("transf_receita_n", "transf_aquisicao_n"))
    def ops(m: dict, chave: str) -> str:
        qtd, soma = numero(m.get(f"transf_{chave}_n", "")), numero(m.get(f"transf_{chave}_rs", ""))
        if qtd is None:
            return "—"
        return f"{fmt(soma, 'rs', lang)} <span class='obs-ui'>({t['operacoes'](int(qtd))})</span>"
    cab = f"<th>{col['ano']}</th><th>{col['fem']}</th>"
    if tem_tr:
        cab += f"<th>{col['rec']}</th><th>{col['aq']}</th>"
    corpo = ""
    for m in mods:
        fem = t["fem_valor"].get(m.get("feminino_situacao") or "", "—")
        cels = f"<th>{m['ano']}</th><td>{fem}</td>"
        if tem_tr:
            cels += f"<td>{ops(m, 'receita')}</td><td>{ops(m, 'aquisicao')}</td>"
        corpo += f"<tr>{cels}</tr>"
    notas = t["alem_nota_fem"] + (" " + t["alem_nota_tr"](n_clubes_tr) if tem_tr else "")
    tabela_alem = rolagem(f'<table class="obs-tabela obs-alem"><thead><tr>{cab}</tr></thead>'
                          f'<tbody>{corpo}</tbody></table>', t["rolagem"](t["alem"]))
    return f'''
## {t["alem"]}

{t["alem_intro"]}

```{{=html}}
{tabela_alem}
<p class="obs-indicador-nota">{notas}</p>
```
'''


def pagina_clube(c: dict, linhas: list[dict], inds: dict, analises: list[dict],
                 versao: dict, lang: str, mods: list[dict] | None = None,
                 n_clubes_tr: int = 0) -> str:
    """Monta o .qmd de um clube num idioma.

    Args:
        c: registro do clube em ``clubes.json``.
        linhas: linhas do painel desse clube, em ordem de ano.
        inds: dicionário campo -> metadados do indicador.
        analises: índice de análises (todas as línguas).
        versao: conteúdo de ``versao.json``.
        lang: "pt" ou "en".
        mods: linhas de ``modulos.csv`` do clube (feminino e transferências).
        n_clubes_tr: quantos clubes têm listas de transferências no site.
    """
    t = TXT[lang]
    ultimo = linhas[-1]
    ano_ult = ultimo["ano"]
    rot = lambda campo: (inds[campo]["rotulo_pt"] if lang == "pt" else inds[campo]["rotulo_en"]) if campo in inds else campo
    fmto = lambda campo: inds[campo]["formato"] if campo in inds else "rs"

    # Entidade: SAF a partir de que ano, ou associação
    anos_saf = [int(l["ano"]) for l in linhas if l.get("regime_entidade") == "SAF"]
    regimes = sorted({l.get("regime_entidade") for l in linhas if l.get("regime_entidade")})
    if anos_saf:
        entidade = t["entidade_saf_desde"](min(anos_saf))
        if len(regimes) > 1:
            outros = [regime_legivel(r, lang) for r in regimes if r != "SAF"]
            entidade += f" · {', '.join(outros)} " + ("antes" if lang == "pt" else "before")
    elif regimes == ["associacao"]:
        entidade = t["entidade_assoc"]
    else:
        entidade = ", ".join(regime_legivel(r, lang) for r in regimes) or t["nd"]
    divisoes = ", ".join(f"{l['ano']} {l['divisao_disputada']}" for l in linhas if l.get("divisao_disputada")) or "—"

    # Retrato: os campos com valor no último exercício
    cartoes = []
    for campo in RETRATO:
        v = numero(ultimo.get(campo, ""))
        if v is None:
            continue
        classe = " obs-negativo" if fmt(v, fmto(campo), lang).startswith("-") else ""
        cartoes.append(f'<div class="obs-cartao"><span class="obs-cartao-rotulo">{rot(campo)}</span>'
                       f'<span class="obs-num{classe}">{fmt(v, fmto(campo), lang)}</span></div>')
    notas = []
    if str(ultimo.get("exercicio_parcial", "")).startswith("S"):
        notas.append(t["col"]["parcial"])
    if re.search("comparativ", str(ultimo.get("fonte_exercicio", "")), re.I):
        notas.append(t["fonte_comparativa"])
    if ultimo.get("tem_ressalva") == "S":
        notas.append(t["limitacao_retrato"])
    nota_retrato = t["retrato_nota"] + (f" ({'; '.join(notas)}.)" if notas else "")

    # Tabela ano a ano com os campos do retrato
    campos_tab = [cp for cp in RETRATO if any(numero(l.get(cp, "")) is not None for l in linhas)]
    cab = "".join(f"<th>{rot(cp)}</th>" for cp in campos_tab)
    corpo = ""
    tem_reapres = False
    for l in linhas:
        cels = "".join(f"<td>{fmt(numero(l.get(cp, '')), fmto(cp), lang)}</td>" for cp in campos_tab)
        marca = ""
        if l.get("reapresentacao_status") in REAPRESENTADO:
            tem_reapres = True
            marca = (f'<span class="obs-marca" aria-hidden="true">†</span>'
                     f'<span class="visually-hidden"> ({t["reapres_rotulo"]})</span>')
        corpo += f"<tr><th>{l['ano']}{marca}</th>{cels}</tr>"
    tabela = rolagem(f'<table class="obs-tabela"><thead><tr><th>{t["col"]["ano"]}</th>{cab}</tr></thead>'
                     f'<tbody>{corpo}</tbody></table>', t["rolagem"](t["tabela"]))
    if tem_reapres:
        tabela += f'\n<p class="obs-indicador-nota">{t["reapres_nota"]}</p>'

    # Indicadores que o Compare já mostra, com a fórmula de indicadores.csv
    campos_ind = [cp for cp in INDICADORES_CLUBE
                  if cp in inds and any(numero(l.get(cp, "")) is not None for l in linhas)]
    tabela_ind = ""
    if campos_ind:
        cab_i = "".join(f"<th>{rot(cp)}</th>" for cp in campos_ind)
        corpo_i = "".join(
            f"<tr><th>{l['ano']}</th>"
            + "".join(f"<td>{fmt(numero(l.get(cp, '')), fmto(cp), lang)}</td>" for cp in campos_ind)
            + "</tr>" for l in linhas)
        chave_desc = "descricao_pt" if lang == "pt" else "description_en"
        formulas = " ".join(f"{rot(cp)}: {inds[cp][chave_desc].rstrip('.')}." for cp in campos_ind)
        tabela_ind = (rolagem(f'<table class="obs-tabela"><thead><tr><th>{t["col"]["ano"]}</th>{cab_i}</tr></thead>'
                              f'<tbody>{corpo_i}</tbody></table>', t["rolagem"](t["indicadores"]))
                      + f'\n<p class="obs-indicador-nota">{html.escape(formulas)}</p>')

    bloco_ind = (f"### {t['indicadores']}\n\n```{{=html}}\n{tabela_ind}\n```\n"
                 if tabela_ind else "")

    # Fontes e limitações, ano a ano
    def fonte(l: dict) -> str:
        f = str(l.get("fonte_exercicio", "") or "")
        if re.search("comparativ", f, re.I):
            return t["fonte_curta"]["comparativa"]
        if re.search("resum", f, re.I):
            return t["fonte_curta"]["resumida"]
        return t["fonte_curta"]["propria"] if f else "—"
    fontes = "".join(
        f"<tr><th>{l['ano']}</th><td>{regime_legivel(l.get('regime_entidade'), lang)}</td>"
        f"<td>{l.get('divisao_disputada') or '—'}</td><td>{l.get('nome_auditor_padronizado') or t['nd']}</td>"
        f"<td>{t['sim'] if l.get('tem_ressalva') == 'S' else t['nao']}</td><td>{fonte(l)}</td>"
        f"<td>{t['sim'] if str(l.get('exercicio_parcial', '')).startswith('S') else t['nao']}</td>"
        f"<td>{t['sim'] if l.get('tem_decisao') == 'S' else t['nao']}</td></tr>" for l in linhas)
    c_ = t["col"]
    tabela_fontes = rolagem(
        f'<table class="obs-tabela obs-fontes"><thead><tr><th>{c_["ano"]}</th><th>{c_["entidade"]}</th>'
        f'<th>{c_["divisao"]}</th><th>{c_["auditor"]}</th><th>{c_["ressalva"]}</th><th>{c_["fonte"]}</th>'
        f'<th>{c_["parcial"]}</th><th>{c_["decisao"]}</th></tr></thead><tbody>{fontes}</tbody></table>',
        t["rolagem"](t["fontes"]))

    # Análises relacionadas (mesma língua, clube citado)
    rel = sorted([a for a in analises if a["lang"] == lang and c["slug"] in a["clubes"]],
                 key=lambda a: a["date"], reverse=True)
    pref = "../../" if lang == "pt" else "../../"
    lista_rel = ("<ul class='obs-lista-analises'>" + "".join(
        f"<li><a href='{pref}{a['href']}'>{a['title']}</a> <span class='obs-ui'>{data_legivel(a['date'], lang)}</span></li>" for a in rel)
        + "</ul>") if rel else f"<p class='obs-vazio'>{t['sem_analises']}</p>"

    # Entidade paralela: a associação que continua publicando depois da SAF.
    par = c.get("entidade_paralela") or []
    bloco_par = ""
    if par:
        papeis = [r["papel"] for r in par if r.get("papel")]
        intro = t["paralela_intro"].get(papeis[0] if papeis else "", "") if papeis else ""
        cp = t["paralela_col"]
        rotulo_par = t["rolagem"](t["paralela"])
        linhas_par = "".join(
            f"<tr><th>{r['ano']}</th><td>{r.get('nome_entidade') or '—'}</td>"
            f"<td>{fmt(r.get('receita_rec'), 'rs', lang)}</td>"
            f"<td>{fmt(r.get('divida_identificada_total'), 'rs', lang)}</td>"
            f"<td>{fmt(r.get('patrimonio_liq'), 'rs', lang)}</td></tr>" for r in par)
        bloco_par = f'''
## {t["paralela"]}

{intro}

```{{=html}}
<div class="obs-tabela-rolagem" role="region" tabindex="0" aria-label="{html.escape(rotulo_par, quote=True)}"><table class="obs-tabela obs-paralela"><thead><tr><th>{cp["ano"]}</th><th>{cp["entidade"]}</th>
<th>{cp["receita"]}</th><th>{cp["divida"]}</th><th>{cp["pl"]}</th></tr></thead>
<tbody>{linhas_par}</tbody></table></div>
<p class="obs-indicador-nota">{t["paralela_nota"]}</p>
```
'''

    pend = c.get("anos_sem_demonstracao") or []
    if pend:
        falta = (f'{t["falta_txt"](pend)} [{t["falta_acao"]}]'
                 f'({link_issue(t["falta_titulo"](c["nome"]))}).')
    else:
        falta = t["falta_nada"]
    # Cobertura: período na base e anos que faltam, logo no cabeçalho
    cobertura = t["cobertura"](periodo(sorted(int(a) for a in c["anos"]), lang))
    if pend:
        cobertura += " · " + t["cobertura_falta"](pend)
    versao_txt = t["versao"](versao["versao"], data_legivel(versao["data"], lang))
    erro = (f'{t["erro_link"]} <a href="{html.escape(link_issue(t["erro_titulo"](c["nome"])), quote=True)}">'
            f'{t["erro_acao"]}</a>.')

    texto_extra = RAIZ / t["textos"] / f"{c['slug']}.md"
    editorial = texto_extra.read_text(encoding="utf-8").strip() if texto_extra.exists() else ""

    # Minigráficos: SVG desenhado aqui e embutido na página (sem arquivo de dados)
    anos_clube = [int(l["ano"]) for l in linhas]
    figs = []
    for campo in RETRATO:
        pts = {int(l["ano"]): (numero(l.get(campo, "")), numero(l.get("saf_validada", "")) == 1)
               for l in linhas if numero(l.get(campo, "")) is not None}
        if not pts:
            continue
        svg = svg_graficos.serie(pts, anos_clube, fmto(campo), lang, f"{rot(campo)}, {c['nome']}")
        figs.append(f'<figure class="obs-mini"><figcaption>{rot(campo)}</figcaption>{svg}</figure>')
    minis = f'<div class="obs-mini-grid">{"".join(figs)}</div>'

    compare_url = f"{t['compare']}?clubes={c['slug']}&indicador=receita_rec"
    titulo = c["nome"]
    desc = (f"Receitas, resultado, patrimônio, dívidas e caixa do {titulo}, ano a ano, a partir dos balanços publicados."
            if lang == "pt" else
            f"{titulo}'s revenue, results, equity, debt and cash, year by year, from its published statements.")

    return f'''---
title: "{titulo}"
description: "{desc}"
---

```{{=html}}
<header class="obs-clube-cab">
  <div class="obs-medalhao" style="--c1:{c['cor1']};--c2:{c['cor2']};--ct:{cor_texto(c['cor1'])}" aria-hidden="true">{c['sigla']}</div>
  <div>
    <p class="obs-ui obs-clube-meta">{c['uf']} · {entidade}</p>
    <p class="obs-ui obs-clube-meta"><strong>{t['divisoes']}:</strong> {divisoes}</p>
    <p class="obs-ui obs-clube-meta">{cobertura} · {versao_txt}</p>
  </div>
</header>
```

{editorial}

## {t['retrato'](ano_ult)}

```{{=html}}
<div class="obs-cartoes">{''.join(cartoes)}</div>
<p class="obs-indicador-nota">{nota_retrato}</p>
```

## {t['evolucao']}

```{{=html}}
{minis}
<p class="obs-legenda-saf">{t['evolucao_nota']}</p>
<p class="obs-acoes"><a class="obs-botao" href="{compare_url}">{t['comparar'](titulo)}</a></p>
```

### {t['tabela']}

```{{=html}}
{tabela}
```

{bloco_ind}
{bloco_campo(linhas, lang)}
{bloco_par}
{bloco_alem(mods or [], n_clubes_tr, lang)}
## {t['analises']}

```{{=html}}
{lista_rel}
```

## {t['fontes']}

```{{=html}}
{tabela_fontes}
<p class="obs-indicador-nota">{t['fontes_nota']} {versao_txt} <a href="{t['como']}">{t['como_link']}</a>.</p>
<p class="obs-indicador-nota">{erro}</p>
```

## {t['falta']}

{falta}
'''


def chave_alfabetica(nome: str) -> str:
    """Chave de ordenação sem acentos e sem diferença entre maiúsculas e minúsculas."""
    sem_acento = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode()
    return sem_acento.casefold()


def pagina_indice(clubes: list[dict], lang: str) -> str:
    """Monta a grade de clubes de um idioma."""
    t = TXT[lang]
    # Ordem alfabética como o leitor espera: sem distinguir maiúsculas e acentos
    # (Náutico antes de Novorizontino, CRB entre Coritiba e Criciúma).
    clubes = sorted(clubes, key=lambda c: chave_alfabetica(c["nome"]))
    cartoes = "".join(
        f'<a class="obs-clube-card" href="{c["slug"]}/index.html">'
        f'<span class="obs-medalhao obs-medalhao-p" style="--c1:{c["cor1"]};--c2:{c["cor2"]};--ct:{cor_texto(c["cor1"])}" aria-hidden="true">{c["sigla"]}</span>'
        f'<span class="obs-clube-card-nome">{c["nome"]}</span>'
        f'<span class="obs-ui obs-clube-card-anos">{periodo(c["anos"], lang)}</span></a>'
        for c in clubes)
    return f'''---
title: "{t['indice_titulo']}"
description: "{t['indice_desc']}"
page-layout: full
---

[{t['indice_intro']}]{{.obs-coluna-intro}}

```{{=html}}
<div class="obs-clubes-grade">{cartoes}</div>
```
'''


def main() -> None:
    """Gera índice de análises, páginas de clubes e grades, nas duas línguas."""
    if not (DADOS / "painel.csv").exists():
        raise SystemExit("dados/painel.csv não existe; rode construir.sh ou copie data/site do repositório de dados.")
    painel = ler_csv("painel.csv")
    clubes = json.loads((DADOS / "clubes.json").read_text(encoding="utf-8"))
    inds = {d["campo"]: d for d in ler_csv("indicadores.csv")}
    versao = json.loads((DADOS / "versao.json").read_text(encoding="utf-8"))

    modulos = ler_csv("modulos.csv") if (DADOS / "modulos.csv").exists() else []
    mods_por_id: dict[str, list[dict]] = {}
    for m in modulos:
        mods_por_id.setdefault(m["clube_id"], []).append(m)
    for lista in mods_por_id.values():
        lista.sort(key=lambda m: int(m["ano"]))
    n_clubes_tr = len({m["clube_id"] for m in modulos if numero(m.get("transf_receita_n", ""))
                       is not None or numero(m.get("transf_aquisicao_n", "")) is not None})

    analises = indice_analises()
    (DADOS / "analises.json").write_text(json.dumps(analises, ensure_ascii=False, indent=1), encoding="utf-8")

    por_clube: dict[str, list[dict]] = {}
    for l in painel:
        por_clube.setdefault(l["clube"], []).append(l)
    for lista in por_clube.values():
        lista.sort(key=lambda l: int(l["ano"]))

    for lang in ("pt", "en"):
        pasta = RAIZ / TXT[lang]["pasta"]
        for antiga in pasta.glob("*/"):
            if antiga.name not in ("_textos", "_texts"):
                shutil.rmtree(antiga)
        gerados = 0
        for c in clubes:
            linhas = por_clube.get(c["clube"])
            if not linhas:
                continue
            destino = pasta / c["slug"]
            destino.mkdir(parents=True, exist_ok=True)
            (destino / "index.qmd").write_text(pagina_clube(c, linhas, inds, analises, versao, lang,
                                                               mods_por_id.get(str(c["clube_id"]), []), n_clubes_tr), encoding="utf-8")
            gerados += 1
        (pasta / "index.qmd").write_text(pagina_indice([c for c in clubes if c["clube"] in por_clube], lang), encoding="utf-8")
        print(f"{lang}: {gerados} páginas de clubes em {pasta.relative_to(RAIZ)}/")
    print(f"analises.json: {len(analises)} textos indexados")


if __name__ == "__main__":
    main()
