# Contas em Campo — site (público)

Portal de análise das finanças do futebol brasileiro, em Quarto, publicado no
GitHub Pages em https://contasemcampo.github.io/. Este repositório é
**público** e **não guarda dados**: `dados/` é copiada no build a partir de
`contasemcampo/dados` (repositório privado), pasta `data/site/`.

**O site publicado também não entrega dados** (desde dez/2026). `dados/` só
alimenta a compilação: vira páginas HTML e gráficos SVG prontos, e nenhum
CSV/JSON da base vai para `_site/`. `scripts/conferir_site.py` derruba o build
se algum aparecer. Não volte a pôr `dados/` em `resources` nem a ler arquivos de
dados no navegador (OJS `d3.csv`, `fetch`): todo gráfico novo é desenhado em
Python na compilação.

## Estrutura

```
_quarto.yml            projeto em português (raiz)
en/_quarto.yml         projeto em inglês, renderizado em _site/en
index.qmd              capa editorial
analises/              listagem + posts (editorias como categorias)
compare.qmd            comparador por temas (inclui _gerado/compare-pt.qmd)
assets/compare.js      lógica do Compare: troca SVGs prontos e destaca até 4 clubes
clubes/                páginas por clube, GERADAS no build (scripts/gerar_clubes.py)
clubes/_textos/        texto editorial opcional por clube, escrito à mão
como-analisamos.qmd    método, indicadores públicos, limites, correções, acesso acadêmico
correcoes.qmd          erratas (tabela gerada no build em _gerado/)
termos.qmd             termos de uso e transição de licença
glossario.qmd, sobre.qmd
theme/                 base.scss + claro.scss + escuro.scss (tokens --obs-*)
scripts/gerar_clubes.py    páginas de clubes, com minigráficos SVG embutidos
scripts/gerar_graficos.py  graficos/<lang>/linhas e ranking (SVG) + _gerado/*.qmd
scripts/svg_graficos.py    desenho dos SVGs (sem dependências); cores em theme/base.scss (.obs-g-*)
scripts/conferir_site.py   falha se _site/ entregar arquivo de dados
construir.sh           copia dados do vizinho ../dados/data/site (se existir), gera clubes e gráficos, renderiza PT e EN, confere
```

Tudo que é gerado (`dados/`, `graficos/`, `_gerado/`, `clubes/*/index.qmd`,
`en/clubs/*/index.qmd`, `_site/`) está no `.gitignore`.

## Gráficos

- Compare: um SVG por indicador com todos os clubes em cinza
  (`graficos/<lang>/linhas/<campo>-<largo|estreito>.svg`) e um por indicador e
  ano com o ranking (`ranking/<campo>-<ano>-<tamanho>.svg`). O JS marca
  `data-slot` 1–4 nos clubes escolhidos; o tema pinta. O índice da página
  (`#obs-compare-dados`) tem temas, anos, nomes, ordem do ranking e avisos,
  **nunca valores**.
- Páginas de clube: seis minigráficos por clube, SVG embutido no HTML.
- Os SVGs não têm valor em texto (sem tooltip, sem rótulo de dado); as
  coordenadas são arredondadas ao pixel. Quem quiser estimar um valor pela
  escala consegue, como em qualquer gráfico.
- Tabelas e cartões das páginas de clube mostram R$ em milhões inteiros
  (`fmt()` em `scripts/gerar_clubes.py`): "-R$ 79 mi"; valor diferente de
  zero abaixo de meio milhão sai como "< R$ 1 mi" (ou "> -R$ 1 mi").
  Porcentagens e múltiplos seguem com uma ou duas casas.
- Toda tabela das páginas de clube passa por `rolagem()` em
  `scripts/gerar_clubes.py`: rola por dentro no celular, sem empurrar a página.
- Coluna "Limitação" (fontes) e o aviso do Compare vêm de `tem_ressalva`, que é
  a limitação da fonte registrada na base (ressalvas R01…), **não** a opinião do
  auditor. Não rotule como "ressalva do auditor".
- "†" na tabela Ano a ano: o balanço seguinte reapresentou ou reclassificou o
  ano (`reapresentacao_status`); a página mostra sempre o valor original.
- Indicadores na página do clube: `INDICADORES_CLUBE`, com a fórmula de
  `indicadores.csv` embaixo.
- Para mudar cor ou espessura: `theme/base.scss`, seção "Gráficos em SVG".
  Para mudar textos do Compare: `TEXTOS` em `assets/compare.js`.

## Publicação

Push na `main` publica. Push em outra branch (ou pull request) só compila e
confere, e deixa o site como artefato `site-previa` na execução do Actions.

## Publicar um texto novo

Crie `analises/posts/AAAA-MM-slug/index.qmd` com o front matter do modelo em
`analises/_modelo.md`: `title`, `description`, `date`, `categories`
(editoria), `clubes` (slugs), `temas`, `base` (versão da base usada).
Commit e push: o workflow renderiza e publica. Tradução, se houver, em
`en/analyses/posts/AAAA-MM-slug/index.qmd`.

Editorias: Contas dos clubes · SAFs e controle · Dinheiro do jogo · Mercado de
atletas · Dívidas e financiamento · Entenda as contas.
A linha de editorias da página Análises (PT e EN) é gerada no build a partir
de `EDITORIAS` em `scripts/gerar_graficos.py`: cada editoria que já tem texto
vira link que filtra a lista; as outras ficam sem link. Editoria nova ou nome
em inglês novo se acrescenta ali, com o mesmo nome usado em `categories:`.

## Construir localmente

```bash
./construir.sh      # precisa de quarto e de ../dados/data/site (ou de dados/ já preenchido)
```

O painel usa OJS e carrega d3/Plot de um CDN; em ambiente sem acesso ao CDN
os gráficos não renderizam, mas o build termina.

## Regras

- Nenhum número é escrito à mão em página gerada; vem de `dados/`.
- Nenhum arquivo de dados vai para o site; o build confere.
- Texto editorial que cite valores informa `base:` no front matter.
- Português primeiro; inglês espelha estrutura, não exige tradução de todo post.
- Estilo: tokens em `theme/*.scss`; nada de cores soltas em páginas.
- Commits em português, explicando o porquê.
- **Em campo** (`bloco_campo()` em `scripts/gerar_clubes.py`): divisão, posição
  (`posicao_na_divisao`), pontos (`pontos_divisao`) e público médio em casa
  (`publico_medio_mandante`, Transfermarkt, só Série A 2020–2024; 0 em 2020 vira
  "sem público"). Séries C e D ainda sem posição e pontos na base: traço.
  Clube sem nenhum ano com posição ou pontos não ganha a seção.
