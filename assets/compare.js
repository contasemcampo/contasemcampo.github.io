/*
  Compare: troca gráficos prontos (SVG gerados na compilação por
  scripts/gerar_graficos.py). Nenhum arquivo de dados é baixado: a página traz
  só um índice sem valores (#obs-compare-dados) e este script busca o SVG do
  indicador escolhido e pinta os clubes selecionados trocando atributos.

  Para mudar textos, edite TEXTOS abaixo. Para mudar cores e espessuras, edite
  as classes .obs-g-* em theme/base.scss.
*/
(function () {
  "use strict";

  const TEXTOS = {
    pt: {
      indicador: "Indicador", clubes: "Clubes",
      adicionar: "Digite o nome de um clube", limpar: "Limpar",
      remover: c => `Remover ${c}`, limite: n => `Até ${n} clubes por vez. Remova um para incluir outro.`,
      ano: "Ano do ranking",
      nenhumClube: "Escolha até quatro clubes para destacá-los no gráfico.",
      semDado: "Nenhum dos clubes escolhidos tem esse número publicado. Campo vazio significa ausência de fonte, não zero.",
      legenda: "Cada linha cinza é um clube. Os escolhidos aparecem em cor. Ponto cheio: a entidade que publicou o balanço era SAF. Ponto vazado: associação ou outra forma jurídica. Linha interrompida: ano sem dado.",
      ranking: a => `Todos os clubes em ${a}`,
      top: n => `Comparar os ${n} primeiros`,
      copiarLink: "Copiar link desta comparação", copiado: "Link copiado",
      versao: (v, d) => `Base ${v}, atualizada em ${d}.`,
      avisos: "Antes de comparar",
      avisoMisto: "A seleção mistura SAF e associação. Os formatos de balanço diferem; veja o que muda nas contas.",
      aviso: {
        parcial: c => `${c}: ao menos um exercício cobre só parte do ano.`,
        comparativo: c => `${c}: ao menos um ano foi lido da coluna comparativa do balanço seguinte, não do documento do próprio ano.`,
        ressalva: c => `${c}: ao menos um ano tem limitação da fonte registrada na base (não é a opinião do auditor).`,
        decisao: c => `${c}: ao menos um valor foi ajustado por decisão metodológica (ver Como analisamos).`
      },
      relacionadas: "Análises sobre este tema",
      nenhumaRelacionada: "Ainda não há análise publicada sobre este tema.",
      oQueMuda: "SAF ou associação: o que muda nas contas",
      oQueMudaHref: "analises/posts/2026-11-saf-ou-associacao/index.html",
      falhou: "Não foi possível carregar o gráfico. Recarregue a página."
    },
    en: {
      indicador: "Indicator", clubes: "Clubs",
      adicionar: "Type a club name", limpar: "Clear",
      remover: c => `Remove ${c}`, limite: n => `Up to ${n} clubs at a time. Remove one to add another.`,
      ano: "Ranking year",
      nenhumClube: "Pick up to four clubs to highlight them in the chart.",
      semDado: "None of the chosen clubs has published this figure. A blank means no source, not zero.",
      legenda: "Each grey line is a club. The ones you pick are coloured. Filled dot: the reporting entity was an SAF. Hollow dot: association or other legal form. Broken line: year without data.",
      ranking: a => `All clubs in ${a}`,
      top: n => `Compare the top ${n}`,
      copiarLink: "Copy link to this comparison", copiado: "Link copied",
      versao: (v, d) => `Dataset ${v}, updated ${d}.`,
      avisos: "Before comparing",
      avisoMisto: "The selection mixes SAFs and associations. Their statements follow different formats; see what changes.",
      aviso: {
        parcial: c => `${c}: at least one financial year covers only part of the year.`,
        comparativo: c => `${c}: at least one year was read from the comparative column of the next statement, not from that year's own document.`,
        ressalva: c => `${c}: at least one year has a source limitation recorded in the dataset (not the auditor's opinion).`,
        decisao: c => `${c}: at least one value was adjusted by a methodological decision (see How we analyse).`
      },
      relacionadas: "Analyses on this theme",
      nenhumaRelacionada: "No analysis published on this theme yet.",
      oQueMuda: "SAF or association: what changes in the books",
      oQueMudaHref: "../analises/posts/2026-11-saf-ou-associacao/index.html",
      falhou: "The chart could not be loaded. Please reload the page."
    }
  };

  const MAX_CLUBES = 4;
  const LARGURA_ESTREITA = 600; // abaixo disso usa o SVG "estreito"

  const raiz = document.getElementById("obs-compare");
  const fonte = document.getElementById("obs-compare-dados");
  if (!raiz || !fonte) return;
  const M = JSON.parse(fonte.textContent);
  const T = TEXTOS[M.lang] || TEXTOS.pt;

  /** Cria um elemento com atributos e filhos. */
  function el(tag, attrs, ...filhos) {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === null || v === undefined || v === false) continue;
      if (k === "texto") e.textContent = v;
      else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
      else e.setAttribute(k, v === true ? "" : v);
    }
    for (const f of filhos) if (f !== null && f !== undefined) e.append(f);
    return e;
  }

  // Datas ISO (2026-12-13) escritas como no resto do site.
  const formatoData = new Intl.DateTimeFormat(M.lang === "en" ? "en-US" : "pt-BR",
    M.lang === "en" ? { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" }
      : { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
  const data = iso => { const d = new Date(`${iso}T00:00:00Z`); return isNaN(d) ? iso : formatoData.format(d) };
  // "Receita comparável" vira "receita comparável", mas siglas como AFAC ficam.
  const minuscula = r => /^\p{Lu}{2}/u.test(r) ? r : r.charAt(0).toLowerCase() + r.slice(1);
  const semAcento = s => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
  const indicadores = M.temas.flatMap(t => t.itens.map(i => ({ ...i, tema: t.id })));
  const temaDe = campo => M.temas.find(t => t.itens.some(i => i.campo === campo));
  const clubePorSlug = new Map(M.clubes.map(c => [c.slug, c]));
  const nomeDe = slug => (clubePorSlug.get(slug) || { nome: slug }).nome;

  // ---------- Estado inicial (vem do endereço, como antes) ----------
  const params = new URLSearchParams(window.location.search);
  let indicador = indicadores.find(i => i.campo === params.get("indicador"))
    || indicadores.find(i => i.campo === "receita_rec") || indicadores[0];
  let selecao = (params.get("clubes") || "").split(",").filter(s => clubePorSlug.has(s)).slice(0, MAX_CLUBES)
    .map((slug, i) => ({ slug, slot: i + 1 }));
  let ano = Number(params.get("ano")) || null;
  if (!params.get("clubes")) {
    // Sem clubes no endereço (atalhos da página inicial, menu): destaca os três
    // primeiros do próprio indicador, para nunca abrir com clubes sem o número.
    const anoRef = String(indicador.anos.includes(ano) ? ano : indicador.anos[0]);
    selecao = (indicador.ranking[anoRef] || []).slice(0, 3).map((slug, i) => ({ slug, slot: i + 1 }));
  }

  // ---------- Esqueleto da página ----------
  const abas = el("div", { class: "obs-temas", role: "tablist" });
  const pergunta = el("p", { class: "obs-tema-pergunta" });
  const selInd = el("select", { "aria-label": T.indicador });
  const chips = el("div", { class: "obs-chips", role: "list" });
  const listaId = "obs-lista-clubes";
  const entrada = el("input", { type: "text", list: listaId, autocomplete: "off", "aria-label": T.adicionar });
  const aviso = el("p", { class: "obs-seletor-aviso", "aria-live": "polite" });
  const datalist = el("datalist", { id: listaId }, ...M.clubes.map(c => el("option", { value: c.nome })));
  const nota = el("p", { class: "obs-indicador-nota" });
  const mensagem = el("div");
  const figLinhas = el("figure", { class: "obs-figura" });
  const avisosBox = el("div");
  const selAno = el("select", { "aria-label": T.ano });
  const tituloRanking = el("h3");
  const figRanking = el("figure", { class: "obs-figura obs-ranking-janela", tabindex: "0" });
  const versaoTxt = el("span", { class: "obs-ui obs-versao", texto: T.versao(M.versao, data(M.data)) });
  const copiar = el("button", { type: "button", class: "obs-botao", texto: T.copiarLink });
  const relacionadas = el("section", { class: "obs-relacionadas" });

  raiz.replaceChildren(
    el("div", { class: "obs-compare-topo" }, abas, pergunta,
      el("div", { class: "obs-seletor" }, el("label", { class: "obs-seletor-rotulo", texto: T.indicador }),
        el("div", { class: "obs-seletor-corpo" }, el("div", { class: "obs-seletor-linha" }, selInd)))),
    el("div", { class: "obs-seletor" }, el("span", { class: "obs-seletor-rotulo", texto: T.clubes }),
      el("div", { class: "obs-seletor-corpo" }, chips,
        el("div", { class: "obs-seletor-linha" }, entrada,
          el("button", { type: "button", class: "obs-botao", texto: T.limpar, onclick: () => { selecao = []; aviso.textContent = ""; atualizar() } })),
        aviso), datalist),
    nota, mensagem, figLinhas,
    el("p", { class: "obs-legenda-saf", texto: T.legenda }),
    avisosBox,
    el("div", { class: "obs-seletor" }, el("label", { class: "obs-seletor-rotulo", texto: T.ano }),
      el("div", { class: "obs-seletor-corpo" }, el("div", { class: "obs-seletor-linha" }, selAno))),
    el("div", { class: "obs-ranking-topo" }, tituloRanking,
      el("button", { type: "button", class: "obs-botao", texto: T.top(MAX_CLUBES), onclick: topN })),
    figRanking,
    el("p", { class: "obs-acoes" }, copiar, versaoTxt),
    relacionadas
  );

  // ---------- Carregar e pintar os SVGs ----------
  const cache = new Map();
  /** Busca um SVG (com cache) e o coloca dentro de ``alvo``. */
  async function mostrarSvg(alvo, arquivo) {
    const url = M.graficos + arquivo;
    alvo.dataset.arquivo = url;
    try {
      if (!cache.has(url)) cache.set(url, fetch(url).then(r => { if (!r.ok) throw new Error(r.status); return r.text() }));
      const texto = await cache.get(url);
      if (alvo.dataset.arquivo !== url) return; // outro pedido chegou depois
      alvo.innerHTML = texto;
      destacar(alvo);
    } catch (e) {
      cache.delete(url);
      alvo.replaceChildren(el("p", { class: "obs-aviso", texto: T.falhou }));
    }
  }

  /** Marca data-slot nos clubes escolhidos e afasta os nomes que se sobrepõem. */
  function destacar(alvo) {
    const slots = new Map(selecao.map(s => [s.slug, s.slot]));
    const grupos = alvo.querySelectorAll("[data-clube]");
    for (const g of grupos) {
      const slot = slots.get(g.dataset.clube);
      if (slot) { g.setAttribute("data-slot", slot); g.parentNode.appendChild(g) }
      else g.removeAttribute("data-slot");
    }
    // Nomes no fim das linhas: empurra para baixo os que ficariam colados
    const nomes = [...alvo.querySelectorAll("[data-slot] .obs-g-nome")]
      .map(t => ({ t, y: Number(t.dataset.y) })).sort((a, b) => a.y - b.y);
    let anterior = -Infinity;
    for (const n of nomes) {
      const y = Math.max(n.y, anterior + 15);
      n.t.setAttribute("y", y);
      anterior = y;
    }
    if (alvo === figRanking) rolarAteDestaque();
  }

  /** Rola a janela do ranking (só ela, não a página) até o clube destacado mais alto. */
  function rolarAteDestaque() {
    const barras = [...figRanking.querySelectorAll(".obs-g-barra[data-slot] rect")];
    if (!barras.length || figRanking.scrollHeight <= figRanking.clientHeight) return;
    const caixa = figRanking.getBoundingClientRect();
    const topo = Math.min(...barras.map(r => r.getBoundingClientRect().top)) - caixa.top + figRanking.scrollTop;
    const fundo = Math.max(...barras.map(r => r.getBoundingClientRect().bottom)) - caixa.top + figRanking.scrollTop;
    const visivel = topo >= figRanking.scrollTop && fundo <= figRanking.scrollTop + figRanking.clientHeight;
    if (!visivel) figRanking.scrollTop = Math.max(0, topo - figRanking.clientHeight / 4);
  }

  const tamanho = () => (raiz.clientWidth || window.innerWidth) < LARGURA_ESTREITA ? "estreito" : "largo";

  // ---------- Partes da página ----------
  function desenharAbas() {
    const tema = temaDe(indicador.campo);
    abas.replaceChildren(...M.temas.map(t => el("button", {
      type: "button", role: "tab", class: "obs-tema", "aria-selected": String(t.id === tema.id), texto: t.rotulo,
      onclick: () => { indicador = indicadores.find(i => i.tema === t.id); atualizar() }
    })));
    pergunta.textContent = tema.pergunta;
    selInd.replaceChildren(...tema.itens.map(i => new Option(i.rotulo, i.campo)));
    selInd.value = indicador.campo;
  }
  selInd.addEventListener("change", () => { indicador = indicadores.find(i => i.campo === selInd.value); atualizar() });

  function desenharChips() {
    chips.replaceChildren(...selecao.map(s => {
      const cor = el("span", { class: "obs-chip-cor" });
      cor.style.background = `var(--obs-s${s.slot})`;
      return el("button", {
        type: "button", class: "obs-chip", role: "listitem", "aria-label": T.remover(nomeDe(s.slug)),
        onclick: () => { selecao = selecao.filter(x => x.slug !== s.slug); aviso.textContent = ""; atualizar() }
      }, cor, nomeDe(s.slug), el("span", { class: "obs-chip-x", "aria-hidden": "true", texto: "×" }));
    }));
    const cheio = selecao.length >= MAX_CLUBES;
    entrada.disabled = cheio;
    entrada.placeholder = cheio ? T.limite(MAX_CLUBES) : T.adicionar;
  }

  /** Inclui um clube pelo nome digitado; devolve true se reconheceu o nome. */
  function adicionar(texto) {
    const q = semAcento(texto.trim());
    const c = M.clubes.find(c => semAcento(c.nome) === q || c.slug === q);
    if (!c) return false;
    entrada.value = "";
    if (selecao.some(s => s.slug === c.slug)) return true;
    if (selecao.length >= MAX_CLUBES) { aviso.textContent = T.limite(MAX_CLUBES); return true }
    const usados = new Set(selecao.map(s => s.slot));
    selecao.push({ slug: c.slug, slot: [1, 2, 3, 4].find(i => !usados.has(i)) });
    aviso.textContent = "";
    atualizar();
    return true;
  }
  entrada.addEventListener("input", () => adicionar(entrada.value));
  entrada.addEventListener("keydown", e => {
    if (e.key !== "Enter") return;
    e.preventDefault();
    const q = semAcento(entrada.value.trim());
    if (!q || adicionar(entrada.value)) return;
    const parecido = M.clubes.find(c => semAcento(c.nome).startsWith(q)) || M.clubes.find(c => semAcento(c.nome).includes(q));
    if (parecido) adicionar(parecido.nome);
  });

  function topN() {
    const ordem = indicador.ranking[String(ano)] || [];
    selecao = ordem.slice(0, MAX_CLUBES).map((slug, i) => ({ slug, slot: i + 1 }));
    aviso.textContent = "";
    atualizar();
  }

  function desenharAvisos() {
    if (!selecao.length) { avisosBox.replaceChildren(); return }
    const escolhidos = selecao.map(s => clubePorSlug.get(s.slug)).filter(Boolean);
    const itens = [];
    const regimes = new Set(escolhidos.flatMap(c => c.regimes));
    if (regimes.has("SAF") && regimes.size > 1)
      itens.push(el("li", {}, T.avisoMisto + " ", el("a", { href: T.oQueMudaHref, texto: T.oQueMuda }), "."));
    for (const tipo of ["parcial", "comparativo", "ressalva", "decisao"]) {
      const quem = escolhidos.filter(c => c.avisos.includes(tipo)).map(c => c.nome);
      if (quem.length) itens.push(el("li", { texto: T.aviso[tipo](quem.join(", ")) }));
    }
    avisosBox.replaceChildren(itens.length
      ? el("div", { class: "obs-aviso obs-comparabilidade" }, el("strong", { texto: T.avisos }), el("ul", {}, ...itens))
      : "");
  }

  function desenharRelacionadas() {
    const lista = M.analises.filter(a => (a.temas || []).includes(indicador.tema))
      .sort((a, b) => b.date.localeCompare(a.date)).slice(0, 5);
    relacionadas.replaceChildren(el("h3", { texto: T.relacionadas }), lista.length
      ? el("ul", {}, ...lista.map(a => el("li", {}, el("a", { href: a.href, texto: a.title }), " ", el("span", { class: "obs-ui", texto: data(a.date) }))))
      : el("p", { class: "obs-vazio", texto: T.nenhumaRelacionada }));
  }

  function guardarEndereco() {
    const p = new URLSearchParams(window.location.search);
    p.set("indicador", indicador.campo);
    p.set("clubes", selecao.map(s => s.slug).join(","));
    p.set("ano", ano);
    history.replaceState(null, "", `${window.location.pathname}?${p.toString()}${window.location.hash}`);
  }

  /** Redesenha tudo a partir do estado atual. */
  function atualizar() {
    if (!indicador.anos.includes(ano)) ano = indicador.anos[0];
    desenharAbas();
    desenharChips();
    nota.replaceChildren(el("strong", { texto: indicador.rotulo + "." }), ` ${indicador.descricao}. ${indicador.cobertura}`);
    const comDado = selecao.filter(s => indicador.clubes.includes(s.slug));
    mensagem.replaceChildren(!selecao.length ? el("p", { class: "obs-aviso", texto: T.nenhumClube })
      : !comDado.length ? el("p", { class: "obs-aviso", texto: T.semDado }) : "");
    const tam = tamanho();
    mostrarSvg(figLinhas, `linhas/${indicador.campo}-${tam}.svg`);
    selAno.replaceChildren(...indicador.anos.map(a => new Option(String(a), String(a))));
    selAno.value = String(ano);
    tituloRanking.textContent = `${T.ranking(ano)}: ${minuscula(indicador.rotulo)}`;
    figRanking.setAttribute("aria-label", tituloRanking.textContent);
    mostrarSvg(figRanking, `ranking/${indicador.campo}-${ano}-${tam}.svg`);
    desenharAvisos();
    desenharRelacionadas();
    guardarEndereco();
  }
  selAno.addEventListener("change", () => { ano = Number(selAno.value); atualizar() });

  copiar.addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(window.location.href); copiar.textContent = T.copiado }
    catch (e) { copiar.textContent = window.location.href }
  });

  let ultimoTamanho = tamanho();
  window.addEventListener("resize", () => {
    const t = tamanho();
    if (t !== ultimoTamanho) { ultimoTamanho = t; atualizar() }
  });

  atualizar();
})();
