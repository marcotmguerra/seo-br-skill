# Nicho: e-commerce

Lojas virtuais disputam buscas nacionais com marketplaces enormes e sofrem com URLs
duplicadas de filtros, descrições copiadas de fornecedor e produtos que saem do ar.

## Exigências e regras

- **Código de Defesa do Consumidor (CDC)**: preço, frete, prazo e política de trocas e
  devolução claros e fáceis de achar. Com acesso à web, confira a regra vigente no site
  oficial (`planalto.gov.br`) antes de citar artigo; sem acesso, peça para confirmar.
- **LGPD**: política de privacidade acessível, explicando uso de dados de cadastro,
  pagamento e cookies.
- **Dados da loja**: razão social, CNPJ e canais reais de atendimento no rodapé e na
  página de contato.

## O que as pessoas buscam

- **Genéricas (categoria)**: "tênis de corrida feminino", "vestido de festa longo".
- **Específicas (produto)**: modelo, marca ou atributo exato ("tênis marca X modelo Y").
- **Apoio à compra**: guia de tamanhos, medidas, comparativos e cuidados com o produto.

## Concorrentes que costumam ocupar a busca

Mercado Livre, Amazon, Shopee e Magalu dominam termos genéricos de produto. Loja pequena
ganha em nicho, atributo específico (material, tamanho, uso), marca própria e conteúdo de
ajuda (guias de escolha, tabelas de medida, comparativos).

## Estrutura recomendada

- **Hierarquia**: home → categorias → subcategorias → produto, com breadcrumb e links
  entre categorias relacionadas. Categoria ranqueia para buscas genéricas; produto, para
  buscas específicas.
- **Página de produto**: title com o que o cliente digita (tipo + marca/modelo + atributo
  principal); descrição própria (não copie a do fornecedor, repetida em dezenas de lojas);
  fotos próprias com `alt`; preço, frete e prazo visíveis; avaliações reais.
- **Filtros e parâmetros** (cor, tamanho, ordenação): evite que cada combinação vire
  página indexável. Use canonical para a categoria ou `noindex` nas combinações sem
  demanda; só crie página própria para filtro com busca real (ex.: "vestido de festa
  longo").
- **Produto esgotado ou descontinuado**: esgotado temporariamente continua no ar, com
  disponibilidade "fora de estoque" no schema e produtos parecidos na página. Produto
  descontinuado de vez pede redirecionamento 301 para o substituto ou para a categoria
  (nunca para a home).
- **Plataformas comuns no Brasil** (Nuvemshop, Tray, Loja Integrada, WooCommerce, Shopify,
  VTEX): normalmente title, descrição e URL se editam no cadastro do produto e da
  categoria, e o sitemap é gerado pela própria plataforma — diga "confira no painel da
  plataforma" para o caminho exato. Em loja feita em código (Next, Astro etc.), siga
  `references/codigo.md`.

## Confiança (E-E-A-T)

- CNPJ, endereço (ou sede), telefone/WhatsApp e política de trocas visíveis.
- Fotos próprias do produto, especificações completas e avaliações reais de compradores.

## Schema

- `Product` com `Offer` (`price`, `priceCurrency: "BRL"`, `availability`), `brand`,
  `sku`/`gtin` quando houver e `aggregateRating` só com avaliações reais exibidas na
  página; `BreadcrumbList` na navegação.
- Confira os campos no Teste de pesquisa aprimorada do Google.

## Diretórios e listagens

- **Google Merchant Center**: permite enviar o catálogo para as abas de compras do Google
  (há listagens gratuitas); recomende conferir a documentação atual do Google antes de
  configurar.
- Se houver loja física ou retirada no local, mantenha o Perfil da Empresa no Google.
