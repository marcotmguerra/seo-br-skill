# SEO local

Para negócio que atende uma cidade ou região, a maior parte dos cliques de buscas
como "advogado em <cidade>" ou "imobiliária perto de mim" vai para o **bloco do mapa**
(os 3 negócios com pin), não para os sites abaixo. O que define esse bloco é,
principalmente: perfil no Google, distância de quem busca, avaliações e relevância.

## Google Meu Negócio (Perfil da Empresa no Google)

- Categoria principal certa e específica da lista do Google — não invente
  categoria ("Advogado trabalhista", não só "Advogado"); categorias secundárias para
  os outros serviços.
- Nome igual ao nome real do negócio. Encher o nome de palavras-chave viola as
  regras e pode suspender o perfil.
- Endereço visível quando atende no local; negócio que atende só no cliente ou
  on-line oculta o endereço e define a área atendida. Telefone, WhatsApp, horário e
  site apontando para a página certa.
- Fotos reais: fachada, equipe, ambiente. Atualizar com frequência.
- Serviços e descrição preenchidos.
- **Avaliações**: pedir a clientes satisfeitos, de forma constante, e responder todas,
  inclusive as negativas, com educação e sem expor dados do cliente.
- Postagens periódicas.

Sem acesso ao perfil, diga que não foi verificado e passe o checklist ao usuário.

## NAP (nome, endereço, telefone)

Igual em todo lugar: site, perfil no Google, redes sociais, diretórios. No Brasil,
inclua também:
- **Descrição única em uma frase** dizendo o que o negócio faz, para quem e onde, igual no site (home e "sobre"), no perfil do Google, Instagram, LinkedIn e diretório do nicho (Jusbrasil, Doctoralia). Sem slogan; em nicho com conselho, sem superlativo.
- CEP no endereço
- **Telefone antigo em diretórios**: busque na web o nome do negócio com a cidade (ex.: "Odonto X Belo Horizonte telefone") e confira se diretórios e guias (TeleListas, Apontador, Guiamais, Yelp) mostram número ou endereço antigos. Liste os que achar para o cliente pedir correção.
- CNPJ ou registro profissional no rodapé (aumenta confiança)
- WhatsApp como canal principal, com link `wa.me` e mensagem pronta

### Tabela de consistência

Colunas: *Campo | Site (rodapé/contato) | Schema | Perfil da Empresa no Google | Diretório principal do nicho | Situação*. Linhas: Nome, Endereço (com CEP), Telefone/WhatsApp, Horário, Site. Cada célula traz a fonte ou `não conferido`; a situação é `igual`, `diferente (qual)` ou `não conferido`.

- Site e schema: o que os scripts já extraem (rodapé, JSON-LD).
- Perfil do Google: só por print do usuário ou página pública lida. Peça: *"Mande um print ou o texto do nome, endereço, telefone e horário como aparecem no seu Perfil da Empresa no Google."*
- Depois da tabela, uma linha com o que unificar e onde. Dado igual em todo lugar evita confusão para o cliente e para o Google; não prometa subir no mapa por isso.

| Campo | Site | Schema | Perfil no Google | Diretório do nicho | Situação |
|---|---|---|---|---|---|
| Nome | Clínica Raízes (rodapé) | Clínica Raízes Psicologia | não conferido | não conferido | diferente (falta "Psicologia" no site) |
| Telefone/WhatsApp | (32) 99999-0000 (contato) | +5532999990000 | não conferido | não conferido | igual (site e schema) |

Unificar: usar "Clínica Raízes Psicologia" no rodapé; conferir o resto no Perfil e no diretório.

## Citações e reputação no Brasil

- Diretórios do nicho (ver arquivo do nicho) e locais (guias da cidade, associação
  comercial); em saúde, por exemplo, mantenha perfil completo no Doctoralia (e
  diretórios equivalentes do nicho) com o mesmo NAP e avaliações — o portal que
  domina a busca também pode ser um canal para aparecer.
- Diretórios valem pela visibilidade e pelo NAP; para links de associações, parceiros e imprensa, veja `references/links.md`.
- Reclame Aqui: para empresas que atendem consumidor, uma reputação ruim aparece na
  busca pelo nome da marca.
- Instagram e Facebook com o mesmo NAP.
- Fora da internet: endereço do site no cartão de visita, na fachada, no receituário
  ou papel timbrado, na assinatura de e-mail, na bio do Instagram e na mensagem
  automática do WhatsApp Business. O Google lembra que o boca a boca é a divulgação
  que mais dura.

## No site

- Cidade e região no title, H1 e texto das páginas de serviço.
- Página de contato com endereço em texto (não só em imagem), mapa incorporado e
  como chegar.
- Schema `LocalBusiness` (ou o tipo do nicho) com `address`, `telephone`,
  `openingHoursSpecification`, `areaServed`, `geo`. Ver `references/schema.md`.
- Se atende várias cidades: uma página por cidade só quando há conteúdo real para
  cada uma (casos, equipe, endereço, particularidades).

## Medir

- Search Console: buscas com o nome da cidade.
- Perfil da Empresa: chamadas, rotas, cliques no site.
- GA4: cliques no botão de WhatsApp e telefone como conversões.
