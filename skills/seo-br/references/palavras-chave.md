# Palavras-chave sem ferramenta paga

O objetivo não é uma lista enorme: é decidir **quais páginas o site precisa** e
**qual busca cada página deve atender**.

Com Search Console, comece por `scripts/oportunidades.py` (buscas que já trazem impressões) antes de pesquisar palavra nova.

## Fontes gratuitas

| Fonte | O que dá | Observação |
|---|---|---|
| Google Search Console | buscas reais que já trazem impressões, posição e cliques | a melhor fonte para site que já existe |
| Autocomplete do Google | como as pessoas completam a busca | variar com cidade, bairro, "preço", "como" |
| "As pessoas também perguntam" | dúvidas reais → posts e FAQs | |
| Pesquisas relacionadas (fim da página) | variações e sinônimos | |
| Google Trends | sazonalidade e comparação entre termos, por estado | mostra tendência relativa, não volume |
| Planejador de Palavras-chave (Google Ads) | faixa de volume | exige conta do Google Ads |
| Concorrentes | títulos e H1 das páginas que ranqueiam | método em `references/concorrentes.md` |

**Nunca invente volume de busca.** Sem fonte, use faixas qualitativas (alta, média,
baixa) e explique de onde vem a estimativa.

## Pedir as buscas ao usuário

Monte 3–5 buscas prontas do serviço e local: `<serviço> <cidade> `, apelido da cidade (`bh`), `<área> <cidade> `, `<serviço> perto de mim ` (só presencial) e, com blog, uma dúvida (`como <problema> `).

> Antes de sugerir as palavras, faça este teste rápido (uns 2 minutos). Ele mostra o que as pessoas buscam de verdade na cidade do cliente.
> Abra o Google numa aba anônima (se for no celular e a anônima bloquear print, use uma aba normal sem estar logado, ou só digite as sugestões), digite cada busca abaixo, dê **um espaço no final** e **não aperte Enter**. Me mande as sugestões que aparecerem (pode ser print da tela). **Ignore sugestões com ícone de relógio**: são o seu histórico, não sugestão do Google.
> 1. `...`
> 2. `...`
> 3. `...`
> Se preferir pular, sigo com estimativas e marco o que precisa confirmar.

| Tipo | Exemplo | O que fazer |
|---|---|---|
| Intenção de contratar | dentista implante, oficina freio | página de serviço (só se o negócio presta); usar no title, H1 e texto a palavra que o cliente usa, não o termo técnico |
| Dúvida | como tirar mancha do dente, quanto custa troca de óleo | post que leva à página de serviço |
| Reputação | bem avaliado, melhor, reclame aqui | Google Meu Negócio e avaliações; sem superlativo no site |
| Restrito pelo nicho | gratuito (advocacia), antes e depois (saúde) | ver o arquivo do nicho antes de sugerir |
| Ruído | vaga, salário, notícia, nome de pessoa | descartar |

Mesmo com busca na sessão, prefira as sugestões do usuário na cidade dele (o autocomplete varia por local).

## Intenção de busca

Classifique cada termo, porque cada intenção pede um tipo de página:

| Intenção | Exemplo | Página certa |
|---|---|---|
| Contratar / comprar | "advogado previdenciário em Juiz de Fora" | página de serviço |
| Local | "imobiliária perto de mim" | perfil no Google Meu Negócio + página da cidade/bairro |
| Informação | "como pedir aposentadoria por invalidez" | post do blog que leva ao serviço |
| Navegação | nome da empresa | home |

Página de comparação só compara opções (procedimento, produto, caminho); em nicho com conselho, nunca compara profissionais ou escritórios.

## Dificuldade estimada pela SERP

Sem ferramenta paga, estime olhando os 10 primeiros resultados (SERP = página de
resultados do Google):

| Quem ocupa o top 10 | Dificuldade |
|---|---|
| Sites pequenos, blogs, perfis locais, páginas fracas | fácil |
| Mistura de sites médios e alguns grandes | possível com página boa |
| Portais e marcas nacionais (ZAP, VivaReal, Jusbrasil, Doctoralia, Mercado Livre, Reclame Aqui, sites do governo) na maioria | difícil para site pequeno |

Ajuste para cima se o resultado mostra muitos anúncios ou o mapa toma a tela (menos
cliques orgânicos). Só cite nome de concorrente, portal ou plataforma que apareceu
numa busca feita nesta conversa (ou que o usuário mostrou); sem busca, descreva o
tipo ("portais de agendamento", "clínicas grandes") e marque como estimativa.

## Estratégia para negócio pequeno

- Termos gerais ("advogado", "apartamento à venda") ficam com os portais. Vá para a
  **cauda longa**: serviço + cidade, serviço + bairro, tipo + característica
  ("apartamento 2 quartos com garagem no Centro").
- Uma página por serviço principal e, quando fizer sentido, por cidade ou bairro
  atendido. Cada página precisa de conteúdo próprio de verdade; páginas idênticas
  trocando só o nome do lugar são vistas como spam (veja
  `references/paginas-em-escala.md`).
- Agrupe termos que o Google responde com os mesmos resultados: viram uma página só
  (agrupar por SERP evita canibalização).

## Formato de entrega

```markdown
| Página (URL sugerida) | Busca principal | Variações | Intenção | Dificuldade (estimada) | Fonte |
|---|---|---|---|---|---|
| /direito-previdenciario | advogado previdenciário em <cidade> | aposentadoria, INSS, BPC | contratar | difícil: mapa + portais | buscas do usuário |
```

Na coluna **Fonte**, informe `buscas do usuário`, `Search Console` ou `estimativa`.

Para as 3 páginas principais sugeridas, entregue **title** e **H1** prontos para usar, com a contagem de caracteres conferida pelo script (`contar.py`).

Depois da tabela, sugira 5–10 posts de blog a partir das dúvidas reais, cada um
apontando para a página de serviço correspondente.
