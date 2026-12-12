# Formato padrão do relatório

Use esta ordem fixa para auditorias de site inteiro e pelo código. Toda resposta de auditoria, planejamento ou correção começa pela linha de perfil; em auditoria sem `seo-contexto.md`, a rodada de confirmação (`references/perguntas.md`) entra logo depois dela e antes de `## Resumo para o cliente` (a rodada conta no limite de palavras).

```markdown
**Projeto:** <nicho> · <área de atendimento> · <objetivo principal> · <fonte: `seo-contexto.md` | deduzido do site | dito na conversa>
*(campo desconhecido fica `?`; em pedido rápido é opcional)*

*(Sem `seo-contexto.md`, em auditoria/correção: até 4 perguntas `P1…` no formato de `references/perguntas.md`, seguidas de: "Segui com as recomendações acima; se alguma estiver errada, me diga que eu refaço o trecho afetado.")*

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

### D1. <ação, começando por verbo> — <prioridade: alta | média | baixa>
- **Evidência:** <o que foi visto e a fonte: script, URL, quantas páginas>
- **Onde:** `<arquivo:linha>` *(só no modo código)*
- **Por que importa:** <efeito em busca, clique ou cliente>
- **Como resolver:** <ação específica, texto pronto ou trecho de código>

➡️ <recomendação: "Recomendo fazer." | "Faço agora?" | "Recomendo não fazer, porque…">

Aprove pelos números (ex.: *D1, D3 e D4 sim; D2 não*).

## Concorrentes e links
*(Opcional: só quando a análise foi feita.)* <tabela comparativa resumida, até 5 oportunidades de link e a fonte de cada uma. As ações viram itens em `## Decisões`, não ficam soltas aqui>

## Mensagem para o cliente
<se houver perguntas para o cliente final: bloco pronto para WhatsApp com no máximo 5 perguntas, pulando o que já se sabe, + buscas sugeridas para autocomplete com as instruções de `references/palavras-chave.md`>

## O que não consegui verificar
<itens marcados como `não conferido`, Search Console, Google Meu Negócio, visual no celular, norma do conselho sem acesso web, etc., com o comando ou passo para conferir>
```

## Avaliação de uma página ou de title/H1/meta

Comece pela linha de perfil quando útil (opcional em pedido rápido) e use apenas as seções **`## Resumo para o cliente` (até ~150 palavras)**, **`## Decisões`** e **`## O que não consegui verificar`** — pulando o placar completo e o bloco de conselho separado (se houver risco legal na página avaliada, inclua como item em `## Decisões`).
