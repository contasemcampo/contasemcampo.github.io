# Contas em Campo — site

Código-fonte de [contasemcampo.github.io](https://contasemcampo.github.io/), portal de análise das finanças do futebol brasileiro, feito com [Quarto](https://quarto.org/).

Este repositório é público e **não guarda dados**. O recorte público da base é lido do repositório privado de dados só durante a compilação: vira páginas e gráficos SVG prontos, e nenhum arquivo de dados é publicado no site (`scripts/conferir_site.py` confere a cada build).

| Caminho | Conteúdo |
|---|---|
| `index.qmd` | Capa |
| `analises/` | Análises por editoria (uma pasta por texto em `posts/`); modelo em `_modelo.md` |
| `compare.qmd`, `assets/compare.js` | Comparador por temas, até quatro clubes destacados sobre gráficos prontos |
| `clubes/` | Páginas por clube, **geradas no build** por `scripts/gerar_clubes.py`; texto editorial opcional em `_textos/` |
| `como-analisamos.qmd`, `correcoes.qmd`, `termos.qmd`, `sobre.qmd`, `glossario.qmd` | Páginas de apoio |
| `en/` | Versão em inglês (projeto Quarto próprio, publicado em `/en/`) |
| `theme/` | Cores, tipografia e estilos (claro e escuro), inclusive dos gráficos |
| `scripts/` | Geradores de páginas e gráficos SVG, e a conferência de que nenhum dado é publicado |

O manual de operação (atualizar a base, publicar textos, mudar o que é público) está em `docs/MANUTENCAO.md`, no repositório privado de dados. Orientações para quem edita este repositório estão em `CLAUDE.md`.

## Renderizar localmente

```bash
./construir.sh          # copia os dados do repositório vizinho, gera as páginas de clubes e renderiza PT e EN
```

## Publicar uma análise

1. Copie o modelo de `analises/_modelo.md` para `analises/posts/AAAA-MM-slug/index.qmd`.
2. Preencha `title`, `description`, `date`, `categories` (editoria), `clubes`, `temas` e `base`.
3. Faça *commit* e *push*: o site é republicado sozinho.

Textos a partir de 15/11/2026: todos os direitos reservados (ver [Termos de uso](https://contasemcampo.github.io/termos.html)). Textos anteriores: CC BY-NC 4.0. Código sob licença MIT.
