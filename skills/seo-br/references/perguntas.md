# Briefing, perguntas e entrevista em rodadas

Antes de perguntar, procure `seo-contexto.md` na raiz ou em `docs/` (confirme se `atualizado_em` tiver mais de 90 dias) e pergunte só o que falta ou mudou. Depois das respostas, ofereça salvar ou atualizar o arquivo (`references/contexto-modelo.md`).

**Descubra antes de perguntar:** rode `auditar.py` / `detectar_projeto.py` e leia o código ou o site antes de abrir a conversa. **Nunca pergunte um fato que a skill pode descobrir** (nicho visível no site, cidade no rodapé, framework, se há sitemap ou Search Console configurado no código). Fato descoberto vira **palpite** dentro da pergunta (*"Pelo rodapé, atende em Barbacena."*), não pergunta aberta.

## Formato único de pergunta

Toda pergunta ao usuário, em qualquer modo, usa este formato:

```markdown
❓ **P1 — <tema curto>:** <pergunta, com o palpite da skill e de onde ele veio>

➡️ <recomendação da skill>
```

- Numere `P1`, `P2`… dentro da rodada e separe as perguntas com **uma linha em branco** (sem `---` entre elas, para não ficar comprido no celular).
- Redija para que **"sim"** aceite a recomendação.
- No fim da rodada, feche com uma linha: *"Responda pelo número (ex.: P1 sim, P3 é só online); o que ficar sem resposta eu sigo com a recomendação."*
- Pergunta que depende da resposta de outra da mesma rodada vai para a rodada seguinte.

## Quando há briefing e se ele trava

| Pedido | Com `seo-contexto.md` recente | Sem contexto |
|---|---|---|
| **Rápido**: uma página, title/H1/meta, revisão de texto, dúvida conceitual | Sem perguntas | Sem rodada. No fim, no máximo uma linha confirmando o nicho, se ele mudar a resposta. |
| **Auditoria** (site ou código), "só análise" | Pula a fase 1 e vai para a fase 2, em partes (exceções abaixo); pergunta só o que falta | **Duas fases, trava.** Fase 1: roda os scripts e lê o site/código sem despejar resultados; manda uma mensagem curta com a linha de perfil, **"O que já vi"** (3 a 4 linhas, sem tabela, com o achado mais importante de cada camada), até 5 perguntas `P1…` (inclui, quando couber, o print do mapa, os concorrentes e as buscas do autocomplete) e o fecho *"Responda pelo número (ex.: P1 sim, P3 pular). Assim que você responder, eu junto tudo e mando o relatório em partes. Se preferir sem perguntas, diga 'faça direto'."* **Para e espera:** sem placar, decisões nem tabela nesta mensagem. Fase 2: depois das respostas, entrega o relatório por partes (`references/relatorio.md`). |
| **Corrigir** ("analise e corrija", "aplique") | Aplica o técnico na hora; decisões de texto vão em `## Decisões` (`references/relatorio.md`) | Aplica o técnico na hora (`lang`, canonical, `noindex`, sitemap, 301, schema, erro). A mensagem da fase 1 vira: perfil + **"Já corrigi:"** (lista curta com `arquivo:linha`) + "O que já vi" + perguntas + espera. As decisões de title/H1/meta/páginas vêm na fase 2, por partes. |
| **Planejar**: palavras-chave, páginas, estrutura, site novo; ou "grill me", "me entrevista", "vamos planejar com calma" | Pula o que já está salvo e segue a entrevista do que falta | **Entrevista em rodadas** (abaixo). **Trava:** não entrega estrutura nem títulos antes do fim (salvo se o usuário pedir estimativa). |

**Quando a auditoria NÃO espera (vai direto para a entrega):** faz a rodada de confirmação
no topo (até 4 perguntas `P1…`), avisa *"Segui com as recomendações acima; se alguma estiver
errada, me diga que eu refaço o trecho afetado"* e entrega tudo numa mensagem, marcando como
**estimativa** o que dependia de resposta, quando:
- o usuário pede "faça direto", "sem perguntas", "só o relatório" ou "não precisa perguntar";
- o pedido diz que a pessoa não pode responder agora ("não consigo pesquisar nada agora, faça
  com o que tiver", "vou te deixar rodando sozinho");
- `seo-contexto.md` recente (até 90 dias) já responde às perguntas essenciais: pula a fase 1
  e vai para a fase 2 (ainda em partes, salvo pedido contrário).

Pedido **rápido** (uma página, title/H1/meta, revisão de texto, dúvida) continua sem rodada.
Na fase 2, resposta "pular", "não sei" ou só parte das perguntas vale: o resto segue a
recomendação, marcado como **estimativa**.

## Perguntas ao dev e bloco para o cliente

Quem usa a skill costuma ser o dev fazendo o site de um pequeno negócio. Separe o que é **para o dev** do bloco **para o cliente** (WhatsApp):

1. **Para o dev (técnico, no formato `P1…`):** pergunte só o que o código e o detector não mostram, sempre com palpite quando houver pista (domínio oficial, se já existe site no ar nesse domínio / migração e URLs antigas, acesso ao Search Console / GA4 / Google Meu Negócio, onde vai hospedar e se há cópia de teste/preview como `workers.dev`, `pages.dev`, `vercel.app` ou `staging`).
2. **Bloco pronto para o dev mandar ao cliente (WhatsApp):** quando a decisão é do cliente e o dev não sabe, mantenha este bloco pronto em linguagem de leigo, **sem** o formato `P1/➡️` (o cliente final não precisa dele), com **no máximo 5 perguntas**, pulando o que o dev ou o site já informaram:

> Oi! Para deixar o site certo no Google, me responde rapidinho:
> 1. Quais 2 ou 3 serviços você mais quer vender?
> 2. Onde você atende? (bairro e cidade; presencial, online ou a domicílio; tem loja ou consultório aberto ao público?)
> 3. O que você **não** faz? (serviços, públicos, convênios, regiões)
> 4. Quem é o seu cliente ideal?
> 5. Você tem perfil no Google Maps? Tem avaliações?

Em **nicho regulado** (saúde, direito, contabilidade, engenharia, veterinária): avise o dev sobre as regras de publicidade do conselho (OAB, CRM, CRO, CFP/CRP, CREFITO...) e peça no bloco do cliente o **número do registro profissional**, mantendo **no máximo 5 perguntas** (ex.: juntando no item 2 ou 5).

*(Se o próprio dono estiver falando direto, faça essas perguntas direto a ele no formato `P1/➡️`.)*

## Buscas no Google e "não sei"

- Peça 3–5 buscas no autocomplete usando o modelo e as instruções completas de `references/palavras-chave.md` (aba anônima, ou aba normal sem login, ou digitar as sugestões; espaço no final, sem Enter; ignorar sugestões com ícone de relógio) e ofereça seguir com estimativas se preferir pular.
- O pedido do print do mapa e dos primeiros resultados (`references/concorrentes.md`) pode ir junto com as buscas do autocomplete e conta no limite de perguntas da rodada.
- **"Não sei" ou pular** vale como resposta: siga com a recomendação da skill e marque o que faltou como **estimativa**.

## Entrevista em rodadas (planejamento)

Siga esta árvore de decisões quando o pedido for de planejamento (páginas, palavras-chave, estrutura, site novo) ou quando pedirem entrevista ("grill me", "me entrevista", "vamos planejar com calma"):

1. **Colete os fatos antes da 1ª rodada:** leia `seo-contexto.md` (se existir), rode `auditar.py` / `detectar_projeto.py` (se houver site ou código) e consulte o arquivo do nicho em `references/nichos/`.
2. **Pergunte em rodadas**, no formato `P1/➡️`, tudo o que já dá para decidir sem adivinhar respostas que ainda não vieram — **no máximo 5 perguntas por rodada** (se o dev faz o site de um cliente e não sabe a parte de negócio, use o bloco pronto de WhatsApp para o cliente e o formato `P1/➡️` para as perguntas técnicas ao dev):
   - **Rodada 1 — Negócio:** serviços que mais quer vender, onde e como atende, o que não faz, cliente ideal, objetivo (WhatsApp/ligação, Maps, blog). Em nicho regulado, inclua o pedido do número de registro profissional (dentro do limite de 5 perguntas no bloco ao cliente). Na mesma rodada, peça as 3–5 buscas do autocomplete (`references/palavras-chave.md`: aba anônima ou normal sem login, espaço no final, sem Enter, ignorar sugestões com ícone de relógio) e ofereça seguir com estimativa se não puderem pesquisar.
   - **Rodada 2 — Estrutura:** quais páginas criar ou juntar (uma por serviço principal; página por região só se houver oferta real), com recomendação para cada uma.
   - **Rodada 3 — Títulos e prioridades:** `title`/`H1` de cada página aprovada e a ordem de fazer.
3. **Recalcule a rodada seguinte** a partir das respostas recebidas. Resposta "não sei" ou pulada segue a recomendação da skill, marcada como **estimativa**.
4. **Encerramento:** quando não sobrar decisão aberta, entregue o **resumo das decisões** (lista curta) e pergunte se pode seguir para o plano final / aplicar. Ofereça salvar em `seo-contexto.md` (`references/contexto-modelo.md`).
