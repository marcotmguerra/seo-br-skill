# Páginas em escala sem virar conteúdo fraco

Gerar páginas em lote (por bairro, cidade, "serviço + cidade" ou variação de produto) funciona quando responde a uma busca real com oferta real. Quando vira um bloco de texto copiado mudando só o nome do lugar, vira página de entrada ("doorway"), que o Google trata como spam ou ignora.

## Quando vale criar

Só crie a página quando as **três condições** acontecerem juntas:

1. **Demanda real**: a combinação aparece nas buscas (sugestões do autocomplete trazidas pelo usuário ou dados do Google Search Console) ou é exatamente como o cliente procura.
2. **Oferta real**: o negócio realmente tem o que mostrar ali (imóveis disponíveis naquele bairro, atendimento real naquela cidade, produto em estoque).
3. **Conteúdo próprio**: cada página traz algo que as outras não têm, de preferência a partir de dados do próprio negócio — lista dos itens disponíveis ali, quantidade, faixa de preço, fotos reais ou dúvidas específicas daquele lugar ou recorte.

## Sinais de página fraca (não crie ou junte)

- Texto idêntico em dezenas de URLs trocando apenas o nome do bairro ou da cidade.
- Página publicada sem nenhum imóvel, produto ou oferta disponível.
- Cidade ou região onde o negócio não atende de verdade.
- Dezenas de combinações criadas no automático para buscas que ninguém faz.

Se várias combinações têm pouca oferta ou respondem à mesma busca, junte tudo em uma página mais abrangente (ex.: região ou categoria pai).

## Regras de implementação

- **Página sem itens no momento**: marque com `noindex` (ou nem publique se nunca houve oferta ali). Se a URL existir (ex.: bairro que ficou temporariamente sem imóveis), mantenha útil para quem chega mostrando alternativas próximas ou aviso claro, mas fora do índice.
- **Sitemap**: inclua apenas páginas com conteúdo e oferta real (sem páginas vazias nem com `noindex`).
- **Canonical**: cada página indexável aponta o `<link rel="canonical">` para a própria URL, nunca todas apontando para a home ou para a listagem geral.
- **Links internos**: ligue a página geral às específicas (ex.: página de imóveis na cidade ligando para os bairros principais) e conecte páginas vizinhas ou relacionadas para facilitar a navegação. Com muitas páginas, monte páginas de índice em níveis (cidade → bairros, categoria → subcategorias), para que toda página gerada receba pelo menos um link de uma página do próprio site. Página que só existe no sitemap, sem link interno apontando para ela, costuma ficar fora do índice.
- **Título e H1**: siga a forma como as pessoas buscam de verdade (veja `references/palavras-chave.md`), usando a combinação real de oferta + lugar.
- **Só dados verdadeiros**: gere textos automáticos exclusivamente com fatos e números reais do banco ou catálogo (quantidade de imóveis, menor e maior preço, tipos disponíveis). Nunca use modelo ou texto genérico inventando características sobre o bairro ou a cidade ("bairro arborizado com ótima infraestrutura...") sem verificar.

## Como fazer no código

Mantenha a estrutura enxuta e controlada pelos dados:

1. **Rota dinâmica a partir dos dados**: use `getStaticPaths` (ou rota de servidor) no Astro, ou `generateStaticParams` (ou rota dinâmica) no Next.js, gerando URLs apenas para combinações existentes na base. Monte o caminho com as palavras da busca, sem acento e com hífen (`/apartamento-2-quartos/savassi`), nunca com ID ou parâmetro (`?bairro=12`). Em site com milhares de páginas (imobiliária, loja), agrupe por pasta de assunto (`/imoveis/`, `/bairros/`, `/blog/`): o Google aprende com que frequência cada pasta muda e rastreia cada uma no seu ritmo. Em site de poucas dezenas de páginas, a pasta não muda nada.
2. **Função de resumo**: crie uma função única que lê os itens filtrados daquela combinação e devolve quantidade, faixa de preço, tipos e estado (`temOferta`) para montar título, texto e a decisão de `index` vs `noindex`.
3. **Teste de segurança**: adicione um teste (no build ou na suíte do projeto) garantindo que nenhuma página gerada como indexável e listada no sitemap saia sem itens.

## Comece pequeno

Não lance 100 ou 200 páginas de uma vez. Comece pelas **5 a 10 combinações** com maior demanda e mais oferta real no negócio. Publique bem feito, acompanhe impressões e cliques no Google Search Console e expanda só para os próximos lugares onde houver busca e catálogo que justifiquem.

Antes de liberar o próximo lote, espere algumas semanas e abra o relatório "Páginas" (indexação) do Search Console. Se boa parte do lote aparece como "Rastreada, mas não indexada" ou "Detectada, mas não indexada", o Google achou as páginas fracas ou parecidas demais: acrescente dados próprios de cada combinação (ou junte as mais fracas) antes de publicar mais. Publicar mais páginas do mesmo modelo não resolve.
