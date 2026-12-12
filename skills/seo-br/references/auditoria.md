# Auditoria: técnico e on-page

Checklist para auditar um site ou uma página. Use como roteiro, não como lista para
copiar no relatório: só entra no relatório o que for problema ou o que o cliente
precisa saber para não estragar.

## Técnico

| Item | Como checar | O que investigar além do script / Problema quando |
|---|---|---|
| **Básico (16 itens)** | `python3 scripts/auditar.py <url>` (com `--renderizar` em SPA) | Qualquer item `problema` ou `não conferido` no placar |
| Indexação | Coberto pelo `auditar.py`, itens 1 e 5 (`robots`, `noindex`) | Conferir se regras parciais no `robots.txt` bloqueiam páginas úteis ou se o `noindex` é intencional |
| Cópia de teste | Domínios `*.workers.dev`, `*.pages.dev`, `*.vercel.app`, `*.netlify.app`, `staging.`, `homolog.`, `dev.` | Responde `index` sem bloqueio; recomendar `X-Robots-Tag: noindex` só na cópia (sem bloquear no `robots.txt`) |
| Canonical | Coberto pelo `auditar.py`, itens 5 e 8 (`noindex`, `canonical`) | Conferir se todas as páginas internas não apontam canonical para a home ou para URL errada |
| Sitemap | Coberto pelo `auditar.py`, item 2 (`sitemap`) | Conferir se faltam páginas de serviço importantes ou se há URLs que não deveriam ser indexadas |
| HTTPS | Coberto pelo `auditar.py`, item 3 (`http_www`) | Verificar conteúdo misto (imagens, CSS ou scripts carregados em `http://`) |
| Idioma | `<html lang="pt-BR">` (`extrair_pagina.py` / `resumir_paginas`) | Ausente ou errado (`lang="en"` em site em português) |
| Mobile | `<meta name="viewport">` (`extrair_pagina.py`) e captura em 390 px | Ausente ou layout quebrado no celular |
| Velocidade | Coberto pelo `auditar.py`, item 10 (`core_web_vitals`); com autorização, `--permitir-npx` / `--sem-sandbox` | Distinguir dados reais (CrUX) de laboratório; rodar `--estrategia desktop` se o público usar computador |
| Imagem principal (LCP) | No HTML da home e das páginas de serviço, a primeira imagem grande visível ao abrir (foto de destaque, banner) | Tem `loading="lazy"` (atrasa o maior elemento da tela) ou, sendo a maior imagem da primeira tela, não tem `fetchpriority="high"`. Correção barata: tirar o `lazy` só dessa imagem e pôr `fetchpriority="high"`; as imagens mais abaixo continuam com `lazy` |
| Peso e contatos | Coberto pelo `auditar.py`, itens 9, 11 e 13 (`og_image`, `peso`, `contatos`); em SPA, rodar `--renderizar` | Conferir páginas de serviço além da home/contato e testar se o destino dos botões leva ao serviço certo |
| Compressão e cache | Coberto pelo `auditar.py`, item 12 (`compressao_cache`) | Conferir páginas de serviço além da home e contato |
| Texto oculto | Coberto pelo `auditar.py`, item 16 (`spam_medicao`) | Em SPA, confirmar no DOM renderizado (`--renderizar`); bloco oculto com termos de busca é prioridade alta |
| Schema | Coberto pelo `auditar.py`, item 14 (`schema_local`) | Abrir o JSON-LD e validar cada campo em `references/schema.md` (cidade vs bairro, CEP vazio, serviço/produto) |
| Links quebrados | Coberto pelo `auditar.py`, item 4 (`links_quebrados`) | Rodar sem `--sem-externos` para externos mortos; olhar `destino_suspeito` (301 para outro assunto) e `nao_verificado` no `varredura.py` |
| Redirecionamentos | Coberto pelo `auditar.py`, item 3 (`http_www`) | Testar mais de uma página interna, barra no fim (`/`) e URLs antigas em migrações |
| Bloqueio fora do Brasil | Não coberto (o script roda de um só lugar) | O rastreador do Google costuma sair dos EUA. Firewall ou hospedagem que bloqueia acesso de fora do país ("só Brasil", comum no Cloudflare e em painel de hospedagem) tira o site do Google. Peça para o dev conferir a regra no firewall e testar na Inspeção de URL do Search Console ("Testar URL publicado") |
| Palavras no endereço | Observação `enderecos` do `auditar.py` (fora do placar), sobre todo o sitemap | Recomendar troca só em página nova ou migração; endereço já indexado fica como está |

Em auditoria de site inteiro, use primeiro `auditar.py`; se precisar inspecionar links suspeitos ou externos em detalhe, rode `varredura.py` e trate `nao_verificado` como "conferir no navegador", não como link morto.

Core Web Vitals de laboratório (Lighthouse) não são os dados reais de usuários. Os
dados reais (CrUX) aparecem no PageSpeed Insights e no Search Console quando o site
tem tráfego suficiente. Diga sempre se a medida é de usuários reais ou de laboratório.

**Visual no celular**: se houver ferramenta de navegador disponível (Playwright, Chrome ou extensão), tire uma captura com 390 px de largura e olhe: texto sobreposto, cortado, botão fora da tela, contagem ou banner quebrado. Salve a captura numa pasta temporária, não no projeto. Sem ferramenta, escreva "visual no celular não verificado". Não descreva o que não viu.

Se o usuário disser que o site foi trocado recentemente, peça o sitemap antigo ou o relatório "Páginas" do Search Console e procure endereços antigos dando 404 sem redirecionamento 301.

## On-page em 5 seções

Na **home**, sempre avalie e comente no relatório estes três itens, mesmo quando
estiverem bons (neste caso, uma linha): title, **meta description** e H1. São o que
aparece no Google para a busca pelo nome e pela atividade principal, e são fáceis de
esquecer quando o site tem muitas páginas. Uma meta description da home que só
lista serviços, sem dizer o que a pessoa ganha nem chamar para ação, é problema.

Para cada página importante (home e páginas de serviço primeiro):

### 1. Presença na busca
- A página está indexável? É a versão canônica?
- Para qual busca ela deveria aparecer? Escreva essa busca. Se não dá para dizer,
  a página não tem foco, e isso já é um achado.

### 2. Title e meta description
- **Title**: a busca principal no começo, a cidade se for negócio local, a marca no
  fim se couber. O Google não publica limite, mas costuma cortar por volta de 55–60
  caracteres (cerca de 580 px). Único em cada página.
- **Meta description**: não ajuda a ranquear, ajuda a ganhar o clique. Fale a língua
  de quem buscou, diga o que a pessoa encontra e termine com uma ação (ex.: "Fale no
  WhatsApp"). Costuma ser cortada por volta de 150–160; o script avisa acima de 155. Uma lista de sete
  serviços não convence ninguém.
- O Google pode reescrever title e description. Quanto mais o texto bate com o
  conteúdo da página, menos ele reescreve.

### 3. Títulos (H1–H3)
- Um H1 que diga o que a página é, com a busca principal. Slogan pode ir num
  subtítulo.
- H1 e title falando da mesma coisa (não precisam ser iguais).
- H2/H3 dividindo o texto longo em seções que a pessoa consegue percorrer.
- Mais de um H1 ou nível pulado (H2 → H4) **não é problema de SEO**: o Google diz que
  quantidade e ordem de títulos não importam para a Pesquisa. Ajuda leitor de tela;
  cite como melhoria de acessibilidade, nunca como item do placar.

### 4. Conteúdo
- Responde o que a pessoa que buscou quer saber? (preço, prazo, como funciona, onde)
- Página de serviço rasa não responde preço, prazo, como funciona e onde: aí ela
  perde para quem responde. Não existe número mínimo de palavras (o Google diz que
  não tem um preferido); não peça "mais texto", peça a resposta que falta.
- Imagem própria perto do texto que fala dela (a foto do consultório na seção do
  consultório, não num carrossel solto). Vídeo importante em página própria, com
  texto sobre ele.
- Sinais de experiência real: casos, fotos próprias, dados, nome de quem escreveu.
- Ver `references/conteudo.md` e `references/escrita-humana.md` para avaliar o texto.

### 5. Links, imagens e conversão
- Links internos entre serviço ↔ blog ↔ contato, com texto descritivo (não "clique
  aqui").
- Imagens com `alt` descritivo quando têm conteúdo; `alt=""` é correto em imagem
  decorativa. Largura e altura definidas, formato moderno (WebP/AVIF).
- Nada cobrindo o conteúdo no celular: pop-up de newsletter, cupom ou contagem
  regressiva que aparece ao abrir a página, e botão flutuante de WhatsApp ou banner de
  cookies que tapa o texto ou o botão de contato. O Google pede que anúncios e janelas
  não atrapalhem a leitura. Confira no navegador em modo celular (o script não vê isso).
- Caminho para o contato visível: WhatsApp, telefone, formulário. Conversão é a
  métrica que importa no fim. Confira se WhatsApp, telefone e vCard abrem de verdade (`conferir_pagina.py`); link de contato quebrado é problema de prioridade alta, porque perde paciente/cliente direto. `conferir_pagina.py <url> --celular` (ou `auditar.py --celular`) renderiza em tamanho de celular e confere se há contato no DOM e se o destino do WhatsApp responde; não é um clique real.

## Medição

- Procure no HTML sinais de GA4/gtag, Google Tag Manager, Meta Pixel, Clarity ou
  similares (o script indica em `medicao_detectada`).
- Se `conferir_pagina.py` apontar dois ou mais contêineres (GTM ou GA4) diferentes na mesma página, peça para conferir qual é o oficial porque podem contar eventos em dobro.
- Os cliques em WhatsApp e telefone devem ser registrados como conversão no GA4
  (evento no clique do link `wa.me` / `tel:`).
- Não encontrar no HTML não prova que não existe: algumas ferramentas são
  injetadas pelo servidor ou pela CDN. Escreva "não encontrei no HTML; confirme no
  painel", não "não há medição".

## LGPD e confiança básica

- Política de privacidade acessível no rodapé.
- Gestão de consentimento de cookies com opção de recusar quando o site usa analytics ou pixels de anúncio (GA4, Meta Pixel).
- Formulários dizem para que o dado será usado.
- Razão social ou nome do profissional, CNPJ ou registro profissional, endereço.

Isso não é fator direto de ranqueamento, mas pesa em confiança, conversão e na
avaliação de qualidade do Google para temas sensíveis.

## Números de extensões (Mangools, SEOquake, Ubersuggest etc.)

Quando o usuário trouxer números de extensões de navegador ou ferramentas automáticas, separe o que vale do que é mito:

- **Title acima de ~60 caracteres**: vale como alerta de corte no resultado da busca, não como punição de ranqueamento.
- **Sem meta description**: vale apontar, porque o Google passa a montar o resumo sozinho e o site perde o controle do convite ao clique.
- **"Páginas com 2.000 palavras ranqueiam melhor"**: é correlação em posts de blog amplos. O Google afirma que contagem de palavras não é fator de ranqueamento; página de serviço precisa responder bem à busca do cliente, não bater meta de palavras.
- **Densidade de palavra-chave e "nota de SEO" da extensão**: não são métricas do Google. Repetir o termo para atingir porcentagem piora o texto e não ajuda a posicionar. Repetir demais (title "Advogado BH | Advogado em BH | Advogado Belo Horizonte", lista de 40 bairros no rodapé) é excesso de palavras-chave, que o Google trata como spam; o `auditar.py` aponta os dois casos em "Observações".
- **"Só um H1 por página" e "títulos em ordem"**: o Google diz que não importa para a Pesquisa. É acessibilidade.
- **Meta keywords**: o Google não usa. Não peça para adicionar nem para remover.
- **Palavra-chave no domínio ou `.com.br` vs `.com`**: quase sem efeito no ranqueamento. O `.com.br` só ajuda a dizer que o site é para o Brasil; escolha o domínio pela marca.
- **"E-E-A-T é fator de ranqueamento"**: não é um fator em si. É o que vários sinais tentam medir (quem escreveu, fonte, reputação). Vale trabalhar, mas não existe "nota de E-E-A-T".
- **Conteúdo duplicado dá penalidade**: não dá. A mesma página em dois endereços só desperdiça rastreamento e confunde quem lê (resolva com 301 ou canonical). O problema é copiar texto de outro site.
