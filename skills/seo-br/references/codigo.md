# Auditoria de SEO pelo código-fonte

Roteiro para auditar projetos web locais (Astro, Next.js, React, WordPress, HTML estático e outros). Ao entregar o relatório, use `references/relatorio.md` (com o placar do modo código) e conte palavras com `python3 scripts/contar.py --arquivo - --limite 1800 --limite-resumo 250 --sem-codigo`.

## Passo 0: rode `auditar.py --codigo <pasta> [--url]`

Rode primeiro o placar automático dos 19 itens (nunca executa código do projeto nem roda `build`/`install`):

```bash
python3 scripts/auditar.py --codigo <pasta>
# Se o site já está no ar, compare código × site publicado:
python3 scripts/auditar.py --codigo <pasta> --url <domínio>
```

- **Build ausente**: os itens que dependem do HTML gerado (`links_quebrados`, `title_meta`, `og_image`, e `peso`/`h1` sem código equivalente) ficam `não conferido` com o comando de build. Avise o usuário ("rode o build e audite de novo; a skill não roda build sozinha").
- **Build desatualizado**: quando `src/`, `app/`, `pages/`, `components/` ou `public/` tiverem alteração mais recente que o build, o placar usa o build pronto e exibe o aviso de data no cabeçalho.
- **Coluna `Leitura` (com `--url`)**: cruza os 16 itens comuns — `só no ar: confira se o build publicado é o atual…` (código ok, site com problema: nunca afirme que já foi corrigido), `problema nos dois`, `só no código: ainda não publicado ou o servidor corrige`, ou `só no ar: configuração fora do repositório` (para `http_www` e `compressao_cache` sem regra no repositório).
- **"O site no ar não parece ser este projeto"** (canonical para outro domínio ou gerador como WordPress/Lovable): é migração. Não leia a comparação item a item; siga o Passo 1b (URLs do site atual e 301).
- **"Parece sistema interno"** (painel, login, admin): confirme com o dev; se for, recomende bloquear a indexação em vez de otimizar SEO.
- **Domínio "provável"**: veio de um link achado no código; confirme qual é o oficial antes de afirmar canonical ou sitemap errados.

## Passo 1: identificar o projeto

Rode o inspetor na raiz do projeto (não executa código do projeto nem instala pacotes):

```bash
python3 scripts/detectar_projeto.py <pasta>
```

Se `astro.site` vier como `(expressão) ...` (constante ou variável de ambiente), o `site` está definido: abra o arquivo de onde vem o valor antes de dizer que falta. Leia o JSON retornado (`frameworks`, `next_router`, `astro`, `next`, `spa_suspeita`, `layouts`, `robots`, `sitemap`, `hospedagem`, `cloudflare`, `dominios_encontrados`, `saida_build`, `dependencias_instaladas`, `scripts_npm`). Sem Python disponível, leia `package.json` e os arquivos de configuração diretamente.

Leia também os documentos de decisão do projeto, se existirem (`CONTEXT.md`, `GLOSSARY.md`, `AGENTS.md`, `DESIGN.md`, `SPEC.md`, `docs/adr/`). Eles dizem o que é intencional (nome dos serviços, slogan, o que não aparece no site). Não aponte como erro algo que contraria uma decisão registrada: cite a decisão e, se o SEO pedir outra coisa, apresente como sugestão para o dono decidir.

## Passo 1b: o domínio já tem um site no ar?

- Descubra o domínio oficial pelo campo `dominios_encontrados` do detector, por `astro.site` ou por `metadataBase`.
- **Com internet**: rode `python3 scripts/extrair_pagina.py --listar <domínio>`. Se o site no ar **não for** este projeto (outro gerador, como WordPress, ou URLs que não existem nas rotas do código), trata-se de uma migração.
- Numa migração, compare as URLs do sitemap atual com as rotas e os redirecionamentos do código novo (`redirects` do `astro.config` ou `next.config`, `vercel.json`, `netlify.toml`, `public/_redirects`, middleware). Liste os grupos de endereços por primeiro segmento (ex.: `/imoveis/` 84, `/bairro/` 45) que ficariam sem destino. Antes da troca, salve um snapshot do site atual (`python3 scripts/snapshot.py salvar <domínio>`) para comparar depois do lançamento.
- **Prioridade**: quando houver endereços sem destino, abra o relatório com eles como **problema 1** ("Antes de lançar: N endereços do site atual vão dar erro") e proponha a tabela de redirecionamentos 301 por grupo, para o destino equivalente mais próximo (não a home para tudo). O que não tem equivalente (post de teste, página de autor, categoria vazia) fica com 404 ou 410: redirecionar para a home é tratado pelo Google como erro do mesmo jeito.
- **Sem internet**: diga em **"O que não consegui verificar"** que não deu para conferir o site atual e peça a lista de páginas (sitemap ou relatório "Páginas" do Search Console).

## Passo 2: checagens além do placar no código

O `auditar.py --codigo` já dá o piso com `arquivo:linha` nos 19 itens; abra os layouts, configurações, rotas e componentes para investigar o que vai além do placar (sempre anotando `arquivo:linha`, erro e impacto):

1. **Title e description por página** *(coberto pelo `auditar.py`, item 6)*: confira se coleções de conteúdo (posts, áreas) exigem `description` no schema e quais rotas herdam o padrão igual.
2. **Canonical** *(coberto pelo `auditar.py`, item 8)*: em SSR, confira se não usa host/query da requisição (use domínio oficial + caminho) e se todas as páginas não apontam para a home.
3. **Indexação** *(coberto pelo `auditar.py`, itens 1 e 5)*: não combine `Disallow` no `robots.txt` com `noindex` na página (o robô precisa abrir a página para ler o `noindex`); confira lógica de variáveis de ambiente.
4. **Sitemap** *(coberto pelo `auditar.py`, item 2)*: confira se rotas importantes ficaram fora da geração e se a linha `Sitemap:` está no `robots.txt`.
5. **Idioma** *(coberto pelo `auditar.py`, item 17)*: `<html lang="pt-BR">` no layout raiz.
6. **Renderização** *(coberto pelo `auditar.py`, item 18)*: além de SPAs Vite/CRA, investigue páginas inteiras em `'use client'` no Next.js buscando dados só no cliente (invisíveis para robôs sem JS).
7. **H1** *(coberto pelo `auditar.py`, item 7)*: confira se o texto do `<h1>` reflete a busca daquela URL (não slogan genérico).
8. **Links e botões** *(links quebrados e contatos cobertos pelo `auditar.py`, itens 4 e 13)*: investigue navegação feita com `<div onClick>` / `<button onClick>` (`router.push` ou `window.open`, que robôs não seguem) e o destino dos CTAs em posts/serviços.
9. **Imagens** *(imagens > 200 KB cobertas pelo `auditar.py`, item 11)*: confira `alt` descritivo (ou `alt=""` decorativo) e `width`/`height` nos componentes.
10. **Schema (JSON-LD)** *(coberto pelo `auditar.py`, item 14)*: confira campo a campo (nome, endereço, cidade/UF, CEP, telefone, OAB/CRECI) contra o conteúdo da página (`references/schema.md`).
11. **Redirecionamentos e barra final** *(regras de domínio cobertas pelo `auditar.py`, item 3)*: confira `trailingSlash` e redirects de rotas antigas em migrações.
12. **Medição** *(duplicidade e presença cobertas pelo `auditar.py`, item 16)*: confira disparo de eventos nos cliques de `wa.me` e `tel:`.
13. **Página 404** *(fora do placar automático)*: confira se há página 404 amigável e se rotas de detalhe (imóvel, produto, post) retornam status 404/410 quando não acham registro (nunca resposta vazia).
14. **Cópia de teste/preview** *(coberto pelo `auditar.py`, item 19)*: confira `workers_dev: false` no Wrangler e `X-Robots-Tag: noindex` em previews.
15. **URLs absolutas em compartilhamento** *(og:image na home coberta pelo `auditar.py`, item 9)*: investigue `og:url`, `twitter:image`, botões de compartilhar e `url` do JSON-LD em páginas internas (produto/imóvel com `og:type`, `og:site_name`, `og:locale` `pt_BR`).
16. **Busca e filtro sem resultado** *(fora do placar automático)*: listagem vazia respondendo 200 vira soft 404 (use `noindex`); combinações de vários filtros pedem `noindex, follow` ou canonical na listagem principal.
17. **Palavras no endereço** *(observação `enderecos` do `auditar.py`, fora do placar)*: rota de detalhe montada só com ID (`/imovel/4821`, `/post/65f2a9c1`) mostra um número na busca e no WhatsApp. Gere o slug a partir do título ou do nome (sem acento, com hífen) e, se precisar do ID, use os dois (`/imovel/4821-casa-3-quartos-savassi`). Em rota que já está no ar, mude só com 301 da antiga (ver `references/fundamentos.md`, "Endereços").

## Onde fica cada coisa, por tecnologia

- **Astro**: `<head>` fica no layout (`src/layouts/*.astro`) recebendo props `title` e `description`. Defina `site` no `astro.config.*`: sem ele, `Astro.site` fica vazio e tanto o canonical (`new URL(Astro.url.pathname, Astro.site)`) quanto o `@astrojs/sitemap` ficam sem domínio. Veja `output` (`static`, `server` ou `hybrid`), `robots.txt` em `public/robots.txt` ou `src/pages/robots.txt.ts`, e coleções em `src/content.config.*` ou `src/content/config.*`.
- **Next.js App Router**: use `export const metadata` ou `generateMetadata` em `layout.tsx` e `page.tsx`. Defina `metadataBase` no `app/layout.tsx` (ou `src/app/layout.tsx`): sem ele, canonical e Open Graph ficam relativos. Use `title.template`, `alternates.canonical`, `app/sitemap.ts` e `app/robots.ts`. Arquivos com `'use client'` não exportam `metadata`.
- **Next.js Pages Router**: `next/head` em cada página de `pages/` (ou `src/pages/`) e `pages/_document.*` para `<Html lang="pt-BR">`.
- **React com Vite ou CRA (SPA)**: normalmente há um único `index.html` na raiz com um `<title>` fixo para todas as rotas. Bibliotecas como `react-helmet` ou `react-helmet-async` só trocam o título depois que o JavaScript executa (caso do item 6 acima).
- **WordPress**: arquivos do tema em `wp-content/themes/<tema>/` (ou na raiz se o repositório for o próprio tema). Confira `header.php` (`wp_head()`, `language_attributes()`) e `functions.php` (`add_theme_support('title-tag')`). Title, meta description e a opção "Evitar que mecanismos de busca indexem este site" costumam vir do banco de dados ou de plugins (Yoast SEO, Rank Math); para esses itens, oriente: "confira no painel do WordPress".
- **HTML estático**: `<head>` e marcação diretamente em cada arquivo `.html`.
- **Outras frameworks** (siga o método geral acima):
  - **Nuxt**: `useSeoMeta` / `useHead` e `nuxt.config.*`.
  - **SvelteKit**: `<svelte:head>` em `+page.svelte` / `+layout.svelte` e `svelte.config.*`.
  - **Gatsby**: Head API (`export const Head`) e `gatsby-config.*`.
  - **Hugo**: templates em `layouts/` e `baseURL` no `hugo.toml` / `config.toml`.
  - **Jekyll**: `_layouts/`, `_includes/` e `_config.yml`.

## Passo 3: conferir o resultado gerado (opcional)

Se `dependencias_instaladas` for `true` (`node_modules` existe) e houver script `build` no `package.json`, pergunte ao usuário se pode rodar o build para inspecionar o HTML final. **Nunca rode `npm install` (ou `pnpm`/`yarn install`) sem o usuário pedir.**

Com a pasta de saída gerada (ou já existente), rode:

```bash
python3 scripts/extrair_pagina.py --pasta <saida> --base-url <dominio>
```

Em SPA ou site com JavaScript pesado, rode também `python3 scripts/peso_js.py <saida>` e informe o JS inicial em KB com gzip e as bibliotecas encontradas. Comentário no código ou configuração de chunks não é medição: só diga que a página é leve com esse número ou com PageSpeed. Sem build, diga "peso do JS inicial não medido".

Pastas comuns de saída: Astro em `dist/`; Next.js com `output: 'export'` em `out/`; Next.js padrão mantém o HTML das páginas estáticas em `.next/server/app/`. Se o build falhar ou demorar, informe o ocorrido e siga a auditoria apenas pelo código-fonte. Projeto que renderiza no servidor (Astro com `adapter`, Next com SSR) não gera HTML no build: com permissão, rode o servidor de preview e analise as URLs locais com `extrair_pagina.py <url>`. As páginas 404/500 ficam fora do resumo do `--pasta`.

## Passo 4: correções

Para cada problema, informe `arquivo:linha`, explique em uma frase e mostre o código corrigido.

Por padrão, **não edite os arquivos**: entregue os trechos e pergunte ao final: "Quer que eu aplique essas correções?".

Se o usuário pediu para corrigir ("analise e corrija", "corrija", "aplique"), aplique na hora as correções técnicas (`lang`, `site`, canonical, `noindex`, sitemap, redirects, imagens, schema, 404). **Antes de alterar `title`, `H1`, `meta description` ou criar páginas**, siga "Perguntas e buscas reais" no `SKILL.md`: pare e peça perguntas e buscas no mesmo recado em que conta o que corrigiu; só escreva (como estimativa) se ele já mandou as buscas ou pediu para seguir sem elas. Se editar e houver build, rode o Passo 3 para confirmar.

Sugestões de `title`, `meta description` e `H1` seguem as regras da skill: conte caracteres com `python3 scripts/contar.py`, respeite o nicho e o conselho profissional (ex.: OAB).

## Camada de estratégia continua valendo

Analisar código não é só revisar tags: use a árvore de rotas e páginas para identificar **serviço sem página própria**, **página que tenta ranquear para tudo**, **canibalização** e **botões levando ao destino errado**. Quando o projeto gera páginas em lote (por bairro, cidade ou variação), confira os critérios em `references/paginas-em-escala.md`.

O código-fonte também não mostra dados de busca nem presença local: liste sempre em **"O que não consegui verificar"** itens como Google Search Console, Google Meu Negócio, métricas de usuários reais (CrUX), comportamento do servidor em produção e configurações salvas em banco/painel (como plugins de WordPress ou regras da Cloudflare).
