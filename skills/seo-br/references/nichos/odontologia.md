# Nicho: odontologia

Tema de saúde (YMYL): o Google exige sinais fortes de quem atende. A publicidade é
regulada pelo Conselho Federal de Odontologia (CFO), o que muda o que se pode
escrever e o que precisa estar no site. A busca é quase sempre local.

## Publicidade (CFO)

A regra está no Código de Ética Odontológica (Resolução CFO-118/2012), capítulo "Do
anúncio, da propaganda e da publicidade". Com acesso à web, abra o texto antes de citar:
`https://website.cfo.org.br/wp-content/uploads/2018/03/codigo_etica.pdf` (conferido em
02/12/2026). Procure também no `cfo.org.br` se há resolução posterior que altere o
capítulo; se houver, cite a mais nova. Aponte riscos e recomende confirmar com o
responsável técnico ou o CRO do estado. Você não dá parecer jurídico.

**Obrigatório no site (art. 43):** nome e número de inscrição no CRO da pessoa física
ou jurídica e o nome da profissão; **em clínica, também nome e CRO do responsável
técnico**. Falta disso é achado de prioridade alta, mesmo com o resto do SEO bom.
Sugira rodapé como `Clínica X · CRO-UF 0000 · Responsável técnico: Nome, CRO-UF 0000`.

**Pode constar (art. 43, §1º):** endereço, telefone, e-mail, horário, convênios,
credenciamentos, atendimento domiciliar e hospitalar, logomarca. Procedimento e área
de atuação vêm precedidos da especialidade registrada no CRO ou de "clínico geral".
Clínica que cita especialidade precisa ter especialista inscrito e mostrar a lista dos
profissionais com as qualificações (§2º).

**Vedado (art. 44), o que mais aparece em site:**
- Preço, serviço gratuito, **modalidade de pagamento** e "antes e depois" (incisos I e
  XII). Não sugira página de preço, "avaliação grátis", "parcelamos em 12x", galeria de
  antes e depois. No schema, evite `priceRange` e `paymentAccepted` (interpretação
  cautelosa: diga que é cautela).
- Especialidade ou título que o dentista não tem registrado (II). "Especialista em
  implante" só com o título no CRO.
- Criticar técnica de outros profissionais (IV) e concorrência desleal (VII): nada de
  comparação com outras clínicas nem "o melhor dentista de...". Comparar opções de
  tratamento para o paciente ("implante ou prótese?") é informativo e pode.
- Divulgar resultado clínico ou dar diagnóstico pela internet (V); dados ou imagem que
  identifiquem paciente sem consentimento e com fim de autopromoção (VI).
- Cartão ou caderno de descontos, sites de compra coletiva, sorteio de tratamento (X, XIV).

## O que as pessoas buscam

- "dentista em <bairro/cidade>", "dentista perto de mim", "dentista 24 horas <cidade>"
- Pela dor: "dor de dente forte", "dente quebrado", "siso inflamado", "gengiva sangrando"
- Por tratamento: "implante dentário", "clareamento", "aparelho invisível"
- Por convênio: "dentista que atende <convênio> em <cidade>"

## Estrutura recomendada

- Uma página por tratamento ou urgência que a clínica realmente faz, com o que é, como é
  o atendimento, quando procurar, cuidados até a consulta e dúvidas comuns. Sem preço.
- Página da equipe com nome, foto, CRO e especialidade registrada de cada dentista.
- Página ou seção de convênios (permitido pelo art. 43, §1º, IV).
- Clínica de urgência: o que fazer até chegar e quando ir ao pronto-socorro.

## Confiança (E-E-A-T)

- CRO da clínica e do responsável técnico no rodapé e na página "sobre".
- Texto de saúde revisado e assinado por dentista (nome e CRO).
- Fotos reais do consultório e da equipe; avaliações no Google respondidas sem expor
  dados de paciente.

## Schema

`Dentist` (ou `MedicalClinic` com `Dentist`) + `Person` para cada dentista (com
`identifier` "CRO-UF número") + `BreadcrumbList`. Use foto da clínica em `image`, não
o logo.

## Diretórios e citações

Perfil no Google, Doctoralia, Instagram e listas dos convênios atendidos, com o mesmo
nome, endereço e telefone do site.

## Concorrentes que costumam ocupar a busca

Redes de clínicas populares, Doctoralia, portais de saúde e páginas de convênios.
