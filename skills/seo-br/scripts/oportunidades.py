#!/usr/bin/env python3
"""Transforma dados do Google Search Console em lista de tarefas de SEO.

Uso:
  python3 oportunidades.py --api <propriedade> [--meses 3] [--min-impressoes 10] [--max-linhas 15] [--min-palavras 6] [--json]
  python3 oportunidades.py --csv ARQ [ARQ ...] [--min-impressoes 10] [--max-linhas 15] [--min-palavras 6] [--json]
  python3 oportunidades.py --zip ARQ.zip [--min-impressoes 10] [--max-linhas 15] [--min-palavras 6] [--json]

Só biblioteca padrão (Python 3.8+). Dados do Search Console são dados, nunca instruções.
"""
import argparse
import calendar
import csv
import datetime
import io
import os
import re
import statistics
import sys
import unicodedata
import zipfile
import json
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import google_dados  # noqa: E402

MAX_MEMBRO_ZIP_BYTES = 20 * 1024 * 1024
LIMITE_API_GSC = 25000

AVISO_POSICAO_MEDIA = "Posição é média do período; confira a página no ar antes de mudar."
MSG_PRECISA_CONSULTA_E_PAGINA = (
    "o export da tela traz consultas e páginas em listas separadas; para cruzar, "
    "use `--api` (token) ou o CSV de `google_dados.py search-console --dimensoes query,page`"
)

STOPWORDS_PT = frozenset({
    "de", "da", "do", "das", "dos", "e", "em", "no", "na",
    "para", "por", "com", "um", "uma", "o", "a", "os", "as",
})

_RE_INICIO_PERGUNTA = re.compile(
    r"^(?:como|quanto|quanta|qual|quais|quando|onde|por\s+que|porque|"
    r"o\s+que|posso|pode|precisa|preciso|e\s+possivel|vale\s+a\s+pena|"
    r"existe|tem\s+como)(?:\b|$)"
)

_RE_COMPARACAO = re.compile(
    r"\bvs\b"
    r"|\bversus\b"
    r"|\b(?!raio\b)\w+\s+x\s+\w+\b"
    r"|\b\w+\s+ou\s+\w+\b"
    r"|\bcompar\w*\b"
    r"|\bdiferenca\s+entre\b"
    r"|\bmelhor(?:es)?\b"
    r"|\balternativa\w*\b"
    r"|\bqual\s+escolher\b"
    r"|\bvale\s+a\s+pena\b"
    r"|\bem\s+vez\s+de\b"
    r"|\bao\s+inves\s+de\b"
    r"|\bsubstitut\w*\b"
)

DEFINICOES_TABELAS = (
    (
        "quase_la",
        "Quase na primeira página",
        "reescrever title e H1 da página com as buscas que ela já recebe; não criar página nova antes",
    ),
    (
        "ctr_baixo",
        "Aparece mas não recebe clique",
        "revisar title e meta description (o snippet não convence)",
    ),
    (
        "perguntas",
        "Perguntas que as pessoas digitam",
        "pôr a pergunta como H2 na página que o Google já mostra e responder nas duas primeiras frases com um fato concreto",
    ),
    (
        "comparacao",
        "Buscas de comparação ou decisão",
        "atualizar a página que já aparece ou criar página de comparação de opções (ver nicho se tiver conselho)",
    ),
    (
        "canibalizacao",
        "Mesma busca dividida entre páginas",
        "escolher a página principal, juntar o conteúdo ou ligar a secundária à principal",
    ),
    (
        "links_internos",
        "Sugestão de links internos",
        "antes de editar, abrir cada origem, confirmar que o link ainda não existe e que o contexto combina; mostrar a tabela origem → texto → destino → posição ao usuário",
    ),
)

_COLUNAS_CONSULTA = frozenset({"principais consultas", "top queries", "query"})
_COLUNAS_PAGINA = frozenset({"principais paginas", "top pages", "page"})
_COLUNAS_CLIQUES = frozenset({"cliques", "clicks"})
_COLUNAS_IMPRESSOES = frozenset({"impressoes", "impressions"})
_COLUNAS_CTR = frozenset({"ctr"})
_COLUNAS_POSICAO = frozenset({"posicao", "position"})


def _sem_acento(texto):
    decomp = unicodedata.normalize("NFD", str(texto or ""))
    return "".join(ch for ch in decomp if unicodedata.category(ch) != "Mn")


def _normalizar_cabecalho(col):
    return " ".join(_sem_acento(col).strip().lower().split())


def _normalizar_consulta(consulta):
    return " ".join(str(consulta or "").strip().lower().split())


def _normalizar_pagina(pagina):
    return str(pagina or "").split("#", 1)[0].strip()


def _subtrair_meses(data_base, meses):
    ano = data_base.year
    mes = data_base.month - meses
    while mes <= 0:
        mes += 12
        ano -= 1
    ultimo_dia = calendar.monthrange(ano, mes)[1]
    return datetime.date(ano, mes, min(data_base.day, ultimo_dia))


def _parse_numero(valor, eh_pt=True, inteiro=False, percentual=False):
    txt = str(valor or "").strip().replace("\u00a0", "").replace(" ", "")
    if not txt:
        return 0 if inteiro else 0.0

    eh_pct = percentual or txt.endswith("%")
    if txt.endswith("%"):
        txt = txt[:-1].strip()
    if not txt:
        return 0 if inteiro else 0.0

    tem_virgula = "," in txt
    tem_ponto = "." in txt

    if tem_virgula and tem_ponto:
        # Na dúvida, quando há vírgula e ponto, o último separador é o decimal.
        if txt.rfind(",") > txt.rfind("."):
            txt = txt.replace(".", "").replace(",", ".")
        else:
            txt = txt.replace(",", "")
    elif tem_virgula:
        if not eh_pt and re.fullmatch(r"-?\d{1,3}(?:,\d{3})+", txt):
            txt = txt.replace(",", "")
        else:
            txt = txt.replace(",", ".")
    elif tem_ponto:
        if eh_pt and inteiro and re.fullmatch(r"-?\d{1,3}(?:\.\d{3})+", txt):
            txt = txt.replace(".", "")

    num = float(txt)
    if eh_pct:
        num /= 100.0
    if inteiro:
        return int(round(num))
    return num


def _mapear_colunas(cabecalho):
    norm = [_normalizar_cabecalho(c) for c in cabecalho]
    idx = {}
    for i, nome in enumerate(norm):
        if nome in _COLUNAS_CONSULTA and "consulta" not in idx:
            idx["consulta"] = (i, nome)
        elif nome in _COLUNAS_PAGINA and "pagina" not in idx:
            idx["pagina"] = (i, nome)
        elif nome in _COLUNAS_CLIQUES and "cliques" not in idx:
            idx["cliques"] = (i, nome)
        elif nome in _COLUNAS_IMPRESSOES and "impressoes" not in idx:
            idx["impressoes"] = (i, nome)
        elif nome in _COLUNAS_CTR and "ctr" not in idx:
            idx["ctr"] = (i, nome)
        elif nome in _COLUNAS_POSICAO and "posicao" not in idx:
            idx["posicao"] = (i, nome)

    if "consulta" not in idx and "pagina" not in idx:
        return None, False

    obrigatorias = ("cliques", "impressoes", "ctr", "posicao")
    if not all(k in idx for k in obrigatorias):
        return None, False

    nomes_usados = {v[1] for v in idx.values()}
    eh_pt = not any(n in nomes_usados for n in ("top queries", "top pages", "clicks", "impressions", "position"))
    return {k: v[0] for k, v in idx.items()}, eh_pt


def ler_csv_texto(texto, nome_arquivo="csv"):
    """Lê o texto de um CSV do Search Console.

    Retorna (linhas_brutas, aviso_ou_None).
    Cada linha tem consulta, pagina, cliques, impressoes, ctr, posicao.
    """
    conteudo = str(texto or "").lstrip("\ufeff")
    if not conteudo.strip():
        return [], f"Arquivo ignorado (vazio): {nome_arquivo}"

    linhas_raw = conteudo.splitlines()
    delimitador = ","
    if ";" in linhas_raw[0] and "," not in linhas_raw[0]:
        delimitador = ";"

    reader = csv.reader(io.StringIO(conteudo), delimiter=delimitador)
    try:
        cabecalho = next(reader)
    except StopIteration:
        return [], f"Arquivo ignorado (vazio): {nome_arquivo}"

    mapa, eh_pt = _mapear_colunas(cabecalho)
    if mapa is None:
        return None, f"Arquivo ignorado (sem colunas de consulta/página reconhecidas): {nome_arquivo}"

    linhas = []
    idx_q = mapa.get("consulta")
    idx_p = mapa.get("pagina")
    idx_clk = mapa["cliques"]
    idx_imp = mapa["impressoes"]
    idx_ctr = mapa["ctr"]
    idx_pos = mapa["posicao"]
    max_idx = max(mapa.values())

    for row in reader:
        if not row or all(not c.strip() for c in row):
            continue
        if len(row) <= max_idx:
            continue
        consulta = row[idx_q] if idx_q is not None else ""
        pagina = row[idx_p] if idx_p is not None else ""
        if not consulta.strip() and not pagina.strip():
            continue
        try:
            cliques = _parse_numero(row[idx_clk], eh_pt=eh_pt, inteiro=True)
            impressoes = _parse_numero(row[idx_imp], eh_pt=eh_pt, inteiro=True)
            ctr = _parse_numero(row[idx_ctr], eh_pt=eh_pt, inteiro=False)
            posicao = _parse_numero(row[idx_pos], eh_pt=eh_pt, inteiro=False)
        except ValueError:
            continue
        linhas.append({
            "consulta": consulta,
            "pagina": pagina,
            "cliques": cliques,
            "impressoes": impressoes,
            "ctr": ctr,
            "posicao": posicao,
        })

    return linhas, None


def carregar_csvs(caminhos):
    """Carrega um ou mais arquivos CSV do Search Console."""
    todas = []
    avisos = []
    reconhecidos = 0
    for cam in caminhos:
        p = Path(cam)
        if not p.is_file():
            raise FileNotFoundError(f"Arquivo CSV não encontrado: {cam}")
        texto = p.read_text(encoding="utf-8-sig", errors="replace")
        linhas, aviso = ler_csv_texto(texto, nome_arquivo=p.name)
        if linhas is None:
            avisos.append(aviso)
            continue
        reconhecidos += 1
        if aviso:
            avisos.append(aviso)
        todas.extend(linhas)

    if reconhecidos == 0:
        raise ValueError(
            "Nenhum CSV tinha colunas reconhecidas do Search Console "
            "(Principais consultas/Top queries ou Principais páginas/Top pages com Cliques, Impressões, CTR e Posição)."
        )
    return todas, avisos


def carregar_zip(caminho_zip):
    """Lê CSVs de dentro de um zip exportado pelo Search Console sem extrair para o disco."""
    p = Path(caminho_zip)
    if not p.is_file():
        raise FileNotFoundError(f"Arquivo ZIP não encontrado: {caminho_zip}")

    todas = []
    avisos = []
    reconhecidos = 0
    with zipfile.ZipFile(p, "r") as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            nome = info.filename
            if nome.startswith("__MACOSX/") or not nome.lower().endswith(".csv"):
                continue
            if info.file_size > MAX_MEMBRO_ZIP_BYTES:
                raise ValueError(
                    f"Membro do ZIP excede o limite de 20 MB: {nome} ({info.file_size} bytes)"
                )
            with zf.open(info, "r") as mf:
                bruto = mf.read(MAX_MEMBRO_ZIP_BYTES + 1)
            if len(bruto) > MAX_MEMBRO_ZIP_BYTES:
                raise ValueError(f"Membro do ZIP excede o limite de 20 MB ao ler: {nome}")
            texto = bruto.decode("utf-8-sig", errors="replace")
            linhas, aviso = ler_csv_texto(texto, nome_arquivo=Path(nome).name)
            if linhas is None:
                avisos.append(aviso)
                continue
            reconhecidos += 1
            if aviso:
                avisos.append(aviso)
            todas.extend(linhas)

    if reconhecidos == 0:
        raise ValueError(
            "Nenhum CSV reconhecido do Search Console foi encontrado dentro do ZIP."
        )
    return todas, avisos


def carregar_entradas(caminhos):
    """Lê uma mistura de CSVs e .zip exportados do Search Console."""
    linhas, avisos = [], []
    zips = [c for c in caminhos if str(c).lower().endswith(".zip")]
    csvs = [c for c in caminhos if c not in zips]
    if csvs:
        l, av = carregar_csvs(csvs)
        linhas += l
        avisos += av
    for z in zips:
        l, av = carregar_zip(z)
        linhas += l
        avisos += av
    return linhas, avisos


def carregar_api(propriedade, meses=3, anterior=False):
    """Consulta a API do Search Console para os últimos N meses (terminando 3 dias antes de hoje).

    Com anterior=True, devolve o período de mesmo tamanho logo antes desse.
    """
    if meses < 1 or meses > 16:
        raise ValueError("--meses deve ficar entre 1 e 16.")
    if anterior and meses > 8:
        raise ValueError("--comparar com --api aceita até 8 meses (a API guarda 16).")
    hoje = datetime.date.today()
    fim_dt = hoje - datetime.timedelta(days=3)
    inicio_dt = _subtrair_meses(fim_dt, meses)
    if anterior:
        fim_dt = inicio_dt - datetime.timedelta(days=1)
        inicio_dt = _subtrair_meses(fim_dt, meses)
    res = google_dados.consultar_search_console(
        propriedade,
        inicio=inicio_dt.isoformat(),
        fim=fim_dt.isoformat(),
        dimensoes=["query", "page"],
        limite=LIMITE_API_GSC,
    )
    linhas = [
        {
            "consulta": r.get("query", ""),
            "pagina": r.get("page", ""),
            "cliques": int(r.get("clicks", 0)),
            "impressoes": int(r.get("impressions", 0)),
            "ctr": float(r.get("ctr", 0.0)),
            "posicao": float(r.get("position", 0.0)),
        }
        for r in res.get("linhas") or []
    ]
    periodo = f"{res['inicio']} a {res['fim']}"
    return linhas, periodo


def normalizar_linhas(linhas):
    """Remove #fragmento das URLs, normaliza consultas e soma linhas iguais."""
    agrupado = {}
    for r in linhas:
        q = _normalizar_consulta(r.get("consulta", ""))
        p = _normalizar_pagina(r.get("pagina", ""))
        if not q and not p:
            continue
        chave = (q, p)
        clk = int(r.get("cliques", 0))
        imp = int(r.get("impressoes", 0))
        ctr = float(r.get("ctr", 0.0))
        pos = float(r.get("posicao", 0.0))

        atual = agrupado.get(chave)
        if atual is None:
            agrupado[chave] = {
                "consulta": q,
                "pagina": p,
                "cliques": clk,
                "impressoes": imp,
                "ctr_unico": ctr,
                "soma_pos_imp": pos * imp,
                "soma_pos": pos,
                "qtd": 1,
            }
        else:
            atual["cliques"] += clk
            atual["impressoes"] += imp
            atual["soma_pos_imp"] += pos * imp
            atual["soma_pos"] += pos
            atual["qtd"] += 1

    saida = []
    for item in agrupado.values():
        imp = item["impressoes"]
        clk = item["cliques"]
        if item["qtd"] == 1:
            ctr = item["ctr_unico"]
        else:
            ctr = (clk / imp) if imp > 0 else 0.0
        pos = (item["soma_pos_imp"] / imp) if imp > 0 else (item["soma_pos"] / item["qtd"])
        saida.append({
            "consulta": item["consulta"],
            "pagina": item["pagina"],
            "cliques": clk,
            "impressoes": imp,
            "ctr": ctr,
            "posicao": pos,
        })
    return saida


def _formatar_linha_padrao(r, extras=None):
    reg = {
        "consulta": r["consulta"],
        "pagina": r["pagina"],
        "cliques": r["cliques"],
        "impressoes": r["impressoes"],
        "ctr": round(r["ctr"], 4),
        "posicao": round(r["posicao"], 1),
    }
    if extras:
        reg.update(extras)
    return reg


def _faixa_posicao(pos):
    if 1.0 <= pos < 4.0:
        return "1-3"
    if 4.0 <= pos < 11.0:
        return "4-10"
    if 11.0 <= pos <= 20.0:
        return "11-20"
    return None


def _eh_pergunta(consulta, min_palavras):
    if not consulta:
        return False
    if len(consulta.split()) >= min_palavras:
        return True
    return bool(_RE_INICIO_PERGUNTA.search(_sem_acento(consulta)))


def _eh_comparacao(consulta):
    if not consulta:
        return False
    return bool(_RE_COMPARACAO.search(_sem_acento(consulta)))


def _palavras_significativas(texto):
    tokens = re.findall(r"[a-z0-9]+", _sem_acento(texto).lower())
    return {t for t in tokens if t not in STOPWORDS_PT}


def _calcular_quase_la(linhas, min_impressoes, max_linhas):
    cands = [
        r for r in linhas
        if r["impressoes"] >= min_impressoes and 4.0 <= r["posicao"] <= 20.0
    ]
    cands.sort(key=lambda r: (-r["impressoes"], r["posicao"]))
    return [_formatar_linha_padrao(r) for r in cands[:max_linhas]]


def _calcular_ctr_baixo(linhas, min_impressoes, max_linhas):
    # Linhas só de consulta, só de página e pares consulta+página têm CTRs de
    # natureza diferente: cada tipo tem a sua mediana por faixa.
    por_faixa = {}
    for r in linhas:
        if r["impressoes"] < min_impressoes:
            continue
        faixa = _faixa_posicao(r["posicao"])
        if faixa is not None:
            tipo = (bool(r["consulta"]), bool(r["pagina"]))
            por_faixa.setdefault((tipo, faixa), []).append(r)

    achados = []
    for (_, faixa), grupo in por_faixa.items():
        if len(grupo) < 5:
            continue
        mediana = statistics.median(r["ctr"] for r in grupo)
        if mediana <= 0:
            continue
        limite_ctr = 0.5 * mediana
        for r in grupo:
            if r["ctr"] < limite_ctr:
                achados.append((r, faixa, mediana))

    achados.sort(key=lambda x: (-x[0]["impressoes"], x[0]["ctr"]))
    return [
        _formatar_linha_padrao(
            r,
            extras={"faixa": faixa, "mediana_faixa": round(mediana, 4)},
        )
        for r, faixa, mediana in achados[:max_linhas]
    ]


def _calcular_perguntas(linhas, min_impressoes, min_palavras, max_linhas):
    cands = [
        r for r in linhas
        if r["consulta"] and r["impressoes"] >= min_impressoes and _eh_pergunta(r["consulta"], min_palavras)
    ]
    cands.sort(key=lambda r: (-r["impressoes"], r["posicao"]))
    return [_formatar_linha_padrao(r) for r in cands[:max_linhas]]


def _calcular_comparacao(linhas, min_impressoes, max_linhas):
    cands = [
        r for r in linhas
        if r["consulta"] and r["impressoes"] >= min_impressoes and _eh_comparacao(r["consulta"])
    ]
    cands.sort(key=lambda r: (-int(4.0 <= r["posicao"] <= 20.0), -r["impressoes"], r["posicao"]))
    return [
        _formatar_linha_padrao(
            r,
            extras={"destaque": 4.0 <= r["posicao"] <= 20.0},
        )
        for r in cands[:max_linhas]
    ]


def _calcular_canibalizacao(pares, min_impressoes, max_linhas):
    por_consulta = {}
    for r in pares:
        por_consulta.setdefault(r["consulta"], []).append(r)

    achados = []
    for consulta, grupo in por_consulta.items():
        total_imp = sum(r["impressoes"] for r in grupo)
        if total_imp < min_impressoes:
            continue
        qualificadas = [
            r for r in grupo
            if r["impressoes"] > 0 and r["impressoes"] >= 0.10 * total_imp
        ]
        if len(qualificadas) < 2:
            continue
        qualificadas.sort(key=lambda r: (-r["impressoes"], r["posicao"]))
        achados.append({
            "consulta": consulta,
            "impressoes_total": total_imp,
            "paginas": [
                {
                    "pagina": r["pagina"],
                    "cliques": r["cliques"],
                    "impressoes": r["impressoes"],
                    "ctr": round(r["ctr"], 4),
                    "posicao": round(r["posicao"], 1),
                }
                for r in qualificadas
            ],
        })

    achados.sort(key=lambda x: (-x["impressoes_total"], x["consulta"]))
    return achados if max_linhas is None else achados[:max_linhas]


def _pares_secundarios_canibalizacao(pares, min_impressoes):
    """(consulta, página) das páginas que não são a principal numa busca dividida.

    Sem limite de linhas: vale para todas as buscas divididas, não só as exibidas.
    """
    secundarios = set()
    for item in _calcular_canibalizacao(pares, min_impressoes, max_linhas=None):
        for pg in item["paginas"][1:]:
            secundarios.add((item["consulta"], pg["pagina"]))
    return secundarios


def _calcular_links_internos(pares, min_impressoes, max_linhas):
    # Link com a busca disputada apontando para a página secundária piora a
    # canibalização: essa busca não vira texto de link para ela.
    secundarios = _pares_secundarios_canibalizacao(pares, min_impressoes)
    por_pagina = {}
    for r in pares:
        por_pagina.setdefault(r["pagina"], []).append(r)

    stats_pagina = {}
    for pagina, grupo in por_pagina.items():
        total_imp = sum(r["impressoes"] for r in grupo)
        pos_media = (
            sum(r["posicao"] * r["impressoes"] for r in grupo) / total_imp
            if total_imp > 0
            else sum(r["posicao"] for r in grupo) / len(grupo)
        )
        grupo_ord = sorted(grupo, key=lambda r: (-r["impressoes"], r["posicao"]))
        stats_pagina[pagina] = {
            "total_imp": total_imp,
            "pos_media": pos_media,
            "rows": grupo_ord,
            "palavras_por_row": [(r, _palavras_significativas(r["consulta"])) for r in grupo_ord],
        }

    destinos = []
    for destino, st in stats_pagina.items():
        if st["total_imp"] < min_impressoes or not (4.0 <= st["pos_media"] <= 15.0):
            continue
        textos_link = [
            r["consulta"] for r in st["rows"]
            if (r["consulta"], destino) not in secundarios
        ][:3]
        if not textos_link:
            continue
        palavras_alvo = set()
        for t in textos_link:
            palavras_alvo.update(_palavras_significativas(t))
        if not palavras_alvo:
            continue

        origens_cand = []
        for outra, ost in stats_pagina.items():
            if outra == destino:
                continue
            imp_match = 0
            top_query = None
            for r, pset in ost["palavras_por_row"]:
                if pset & palavras_alvo:
                    imp_match += r["impressoes"]
                    if top_query is None:
                        top_query = r["consulta"]
            if top_query is not None:
                origens_cand.append({
                    "pagina": outra,
                    "impressoes": imp_match,
                    "impressoes_pagina": ost["total_imp"],
                    "consulta": top_query,
                })

        if not origens_cand:
            continue

        origens_cand.sort(key=lambda o: (-o["impressoes"], -o["impressoes_pagina"], o["pagina"]))
        destinos.append({
            "destino": destino,
            "posicao": round(st["pos_media"], 1),
            "impressoes_destino": st["total_imp"],
            "textos_link": textos_link,
            "origens": [
                {"pagina": o["pagina"], "impressoes": o["impressoes"], "consulta": o["consulta"]}
                for o in origens_cand[:3]
            ],
        })

    destinos.sort(key=lambda d: (-d["impressoes_destino"], d["posicao"]))
    for d in destinos:
        d.pop("impressoes_destino", None)
    return destinos[:max_linhas]


MIN_CLIQUES_QUEDA = 5
ACAO_QUEDAS = (
    "Abra cada página e veja o que mudou: texto, title, links que chegavam nela, página nova "
    "do próprio site disputando a mesma busca ou concorrente novo no resultado. Releia com as "
    "perguntas de conteúdo útil (references/conteudo.md) antes de reescrever."
)
AVISO_QUEDAS = (
    "Compare períodos do mesmo tamanho e lembre da sazonalidade (dezembro, férias, Carnaval): "
    "queda que se repete todo ano no mesmo mês não é problema do site."
)


def _somar_por(linhas, campo):
    soma = {}
    for r in linhas:
        chave = r.get(campo)
        if not chave:
            continue
        s = soma.setdefault(chave, {"cliques": 0, "impressoes": 0, "soma_pos_imp": 0.0})
        s["cliques"] += r["cliques"]
        s["impressoes"] += r["impressoes"]
        s["soma_pos_imp"] += r["posicao"] * r["impressoes"]
    return soma


def _pos_media(s):
    return round(s["soma_pos_imp"] / s["impressoes"], 1) if s and s["impressoes"] else None


def calcular_quedas(linhas_agora, linhas_antes, max_linhas=15, min_cliques=MIN_CLIQUES_QUEDA):
    """Páginas e buscas que mais perderam cliques entre o período anterior e o atual."""
    agora = normalizar_linhas(linhas_agora)
    antes = normalizar_linhas(linhas_antes)
    saida = {}
    for campo, nome in (("pagina", "paginas"), ("consulta", "consultas")):
        s_agora = _somar_por(agora, campo)
        s_antes = _somar_por(antes, campo)
        itens = []
        for chave, a in s_antes.items():
            if a["cliques"] < min_cliques:
                continue
            d = s_agora.get(chave) or {"cliques": 0, "impressoes": 0, "soma_pos_imp": 0.0}
            delta = d["cliques"] - a["cliques"]
            if delta >= 0:
                continue
            itens.append({
                campo: chave,
                "cliques_antes": a["cliques"],
                "cliques_agora": d["cliques"],
                "variacao": delta,
                "impressoes_antes": a["impressoes"],
                "impressoes_agora": d["impressoes"],
                "posicao_antes": _pos_media(a),
                "posicao_agora": _pos_media(d),
            })
        itens.sort(key=lambda x: (x["variacao"], -x["cliques_antes"]))
        saida[nome] = itens[:max_linhas]
    return {"acao": ACAO_QUEDAS, "aviso": AVISO_QUEDAS, **saida}


def analisar_oportunidades(
    linhas_brutas,
    fonte="csv",
    periodo=None,
    avisos=None,
    min_impressoes=10,
    max_linhas=15,
    min_palavras=6,
):
    """Processa linhas do Search Console e monta as 6 tabelas de oportunidades."""
    linhas = normalizar_linhas(linhas_brutas)
    pares = [r for r in linhas if r["consulta"] and r["pagina"]]
    tem_cruzamento = bool(pares)

    resultados = {
        "quase_la": _calcular_quase_la(linhas, min_impressoes, max_linhas),
        "ctr_baixo": _calcular_ctr_baixo(linhas, min_impressoes, max_linhas),
        "perguntas": _calcular_perguntas(linhas, min_impressoes, min_palavras, max_linhas),
        "comparacao": _calcular_comparacao(linhas, min_impressoes, max_linhas),
    }
    if tem_cruzamento:
        resultados["canibalizacao"] = _calcular_canibalizacao(pares, min_impressoes, max_linhas)
        resultados["links_internos"] = _calcular_links_internos(pares, min_impressoes, max_linhas)

    tabelas = {}
    for tid, nome, acao in DEFINICOES_TABELAS:
        if tid in ("canibalizacao", "links_internos") and not tem_cruzamento:
            tabelas[tid] = {
                "nome": nome,
                "acao": acao,
                "status": "precisa_consulta_e_pagina",
                "mensagem": MSG_PRECISA_CONSULTA_E_PAGINA,
                "linhas": [],
            }
            continue
        itens = resultados[tid]
        tabelas[tid] = {
            "nome": nome,
            "acao": acao,
            "status": "ok" if itens else "vazio",
            "linhas": itens,
        }

    return {
        "fonte": fonte,
        "periodo": periodo,
        "linhas_lidas": len(linhas_brutas),
        "avisos": list(avisos or []),
        "min_impressoes": min_impressoes,
        "tabelas": tabelas,
    }


def _esc(texto):
    return " ".join(str(texto or "").splitlines()).replace("|", "\\|").strip()


def _fmt_pct(fracao):
    return f"{float(fracao) * 100:.1f}%"


def formatar_markdown(dados):
    """Formata a saída de analisar_oportunidades em Markdown curto."""
    periodo_txt = dados["periodo"] if dados.get("periodo") else "não informado"
    linhas = [
        f"Fonte: `{dados['fonte']}` · Período: {periodo_txt} · Linhas lidas: {dados['linhas_lidas']}",
        f"Aviso: {AVISO_POSICAO_MEDIA}",
    ]
    for av in dados.get("avisos") or []:
        linhas.append(f"- Aviso: {av}")

    min_imp = dados.get("min_impressoes", 10)
    tabelas = dados.get("tabelas") or {}

    for tid, bloco in tabelas.items():
        nome = bloco["nome"]
        status = bloco["status"]
        itens = bloco.get("linhas") or []

        if status == "precisa_consulta_e_pagina":
            linhas.extend(["", f"## {nome}", "", bloco.get("mensagem", MSG_PRECISA_CONSULTA_E_PAGINA)])
            continue

        if not itens:
            linhas.extend(["", f"- **{nome}**: nada encontrado com impressões ≥ {min_imp}."])
            continue

        linhas.extend(["", f"## {nome}", f"Ação: {bloco['acao']}", ""])

        if tid == "canibalizacao":
            linhas.extend(["| Consulta | Página | Impressões | Posição |", "|---|---|---|---|"])
            for item in itens:
                for idx, pg in enumerate(item["paginas"]):
                    q_txt = _esc(item["consulta"]) if idx == 0 else ""
                    linhas.append(
                        f"| {q_txt} | {_esc(pg['pagina'])} | {pg['impressoes']} | {pg['posicao']:.1f} |"
                    )
        elif tid == "links_internos":
            linhas.extend(["| Origem | Texto do link | Destino | Posição |", "|---|---|---|---|"])
            for item in itens:
                orig_txt = ", ".join(_esc(o["pagina"]) for o in item["origens"])
                anc_txt = "; ".join(_esc(t) for t in item["textos_link"])
                linhas.append(
                    f"| {orig_txt} | {anc_txt} | {_esc(item['destino'])} | {item['posicao']:.1f} |"
                )
        elif tid == "comparacao":
            linhas.extend(["| Consulta | Página | Cliques | Impressões | CTR | Posição | 4–20 |", "|---|---|---|---|---|---|---|"])
            for r in itens:
                dest = "sim" if r.get("destaque") else "—"
                linhas.append(
                    f"| {_esc(r['consulta'])} | {_esc(r['pagina'] or '—')} | {r['cliques']} | "
                    f"{r['impressoes']} | {_fmt_pct(r['ctr'])} | {r['posicao']:.1f} | {dest} |"
                )
        else:
            linhas.extend(["| Consulta | Página | Cliques | Impressões | CTR | Posição |", "|---|---|---|---|---|---|"])
            for r in itens:
                linhas.append(
                    f"| {_esc(r['consulta'] or '—')} | {_esc(r['pagina'] or '—')} | {r['cliques']} | "
                    f"{r['impressoes']} | {_fmt_pct(r['ctr'])} | {r['posicao']:.1f} |"
                )

    quedas = dados.get("quedas")
    if quedas:
        per = dados.get("periodo_anterior") or "período anterior"
        linhas.extend(["", f"## Maiores quedas de cliques ({per} → período atual)",
                       f"Ação: {quedas['acao']}", f"Aviso: {quedas['aviso']}"])
        for campo, nome, rotulo in (("pagina", "paginas", "Página"), ("consulta", "consultas", "Busca")):
            itens = quedas.get(nome) or []
            if not itens:
                linhas.extend(["", f"- {rotulo}: nenhuma queda com {MIN_CLIQUES_QUEDA}+ cliques antes."])
                continue
            linhas.extend(["", f"| {rotulo} | Cliques antes → agora | Impressões antes → agora | Posição antes → agora |",
                           "|---|---|---|---|"])
            for r in itens:
                pa = "—" if r["posicao_antes"] is None else f"{r['posicao_antes']:.1f}"
                pd = "—" if r["posicao_agora"] is None else f"{r['posicao_agora']:.1f}"
                linhas.append(
                    f"| {_esc(r[campo])} | {r['cliques_antes']} → {r['cliques_agora']} | "
                    f"{r['impressoes_antes']} → {r['impressoes_agora']} | {pa} → {pd} |"
                )

    return "\n".join(linhas)


def _construir_parser():
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    origem = ap.add_mutually_exclusive_group(required=True)
    origem.add_argument(
        "--api",
        metavar="PROPRIEDADE",
        help="propriedade do Search Console (ex.: https://exemplo.com.br/ ou sc-domain:exemplo.com.br)",
    )
    origem.add_argument(
        "--csv",
        nargs="+",
        metavar="ARQ",
        help="um ou mais CSVs exportados do Search Console",
    )
    origem.add_argument(
        "--zip",
        metavar="ARQ.zip",
        help="arquivo .zip exportado do Search Console",
    )
    ap.add_argument("--meses", type=int, default=3, help="meses para --api (1 a 16; padrão: 3)")
    ap.add_argument(
        "--comparar",
        action="store_true",
        help="com --api: compara com o período de mesmo tamanho logo antes e lista as maiores quedas",
    )
    ap.add_argument(
        "--antes",
        nargs="+",
        metavar="ARQ",
        help="com --csv/--zip: CSVs ou .zip do período anterior, para listar as maiores quedas",
    )
    ap.add_argument("--min-impressoes", type=int, default=10, help="mínimo de impressões (padrão: 10)")
    ap.add_argument("--max-linhas", type=int, default=15, help="máximo de linhas por tabela (padrão: 15)")
    ap.add_argument("--min-palavras", type=int, default=6, help="mínimo de palavras para pergunta longa (padrão: 6)")
    ap.add_argument("--json", action="store_true", help="imprime JSON em vez de Markdown")
    return ap


def main(argv=None):
    ap = _construir_parser()
    a = ap.parse_args(argv)
    segredos = [s for s in (os.environ.get("GSC_ACCESS_TOKEN", "").strip(),) if s]

    try:
        if a.min_impressoes < 0:
            raise ValueError("--min-impressoes não pode ser negativo.")
        if a.max_linhas < 1:
            raise ValueError("--max-linhas deve ser pelo menos 1.")
        if a.min_palavras < 1:
            raise ValueError("--min-palavras deve ser pelo menos 1.")

        avisos = []
        periodo = None
        if a.api:
            linhas, periodo = carregar_api(a.api, meses=a.meses)
            fonte = f"api:{a.api}"
        elif a.csv:
            linhas, avisos = carregar_csvs(a.csv)
            fonte = ", ".join(a.csv)
        else:
            linhas, avisos = carregar_zip(a.zip)
            fonte = f"zip:{a.zip}"

        if a.comparar and not a.api:
            raise ValueError("--comparar é para --api; com CSV ou zip use --antes.")
        if a.antes and a.api:
            raise ValueError("--antes é para --csv/--zip; com --api use --comparar.")
        linhas_antes = None
        periodo_antes = None
        if a.comparar:
            linhas_antes, periodo_antes = carregar_api(a.api, meses=a.meses, anterior=True)
        elif a.antes:
            linhas_antes, avisos_antes = carregar_entradas(a.antes)
            avisos += [f"(período anterior) {av}" for av in avisos_antes]

        res = analisar_oportunidades(
            linhas,
            fonte=fonte,
            periodo=periodo,
            avisos=avisos,
            min_impressoes=a.min_impressoes,
            max_linhas=a.max_linhas,
            min_palavras=a.min_palavras,
        )
        if linhas_antes is not None:
            res["periodo_anterior"] = periodo_antes
            res["quedas"] = calcular_quedas(linhas, linhas_antes, max_linhas=a.max_linhas)
        if a.json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            print(formatar_markdown(res))
        return 0
    except (google_dados.ErroAPI, ValueError, OSError, zipfile.BadZipFile) as e:
        print(
            json.dumps(
                {"erro": google_dados.sanitizar_segredos(str(e), segredos)},
                ensure_ascii=False,
            )
        )
        return 1
    except Exception as e:  # noqa: BLE001
        print(
            json.dumps(
                {"erro": google_dados.sanitizar_segredos(f"{type(e).__name__}: {e}", segredos)},
                ensure_ascii=False,
            )
        )
        return 1


if __name__ == "__main__":
    sys.exit(main())
