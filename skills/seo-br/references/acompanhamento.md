# Acompanhamento: medir se o SEO deu resultado

## Fontes

| Ferramenta | Mede | Atraso |
|---|---|---|
| Google Search Console | impressões, cliques, CTR, posição média por busca e página | dados com ~2 dias de atraso; mudança visível em 2–8 semanas |
| Google Analytics 4 | visitas orgânicas e eventos principais (conversões) (WhatsApp, telefone, formulário) | tempo real para teste; 24–48 h nos relatórios padrão |
| Perfil da Empresa no Google | chamadas, rotas, cliques no site | dias |
| PageSpeed Insights | velocidade real (CrUX) e de laboratório | dados reais em janela de 28 dias |

A métrica final é **conversão** vinda do Google (contatos), não posição.

## Método antes/depois

1. **Linha de base**: antes de mudar, registre as últimas 4 semanas (ou 3 meses) do
   Search Console por página e por busca: impressões, cliques, CTR, posição.
2. **Registre cada mudança com data** (o que mudou, em qual página).
3. **Grupo de controle**: quando possível, mude algumas páginas e deixe outras
   parecidas como estão. Se só as alteradas melhorarem, foi o trabalho.
4. **Compare em 4, 8 e 12 semanas**, contra o mesmo período do ano anterior quando
   houver dados (sazonalidade).
5. **Contexto**: anote atualizações do algoritmo e mudanças de mercado no período.
6. **Solicitar indexação**: depois de publicar ou mudar página importante, vá em Search Console → Inspeção de URL → Solicitar indexação (há limite diário; use só para as importantes).

## Dados direto do Google (opcional)

Se houver internet e credenciais do dev, o script `scripts/google_dados.py` busca os
números direto das APIs:

```bash
python3 scripts/google_dados.py pagespeed <url> [--estrategia mobile|desktop]
python3 scripts/google_dados.py search-console <propriedade> --inicio AAAA-MM-DD --fim AAAA-MM-DD [--dimensoes query,page] [--limite 1000] [--csv saida.csv]
```

- **PageSpeed**: funciona sem chave (com limite menor) ou com chave grátis em
  `PAGESPEED_API_KEY` (ou `--chave`). Se der erro 429, use `pagespeed.web.dev` no
  navegador.
- **Search Console**: propriedade como `https://exemplo.com.br/` ou
  `sc-domain:exemplo.com.br` e token OAuth em `GSC_ACCESS_TOKEN`, obtido com:
  `gcloud auth application-default login --scopes=https://www.googleapis.com/auth/webmasters.readonly,https://www.googleapis.com/auth/cloud-platform`
  e depois `export GSC_ACCESS_TOKEN=$(gcloud auth application-default print-access-token)`.

Sem chave ou token, siga com o CSV exportado abaixo ou com o PageSpeed no navegador.

## Lista de tarefas do Search Console

Use `scripts/oportunidades.py` para transformar os dados do Search Console em lista de tarefas antes de criar páginas novas:

```bash
python3 scripts/oportunidades.py --api <propriedade> [--meses 3]
python3 scripts/oportunidades.py --csv Consultas.csv Páginas.csv
python3 scripts/oportunidades.py --zip export.zip
python3 scripts/oportunidades.py --api <propriedade> --meses 3 --comparar      # maiores quedas
python3 scripts/oportunidades.py --zip atual.zip --antes anterior.zip          # idem com export
```

- **Export da tela**: Desempenho → Resultados da pesquisa → Exportar → CSV (ou zip).
- **Site com pouco tráfego**: rode com `--meses 16 --min-impressoes 5`.
- **O que cada tabela pede**:
  - `quase_la` (posição 4–20): reescreva `title` e H1 com as buscas que a página já recebe; **comece por aqui e por `ctr_baixo`; não escreva página nova antes de atualizar as que já aparecem**.
  - `ctr_baixo` (CTR abaixo de metade da mediana do site na faixa): revise `title` e `meta description`.
  - `perguntas`: coloque a dúvida como H2 na página que já aparece e responda nas duas primeiras frases com um fato concreto.
  - `comparacao`: atualize a página que já aparece ou crie comparação de opções (respeitando conselho profissional, quando houver).
  - `canibalizacao` (exige `--api` ou CSV `query,page`): escolha uma página principal e junte o conteúdo ou aponte a secundária para ela.
  - `links_internos` (exige `--api` ou CSV `query,page`): abra cada página de origem candidata, confirme que o link não existe e que o contexto combina, e mostre a tabela ao usuário antes de editar.
- **Queda de tráfego** (`--comparar` ou `--antes`): lista as páginas e as buscas que mais perderam cliques entre dois períodos do mesmo tamanho, com posição antes e depois. É o que o Google recomenda fazer primeiro numa queda. Para cada página: abra e veja o que mudou (texto, title, link que chegava nela, página nova do próprio site disputando a busca, concorrente novo no resultado) e releia com as perguntas de `references/conteudo.md`. Posição igual com menos cliques costuma ser busca que caiu no ano (sazonalidade) ou resultado com IA em cima; compare com o mesmo mês do ano anterior antes de mexer.

## Sem acesso à API

Peça ao usuário um export CSV do Search Console (Desempenho → Exportar), com as abas
de consultas e páginas, do período de linha de base e do período atual, e rode
`oportunidades.py --zip atual.zip --antes linha-de-base.zip`. Sem o script, compare:

```markdown
| Página | Cliques antes → depois | Impressões | CTR | Posição |
|---|---|---|---|---|
```

Destaque buscas que surgiram, subiram ou caíram, e páginas com muitas impressões e
CTR baixo (title e meta description a melhorar).

## Antes e depois automático

Para checar o que mudou na estrutura das páginas, salve um retrato antes de lançar, migrar ou aplicar correções e repita uma semana depois. Esse script detecta regressões técnicas (4xx/5xx, `noindex`, canonical, títulos, H1, schema e tamanho do texto) e funciona junto do Search Console, não no lugar dele.

```bash
python3 scripts/snapshot.py salvar <site>
# ou a partir da pasta de build:
python3 scripts/snapshot.py salvar --pasta dist --base-url https://dominio
```

Depois da mudança, salve o segundo retrato e compare os dois:

```bash
python3 scripts/snapshot.py comparar antes.json depois.json
```

## Cuidados

- Site com pouco tráfego tem números pequenos e oscilantes; espere mais tempo antes de
  concluir.
- Posição média mistura buscas diferentes; olhe por busca, não só o total.
- Não atribua ao SEO uma melhora que coincidiu com anúncios, sazonalidade ou campanha.
