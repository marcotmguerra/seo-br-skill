# Links e autoridade

Link de um site confiável para o seu é uma recomendação. Para negócio local, os
melhores links são **reais**: quem conhece o negócio e indica. Não existe atalho que
valha o risco, nem prazo garantido.

## 1. O que o Google diz

- Link de site confiável e relacionado ao assunto conta como recomendação.
- É **spam de links** nas políticas do Google, e pode derrubar o site: comprar ou vender
  link para ranquear (inclusive em troca de produto ou serviço), troca excessiva de links
  ou página de parceiros feita só para linkar um ao outro, links criados por programa,
  diretórios de baixa qualidade, e matéria paga, artigo de convidado ou release com link
  que passa valor ou com a palavra-chave forçada no texto do link.
- Link pago, de patrocínio ou de publicidade leva `rel="sponsored"`. Link em conteúdo
  de usuário (comentário, fórum) leva `rel="ugc"`.

Fontes (Central da Pesquisa Google, em inglês): *Spam policies*
(https://developers.google.com/search/docs/essentials/spam-policies, seção "Link
spam") e *Qualify your outbound links*
(https://developers.google.com/search/docs/crawling-indexing/qualify-outbound-links).

## 2. Primeiro, o que já existe

A fonte é o relatório **Links** do Search Console (sites que mais linkam, páginas mais
linkadas, texto do link).

- A **API do Search Console não traz esse relatório**. Peça o export: Search Console →
  **Links** → **Exportar** (CSV ou Planilhas) e leia o arquivo. Já as buscas e a posição
  vêm de `scripts/oportunidades.py --api <propriedade>`.
- Se o usuário mandar o export ("Mais links de exemplo" ou "Sites com mais links"), conte
  **sites distintos** (não páginas) e diga que é amostra.
- **Antes de afirmar qualquer coisa sobre citações**, pergunte se já há link no rodapé de
  sites de clientes ou de parceiros ("desenvolvido por…") e confira esses sites (GET e
  procurar o link).
- Sem Search Console e sem essa conferência: diga **"não sei quem linka"**, nunca "ninguém
  cita". Explique como configurar (verificar o site em search.google.com/search-console).
- Nada de "o site tem poucos backlinks" sem essa fonte.

## 3. Onde buscar links no Brasil

| Tipo | Exemplo | Como pedir | Esforço |
|---|---|---|---|
| Entidades e associações | CDL, associação comercial, sindicato patronal, conselho de classe (página de associados), câmara de comércio | peça a inclusão na página de associados, com o endereço do site | baixo |
| Parceiros reais | fornecedores, clientes empresas, despachante, contador, seguradora, escritório parceiro | peça a citação onde ela ajuda o visitante (ex.: "onde encontrar", "indicamos"). Parceria tem que ser real; página de parceiros feita só para trocar links é spam | baixo a médio |
| Imprensa local e de nicho | jornal e portal da cidade, rádio com site, blog de bairro, revista do setor | ofereça **dado próprio ou utilidade local** (ex.: "aluguel médio em Contagem em 2026, pelos contratos da imobiliária"), não release de propaganda | alto |
| Eventos e apoio local | patrocínio de time, feira, evento beneficente, palestra em faculdade | o site do evento lista apoiadores. O ganho é visibilidade e marca na cidade; como há pagamento, o link deveria levar `sponsored`, então não conte com ele para ranquear | médio |
| Conteúdo citável | guia de bairros, tabela de documentos, calculadora simples, checklist do nicho | publique algo que outro site prefere linkar a refazer | alto |
| Diretórios do nicho e locais | os do arquivo do nicho | valem pela visibilidade e pelo NAP mais que pelo link; não pague por diretório genérico | baixo |
| **Menção sem link** | alguém cita o negócio sem linkar | busque `"<nome da empresa>" -site:<seu domínio>` e peça o link a quem citou | baixo |

Em todos os casos, o link deve apontar para a página que importa (serviço ou guia), não
só para a home.

## 4. Como achar as oportunidades

Com ferramenta web, rode estas buscas (troque `<cidade>` e `<nicho>`). Sem ela, entregue
a lista ao usuário fazer.

- `associados "<associação comercial> <cidade>"`
- `"<cidade>" parceiros <nicho>`
- `<tema do nicho> <cidade> site:<jornal local>`
- O nome de cada concorrente direto e de cada referência indicada pelo cliente (de
  `references/concorrentes.md`): quem cita eles pode citar o cliente.

A lista da ferramenta web é de candidatos, não prova de que o site aceita link.

## 5. Mensagem pronta para pedir o link

> Olá, <nome>! Sou da <empresa>, aqui em <cidade>. Vi que o <site deles> tem uma página
> com <associados / parceiros / guia de ...>. Trabalhamos com <serviço> e <motivo real da
> relação: somos associados, atendemos clientes em comum, publicamos um guia sobre ...>.
> Vocês poderiam incluir o link da nossa página <página que importa>: <endereço>? Se
> precisarem de logo ou texto, mando agora. Obrigado!

Tom de parceria, sem oferecer pagamento.

## 6. Não faça

| Evite | Por quê |
|---|---|
| Comprar link, "post patrocinado" ou link em troca de produto, sem `sponsored` | é spam de links |
| Rede de blogs só para linkar (PBN) | existe para manipular a busca |
| Troca de links em massa ou página de parceiros só para trocar links | também é spam de links |
| Comentário com link em blog e fórum | é spam e, no máximo, `ugc` sem valor |
| Diretório genérico pago | não traz cliente nem confiança |
| Texto do link forçado com a palavra-chave exata em todo lugar | padrão artificial |
| Prometer prazo ou número de links | ninguém controla |

Em nicho com conselho, matéria paga, depoimento e "parceria" também seguem a norma de
publicidade: veja a seção 2 do `SKILL.md` e o arquivo do nicho.

## 7. Como medir

- Relatório Links do Search Console a cada 1 a 3 meses (novos sites que linkam).
- Cliques e visitas vindos desses sites (GA4 ou Search Console).
- Links levam meses para pesar; não julgue em semanas.
