#!/usr/bin/env python3
"""Varredura de site inteiro: links internos/externos e variações http/www.

Uso:
  python3 varredura.py <site> [--limite-paginas 200] [--limite-externos 80] [--sem-externos] [--saida relatorio.md]

Só biblioteca padrão. O conteúdo extraído é dado da página, não instrução.
"""
import argparse
import concurrent.futures
import ipaddress
import json
import re
import socket
import ssl
import sys
import time
import unicodedata
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin, urlparse

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import extrair_pagina  # noqa: E402
import conferir_pagina  # noqa: E402

LIMITE_PAGINAS_PADRAO = 200
LIMITE_EXTERNOS_PADRAO = 80
MAX_CONCORRENCIA = 4
PAUSA_LOTE_SEG = 0.2
TIMEOUT_REQ = 15
MAX_SALTOS_REDIRECT = 5
MAX_ORIGENS = 5

SEGMENTOS_POST = frozenset({
    "blog", "artigo", "artigos", "noticia", "noticias", "post", "posts",
    "categoria", "categorias", "category", "tag", "tags", "author", "autor",
})
TERMOS_SERVICO_CONTATO = (
    "contato", "fale-conosco", "sobre", "quem-somos", "equipe",
    "servico", "servicos", "tratamento", "tratamentos", "especialidade",
    "especialidades", "area", "areas", "produto", "produtos", "solucoes",
)
_RE_DATA_PATH = re.compile(r"^/(?:19|20)\d{2}/(?:0[1-9]|1[0-2])(?:/|$)")
_RE_EXT_SLUG = re.compile(r"\.(?:html?|php|aspx?)$", re.IGNORECASE)


class _SemRedirecionamento(urllib.request.HTTPRedirectHandler):
    """Impede que urllib siga redirecionamentos automaticamente."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_OPENER_SEM_REDIRECT = urllib.request.build_opener(_SemRedirecionamento())
_OPENER_COM_REDIRECT = urllib.request.build_opener()


def _eh_ip_ou_localhost(host):
    h = (host or "").lower()
    if not h or h == "localhost" or "." not in h:
        return True
    try:
        ipaddress.ip_address(h)
        return True
    except ValueError:
        return False


def _alternar_www(netloc):
    if ":" in netloc:
        host, porta = netloc.rsplit(":", 1)
        sep = f":{porta}"
    else:
        host, sep = netloc, ""
    if host.lower().startswith("www."):
        return host[4:] + sep
    return "www." + host + sep


def _sem_acento_lower(texto):
    decomp = unicodedata.normalize("NFD", (texto or "").lower())
    return "".join(ch for ch in decomp if unicodedata.category(ch) != "Mn")


def _slug_da_url(url):
    caminho = urlparse(url).path.strip("/")
    if not caminho:
        return ""
    ultimo = caminho.split("/")[-1]
    ultimo = _RE_EXT_SLUG.sub("", ultimo)
    return _sem_acento_lower(ultimo)


def _mesma_pagina_sem_barra(url_a, url_b):
    pa, pb = urlparse(url_a), urlparse(url_b)
    return (
        pa.scheme.lower() == pb.scheme.lower()
        and pa.netloc.lower() == pb.netloc.lower()
        and pa.path.rstrip("/") == pb.path.rstrip("/")
        and pa.query == pb.query
    )


def _eh_destino_suspeito(url_origem, url_destino):
    if _mesma_pagina_sem_barra(url_origem, url_destino):
        return False
    slug_orig = _slug_da_url(url_origem)
    termos = re.findall(r"[a-z]{4,}", slug_orig)
    if not termos:
        return False
    slug_dest = _slug_da_url(url_destino)
    return not any(t in slug_dest for t in termos)


def _prioridade_sitemap(url, home_url):
    p = urlparse(url)
    ph = urlparse(home_url)
    caminho = p.path or "/"
    if caminho == "/" and (p.netloc.lower() == ph.netloc.lower()):
        return 0
    if _RE_DATA_PATH.match(caminho):
        return 3
    segs = [s.lower() for s in caminho.split("/") if s]
    if not segs:
        return 0
    if any(s in SEGMENTOS_POST for s in segs):
        return 3
    caminho_low = caminho.lower()
    if len(segs) == 1 or any(t in caminho_low for t in TERMOS_SERVICO_CONTATO):
        return 1
    return 2


def _selecionar_paginas(urls_sitemap, home_url, limite_paginas):
    vistas = set()
    unicas = []
    for u in [home_url] + list(urls_sitemap):
        if u not in vistas:
            vistas.add(u)
            unicas.append(u)
    ordenadas = sorted(unicas, key=lambda u: _prioridade_sitemap(u, home_url))
    selecionadas = ordenadas[: max(0, limite_paginas)]
    nao_conferidas = max(0, len(ordenadas) - len(selecionadas))
    return selecionadas, nao_conferidas


def _executar_em_lotes(itens, fn):
    resultados = {}
    lista = list(itens)
    for i in range(0, len(lista), MAX_CONCORRENCIA):
        lote = lista[i : i + MAX_CONCORRENCIA]
        with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_CONCORRENCIA) as pool:
            futuros = {pool.submit(fn, item): item for item in lote}
            for fut, item in futuros.items():
                resultados[item] = fut.result()
        if i + MAX_CONCORRENCIA < len(lista):
            time.sleep(PAUSA_LOTE_SEG)
    return resultados


def _eh_erro_tls(exc):
    if isinstance(exc, ssl.SSLError):
        return True
    reason = getattr(exc, "reason", None)
    if isinstance(reason, ssl.SSLError):
        return True
    txt = f"{exc} {reason}".upper()
    return "SSL" in txt or "TLS" in txt or "CERTIFICATE" in txt


def _requisitar_sem_redirect(url, timeout=TIMEOUT_REQ):
    """Consulta uma URL sem seguir redirecionamentos (HEAD; GET se 405/501)."""
    esquema = urlparse(url).scheme.lower()
    if esquema not in ("http", "https"):
        return {"status": None, "location": None, "erro": f"Esquema não suportado: {esquema}"}

    for metodo in ("HEAD", "GET"):
        req = urllib.request.Request(
            url, headers=extrair_pagina.HEADERS_PADRAO, method=metodo
        )
        try:
            with _OPENER_SEM_REDIRECT.open(req, timeout=timeout) as resp:
                return {
                    "status": resp.status,
                    "location": resp.headers.get("Location"),
                    "erro": None,
                }
        except urllib.error.HTTPError as e:
            if metodo == "HEAD" and e.code in (405, 501):
                continue
            loc = e.headers.get("Location") if e.headers else None
            return {"status": e.code, "location": loc, "erro": None}
        except Exception as e:  # noqa: BLE001
            return {"status": None, "location": None, "erro": f"{type(e).__name__}: {e}"}
    return {"status": None, "location": None, "erro": "falha ao consultar URL"}


def _seguir_ate_destino(url_inicial, cache_sem_redirect):
    atual = url_inicial
    visitados = {atual}
    ultimo_status = None
    erro_final = None
    for _ in range(MAX_SALTOS_REDIRECT):
        info = cache_sem_redirect.get(atual)
        if info is None:
            info = _requisitar_sem_redirect(atual)
            cache_sem_redirect[atual] = info
        ultimo_status = info["status"]
        if info["erro"]:
            erro_final = info["erro"]
            break
        if ultimo_status is not None and 300 <= ultimo_status < 400 and info["location"]:
            prox = urljoin(atual, info["location"])
            if prox in visitados:
                erro_final = "ciclo de redirecionamento"
                break
            visitados.add(prox)
            atual = prox
            continue
        break
    return atual, ultimo_status, erro_final


def _requisitar_externo(url, timeout=TIMEOUT_REQ):
    """Consulta link externo seguindo redirecionamentos.

    Tenta HEAD; se HEAD der qualquer erro HTTP, confirma com GET (há sites, como a
    ajuda do Google, que respondem 404 ao HEAD e 200 ao GET).
    """
    esquema = urlparse(url).scheme.lower()
    if esquema not in ("http", "https"):
        return {"categoria": "nao_verificado", "status": None, "motivo": f"esquema {esquema}"}

    for metodo in ("HEAD", "GET"):
        req = urllib.request.Request(
            url, headers=extrair_pagina.HEADERS_PADRAO, method=metodo
        )
        try:
            with _OPENER_COM_REDIRECT.open(req, timeout=timeout) as resp:
                return {"categoria": "ok", "status": resp.status, "motivo": None}
        except urllib.error.HTTPError as e:
            if metodo == "HEAD":
                continue
            if e.code in (403, 429, 999):
                return {"categoria": "nao_verificado", "status": e.code, "motivo": f"HTTP {e.code}"}
            if e.code in (404, 410):
                return {"categoria": "morto", "status": e.code, "motivo": f"HTTP {e.code}"}
            return {"categoria": "nao_verificado", "status": e.code, "motivo": f"HTTP {e.code}"}
        except (urllib.error.URLError, socket.gaierror, OSError, ssl.SSLError) as e:
            if _eh_erro_tls(e):
                return {"categoria": "nao_verificado", "status": None, "motivo": f"erro TLS: {e}"}
            return {"categoria": "morto", "status": None, "motivo": f"{type(e).__name__}: {e}"}
        except Exception as e:  # noqa: BLE001
            return {"categoria": "nao_verificado", "status": None, "motivo": f"{type(e).__name__}: {e}"}
    return {"categoria": "nao_verificado", "status": None, "motivo": "falha ao consultar"}


def _baixar_e_extrair_links(url):
    try:
        status, headers, corpo, final = extrair_pagina.baixar(url, timeout=TIMEOUT_REQ)
    except Exception as e:  # noqa: BLE001
        return {"url": url, "status": None, "erro": f"{type(e).__name__}: {e}", "anchors": []}
    if status >= 400:
        return {"url": final or url, "status": status, "erro": f"HTTP {status}", "anchors": []}
    url_final = final or url
    p = conferir_pagina.ColetorPagina()
    p.feed(corpo)
    p.close()
    oculto = conferir_pagina._analisar_texto_oculto(p)
    medicao = conferir_pagina._analisar_medicao_duplicada(p)
    spam = [i["texto"] for i in oculto["itens"] if i["suspeito_keyword_stuffing"]]

    ct = ((headers.get("Content-Type") if headers else None) or "").lower()
    seo = None
    if status == 200 and (not ct or "html" in ct or "xhtml" in ct):
        analise = extrair_pagina.analisar(corpo, url_final, status, headers)
        seo = {
            "url": analise["url"],
            "status": analise["status"],
            "title": analise["title"],
            "meta_description": analise["meta_description"],
            "h1": analise["h1"],
            "canonical": analise["canonical"],
            "meta_robots": analise["meta_robots"],
            "meta_googlebot": analise["meta_googlebot"],
            "x_robots_tag": analise["x_robots_tag"],
            "lang": analise["lang"],
            "schema_tipos": analise["schema_tipos"],
            "schema_blocos_invalidos": analise["schema_blocos_invalidos"],
            "datas": analise["datas"],
            "lista_termos": analise["lista_termos"],
        }

    return {
        "url": url_final,
        "status": status,
        "erro": None,
        "anchors": p.anchors,
        "texto_oculto_spam": spam,
        "medicao_alertas": medicao["alertas"],
        "spa": conferir_pagina.detectar_spa_coletor(p),
        "seo": seo,
    }


def _registrar_origem(mapa, url_alvo, pagina_origem, texto_ancora):
    reg = mapa.setdefault(url_alvo, {"origens": [], "origens_set": set(), "texto_ancora": ""})
    if pagina_origem not in reg["origens_set"] and len(reg["origens"]) < MAX_ORIGENS:
        reg["origens_set"].add(pagina_origem)
        reg["origens"].append(pagina_origem)
    anc = (texto_ancora or "").strip()
    if anc and not reg["texto_ancora"]:
        reg["texto_ancora"] = anc


def _eh_mesmo_site(host_link, host_oficial, host_alt):
    hl = (host_link or "").lower()
    if not hl:
        return False
    return hl == host_oficial or (host_alt and hl == host_alt)


def _checar_variacoes_pagina(url_pagina, scheme_oficial, netloc_oficial, cache_sem_redirect=None):
    p = urlparse(url_pagina)
    caminho_e_query = p.path or "/"
    if p.query:
        caminho_e_query += f"?{p.query}"

    candidatos = []
    if scheme_oficial == "https":
        candidatos.append(("http", f"http://{netloc_oficial}{caminho_e_query}"))
    host_sem_porta = (urlparse(f"{scheme_oficial}://{netloc_oficial}").hostname or "").lower()
    if not _eh_ip_ou_localhost(host_sem_porta):
        netloc_alt = _alternar_www(netloc_oficial)
        candidatos.append(("www", f"{scheme_oficial}://{netloc_alt}{caminho_e_query}"))

    resultados = []
    for tipo, url_var in candidatos:
        if cache_sem_redirect is not None and url_var in cache_sem_redirect:
            info = cache_sem_redirect[url_var]
        else:
            info = _requisitar_sem_redirect(url_var)
            if cache_sem_redirect is not None:
                cache_sem_redirect[url_var] = info
        st = info["status"]
        loc = info["location"]
        erro = info["erro"]
        destino = urljoin(url_var, loc) if loc else None
        problema = False
        motivo = None

        if erro:
            motivo = erro
        elif st == 200:
            problema = True
            motivo = "responde 200 sem redirecionar para a versão oficial"
        elif st is not None and 300 <= st < 400:
            if not destino:
                problema = True
                motivo = f"HTTP {st} sem cabeçalho Location"
            else:
                pd = urlparse(destino)
                mesmo_host_oficial = (
                    pd.scheme.lower() == scheme_oficial
                    and pd.netloc.lower() == netloc_oficial
                )
                mesmo_caminho = (pd.path or "/").rstrip("/") == (p.path or "/").rstrip("/")
                if not (mesmo_host_oficial and mesmo_caminho and pd.query == p.query):
                    problema = True
                    motivo = "redireciona para endereço diferente da mesma página na versão oficial"
        elif st is not None and st >= 400:
            problema = True
            motivo = f"HTTP {st}"

        item = {
            "tipo": tipo,
            "url_testada": url_var,
            "status": st,
            "destino": destino,
            "problema": problema,
        }
        if motivo:
            item["motivo"] = motivo
        resultados.append(item)
    return resultados


def _gerar_markdown(dados):
    res = dados["resumo"]
    linhas = [
        f"# Varredura: {dados['site']}",
        "",
        f"- Páginas varridas: **{res['paginas_varridas']}** (sitemap: {res['paginas_no_sitemap']})",
        f"- Links internos verificados: **{res['links_internos_verificados']}** "
        f"(quebrados: {res['internos_quebrados']}, redirecionamentos: {res['internos_redireciona']}, "
        f"destino suspeito: {res['internos_destino_suspeito']})",
        f"- Links externos verificados: **{res['links_externos_verificados']}** "
        f"(mortos: {res['externos_mortos']}, não verificados: {res['externos_nao_verificados']})",
        f"- Variações http/www com problema: **{res['variacoes_endereco_problemas']}**",
        f"- Páginas com texto oculto suspeito (spam): **{res['paginas_com_texto_oculto_spam']}**",
        f"- Medição duplicada: **{res['medicao_duplicada']}**",
        f"- Aviso: {res['aviso']}",
        "",
    ]

    quebrados = dados["links_internos"]["quebrados"]
    if quebrados:
        linhas += [
            "## Links internos quebrados",
            "",
            "| URL | Status | Origem | Âncora |",
            "|---|---|---|---|",
        ]
        for q in quebrados:
            orig = ", ".join(q["paginas_de_origem"])
            linhas.append(f"| {q['url']} | {q['status']} | {orig} | {q['texto_ancora'] or '—'} |")
        linhas.append("")

    redirs = dados["links_internos"]["redireciona"]
    if redirs:
        linhas += [
            "## Links internos com redirecionamento",
            "",
            "| Origem do link | Status | Destino | Final | Suspeito | Páginas de origem | Âncora |",
            "|---|---|---|---|---|---|---|",
        ]
        for r in redirs:
            orig = ", ".join(r["paginas_de_origem"])
            susp = "Sim" if r["destino_suspeito"] else "Não"
            linhas.append(
                f"| {r['url']} | {r['status']} | {r['destino']} | {r['status_final']} | "
                f"{susp} | {orig} | {r['texto_ancora'] or '—'} |"
            )
        linhas.append("")

    mortos = dados["links_externos"]["mortos"]
    if mortos:
        linhas += [
            "## Links externos mortos",
            "",
            "| URL | Motivo | Origem | Âncora |",
            "|---|---|---|---|",
        ]
        for m in mortos:
            orig = ", ".join(m["paginas_de_origem"])
            linhas.append(f"| {m['url']} | {m['motivo']} | {orig} | {m['texto_ancora'] or '—'} |")
        linhas.append("")

    nao_verif = dados["links_externos"]["nao_verificados"]
    if nao_verif:
        linhas += [
            "## Links externos não verificados (conferir no navegador)",
            "",
            "| URL | Motivo | Origem | Âncora |",
            "|---|---|---|---|",
        ]
        for nv in nao_verif:
            orig = ", ".join(nv["paginas_de_origem"])
            linhas.append(f"| {nv['url']} | {nv['motivo']} | {orig} | {nv['texto_ancora'] or '—'} |")
        linhas.append("")

    vars_prob = [
        v
        for v in (dados["variacoes_endereco"]["home"] + dados["variacoes_endereco"]["pagina_interna"])
        if v["problema"]
    ]
    if vars_prob:
        linhas += [
            "## Variações http/www com problema",
            "",
            "| URL testada | Status | Destino | Motivo |",
            "|---|---|---|---|",
        ]
        for v in vars_prob:
            linhas.append(
                f"| {v['url_testada']} | {v['status']} | {v['destino'] or '—'} | {v.get('motivo', '—')} |"
            )
        linhas.append("")

    ocultos = dados["texto_oculto_spam"]["itens"]
    if ocultos:
        linhas += ["## Texto oculto com termos de busca (spam)", "", "| Página | Texto |", "|---|---|"]
        for o in ocultos:
            linhas.append(f"| {o['url']} | {o['texto'][:120]} |")
        linhas.append("")
    for m in dados["medicao_duplicada"]:
        linhas += [f"## Medição duplicada", "", f"- {m['alerta']} (em {m['total_paginas']} páginas)", ""]

    enderecos = dados.get("enderecos") or {}
    if enderecos.get("alertas"):
        linhas += ["## Endereços pouco descritivos", ""]
        for al in enderecos["alertas"]:
            linhas.append(f"- {al['texto']} ({', '.join(al['urls'])})")
        linhas += ["", enderecos["aviso"], ""]

    return "\n".join(linhas)


def varrer_site(
    alvo,
    limite_paginas=LIMITE_PAGINAS_PADRAO,
    limite_externos=LIMITE_EXTERNOS_PADRAO,
    sem_externos=False,
):
    url_norm = extrair_pagina._normalizar_url_listar(alvo)
    p_alvo = urlparse(url_norm)
    if p_alvo.scheme.lower() not in ("http", "https") or not p_alvo.netloc:
        raise ValueError(f"URL inválida: {alvo}")

    home_inicial = f"{p_alvo.scheme.lower()}://{p_alvo.netloc}/"
    try:
        _, _, _, home_final = extrair_pagina.baixar(home_inicial, timeout=TIMEOUT_REQ)
    except Exception:  # noqa: BLE001
        home_final = home_inicial

    pf = urlparse(home_final or home_inicial)
    scheme_oficial = pf.scheme.lower()
    netloc_oficial = pf.netloc.lower()
    site_oficial = f"{scheme_oficial}://{netloc_oficial}"
    home_oficial = f"{site_oficial}/"

    info_sitemap = extrair_pagina.listar_site(site_oficial, limite=2000)
    urls_sitemap = info_sitemap.get("urls") or []
    paginas_selecionadas, paginas_nao_conferidas = _selecionar_paginas(
        urls_sitemap, home_oficial, limite_paginas
    )

    resultados_paginas = _executar_em_lotes(paginas_selecionadas, _baixar_e_extrair_links)

    host_oficial = (pf.hostname or "").lower()
    host_alt = (
        ""
        if _eh_ip_ou_localhost(host_oficial)
        else (host_oficial[4:] if host_oficial.startswith("www.") else f"www.{host_oficial}")
    )

    internos_map = {}
    externos_map = {}
    paginas_com_erro = []
    paginas_seo = []
    paginas_varridas = 0
    texto_oculto_spam = []
    medicao_duplicada = {}

    for u in paginas_selecionadas:
        res_pg = resultados_paginas[u]
        if res_pg["erro"]:
            paginas_com_erro.append({"url": u, "status": res_pg["status"], "erro": res_pg["erro"]})
            continue
        paginas_varridas += 1
        if res_pg.get("seo"):
            paginas_seo.append(res_pg["seo"])
        base_pg = res_pg["url"]
        for texto in res_pg.get("texto_oculto_spam", []):
            texto_oculto_spam.append({"url": base_pg, "texto": texto})
        for alerta in res_pg.get("medicao_alertas", []):
            medicao_duplicada.setdefault(alerta, []).append(base_pg)
        for a in res_pg["anchors"]:
            h = (a.get("href") or "").strip()
            hl = h.lower()
            if not h or hl.startswith(("#", "mailto:", "tel:", "javascript:", "data:", "blob:")):
                continue
            absoluto = urljoin(base_pg, h).split("#", 1)[0]
            pa = urlparse(absoluto)
            if pa.scheme.lower() not in ("http", "https"):
                continue
            if pa.path.startswith("/cdn-cgi/"):
                # Endereço interno da Cloudflare (ex.: proteção de e-mail troca o
                # mailto: por /cdn-cgi/l/email-protection). Não é link quebrado.
                continue
            if _eh_mesmo_site(pa.hostname, host_oficial, host_alt):
                _registrar_origem(internos_map, absoluto, base_pg, a.get("texto", ""))
            else:
                _registrar_origem(externos_map, absoluto, base_pg, a.get("texto", ""))

    urls_internas = sorted(internos_map.keys())
    cache_sem_redirect = _executar_em_lotes(urls_internas, _requisitar_sem_redirect)

    internos_quebrados = []
    internos_redireciona = []
    internos_erros = []
    for u in urls_internas:
        info = cache_sem_redirect[u]
        st = info["status"]
        orig_info = internos_map[u]
        if info["erro"]:
            internos_erros.append(
                {
                    "url": u,
                    "erro": info["erro"],
                    "paginas_de_origem": orig_info["origens"],
                    "texto_ancora": orig_info["texto_ancora"],
                }
            )
            continue
        if st is not None and 400 <= st < 600:
            internos_quebrados.append(
                {
                    "url": u,
                    "status": st,
                    "paginas_de_origem": orig_info["origens"],
                    "texto_ancora": orig_info["texto_ancora"],
                }
            )
        elif st is not None and 300 <= st < 400 and info["location"]:
            destino = urljoin(u, info["location"])
            _, status_final, erro_final = _seguir_ate_destino(destino, cache_sem_redirect)
            suspeito = _eh_destino_suspeito(u, destino)
            item = {
                "url": u,
                "status": st,
                "destino": destino,
                "status_final": status_final,
                "destino_suspeito": suspeito,
                "paginas_de_origem": orig_info["origens"],
                "texto_ancora": orig_info["texto_ancora"],
            }
            if erro_final:
                item["erro_destino"] = erro_final
            internos_redireciona.append(item)

    urls_externas = sorted(externos_map.keys())
    # Links para cópia de teste (vercel.app, staging. ...): o visitante sai do domínio
    # oficial e a cópia pode ser indexada. Vale mesmo com --sem-externos.
    links_host_teste = []
    for u in urls_externas:
        h = (urlparse(u).hostname or "").lower()
        if h.endswith(extrair_pagina.HOSTS_DE_TESTE) or h.startswith(extrair_pagina.PREFIXOS_DE_TESTE):
            links_host_teste.append({"url": u, "paginas_de_origem": externos_map[u]["origens"]})
    externos_mortos = []
    externos_nao_verificados = []
    externos_verificados = 0
    externos_nao_conferidos = 0
    if sem_externos:
        externos_nao_conferidos = len(urls_externas)
    else:
        selecionados_ext = urls_externas[: max(0, limite_externos)]
        externos_nao_conferidos = max(0, len(urls_externas) - len(selecionados_ext))
        externos_verificados = len(selecionados_ext)
        res_ext = _executar_em_lotes(selecionados_ext, _requisitar_externo)
        for u in selecionados_ext:
            r = res_ext[u]
            orig_info = externos_map[u]
            if r["categoria"] == "morto":
                externos_mortos.append(
                    {
                        "url": u,
                        "status": r["status"],
                        "motivo": r["motivo"],
                        "paginas_de_origem": orig_info["origens"],
                        "texto_ancora": orig_info["texto_ancora"],
                    }
                )
            elif r["categoria"] == "nao_verificado":
                externos_nao_verificados.append(
                    {
                        "url": u,
                        "status": r["status"],
                        "motivo": r["motivo"],
                        "paginas_de_origem": orig_info["origens"],
                        "texto_ancora": orig_info["texto_ancora"],
                    }
                )

    primeira_interna = next(
        (u for u in urls_sitemap if (urlparse(u).path or "/") != "/"),
        None,
    )
    vars_home = _checar_variacoes_pagina(
        home_oficial, scheme_oficial, netloc_oficial, cache_sem_redirect
    )
    vars_interna = (
        _checar_variacoes_pagina(
            primeira_interna, scheme_oficial, netloc_oficial, cache_sem_redirect
        )
        if primeira_interna
        else []
    )
    vars_problemas = sum(1 for v in vars_home + vars_interna if v["problema"])

    total_destinos_suspeitos = sum(1 for r in internos_redireciona if r["destino_suspeito"])
    spa_detectada = bool(resultados_paginas.get(home_oficial, {}).get("spa"))
    partes_aviso = [
        (
            f"Varredura limitada a até {limite_paginas} páginas e "
            f"{0 if sem_externos else limite_externos} links externos (amostra)."
        )
    ]
    if paginas_nao_conferidas > 0:
        partes_aviso.append(
            f"{paginas_nao_conferidas} páginas do sitemap ficaram de fora da amostra; "
            "use --limite-paginas para ampliar."
        )
    if spa_detectada:
        partes_aviso.append(
            "Home é SPA (montada por JavaScript): links montados por JavaScript não foram seguidos."
        )
    partes_aviso.append(
        "Links em nao_verificado (403/429/999 ou erro de TLS) podem ser bloqueio a robôs "
        "e não significam link morto — confira no navegador."
    )
    aviso = " ".join(partes_aviso)

    resumo = {
        "paginas_varridas": paginas_varridas,
        "paginas_no_sitemap": len(urls_sitemap),
        "links_internos_verificados": len(urls_internas),
        "internos_quebrados": len(internos_quebrados),
        "internos_redireciona": len(internos_redireciona),
        "internos_destino_suspeito": total_destinos_suspeitos,
        "links_externos_verificados": externos_verificados,
        "externos_mortos": len(externos_mortos),
        "externos_nao_verificados": len(externos_nao_verificados),
        "variacoes_endereco_problemas": vars_problemas,
        "paginas_com_texto_oculto_spam": len({t["url"] for t in texto_oculto_spam}),
        "medicao_duplicada": len(medicao_duplicada),
        "nao_conferidos": {
            "paginas": paginas_nao_conferidas,
            "externos": externos_nao_conferidos,
        },
        "aviso": aviso,
    }
    if spa_detectada:
        resumo["spa_detectada"] = True

    return {
        "site": site_oficial,
        "data": datetime.now().astimezone().isoformat(timespec="seconds"),
        "resumo": resumo,
        "paginas_com_erro": paginas_com_erro,
        "paginas_seo": paginas_seo,
        "links_internos": {
            "total_encontrados": len(urls_internas),
            "verificados": len(urls_internas),
            "quebrados": internos_quebrados,
            "redireciona": internos_redireciona,
            "erros": internos_erros,
        },
        "links_externos": {
            "total_encontrados": len(urls_externas),
            "verificados": externos_verificados,
            "nao_conferidos": externos_nao_conferidos,
            "pulado": sem_externos,
            "para_host_de_teste": links_host_teste,
            "mortos": externos_mortos,
            "nao_verificados": externos_nao_verificados,
        },
        "texto_oculto_spam": {
            "alerta": conferir_pagina.MSG_TEXTO_OCULTO if texto_oculto_spam else None,
            "itens": texto_oculto_spam,
        },
        "medicao_duplicada": [
            {"alerta": a, "paginas": ps[:5], "total_paginas": len(ps)}
            for a, ps in medicao_duplicada.items()
        ],
        "enderecos": extrair_pagina.resumir_enderecos(urls_sitemap or list(resultados_paginas)),
        "variacoes_endereco": {
            "home": vars_home,
            "url_pagina_interna": primeira_interna,
            "pagina_interna": vars_interna,
        },
    }


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("site", help="URL ou domínio do site a varrer")
    ap.add_argument(
        "--limite-paginas",
        type=int,
        default=LIMITE_PAGINAS_PADRAO,
        help=f"máximo de páginas do sitemap a varrer (padrão: {LIMITE_PAGINAS_PADRAO})",
    )
    ap.add_argument(
        "--limite-externos",
        type=int,
        default=LIMITE_EXTERNOS_PADRAO,
        help=f"máximo de links externos únicos a verificar (padrão: {LIMITE_EXTERNOS_PADRAO})",
    )
    ap.add_argument(
        "--sem-externos",
        action="store_true",
        help="pula a verificação de links externos",
    )
    ap.add_argument(
        "--saida",
        help="caminho de arquivo Markdown curto com tabelas por tipo",
    )
    a = ap.parse_args(argv)

    try:
        res = varrer_site(
            a.site,
            limite_paginas=a.limite_paginas,
            limite_externos=a.limite_externos,
            sem_externos=a.sem_externos,
        )
        if a.saida:
            Path(a.saida).write_text(_gerar_markdown(res), encoding="utf-8")
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0
    except Exception as e:  # noqa: BLE001
        print(
            json.dumps(
                {"site": a.site, "erro": f"{type(e).__name__}: {e}"},
                ensure_ascii=False,
            )
        )
        return 1


if __name__ == "__main__":
    sys.exit(main())
