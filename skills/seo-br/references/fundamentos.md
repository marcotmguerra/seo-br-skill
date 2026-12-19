# Fundamentos de SEO

Consulte quando tiver dúvida sobre um fundamento. A medição vem do `auditar.py`; isto explica o porquê e como corrigir.

## Title e meta description
- **O que é:** `<title>` é o título clicável no resultado do Google; `<meta name="description">` é o resumo abaixo dele.
- **Quando é problema:** ausente, igual em várias páginas, desconectado da busca do cliente, ou description que só lista serviços sem chamada para ação. Limites (~55–60 caracteres no title, ~150–160 na description) são de **exibição** (pode ser cortado), não de ranqueamento; meta description não é fator direto de posição, mas decide o clique. O Google pode reescrever ambos se não baterem com a página.
- **Como corrigir:** coloque a busca principal no início do title (com cidade em negócio local) e escreva description única com benefício e convite à ação. Confira os caracteres com `scripts/contar.py` e veja os critérios completos em `references/auditoria.md`.

## H1 e títulos (H2–H3)
- **O que é:** `<h1>` é o título principal visível da página; `<h2>` e `<h3>` organizam as seções.
- **Quando é problema:** página sem H1 ou com H1 que não diz do que a página trata (só o slogan ou só o nome da marca). O Google usa os títulos visíveis para montar o título do resultado quando o `<title>` é ruim.
- **Não é problema de SEO:** mais de um H1 ou nível pulado. O Google diz que quantidade e ordem de títulos não importam para a Pesquisa. Ajuda leitor de tela: sugira como melhoria de acessibilidade, sem pôr no placar (o `auditar.py` mostra como nota no item H1, com status ok).
- **Como corrigir:** um `<h1>` alinhado ao assunto do `<title>` e à busca principal; slogan em subtítulo ou parágrafo; `<h2>` e `<h3>` dividindo o texto longo em seções.

## Canonical
- **O que é:** `<link rel="canonical" href="...">` indica ao Google qual é o endereço oficial da página quando há variações de URL ou parâmetros.
- **Quando é problema:** ausente, apontando para outro domínio (ex.: cópia de teste ou domínio antigo), ou apontando todas as páginas internas para a home.
- **Como corrigir:** adicione canonical absoluto na URL oficial (com `https://` e `www` conforme o padrão do site) apontando para a própria página.

## Robots e noindex (incluindo cópia de teste)
- **O que é:** `robots.txt` controla o rastreamento de caminhos; `<meta name="robots" content="noindex">` e o cabeçalho HTTP `X-Robots-Tag: noindex` impedem a indexação no Google.
- **Quando é problema:** `robots.txt` bloqueando `Googlebot` no site ou retornando 5xx/429 (bloqueio temporário); página de serviço ou sitemap com `noindex`; cópia de teste/homologação (`*.workers.dev`, `*.pages.dev`, `*.vercel.app`, `*.netlify.app`, `staging.`, `homolog.`) indexável.
- **Como corrigir:** libere páginas públicas no `robots.txt` e remova `noindex` indevido. Em cópia de teste, envie `X-Robots-Tag: noindex` no servidor/CDN **sem** bloquear no `robots.txt` (bloquear o rastreamento impede o Google de ler o `noindex`).

## Sitemap
- **O que é:** arquivo XML (ex.: `/sitemap.xml`, `/wp-sitemap.xml`) que lista as URLs que o site quer indexar.
- **Quando é problema:** ausente, com erro de leitura/XML, contendo URLs 404/301/noindex, ou deixando páginas de serviço de fora.
- **Como corrigir:** gere o sitemap automaticamente só com URLs canônicas que respondem HTTP 200 e declare o caminho no `robots.txt`.

## Redirecionamentos http/www
- **O que é:** direcionamento permanente (HTTP 301 ou 308) de `http://` e da variante com/sem `www` para o endereço oficial único.
- **Quando é problema:** variação respondendo HTTP 200 (duas versões abertas — comum em páginas internas mesmo quando a home redireciona), usando 302 temporário, ou redirecionando URLs antigas para páginas de outro assunto sem relação.
- **Como corrigir:** configure redirecionamento 301/308 no servidor/CDN mantendo caminho e query string tanto na home quanto nas páginas internas; em migrações, redirecione cada URL antiga para a equivalente nova.

## Links internos
- **O que é:** ligações entre páginas do próprio site que distribuem relevância e guiam o usuário até o contato.
- **Quando é problema:** links quebrados (404/410/5xx), links internos que redirecionam (301) em vez de apontar direto para a URL final, ou textos âncora genéricos ("clique aqui", "saiba mais").
- **Como corrigir:** atualize links quebrados e redirecionados para a URL final, use texto descritivo e ligue posts do blog às páginas de serviço e contato.

## Endereços (URLs)
- **O que é:** o caminho da página (`/clareamento-dental`). O Google mostra o endereço no resultado da busca e as pessoas o veem quando o link circula no WhatsApp ou no e-mail. Palavras do assunto ajudam quem lê a saber o que vai abrir. O peso direto no ranqueamento é pequeno.
- **Quando é problema:** página identificada por parâmetro (`?p=123`, `?id=`) ou por número ou código (`/blog/78431`), `_` no lugar de hífen, título inteiro virando endereço (10 palavras ou mais), acento ou `ç` (vira `%C3%A7` quando alguém copia o link). O `extrair_pagina.py --listar`, o `varredura.py` e o `auditar.py` apontam esses casos em "Endereços pouco descritivos" e em `observacoes.enderecos`.
- **Como corrigir:** em página nova, escreva o caminho com 2 a 5 palavras do assunto, sem acento, separadas por hífen, em minúsculas (`/implante-dentario-bh`, `/advogado-trabalhista`). Não precisa repetir a cidade se o site inteiro é de uma cidade só. Não troque endereço que já está no Google só por isso: a troca exige 301 de cada endereço antigo e a página pode oscilar por semanas. Vale fazer em página nova, em migração ou quando o endereço já vai mudar por outro motivo. No WordPress, ajuste o slug antes de publicar e use Configurações → Links permanentes → "Nome do post" em vez de "Simples" (`?p=123`).

## Velocidade (Core Web Vitals)
- **O que é:** métricas de experiência real do usuário — LCP (carregamento do maior elemento, meta ≤ 2,5 s), CLS (estabilidade visual, meta ≤ 0,1) e INP (resposta a cliques/toques, meta ≤ 200 ms; no laboratório do Lighthouse usa-se TBT ≤ 200 ms).
- **Quando é problema:** qualquer métrica acima da meta. Dados de laboratório (Lighthouse) simulam o carregamento e não substituem os dados reais de usuários (CrUX no PageSpeed/Search Console). **Nunca estime nota de velocidade** pelo código-fonte.
- **Como corrigir:** ative compressão (gzip/brotli), cache longo em arquivos versionados, otimize imagens pesadas e reduza scripts bloqueantes. Detalhes de medição em `references/auditoria.md`.

## Imagens
- **O que é:** fotos, ilustrações, ícones e a imagem de compartilhamento (`og:image`).
- **Quando é problema:** arquivos pesados (> 200 KB, ou PNG/JPEG > 100 KB), imagens de conteúdo sem atributo `alt` descritivo, falta de dimensões (causa CLS) ou `og:image` ausente/SVG (WhatsApp e Facebook não exibem SVG).
- **Como corrigir:** converta fotos para WebP ou AVIF, defina `width`/`height`, use `alt` descritivo em imagens informativas (`alt=""` em decorativas) e `og:image` absoluta em PNG/JPG 1200×630. Nomeie o arquivo de forma curta e descritiva, com hífens e sem acento (`consultorio-odontologico-savassi.webp`, não `IMG_2041.jpg`): o nome dá ao Google só uma pista leve sobre a imagem, então é refinamento barato, nunca problema no placar, e não substitui o `alt`. Não encha o nome de palavras-chave.

## Mobile
- **O que é:** adaptação do site para telas pequenas, onde ocorre a maioria das buscas locais.
- **Quando é problema:** ausência de `<meta name="viewport">`, texto cortado ou sobreposto, botão fora da tela em 390 px, ou número de telefone/WhatsApp que não abre no celular.
- **Como corrigir:** inclua `<meta name="viewport" content="width=device-width, initial-scale=1">` e valide o visual em 390 px de largura.

## Schema (dados estruturados)
- **O que é:** marcação JSON-LD que identifica negócio, endereço, profissionais, serviços, artigos e produtos para o Google.
- **Quando é problema:** ausente, JSON inválido, tipo errado, campos vazios/invertidos ou dados incompatíveis com o texto visível. `FAQPage`, `HowTo` e avaliações próprias em `LocalBusiness` não geram mais resultado rico.
- **Como corrigir:** veja tipos, regras e o modelo brasileiro em `references/schema.md`.

## E-E-A-T e YMYL
- **O que é:** critérios do Google de Experiência, Especialidade, Autoridade e Confiabilidade, críticos em saúde, direito, finanças e imóveis (YMYL). Não é um fator de ranqueamento em si: é o que vários sinais tentam medir. O mais importante é a confiança.
- **Quando é problema:** ausência de autor identificado com registro profissional, página "Sobre" fraca, afirmações legais/médicas sem fonte oficial ou promessas de resultado.
- **Como corrigir:** siga o checklist de quem/como/por quê e os critérios de página em `references/conteudo.md`.

## Canibalização
- **O que é:** duas ou mais páginas do mesmo site disputando a mesma busca no Google, dividindo sinais e perdendo força.
- **Quando é problema:** página de serviço e post de blog (ou duas páginas locais parecidas) com foco no mesmo termo e mesma intenção.
- **Como corrigir:** agrupe termos que geram resultados iguais em uma página principal, redirecione ou diferencie a intenção (informativa no blog vs contratação no serviço). Veja `references/palavras-chave.md`.

## Medição (GA4/GTM, WhatsApp e telefone)
- **O que é:** rastreamento de visitas e conversões reais (cliques em `wa.me`, `tel:` e envios de formulário).
- **Quando é problema:** nenhum evento de clique em WhatsApp/telefone configurado, ou dois ou mais contêineres GTM/GA4 na mesma página (risco de contagem duplicada). Se não aparecer no HTML, não afirme que não existe — peça para confirmar no painel (pode vir de servidor/CDN).
- **Como corrigir:** mantenha um único contêiner oficial e registre cliques em contato como conversão no GA4. Mais detalhes em `references/auditoria.md`.
