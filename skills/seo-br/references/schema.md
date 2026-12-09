# Dados estruturados (schema)

Schema é um código (JSON-LD) que descreve a página para o Google: quem é o negócio,
endereço, serviços, artigos. Ajuda o Google a entender a entidade e pode gerar
resultados ricos (estrelas, preço, breadcrumb). Negócio local não ganha estrelas no
resultado com avaliação própria no site.

## Regras

- Use JSON-LD num `<script type="application/ld+json">`.
- Só marque o que está visível na página. Dados escondidos ou falsos (avaliações
  inventadas, por exemplo) violam as regras do Google.
- Valide no Teste de pesquisa aprimorada do Google e no validator.schema.org.
- **Situação atual**: `FAQPage` e `HowTo` não geram mais resultado rico no Google.
  Manter um `FAQPage` existente não faz mal, mas não venda a adição como ganho de
  visibilidade. Avaliações próprias (`AggregateRating` de si mesmo em `LocalBusiness`)
  não geram estrelas.

## Conferir um JSON-LD existente

Não diga que o schema "está certo" só porque o tipo existe. Confira cada campo contra o significado no schema.org:

- `addressLocality` = cidade; `addressRegion` = UF (`MG`); bairro vai em `streetAddress` ou fica de fora. Erro comum: bairro em `addressLocality` e cidade em `addressRegion`.
- Campo vazio (`""`) ou placeholder sai do JSON (melhor ausente que vazio).
- Em `RealEstateListing`, as características do imóvel (`numberOfRooms`, `floorSize`, `numberOfBathroomsTotal`, endereço) ficam no imóvel descrito (`about` ou `mainEntity` com `Apartment`, `House` ou `SingleFamilyResidence`), não direto no anúncio.
- Aluguel: `Offer` com `priceSpecification` (`UnitPriceSpecification`, `price`, `priceCurrency`, `unitCode: "MON"`), para não parecer preço de venda.
- Valores vindos de condição que nunca muda (ex.: catálogo só com disponíveis) não são erro de SEO, mas sinal de código morto; cite só se ajudar.

Valide no Teste de pesquisa aprimorada e no validator.schema.org quando houver URL pública; no modo código, monte o JSON de um registro real ou de exemplo e confira os campos à mão.

## Tipos por situação

| Situação | Tipo |
|---|---|
| Negócio local | `LocalBusiness` ou subtipo (`LegalService`, `RealEstateAgent`, `Dentist`, `MedicalClinic`...) |
| Profissional | `Person` com `jobTitle`, `identifier` (registro profissional), `sameAs` |
| Serviço | `Service` com `provider`, `areaServed`, `serviceType` |
| Imóvel anunciado | `RealEstateListing` |
| Produto | `Product` com `offers` (`priceCurrency: "BRL"`) — ver `references/nichos/ecommerce.md` |
| Post | `BlogPosting` ou `Article` com `author` (Person) e `datePublished` |
| Navegação | `BreadcrumbList` |
| Site | `WebSite` + `Organization` |

## Modelo brasileiro (negócio local)

```json
{
  "@context": "https://schema.org",
  "@type": "LocalBusiness",
  "@id": "https://exemplo.com.br/#negocio",
  "name": "Nome do Negócio",
  "url": "https://exemplo.com.br",
  "telephone": "+5532999999999",
  "image": "https://exemplo.com.br/foto.jpg",
  "address": {
    "@type": "PostalAddress",
    "streetAddress": "Rua Exemplo, 100, sala 2",
    "addressLocality": "Barbacena",
    "addressRegion": "MG",
    "postalCode": "36200-000",
    "addressCountry": "BR"
  },
  "geo": { "@type": "GeoCoordinates", "latitude": -21.22, "longitude": -43.77 },
  "openingHoursSpecification": [{
    "@type": "OpeningHoursSpecification",
    "dayOfWeek": ["Monday","Tuesday","Wednesday","Thursday","Friday"],
    "opens": "09:00", "closes": "18:00"
  }],
  "areaServed": [{ "@type": "City", "name": "Barbacena" }],
  "hasMap": "https://maps.google.com/?cid=...",
  "sameAs": ["https://www.instagram.com/perfil"]
}
```

Telefone no formato internacional (+55 DDD número). Ao avaliar um schema existente,
confira se os dados batem com os do site e do perfil no Google (NAP).
