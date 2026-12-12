# Nicho: imobiliário

Imobiliárias e corretores disputam a busca com portais enormes. A estratégia é não
brigar onde o portal domina e ganhar nos detalhes locais.

## Exigências

- **CRECI**: o número do CRECI (da imobiliária ou do corretor) deve constar na
  publicidade. Coloque no rodapé de todas as páginas e nos anúncios.
- Informações do imóvel corretas (preço, área, condomínio, IPTU). Anúncio
  desatualizado gera reclamação e perde confiança.

## Concorrência

ZAP Imóveis, VivaReal, OLX, QuintoAndar, Imovelweb, Chaves na Mão dominam termos como
"apartamento à venda em <cidade>". Para um site pequeno, esses termos são difíceis.

Portal é canal, não alvo; para comparar com imobiliárias que aparecem na busca, veja `references/concorrentes.md`.

Onde o site pequeno ganha:
- **Bairro**: "casas à venda no bairro X em <cidade>", com página do bairro (o que tem
  perto, perfil, faixa de preço, imóveis disponíveis).
- **Tipo + característica**: "apartamento 2 quartos com garagem no Centro",
  "casa com quintal para alugar".
- **Serviços**: "avaliação de imóvel em <cidade>", "administração de aluguel".
- **Perfil no Google** para "imobiliária em <cidade>" e "imobiliária perto de mim".

## Estrutura recomendada

- Páginas de categoria: cidade → bairro → tipo (venda/aluguel). Cada uma com texto
  próprio, não só a lista de imóveis.
- Página de imóvel: título descritivo (tipo, quartos, bairro, cidade), fotos
  próprias com `alt`, descrição original (não a mesma do portal), dados completos,
  mapa aproximado, botão de WhatsApp com o código do imóvel.
- **Imóvel vendido ou alugado**: não deixe virar 404 de repente. Marque como
  "vendido" por um tempo com sugestões parecidas, ou redirecione (301) para a
  categoria do bairro.
- Filtros de busca do site (preço, quartos) geram milhares de URLs: use canonical ou
  `noindex` nas combinações sem valor para não desperdiçar rastreamento.

## Conteúdo

- Guias de bairro, custo de vida, documentação para comprar/alugar, financiamento,
  ITBI e escritura na cidade.
- Dados reais do mercado local (preço médio do m² no bairro, tempo médio de venda)
  valem muito, se o negócio tiver.

## Schema

`RealEstateAgent` (negócio) + `RealEstateListing` (anúncios) + `Offer` com
`priceCurrency: "BRL"` + `BreadcrumbList`. Dados do schema iguais aos da página.

## Confiança

CRECI visível, fotos da equipe, endereço, avaliações no Google, tempo de mercado.
