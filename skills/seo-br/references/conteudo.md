# Conteúdo e E-E-A-T

O Google avalia se o conteúdo foi feito para ajudar pessoas, por alguém com
**E**xperiência, **E**specialidade, **A**utoridade e **C**onfiabilidade (E-E-A-T).
Em temas que afetam saúde, dinheiro, direitos ou segurança (YMYL: advocacia, saúde,
finanças, imóveis), o nível exigido é mais alto.

## Teste rápido: quem, como e por quê

| Pergunta | O que procurar |
|---|---|
| **Quem** fez? | autor com nome, foto, registro profissional, página "sobre" |
| **Como** foi feito? | experiência própria, casos, dados, fontes citadas (lei, órgão oficial) |
| **Por que** existe? | para ajudar quem pesquisa, não só para pegar clique |

- **Página de autor**: biografia, foto, formação e registro (OAB, CRM, CRO…) **visíveis**, não só no schema; artigo com autor sem página de autor útil é ponto fraco em tema de saúde, direito ou dinheiro. A assinatura do post leva para essa página.

## Página "Sobre" e autoria honesta

Humanizar o "Sobre" vale a pena quando é verdade. O Google pede que fique claro quem
fez o conteúdo, e a pessoa que vai contratar um advogado ou dentista quer ver quem vai
atender.

- **O que entra:** foto real da pessoa e do lugar, nome completo, registro (OAB, CRO,
  CRM, CRECI) com número, formação, há quanto tempo atende, que tipo de caso atende e
  que tipo não atende, como é o primeiro atendimento, cidade e bairro. Um caso ou
  número próprio ("atendo cerca de 30 inventários por ano") vale mais que adjetivo.
- **O que não entra:** história inventada, foto de banco de imagem ou gerada por IA
  passando por foto da equipe, credencial ou prêmio que não existe, autor fictício. O
  Google trata autoria enganosa como sinal de página de baixa qualidade, e em advocacia
  e saúde isso também esbarra na OAB e no CFO/CFM.
- **Texto feito com IA:** pode, mas quem assina é quem leu, corrigiu e responde pelo
  conteúdo. Ao escrever texto para o site, deixe claro para o dev que o profissional
  precisa revisar antes de publicar com o nome dele. Se o leitor tende a se perguntar
  "como isso foi feito?" (comparativo, teste, levantamento), diga no texto como foi
  feito e se teve ajuda de automação.
- Se o dev não tem essas informações, liste as perguntas para o cliente
  (`references/perguntas.md`) em vez de preencher com texto genérico.

## Avaliar uma página de conteúdo

- Responde a dúvida logo no começo, depois detalha.
- Traz algo que só esse negócio sabe: caso real (sem dados do cliente), preço médio,
  prazo típico, foto própria, particularidade local.
- Cita fonte primária quando afirma regra ou número (lei, INSS, Receita, Banco Central).
  Ao auditar, abra 2–3 posts e verifique: se o texto afirma um direito, prazo ou
  valor, ele diz de onde vem? Aponte um exemplo concreto do que faltou citar (ex.:
  "o post sobre financiamento diz que dá para usar o FGTS mas não cita as regras da
  Caixa nem a lei do FGTS"). Só nomeie a norma se tiver segurança de qual é; senão diga
  "falta citar a norma que define isso".
- Tem data de publicação e de atualização **visíveis no texto** em post. Troque "atualizado em" só quando o conteúdo mudou de verdade (preço, lei, horário, foto); mudar só a data sem mudar o conteúdo não ajuda e pode enganar o leitor. Temas que mudam (benefícios, juros, leis) e páginas que trazem contato devem ser revisados a cada 3 a 6 meses.
- Texto longo dividido em seções com subtítulos, parágrafos curtos, sem erro de
  ortografia.
- Cobre o assunto por completo: os subtemas, perguntas vizinhas e termos
  relacionados que quem entende do tema esperaria encontrar (numa página de
  implante: enxerto, prótese, recuperação, contraindicações). Isso é completude
  do tema, não lista de sinônimos para espalhar pelo texto: forçar termo
  relacionado vira excesso de palavras-chave e piora a leitura. Não fale em
  "LSI keywords" nem em porcentagem de densidade; o Google não usa LSI e não
  tem densidade preferida.
- Leva para a página de serviço e para o contato.
- Não promete resultado ("ganhe sua causa", "aprovação garantida").

## Brief de conteúdo (para escrever um post ou página)

```markdown
**Busca principal:** ...
**Intenção:** informação / contratar
**Quem pesquisa e o que quer saber:** ...
**Título (H1) sugerido:** ...
**Title (~60 caracteres):** ...
**Meta description (~155 caracteres):** ...
**Estrutura:** H2s com o que cada um responde
**Experiência própria a incluir:** (pergunte ao cliente: casos, números, fotos)
**Fontes oficiais:** ...
**Link interno para:** página de serviço X
**Chamada para ação:** ...
```

O campo "experiência própria" é o que diferencia o texto de mil outros iguais. Se o
usuário não tiver essa informação, diga isso e deixe marcado para ele preencher, em
vez de inventar.

## Sinais de conteúdo feito para o buscador

O Google lista o que indica conteúdo feito para pegar clique e não para ajudar. Aponte
quando ver:

- post sobre assunto fora do que o negócio atende, só porque está em alta;
- texto escrito para bater número de palavras (o Google não tem número preferido);
- resumo do que outros sites dizem, sem nada próprio;
- promessa de resposta que não existe ("data do pagamento do benefício X" antes de sair);
- data trocada sem o conteúdo mudar, ou muitos posts publicados ou apagados de uma vez
  para o site "parecer novo" (não funciona);
- muitas páginas geradas por automação sem revisão (`references/paginas-em-escala.md`).

Para revisar um texto, use as perguntas do próprio Google: traz informação ou análise
original? O título resume a página sem exagero? A pessoa salvaria ou mandaria para um
amigo? Depois de ler, ela precisa buscar de novo em outro site?

**Atualizar ou apagar:** confira de tempos em tempos os posts antigos. Atualize o que
mudou; apague (com 301 para o post ou serviço mais próximo) o que não serve mais para
ninguém, como promoção encerrada ou serviço que o negócio deixou de fazer.

## Blog sem estratégia

Sinais de problema: posts sobre temas que o negócio não atende, posts sem link para
serviço, dezenas de posts rasos sobre o mesmo assunto, temas sem relação com a cidade
ou o público. Menos posts melhores vencem muitos posts genéricos.
