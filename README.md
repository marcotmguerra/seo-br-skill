# seo-br

Skill de SEO para sites brasileiros, focada em posicionamento orgânico no Google no Brasil (Search, Maps e dados estruturados), com checagem sob demanda para respostas de IA (ChatGPT, Claude, Perplexity, Gemini e AI Overviews). Faz auditoria técnica e de página, planejamento de palavras-chave sem ferramenta paga, SEO local, conteúdo E-E-A-T, revisão de texto em português do Brasil e acompanhamento pelo Search Console; não faz gestão de anúncios pagos (Google Ads).


**Para quem é:** desenvolvedores que fazem sites para clientes (pequenos negócios no Brasil). A skill analisa o site publicado ou o código do projeto (Astro, Next.js, React, WordPress, HTML), corrige o que é técnico, pergunta ao dev o que falta (e entrega as perguntas prontas para ele mandar ao cliente) e escreve o resumo que o dev repassa ao dono do negócio.

## Como instalar

### Claude Code (plugin)

```text
/plugin marketplace add marcotmguerra/seo-br-skill
/plugin install seo-br@seo-br
```

### Claude Code (pasta)

Baixe o `seo-br.zip` da [última versão](https://github.com/marcotmguerra/seo-br-skill/releases/latest) e descompacte em `~/.claude/skills/`:

```bash
unzip seo-br.zip -d ~/.claude/skills/
```

Ou pelo Git:

```bash
git clone https://github.com/marcotmguerra/seo-br-skill.git
cp -r seo-br-skill/skills/seo-br ~/.claude/skills/
```

Abra o Claude Code dentro do projeto do site e peça, por exemplo, "Analise o SEO deste
projeto". Os scripts usam só Python 3.8+ (sem instalar nada).

### Claude.ai (web e app)

1. Baixe o `seo-br.zip` da [última versão](https://github.com/marcotmguerra/seo-br-skill/releases/latest).
2. Ative a execução de código nas configurações da sua conta e envie o `seo-br.zip`
   na área de Skills. Veja o passo a passo oficial em
   [Using Skills in Claude](https://support.claude.com/en/articles/12512180-using-skills-in-claude).
3. **Sem acesso à rede**: quando o Claude.ai estiver sem internet no ambiente de execução,
   salve a página no navegador (`Ctrl+S` → "Página da web, somente HTML") e envie o arquivo
   `.html` na conversa.

### Antigravity

Descompacte o `seo-br.zip` (ou use a pasta `skills/seo-br/` do repositório) e copie a pasta `seo-br/` para:

- **Global** (todos os projetos): `~/.gemini/config/skills/seo-br/`
- **Projeto**: `.agents/skills/seo-br/`

### API da Anthropic

Envie a skill pelo endpoint `/v1/skills` (o contêiner da API não tem rede, então análises
de site usam HTML salvo ou texto colado); veja o
[Skills Guide da Anthropic](https://platform.claude.com/docs/en/build-with-claude/skills-guide).

## Limitações conhecidas

- Velocidade: mede pela API do PageSpeed (com rede) ou pelo Lighthouse local; se os dois
  falharem, diz "não medido", nunca dá nota de cabeça.
- Sites atrás de firewall (Vercel, Cloudflare) podem bloquear o script depois de muitas
  requisições; a skill avisa quando o item ficou "não conferido" por isso.

Achou um erro? Abra uma issue com o pedido que você fez, o tipo de projeto (Astro,
WordPress, React...) e o que a skill disse de errado. Não mande senha, token do Search
Console nem dado de cliente.

## Como conversar com a skill

A skill trabalha em três passos: **descobre sozinha** o que o site ou o código mostram,
**pergunta só o que é decisão sua e espera a resposta**, e depois **entrega o relatório em
partes**, com as ações como decisões numeradas que dizem quem faz cada uma.

### 1. Linha de perfil

Toda auditoria, planejamento ou correção começa com uma linha dizendo o que a skill
entendeu do projeto e de onde tirou isso:

> **Projeto:** psicologia · Juiz de Fora (presencial e online) · contatos pelo WhatsApp · deduzido do site

Se algo estiver errado, corrija logo; o resto da análise depende disso.

### 2. Perguntas numeradas, com palpite e recomendação

> ❓ **P1 — Área:** pelo rodapé, atende em Juiz de Fora, presencial e online.
>
> ➡️ Confirmo e sigo assim.
>
> ❓ **P2 — Objetivo:** o site só tem botão de WhatsApp.
>
> ➡️ Recomendo focar em contatos pelo WhatsApp vindos do Google Maps.

**Como responder:** pelo número, só o que muda. Ex.: *"P1 sim, P2 é para vender
avaliação psicológica"*. O que você não responder segue a recomendação. "Não sei" também
vale: a skill segue e marca como **estimativa**.

### 3. Quando ela pergunta e quando segue direto

| Você pede | O que a skill faz |
|---|---|
| Algo rápido ("esse title está bom?", "revise esse texto") | Responde direto, sem perguntas |
| Auditoria ("analise o SEO deste projeto") | **Duas fases.** Primeiro uma mensagem curta: o que já viu e até 5 perguntas; **espera** sua resposta. Depois junta tudo e entrega o relatório **em partes** (resumo e placar → decisões → concorrentes, links e NAP → o que não conferiu), cada uma terminando em "continuar" |
| Correção ("analise e corrija") | Corrige o técnico na hora (canonical, `lang`, sitemap, schema...), conta o que fez e **espera** sua resposta antes de mexer em title, H1, meta ou criar páginas |
| Planejamento ("quais páginas o site precisa?", "palavras-chave", "me entrevista") | **Entrevista em rodadas** de até 5 perguntas (negócio → estrutura de páginas → títulos) e só entrega o plano quando tudo estiver decidido |

Para pedir a entrevista mesmo em outro tipo de pedido: *"me entrevista"*, *"grill me"* ou
*"vamos planejar com calma"*. Para pular as perguntas e receber tudo de uma vez: *"faça
direto"*.

### 4. Decisões numeradas no fim

Cada ação diz quem faz, quanto tempo leva e a prioridade, em linguagem simples:

> ### D1. Trocar o título da home · *Eu faço, no código* · 2 minutos · prioridade alta
> Hoje o título é "Home" (`src/pages/index.astro:4`), que não diz nada a quem busca.
> Vou trocar para "Psicóloga em Juiz de Fora | Clínica Raízes".
>
> ### D2. Pedir avaliações aos pacientes · *Você faz, no Perfil da Empresa* · 15 minutos · prioridade alta
> 1. No perfil, toque em "Pedir avaliações" e copie o link. 2. Mande com a mensagem pronta…

No fim vem **"Posso aplicar agora: D1"** e **"Com você: D2"**. Responda *"sim"*, *"só D1"* ou
*"não"*: a skill só mexe nos arquivos depois do seu sim. No modo correção, o que ela já
arrumou sozinha aparece antes, numa lista **"Já corrigi"**.

### 5. Site de cliente: bloco pronto para WhatsApp

Quando a decisão é do dono do negócio e você não sabe responder, a skill entrega um bloco
em linguagem simples (no máximo 5 perguntas) para você copiar e mandar ao cliente. Cole a
resposta dele na conversa quando chegar.

### 6. Contexto salvo (`seo-contexto.md`)

No fim, a skill pede permissão para salvar as respostas em `seo-contexto.md`, na raiz do
projeto. Nas próximas conversas ela lê esse arquivo e não pergunta de novo (se tiver mais
de 90 dias, confirma se ainda vale). Não guarda senha nem token.

## O que funciona onde

| Tarefa | Com rede (Claude Code, VPS) | Sem rede (API, Claude.ai offline) |
|---|---|---|
| Auditoria de site ou página | Baixa URLs, sitemap e `robots.txt` direto com `extrair_pagina.py` | Analisa arquivo `.html` salvo (`--arquivo`) e `robots.txt` (`--robots-arquivo`) |
| Auditoria pelo código | Sim (Claude Code e Antigravity leem os arquivos do projeto direto) | No Claude.ai ou API, só se o usuário enviar os arquivos |
| Checagem de robôs de IA | Baixa `/robots.txt` com `--robots <url>` | Analisa `robots.txt` anexado com `--robots-arquivo` |
| Palavras-chave e páginas | Usa Search Console (API, CSV ou zip) e pesquisa no Google quando disponível | Usa CSV do Search Console e conhecimento do nicho (marca como hipótese) |
| Title, H1, meta e revisão de texto | Completo, com contagem exata via `contar.py` | Completo, com contagem exata via `contar.py` |
| Acompanhamento antes/depois | Completo com Search Console / GA4 | Completo com CSV do Search Console / GA4 |

## O que a skill faz

- **Placar do básico** (`auditar.py`): rastreio, página, velocidade e confiança, no site
  publicado ou no código (`--codigo <pasta>`, com `arquivo:linha`). Cada item é `ok`,
  `problema` com prova, ou `não conferido` com o comando para conferir. Nunca roda build
  nem install no projeto.
- **Só afirma o que mediu.** Cada achado diz de onde veio; o que não foi testado não
  aparece como certo.
- **Varredura do site inteiro**: links quebrados e redirecionados, `http`/`www`, texto
  oculto com palavras-chave, medição duplicada, domínio `.com` copiando o `.com.br`,
  endereços sem palavras úteis, excesso de palavras-chave e datas de post suspeitas.
- **Contato que funciona**: WhatsApp sem `https://`, número incompleto, e-mail de outro
  domínio, `og:image` ausente, em SVG ou pequena demais para a prévia do WhatsApp.
- **Regras brasileiras**: OAB, CFO e outros conselhos (confere a norma no site oficial),
  LGPD e cookies, Google Meu Negócio, autocomplete em pt-BR. Nichos prontos: advocacia,
  odontologia, imobiliário e e-commerce.
- **Search Console vira lista de tarefas** (`oportunidades.py`): quase na primeira página,
  CTR baixo, perguntas, comparação, canibalização, links internos e maiores quedas.
- **Migração e antes/depois**: avisa quando o site no ar é outro (WordPress, Lovable...),
  e `snapshot.py` compara o site antes e depois de lançar.
- **Pergunta em vez de supor**, com palpite e recomendação em cada pergunta, e entrega a
  ação como decisões numeradas (veja "Como conversar com a skill"); guarda as respostas
  em `seo-contexto.md` no projeto.
- **Concorrentes**: pergunta quem o cliente conhece (concorrente da cidade e referência
  de outra cidade); se ele não souber, pesquisa e sugere. Compara páginas, perfil no
  Google e quem cita cada um, com a fonte em cada célula, e pede o print do mapa quando
  a busca da IA não mostra o ranking local.
- **Links e autoridade**: onde conseguir links no Brasil (associações, parceiros,
  imprensa local, conteúdo citável, menção sem link), mensagem pronta para pedir e o que
  as políticas do Google tratam como spam.
- **Bing e Copilot**: de onde cada IA busca e quando vale marcar `FAQPage` (o Google não
  mostra mais, o Bing ainda lê).
- **Contato no celular** (`--celular`): abre a página em tamanho de celular e confere se o
  WhatsApp e o telefone estão lá e se o link do WhatsApp responde (não é um clique real, e
  ela diz isso).
- **NAP em tabela**: nome, endereço, telefone e horário do site, do schema, do Perfil da
  Empresa e do diretório do nicho, lado a lado, com a fonte de cada célula.
- **Prioridade por impacto**: indexação bloqueada primeiro, depois contato e medição,
  Perfil da Empresa e avaliações, páginas que faltam, confiança e, por fim, refinamentos.
- **Texto em pt-BR** sem cara de IA, com autoria honesta (quem assina é quem revisou).

## Exemplos de pedidos

- "Estou fazendo o site de uma clínica de fisioterapia em Contagem. Quais páginas e títulos?"
- "Analise o SEO deste projeto e corrija"
- "Me entrevista para planejar as páginas do site de uma dentista em Juiz de Fora"
- "Grill-me: quero planejar o SEO do site do cliente com calma"
- "Analise o SEO do site https://exemplo.com.br"
- "O básico de SEO do site do cliente está ok? Quero o placar"
- "Audite o SEO deste projeto e compare com o que está no ar"
- "Varra o site inteiro do cliente atrás de links quebrados e texto escondido"
- "O WhatsApp e o e-mail do site do cliente estão funcionando?"
- "Revise o SEO deste projeto (Astro)"
- "Por que meu site em React não aparece no Google? Olha o código"
- "Analise essa página pelo HTML que anexei (salvei em `pagina.html`, a URL oficial é https://exemplo.com.br/servicos)"
- "Esse title e H1 estão bons para o Google?"
- "Quais palavras-chave uma imobiliária em Barbacena deveria usar?"
- "Por que meu concorrente aparece antes de mim no Google?"
- "Como consigo mais links para o site da minha imobiliária em Contagem?"
- "Revise esse texto para soar menos robótico"
- "Meu site aparece quando perguntam no ChatGPT sobre direito trabalhista em BH? O que eu faço?"

## Para quem quer mexer na skill

### Estrutura

```text
.claude-plugin/
  plugin.json
  marketplace.json
skills/
  seo-br/
    SKILL.md                    roteiro principal (sempre carregado)
    references/                 lido sob demanda, conforme a tarefa
      auditoria.md
      codigo.md
      palavras-chave.md
      local.md
      schema.md
      conteudo.md
      escrita-humana.md
      acompanhamento.md
      busca-ia.md
      relatorio.md
      fundamentos.md            fundamentos de SEO para consulta (title, H1, canonical, velocidade...)
      perguntas.md              formato das perguntas, quando perguntar e entrevista em rodadas
      contexto-modelo.md        modelo do seo-contexto.md salvo no projeto
      paginas-em-escala.md      páginas por bairro/cidade sem conteúdo fraco
      concorrentes.md           quem aparece na frente e por quê (fontes, sugestão, tabela)
      links.md                  conquista de links no Brasil e o que é spam para o Google
      nichos/
        advocacia.md
        imobiliario.md
        ecommerce.md
        odontologia.md
        _modelo.md              copie para criar um nicho novo
    scripts/
      detectar_projeto.py       identifica framework, configs e arquivos de SEO do projeto
      extrair_pagina.py         extrai SEO, schema, medição, links, robots.txt e pasta de build (só stdlib)
      contar.py                 conta caracteres de title/meta e palavras do relatório
      snapshot.py               foto do SEO do site e comparação antes/depois
      google_dados.py           PageSpeed, Lighthouse local e Search Console com a chave/token do dev
      oportunidades.py          lista de tarefas a partir do Search Console (API, CSV ou zip exportado)
      peso_js.py                peso do JavaScript e CSS iniciais de um build
      conferir_pagina.py        peso da página, contatos, e-mail, og:image, texto oculto e medição duplicada
      varredura.py              varre o site pelo sitemap: links, http/www, texto oculto, medição duplicada
      auditar.py                placar do básico: site publicado (<url>) ou código (--codigo <pasta>)
      auditar_codigo.py         itens do placar lidos do código-fonte e do build
```

### Novo nicho

Copie `skills/seo-br/references/nichos/_modelo.md` para `skills/seo-br/references/nichos/<nicho>.md`, preencha e acrescente o nome na lista da seção "Detecte o nicho" do `skills/seo-br/SKILL.md`.

### Testar num projeto sem instalar

Dentro da pasta do projeto que deseja analisar, rode:

```bash
claude -p "Analise o SEO deste projeto." --plugin-dir <caminho do seo-br> --disallowedTools Edit Write
```

O parâmetro `--disallowedTools Edit Write` garante que a execução não altere nenhum arquivo do projeto testado.

## Créditos

Adaptado de [claude-seo](https://github.com/AgriciDaniel/claude-seo) (MIT). Veja `LICENSE`.
