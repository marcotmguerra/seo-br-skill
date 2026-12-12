# Busca por IA (ChatGPT, Claude, Perplexity, Gemini, AI Overviews)

Leia este arquivo só quando o usuário perguntar sobre aparecer ou ser citado por
assistentes de IA, ou — apenas a seção "Checagem rápida" — durante uma auditoria de
site inteiro.

## Como funciona

Os assistentes de IA buscam na web na hora e citam páginas como fonte. Não há como
pagar para ser citado dentro da resposta; anúncios, quando existem, aparecem em um
espaço separado. Nunca prometa que o site vai ser citado.

## Checagem rápida

Esta é a única parte usada na auditoria de site inteiro (camada técnica). Só entre
no relatório se houver problema, em uma linha dentro de "Problemas" ou "Ajustes
menores". Se estiver tudo certo, não escreva nada sobre IA.

- **Robôs de busca de IA no `robots.txt`**: se estiverem bloqueados, isso impede o
  site de aparecer nas respostas de busca e é um problema. Confira (ou rode
  `python3 scripts/extrair_pagina.py --robots <url>`):
  - `OAI-SearchBot` e `ChatGPT-User` (OpenAI / ChatGPT)
  - `Claude-SearchBot` e `Claude-User` (Anthropic / Claude)
  - `PerplexityBot` e `Perplexity-User` (Perplexity)
  - `Bingbot` (Bing / Copilot)
  - `Googlebot` (bloquear tira o site do Google e das AI Overviews)
- **Robôs de treino**: `GPTBot`, `ClaudeBot`, `Google-Extended`, `CCBot` e
  `Applebot-Extended` coletam dados para treinar modelos. Bloquear esses robôs é
  escolha do dono, não problema de SEO — só mencione se o usuário perguntar. O
  `Google-Extended` não afeta a Busca do Google nem as AI Overviews.
- **Cloudflare**: o recurso da Cloudflare de bloquear robôs de IA não aparece no
  `robots.txt`. Quando o site usar Cloudflare, diga: "não consigo ver daqui; confira
  no painel da Cloudflare".
- **De onde cada IA busca** (para saber onde aparecer): Copilot usa o Bing; o ChatGPT tem índice próprio e também usa o Bing como parceiro (a OpenAI não diz em que proporção); Gemini e AI Overviews usam o Google; o Claude usa o Brave Search; o Perplexity tem índice próprio. Por isso, estar bem no Bing (cadastro no Bing Webmaster Tools, sitemap e IndexNow para avisar páginas novas ou mudadas) vale para mais de uma IA. Não afirme a fonte de outra IA sem conferir: isso muda com frequência.
- **Bing Webmaster Tools**: o cadastro não se confere de fora. Quando o usuário perguntar sobre IA, oriente a abrir o relatório **AI Performance** no Bing Webmaster Tools.

## O que aumenta a chance de ser citado

O caminho é o mesmo bom SEO para o Google — não existe truque separado para IA:

- **Resposta direta logo no começo da página**, com a fonte citada (lei, órgão
  oficial).
- **Autoria clara** com nome e registro profissional (OAB, CRECI, CRM etc.).
- **Dados próprios** e experiência real do negócio.
- **Uma página por serviço** principal, explicando como funciona e onde atende.
- **Perfil no Google Meu Negócio** completo e **menções em outros sites** confiáveis.

## `llms.txt`

É uma proposta de arquivo para resumir o site, ainda sem adoção confirmada pelos
grandes assistentes. Se o cliente quiser fazer, custa pouco e não atrapalha, mas não
venda como ganho garantido.

## Medição

- **Bing Webmaster Tools → AI Performance** (prévia pública desde fev/2026, ampliada em jun/2026): mostra quantas vezes as páginas do site foram citadas no Copilot e nos resumos de IA do Bing, as **grounding queries** (como o Bing interpretou a pergunta), qual página foi citada para cada uma, intenção e parcela de citações. Não mostra cliques nem cobre ChatGPT. Passo para o dev: cadastrar o site no Bing Webmaster Tools (dá para importar direto do Search Console) e abrir **AI Performance**. Se a página citada for um post antigo e houver página melhor, atualize a citada.
- **Canal "IA" no GA4**: Administrador → Exibição de dados → Grupos de canais → criar grupo novo (copiando o padrão) → canal "IA" com a condição "Origem" correspondendo à regex `chatgpt\.com|openai\.com|perplexity\.ai|gemini\.google\.com|copilot\.microsoft\.com|claude\.ai`, posicionado **acima** de "Referência". Os nomes de menu podem mudar; se não achar, procure "grupos de canais" na ajuda do GA4.
- **Teste mensal de perguntas de cliente**: liste 10 a 20 perguntas que um cliente faz antes de contratar (ex.: "advogado trabalhista em Campinas que atende online"). Uma vez por mês, rode cada uma em conversa nova no ChatGPT, Gemini, Perplexity, Claude e na busca do Google (AI Overview), e marque: **recomendado**, **citado** (link para o site), **mencionado** (nome sem link) ou **ausente**. Anote a data e a URL que o assistente citou no lugar. As ausentes são a lista de trabalho; a resposta varia a cada vez, então compare tendência, não um teste só. Entregue esta tabela ao usuário:

```markdown
| Data | Pergunta | ChatGPT | Gemini | Perplexity | Claude | Google (AI Overview) | URL citada no lugar |
|---|---|---|---|---|---|---|---|
| AAAA-MM-DD | ... | recomendado / citado / mencionado / ausente | ... | ... | ... | ... | ... |
```

## Nichos YMYL (advocacia, saúde)

As mesmas regras de publicidade do conselho profissional (como OAB e conselhos de
saúde) valem para qualquer conteúdo pensado para aparecer em respostas de IA.
