# Nicho: advocacia

Tema YMYL (afeta direitos e dinheiro): o Google exige sinais fortes de quem está por
trás. A publicidade é regulada pela OAB, o que muda o que se pode escrever.

## Publicidade (OAB)

As regras principais estão no Código de Ética e Disciplina e no Provimento 205/2021
do Conselho Federal. Com acesso à web, abra o texto vigente antes de citar:
`https://www.oab.org.br/leisnormas/legislacao/provimentos/205-2021` (conferido em
01/12/2026; se mudou, busque no site da OAB). Aponte riscos e recomende confirmar com o advogado ou a
seccional. Você não dá parecer jurídico sobre a publicidade.

Pontos de atenção:
- **"Especialista"**: use só se o advogado tem o título de especialização
  correspondente. Sem título, prefira "atuação em" ou "advogado de".
- **Promessa de resultado** ("ganhe sua causa", "aposentadoria garantida"): evite.
- **Captação e mercantilização**: evite apelos de venda agressivos, "consulta
  gratuita" como isca, preço de honorários como chamariz e superlativos ("o melhor
  advogado de..."). Prefira tom informativo.
- **Chamada para ação discreta**: conforme o Provimento 205/2021, use convites
  sóbrios ("Fale com o escritório", não "Consulta grátis" ou "Processe agora").
- **Casos e depoimentos**: cautela com resultados de processos e com dados de
  clientes (sigilo profissional). Na dúvida, apenas linguagem genérica.
- **Termos do autocomplete**: se as buscas do usuário trouxerem "gratuito" ou "bem avaliados", não sugira página, título ou chamada com gratuidade nem superlativo (Provimento 205/2021); "bem avaliados" se trabalha com avaliações reais no Google Meu Negócio.
- **Comparação**: o Provimento 205/2021, art. 3º, IV, veda "orações ou expressões persuasivas, de autoengrandecimento ou de comparação". Não sugira página "escritório X vs Y", "melhor que" nem tabela contra concorrente. Comparar **caminhos** para o cliente é informativo e pode ("acordo ou ação judicial?", "inventário em cartório ou judicial?"), sem dizer que o escritório é melhor. Busca de comparação no Search Console (`comparacao` em `oportunidades.py`) vira esse tipo de página.
- Anúncios pagos e conteúdo informativo (blog, redes) são permitidos dentro das
  regras.

## O que as pessoas buscam

- "advogado <área> em <cidade>", "advogado <área> perto de mim"
- Pela dor, não pela área: "demissão por justa causa", "INSS negou benefício",
  "voo cancelado indenização", "nome sujo indevidamente", "inventário quanto custa"
- Muitas buscas são de informação; o blog pega essas e leva à página da área.

## Estrutura recomendada

- Uma página por área de atuação que o escritório realmente atende, com H1 "Advogado
  de <área> em <cidade>" (ou variação natural) e conteúdo sobre os problemas que a
  área resolve, como funciona o atendimento, documentos necessários e dúvidas comuns.
- Áreas que aparecem no blog, no menu ou nas meta descriptions precisam de página
  de área. Se o escritório não atua na área, o conteúdo atrai o lead errado.
- Página "sobre" com nome completo, foto, número da OAB (com seccional), formação e
  trajetória.
- Atendimento on-line para o Brasil é um bom diferencial, mas ranquear nacionalmente
  para "advogado <área>" é muito difícil. O caminho é conteúdo de dúvida específica.

## Confiança (E-E-A-T)

- OAB/UF e número visíveis no rodapé e na página sobre.
- Link para o perfil do advogado no Cadastro Nacional dos Advogados (cna.oab.org.br)
  pode reforçar a verificação.
- Autor nos posts (Person com `identifier` da OAB).
- Endereço físico, CNPJ da sociedade (quando houver), mapa.
- Avaliações no Google, respondidas sem revelar nada do caso do cliente.

## Fontes que o conteúdo deveria citar

Leis no Planalto (planalto.gov.br), regras do INSS e da Previdência (gov.br/inss),
resoluções de agências reguladoras e do Banco Central, súmulas
e temas dos tribunais (STJ, TST, STF). Post jurídico sem a base legal perde
confiança diante do leitor e diante de concorrentes como o Jusbrasil.

## Schema

`LegalService` (não o tipo `Attorney`, que está em desuso) + `Person` (advogado, com
`jobTitle` e `identifier` "OAB/UF número") + `Service` por área + `BreadcrumbList`.

## Diretórios e citações

Perfil no Google, Jusbrasil (perfil do advogado), Instagram e LinkedIn com o mesmo
NAP, guias locais.

## Concorrentes que costumam ocupar a busca

Jusbrasil e portais jurídicos (buscas de informação), grandes escritórios de
atuação nacional, sites do governo (gov.br, INSS) para dúvidas previdenciárias.
