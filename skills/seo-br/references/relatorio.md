# Formato padrão do relatório

Use esta ordem fixa para auditorias de site inteiro e pelo código. Toda resposta de auditoria, planejamento ou correção começa pela linha de perfil.

## Auditoria em duas fases

**Fase 1 (uma mensagem curta, depois para e espera):** linha de perfil, **"O que já vi"** (3 a 4 linhas, sem tabela, com o achado mais importante de cada camada; ex.: "Técnico quase todo ok (15 de 19 no placar); o que pesa é confiança e autoridade; achei 2 concorrentes na busca, falta ver o mapa da sua cidade."), até 5 perguntas `P1…` (`references/perguntas.md`) e o fecho: *"Responda pelo número (ex.: P1 sim, P3 pular). Assim que você responder, eu junto tudo e mando o relatório em partes. Se preferir sem perguntas, diga 'faça direto'."* Nada de placar, decisões nem tabela nesta mensagem. No modo corrigir, entra também **"Já corrigi:"** (lista curta com `arquivo:linha`) antes do "O que já vi".

**Fase 2 (depois das respostas):** o relatório abaixo sai por partes. Resposta "pular", "não sei" ou só parte das perguntas vale: o resto segue a recomendação, marcado como **estimativa**.

| Parte | Conteúdo | Fecha com |
|---|---|---|
| 1 | `## Resumo para o cliente` + `## Placar do básico` + `## Conselho profissional e riscos legais` (se houver) | "Digite **continuar** para as decisões." |
| 2 | `## Decisões` (D1…) | O fecho de decisões (*"Posso aplicar estas? Responda 'sim', 'só D5' ou 'não'."*) e/ou "digite **continuar**." |
| 3 | `## Concorrentes e links` (só se a análise foi feita), `## NAP (nome, endereço, telefone)` (negócio local) e `## Mensagem para o cliente` (se houver) | "Digite **continuar** para o fechamento." |
| 4 | `## O que não consegui verificar` + próximos passos (o que fazer com as decisões aprovadas) e oferta de salvar `seo-contexto.md` | — |

- Parte sem conteúdo é pulada (renumere). Se o relatório inteiro couber em ~700 palavras, junte numa mensagem só.
- O usuário pode aprovar decisões ("sim", "só D5"), pedir para pular uma parte ou pedir "manda tudo" a qualquer momento; respeite.
- O limite de palavras do `SKILL.md` (seção 6) vale para a **soma das partes**; cada parte fica com até ~600 palavras.

**Exceções (sem fase 1 com espera):** pedido "faça direto" / "sem perguntas" / "só o relatório", pedido que diz que a pessoa não pode responder agora ("não consigo pesquisar nada agora") ou `seo-contexto.md` recente que já responde o essencial (pula a fase 1 e entrega em partes). Nas duas primeiras, a rodada de confirmação abre o relatório logo depois da linha de perfil (conta no limite de palavras) e tudo sai numa mensagem só.

```markdown
**Projeto:** <nicho> · <área de atendimento> · <objetivo principal> · <fonte: `seo-contexto.md` | deduzido do site | dito na conversa>
*(campo desconhecido fica `?`; em pedido rápido é opcional)*

*(Só nas exceções acima, sem a fase 1: até 4 perguntas `P1…` no formato de `references/perguntas.md`, seguidas de: "Segui com as recomendações acima; se alguma estiver errada, me diga que eu refaço o trecho afetado." No fluxo normal, essas perguntas já foram feitas na fase 1 e este modelo é a fase 2.)*

# Análise de SEO: <site ou página>

## Resumo para o cliente
<frase com a resposta direta, sem jargão técnico, ~250 palavras>

**O que fazer primeiro:**
1. <ação que traz cliente> — <por que importa em uma linha> (D1)
2. ... (D2)
3. ... (D3)

**Decisões que dependem de você:** <números das decisões que esperam resposta (ex.: D2 e D4), se houver>

**Quando esperar resultado:** <uma linha: correção técnica aparece em dias a semanas; title e conteúdo, em 2 a 8 semanas; Google Meu Negócio e avaliações, em semanas a meses. Nada garante primeira posição>

---

## Placar do básico
<cole a tabela de `auditar.py`; se precisar economizar palavras, mantenha os problemas e não conferidos na tabela e junte os acertos numa linha: "Ok: robots, sitemap, ...". Para contestar um problema do script, repita o teste **na mesma URL da prova**; testar outra página (ex.: só a home) não derruba o item>

## Conselho profissional e riscos legais
<se o nicho tiver conselho: norma vigente, link oficial e data da consulta (abra a página oficial nesta análise; "não consultei" só vale se a busca ou o WebFetch falhou, e diga o erro); termos a trocar no site; LGPD/cookies se houver formulário ou medição. Se o nicho não tiver conselho, diga em uma linha (e cite LGPD se houver formulário)>

*(Apenas no modo corrigir, antes das decisões — o técnico já aplicado não vira decisão:)*
**Já corrigi:**
- <ajuste técnico aplicado> (`<arquivo:linha>`)

## Decisões
*(Numere na ordem de prioridade da seção 5 do `SKILL.md`. Se precisar economizar palavras, junte decisões de prioridade baixa numa linha.)*

### D1. <ação em linguagem simples, começando por verbo> · <Eu faço, no código | Você faz, no <onde: Perfil da Empresa no Google, Cloudflare, painel da hospedagem…> | Juntos: <o que é de cada um>> · <tempo aproximado: minutos, 1 hora, semanas> · prioridade <alta|média|baixa>

<2 a 4 frases: o que está hoje, o que muda e por que importa para o cliente e para o Google, citando de onde veio o dado entre parênteses (script, URL, print, Search Console). Sem jargão; termo técnico só com explicação curta.>

<Se "Eu faço": o que exatamente vou mudar (`arquivo:linha` só no modo código, e o texto novo). Se "Você faz": passo a passo numerado e curto, com o caminho no painel e mensagem pronta quando houver.>

**Fecho da seção** (no lugar de "aprove pelos números"):

**Posso aplicar agora:** D2, D5 *(as "Eu faço" ou "Juntos" que cabem na sessão: há projeto aberto e permissão de edição)*
**Com você:** D1, D4 *(passo a passo acima)*

Posso aplicar estas? Responda "sim", "só D5" ou "não".

- Sem projeto aberto (só URL) não há "Eu faço" no código: a decisão vira "Você faz" com o texto pronto para colar, e o fecho pergunta se a pessoa quer o texto de alguma em outro formato.
- **Depois do "sim":** aplique só as aprovadas, mostre o que mudou (`arquivo:linha`, antes → depois) e rode de novo o script que mede aquele item, se houver. Nunca edite sem esse "sim" (exceto o técnico do modo corrigir, já aplicado na fase 1).

## Concorrentes e links
*(Opcional: só quando a análise foi feita.)* <tabela comparativa resumida, até 5 oportunidades de link e a fonte de cada uma. As ações viram itens em `## Decisões`, não ficam soltas aqui>

## NAP (nome, endereço, telefone)
*(Só negócio local. Tabela de `references/local.md`, seção "Tabela de consistência": cada célula com a fonte ou `não conferido`. A ação de unificar vira decisão em `## Decisões`.)*

## Mensagem para o cliente
<se houver perguntas para o cliente final: bloco pronto para WhatsApp com no máximo 5 perguntas, pulando o que já se sabe, + buscas sugeridas para autocomplete com as instruções de `references/palavras-chave.md`>

## O que não consegui verificar
<itens marcados como `não conferido`, Search Console, Google Meu Negócio, visual no celular, norma do conselho sem acesso web, etc., com o comando ou passo para conferir>
```

## Avaliação de uma página ou de title/H1/meta

Comece pela linha de perfil quando útil (opcional em pedido rápido) e use apenas as seções **`## Resumo para o cliente` (até ~150 palavras)**, **`## Decisões`** e **`## O que não consegui verificar`** — pulando o placar completo e o bloco de conselho separado (se houver risco legal na página avaliada, inclua como item em `## Decisões`).
