# Análise de concorrentes

Concorrente, no Google, é **quem aparece na busca do seu cliente**, não quem você vê
na rua. Esta análise mostra quem está na frente, por quê, e o que dá para fazer. A regra
é a de sempre: só se afirma o que foi visto.

## Quando usar

- Pedido direto: "analise meus concorrentes", "por que o fulano aparece antes de mim?",
  "quem está na minha frente no Google ou no Maps?".
- Em auditoria de negócio local ou planejamento: ofereça **em uma linha** ("Quer que eu
  compare com até 3 concorrentes?"). Não rode sem o usuário topar, porque gasta buscas
  e tempo.

## De onde vêm os dados

Use as fontes nesta ordem e diga qual usou.

| Fonte | O que dá | Limite |
|---|---|---|
| **Ferramenta web da sessão** (busca e leitura) | achar candidatos e ler as páginas deles (com terminal, rode `scripts/extrair_pagina.py <url>`) | **não é o Google do cliente**: não mostra o mapa nem a posição local, e não muda por cidade |
| **O usuário** (pedido pronto, abaixo) | o que o Google mostra na cidade dele: os 3 do mapa e os primeiros resultados | depende dele fazer; "pular" vale e vira estimativa |
| **Search Console** do cliente | `scripts/oportunidades.py --api <propriedade>` (ou CSV) mostra as buscas que já trazem impressões e a posição do cliente, para escolher o que pesquisar | não mostra buscas nem links de concorrentes; o relatório **Links** não vem pela API (veja `references/links.md`) |

Sem ferramenta web e sem resposta do usuário, entregue **o método e os pedidos prontos**,
sem tabela inventada.

## 1. Escolha as buscas

Escolha 2 a 3 buscas que **trazem cliente**: as de mais impressões no Search Console, as
do autocomplete (`references/palavras-chave.md`) ou `<serviço principal> <cidade>`.
Nunca o nome da empresa (quem busca o nome já conhece o negócio).

## 2. Pergunte quem o cliente já conhece

Faça uma pergunta `P…` (formato de `references/perguntas.md`), na mesma rodada do pedido
de print:

❓ **P2 — Concorrentes:** Quais sites de concorrentes você conhece? E de quem faz o mesmo
trabalho bem feito, mesmo em outra cidade?

➡️ Se não souber, eu mesmo pesquiso e sugiro.

Os dois grupos têm usos diferentes:

| Quem o cliente citou | Como entra |
|---|---|
| **Concorrente da mesma área** | entra na comparação **só se aparecer nas buscas** (passo 4). Se não aparecer, diga com tato: no Google, concorrente é quem aparece |
| **Referência de outra cidade ou de porte maior** | não é concorrente: vira **modelo** (que páginas, guias e provas de confiança ela tem e o cliente não). Pode ser lida sem o limite de 3. Nunca copie texto |
| **"Não sei", sem resposta, poucos nomes** | a skill pesquisa sozinha (abaixo) |

### Se o cliente não souber

Primeiro **entenda o que o cliente faz**, sem perguntar o que dá para descobrir: leia
`seo-contexto.md`, o site ou o código (serviços, cidade, bairros, público). Se faltar o
essencial (serviço principal ou área), faça no máximo 1 ou 2 perguntas `P…` com palpite.
Depois monte as buscas do passo 1 e:

- **Com ferramenta web:** busque e **sugira** até 3 concorrentes diretos e até 3
  referências de outra cidade (busque `<serviço> <capital ou cidade maior do estado>` e
  escolha sites que se destacam em conteúdo e confiança). Diga por que escolheu cada um e
  peça confirmação em uma pergunta `P…` ("são esses mesmo?"). Na auditoria, ela vai junto
  com as perguntas da fase 1 (`references/perguntas.md`); **sem travar** (segue com eles se
  não houver resposta) só nas exceções em que a auditoria não espera.
- **Sem ferramenta web:** entregue as buscas prontas para o usuário fazer e explique o
  que mandar de volta.

Nenhum nome de concorrente sai "de memória": todo nome vem de uma busca feita nesta
conversa ou do usuário.

## 3. Descubra quem aparece

**Pedido ao usuário** (bloco pronto, no estilo do autocomplete):

> Para eu ver quem está na sua frente, faça este teste (uns 5 minutos). Abra o Google
> numa aba normal **sem estar logado** (no celular, a aba anônima do Chrome bloqueia
> print) ou numa anônima no computador. Busque cada termo abaixo, de preferência
> **estando na cidade do negócio** (fora dela, o mapa muda; mantenha o nome da cidade na busca).
> Mande print ou só **digite os nomes** dos **3 negócios do mapa** e dos **5 primeiros
> resultados comuns** (sem contar anúncios). Se não puder agora, diga "pular" e sigo com estimativa.
> 1. `...`
> 2. `...`

**Ferramenta web:** busque os mesmos termos e anote os sites que aparecem, deixando claro
que **essa lista não é o ranking local**.

## 4. Separe os tipos

| Tipo | Exemplos | O que fazer |
|---|---|---|
| **Portal ou diretório** | ZAP, Doctoralia, Jusbrasil, iFood, Mercado Livre | é **canal**, não alvo: dá para ter perfil lá, mas não se compara |
| **Concorrente direto** | negócio do mesmo porte, mesmo serviço, mesma área | é o alvo; escolha **até 3** |
| **Conteúdo** | blog, notícia, órgão público | mostra a intenção da busca; pergunte que página responderia melhor |

## 5. O que comparar

Uma linha por item, colunas do cliente e de até 3 concorrentes. **Cada célula traz a
fonte ou `não conferido`.**

- Página própria para cada serviço principal e para a área (bairro ou cidade) da busca.
- Title e H1 da página que ranqueia (`extrair_pagina.py` ou leitura).
- Assuntos que o concorrente cobre e o cliente não (guias, perguntas, preço quando o
  nicho permite).
- Perfil da Empresa no Google: categoria principal e adicionais, número de avaliações e
  nota, fotos, se responde avaliações. Só com print do usuário ou página pública lida;
  senão, `não conferido`.
- Quem cita o concorrente: imprensa, associações, diretórios do nicho (busque o nome
  dele).
- Velocidade: só com PageSpeed ou Lighthouse rodado (regra do `SKILL.md`, seção 7).

## 6. Conclusão prática

Escreva 3 a 5 frases no molde: "o concorrente X está na frente em Y porque Z; para
alcançar ou passar, fazer W". Cada uma aponta para uma decisão `D…` do relatório.
Separe o que dá para fazer **já** (categoria do perfil, title, página que falta) do que
leva meses (avaliações, links).

## Exemplo curto

Dentista em Juiz de Fora/MG. Busca: `dentista implante juiz de fora`. O usuário mandou
print do mapa; a ferramenta web leu os sites.

| Item | Cliente | Clínica A (mapa, posição 1) | Clínica B (orgânico, posição 2) |
|---|---|---|---|
| Página própria de implante | não tem (menu lista "Implantes", sem página; site lido) | tem (`/implante-dentario`, lida) | tem (lida) |
| H1 da página que ranqueia | não conferido | "Implante dentário em Juiz de Fora" (lido) | "Clínica odontológica" (lido) |
| Categoria principal no perfil | não conferido | "Dentista" (print do usuário) | não conferido |
| Avaliações no perfil | não conferido | visível no print | não conferido |
| Quem cita | não conferido | não conferido | associação local lista a clínica (busca feita) |

Portais como Doctoralia apareceram na busca: são canal, ficam fora da tabela.

Conclusão: a Clínica A está na frente no mapa e tem página própria de implante; o
cliente tem só o item no menu. Já: criar a página (D1) e conferir a categoria do perfil
(D2). Em meses: avaliações e citação em associação (D3). A Clínica B vence no
orgânico mesmo com H1 genérico; sem ver o conteúdo inteiro, não afirmo o motivo.

## Não faça

- Copiar texto de concorrente.
- Inventar número de backlinks, tráfego ou autoridade de domínio.
- Citar ferramenta paga como se tivesse sido rodada.
- Afirmar posição que ninguém viu.
- Dar nome de concorrente sem busca feita na conversa.
- Falar mal do concorrente no site do cliente. Em nicho com conselho (OAB, CFO, CRM),
  comparar-se com colegas costuma ser vedado: veja o arquivo do nicho e a norma
  oficial (`SKILL.md`, seção 2).
