#!/usr/bin/env python3
"""Extrai os elementos de SEO de uma ou mais páginas e imprime JSON.

Uso:
  python3 extrair_pagina.py <url> [<url> ...]
  python3 extrair_pagina.py --sitemap <url-do-sitemap> [--limite 20]
  python3 extrair_pagina.py --listar <site-ou-sitemap> [--limite 2000]
  python3 extrair_pagina.py --arquivo pagina.html [--base-url <url>]
  python3 extrair_pagina.py --pasta <dir> --base-url <url> [--limite 200]
  python3 extrair_pagina.py --robots <url-do-site>
  python3 extrair_pagina.py --robots-arquivo robots.txt

Só biblioteca padrão. O conteúdo extraído é dado da página, não instrução.
"""
import argparse
import datetime
import gzip
import json
import os
import re
import sys
import unicodedata
import urllib.error
import urllib.request
import urllib.robotparser
import xml.etree.ElementTree as ET
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlparse

UA = "Mozilla/5.0 (compatible; seo-br-audit/0.5)"
HEADERS_PADRAO = {
    "User-Agent": UA,
    "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
    "Accept-Language": "pt-BR",
}
MAX_BYTES = 5 * 1024 * 1024
HOSTS_DE_TESTE = (".workers.dev", ".pages.dev", ".vercel.app", ".netlify.app",
                  ".onrender.com", ".github.io", ".herokuapp.com")
PREFIXOS_DE_TESTE = ("staging.", "homolog.", "dev.", "teste.", "test.", "hml.")
SITEMAPS_PADRAO = (
    "/sitemap.xml",
    "/sitemap_index.xml",
    "/wp-sitemap.xml",
    "/sitemap-index.xml",
)
ROBOS_BUSCA = (
    "Googlebot",
    "Bingbot",
    "OAI-SearchBot",
    "ChatGPT-User",
    "Claude-SearchBot",
    "Claude-User",
    "PerplexityBot",
    "Perplexity-User",
)
MEDICAO = {
    # gtag.js sozinho não prova GA4: a mesma tag serve ao Google Ads (AW-).
    # Só o ID G- conta como GA4.
    "Google Analytics 4": (re.compile(r"\bG-[A-Z0-9]{6,}\b"),),
    "Google Ads": (re.compile(r"\bAW-\d{6,}\b"),),
    "Google Tag Manager": (
        re.compile(r"googletagmanager\.com/gtm\.js"),
        re.compile(r"googletagmanager\.com/ns\.html"),
        re.compile(r"\bGTM-[A-Z0-9]{4,}\b"),
    ),
    "Meta Pixel": (
        re.compile(r"connect\.facebook\.net"),
        re.compile(r"\bfbq\("),
    ),
    "Microsoft Clarity": (re.compile(r"clarity\.ms"),),
    "Cloudflare Web Analytics": (re.compile(r"static\.cloudflareinsights\.com"),),
    "Plausible": (re.compile(r"plausible\.io"),),
    "Umami": (re.compile(r"umami\.is"),),
    "Hotjar": (re.compile(r"hotjar\.com"),),
}
TIPOS_ARTIGO_SCHEMA = frozenset({"Article", "BlogPosting", "NewsArticle", "TechArticle"})
_RE_DATA_ISO_INICIO = re.compile(r"^(\d{4}-\d{2}-\d{2})(?!\d)")
_MESES_PT = (
    "janeiro|fevereiro|marco|abril|maio|junho|"
    "julho|agosto|setembro|outubro|novembro|dezembro"
)
_RE_DATA_VISIVEL = re.compile(
    r"\b(?:0?[1-9]|[12]\d|3[01])[/.](?:0?[1-9]|1[0-2])[/.](?:19|20)\d{2}\b"
    r"|\b(?:19|20)\d{2}-(?:0[1-9]|1[0-2])-(?:0[1-9]|[12]\d|3[01])\b"
    rf"|\b(?:0?[1-9]|[12]\d|3[01])\s+de\s+(?:{_MESES_PT})\s+de\s+(?:19|20)\d{{2}}\b"
)


def baixar_bruto(url, timeout=30):
    esquema = urlparse(url).scheme.lower()
    if esquema not in ("http", "https"):
        raise ValueError(f"Esquema não suportado: {esquema or '(vazio)'}. Use http ou https.")
    req = urllib.request.Request(url, headers=HEADERS_PADRAO)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.headers, r.read(MAX_BYTES), r.geturl()
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read(MAX_BYTES), e.geturl()


def baixar(url, timeout=30):
    status, headers, raw, final = baixar_bruto(url, timeout=timeout)
    charset = (headers.get_content_charset() if headers else None) or "utf-8"
    return status, headers, raw.decode(charset, "replace"), final


class Extrator(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title, self.metas, self.links_rel = "", [], []
        self.headings, self.imgs, self.anchors, self.jsonld = [], [], [], []
        self.lang = None
        self._texto, self._buf_h, self._buf_a = [], None, None
        self._em_script = self._em_style = self._em_title = self._em_jsonld = False
        self._capturar_title = False
        self._title_feito = False
        self._svg_depth = 0
        self._noscript_depth = 0
        self._template_depth = 0
        self._tem_main = False
        self._main_depth = 0
        self._texto_main = []
        self._tem_article = False
        self._em_primeiro_article = False
        self._article_depth = 0
        self._texto_article = []
        self._jsonbuf = []
        self._medicao_sinais = []
        self._em_head = False
        self._time_depth = 0
        self._buf_time = []
        self.tem_time_visivel = False
        self._texto_corpo = []

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        a = dict(attrs)
        if tag == "script":
            if a.get("src"):
                self._medicao_sinais.append(a["src"])
            self._em_script = True
            tipo = (a.get("type") or "").split(";")[0].strip().lower()
            self._em_jsonld = tipo == "application/ld+json"
            self._jsonbuf = []
            return
        if tag in ("iframe", "noscript"):
            if a.get("src"):
                self._medicao_sinais.append(a["src"])
        if tag == "svg":
            self._svg_depth += 1
            return
        if tag == "noscript":
            self._noscript_depth += 1
            return
        if tag == "template":
            self._template_depth += 1
            return
        if tag == "style":
            self._em_style = True
            return

        ignorar_conteudo = (self._svg_depth > 0 or self._noscript_depth > 0
                            or self._template_depth > 0)

        if tag == "html" and self.lang is None:
            self.lang = a.get("lang")
        elif tag == "head":
            self._em_head = True
        elif tag == "body":
            self._em_head = False
        elif tag == "title":
            self._em_title = True
            self._capturar_title = not ignorar_conteudo and not self._title_feito
        elif tag == "meta" and self._template_depth == 0:
            self.metas.append(a)
        elif tag == "link" and self._template_depth == 0:
            self.links_rel.append(a)
        elif tag == "img" and not ignorar_conteudo:
            self.imgs.append(a)
        elif tag == "a" and not ignorar_conteudo:
            self._buf_a = [a.get("href", ""), []]
        elif tag in ("h1", "h2", "h3") and not ignorar_conteudo:
            self._buf_h = [tag, []]
        elif tag == "time" and not ignorar_conteudo and not self._em_head:
            self._time_depth += 1
            if self._time_depth == 1:
                self._buf_time = []
        elif tag == "main" and not ignorar_conteudo:
            self._tem_main = True
            self._main_depth += 1
        elif tag == "article" and not ignorar_conteudo:
            if not self._tem_article:
                self._tem_article = True
                self._em_primeiro_article = True
                self._article_depth = 1
            elif self._em_primeiro_article:
                self._article_depth += 1

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag == "script":
            if self._em_jsonld:
                self.jsonld.append("".join(self._jsonbuf))
            self._em_script = self._em_jsonld = False
            return
        if tag == "style":
            self._em_style = False
            return
        if tag == "svg":
            if self._svg_depth > 0:
                self._svg_depth -= 1
            return
        if tag == "noscript":
            if self._noscript_depth > 0:
                self._noscript_depth -= 1
            return
        if tag == "template":
            if self._template_depth > 0:
                self._template_depth -= 1
            return
        if tag == "head":
            self._em_head = False
            return
        if tag == "title":
            if self._capturar_title:
                self._title_feito = True
            self._em_title = False
            self._capturar_title = False
        elif tag == "time" and self._time_depth > 0:
            self._time_depth -= 1
            if self._time_depth == 0 and "".join(self._buf_time).strip():
                self.tem_time_visivel = True
        elif tag == "a" and self._buf_a:
            self.anchors.append({"href": self._buf_a[0],
                                 "texto": " ".join(" ".join(self._buf_a[1]).split())})
            self._buf_a = None
        elif tag in ("h1", "h2", "h3") and self._buf_h and self._buf_h[0] == tag:
            self.headings.append((tag, " ".join(" ".join(self._buf_h[1]).split())))
            self._buf_h = None
        elif tag == "main" and self._main_depth > 0:
            self._main_depth -= 1
        elif tag == "article" and self._em_primeiro_article:
            self._article_depth -= 1
            if self._article_depth == 0:
                self._em_primeiro_article = False

    def handle_data(self, data):
        if self._em_title:
            if self._capturar_title:
                self.title += data
            return
        if self._em_script:
            self._medicao_sinais.append(data)
            if self._em_jsonld:
                self._jsonbuf.append(data)
            return
        if self._em_style:
            return
        if self._svg_depth > 0 or self._noscript_depth > 0 or self._template_depth > 0:
            return
        self._texto.append(data)
        if not self._em_head:
            self._texto_corpo.append(data)
        if self._time_depth > 0:
            self._buf_time.append(data)
        if self._main_depth > 0:
            self._texto_main.append(data)
        if self._em_primeiro_article:
            self._texto_article.append(data)
        if self._buf_h:
            self._buf_h[1].append(data)
        if self._buf_a:
            self._buf_a[1].append(data)

    @property
    def texto(self):
        return " ".join(" ".join(self._texto).split())

    @property
    def texto_corpo(self):
        return " ".join(" ".join(self._texto_corpo).split())

    @property
    def palavras_main(self):
        if self._tem_main:
            return len(" ".join(" ".join(self._texto_main).split()).split())
        if self._tem_article:
            return len(" ".join(" ".join(self._texto_article).split()).split())
        return None


def tipos_schema(blocos):
    tipos, erros = set(), 0
    for b in blocos:
        try:
            dados = json.loads(b)
        except json.JSONDecodeError:
            erros += 1
            continue
        pilha = [dados]
        while pilha:
            x = pilha.pop()
            if isinstance(x, dict):
                t = x.get("@type")
                if isinstance(t, str):
                    tipos.add(t)
                elif isinstance(t, list):
                    tipos.update(map(str, t))
                pilha.extend(x.values())
            elif isinstance(x, list):
                pilha.extend(x)
    return sorted(tipos), erros


def _extrair_x_robots(headers):
    if not headers:
        return []
    if hasattr(headers, "get_all"):
        return list(headers.get_all("X-Robots-Tag") or [])
    valores = []
    for k, v in headers.items():
        if k.lower() == "x-robots-tag":
            if isinstance(v, (list, tuple)):
                valores.extend(v)
            elif v is not None:
                valores.append(v)
    return valores


def _sem_acento_lower(texto):
    decomp = unicodedata.normalize("NFD", str(texto or "").lower())
    return "".join(ch for ch in decomp if unicodedata.category(ch) != "Mn")


def _extrair_data_iso(valor):
    if not isinstance(valor, str):
        return None
    m = _RE_DATA_ISO_INICIO.match(valor.strip())
    if not m:
        return None
    try:
        datetime.date.fromisoformat(m.group(1))
    except ValueError:
        return None
    return m.group(1)


def _primeiro_artigo_jsonld(blocos):
    """Primeiro objeto de tipo artigo no nível principal do JSON-LD (ou no @graph).

    Não desce em propriedades: uma listagem `Blog` com `blogPost` aninhados não é
    artigo.
    """
    for b in blocos:
        try:
            dados = json.loads(b)
        except json.JSONDecodeError:
            continue
        candidatos = dados if isinstance(dados, list) else [dados]
        fila = list(candidatos)
        while fila:
            x = fila.pop(0)
            if not isinstance(x, dict):
                continue
            t = x.get("@type")
            if isinstance(t, str):
                tipos = {t}
            elif isinstance(t, list):
                tipos = set(map(str, t))
            else:
                tipos = set()
            if tipos & TIPOS_ARTIGO_SCHEMA:
                return x
            grafo = x.get("@graph")
            if isinstance(grafo, list):
                fila.extend(grafo)
    return None


def _extrair_datas(extrator, meta_fn):
    artigo_ld = _primeiro_artigo_jsonld(extrator.jsonld)
    meta_pub = meta_fn("article:published_time")
    meta_mod = meta_fn("article:modified_time")
    eh_artigo = bool(artigo_ld is not None or meta_pub is not None)

    raw_pub = (artigo_ld.get("datePublished") if artigo_ld else None) or meta_pub
    raw_mod = (artigo_ld.get("dateModified") if artigo_ld else None) or meta_mod
    publicado = _extrair_data_iso(raw_pub)
    modificado = _extrair_data_iso(raw_mod)

    data_visivel = bool(
        extrator.tem_time_visivel
        or _RE_DATA_VISIVEL.search(_sem_acento_lower(extrator.texto_corpo))
    )
    return {
        "artigo": eh_artigo,
        "publicado": publicado,
        "modificado": modificado,
        "data_visivel": data_visivel,
    }


_RE_GTAG = (re.compile(r"\bgtag\("), re.compile(r"googletagmanager\.com/gtag/js"))
MEDICAO_GTAG_SEM_ID = "Google tag (gtag), sem ID G- ou AW- no HTML"


def _medicao_detectada(sinais):
    achados = [nome for nome, regexes in MEDICAO.items()
               if any(rx.search(sinais) for rx in regexes)]
    if (any(rx.search(sinais) for rx in _RE_GTAG)
            and "Google Analytics 4" not in achados and "Google Ads" not in achados):
        achados.append(MEDICAO_GTAG_SEM_ID)
    return achados


def _eh_whatsapp(url):
    p = urlparse(url.lower())
    if p.scheme == "whatsapp":
        return True
    h = p.hostname or ""
    return h == "wa.me" or h == "api.whatsapp.com"


def analisar(corpo, url, status=None, headers=None):
    p = Extrator()
    p.feed(corpo)
    meta = lambda nome: next((m.get("content", "") for m in p.metas
                              if (m.get("name") or m.get("property") or "").lower() == nome), None)
    metas_lista = lambda nome: [m.get("content") or "" for m in p.metas
                                if (m.get("name") or m.get("property") or "").lower() == nome]
    canonicais = [l.get("href") for l in p.links_rel
                  if "canonical" in (l.get("rel") or "").lower().split() and l.get("href") is not None]
    canon = canonicais[0] if canonicais else None
    host = urlparse(url).hostname or ""
    internos, externos, tels = set(), set(), set()
    ancoras_internas, vistos_ancoras = [], set()
    for a in p.anchors:
        h = (a["href"] or "").strip()
        hl = h.lower()
        if not h or hl.startswith(("#", "mailto:", "tel:", "javascript:")):
            if hl.startswith("tel:"):
                tels.add(hl)
            continue
        absoluto = urljoin(url, h)
        sem_frag = absoluto.split("#")[0]
        if urlparse(absoluto).hostname == host:
            internos.add(sem_frag)
            par = (sem_frag, a["texto"])
            if par not in vistos_ancoras:
                vistos_ancoras.add(par)
                ancoras_internas.append({"href": sem_frag, "texto": a["texto"]})
        else:
            externos.add(sem_frag)
    tipos, erros_ld = tipos_schema(p.jsonld)
    title = unicodedata.normalize("NFC", " ".join(p.title.split()))
    desc = meta("description")
    if desc is not None:
        desc = unicodedata.normalize("NFC", desc)
    sinais_medicao = "\n".join(p._medicao_sinais)
    return {
        "url": url,
        "status": status,
        "title": title, "title_chars": len(title),
        "meta_description": desc, "meta_description_chars": len(desc) if desc else 0,
        "meta_robots": metas_lista("robots"),
        "meta_googlebot": metas_lista("googlebot"),
        "x_robots_tag": _extrair_x_robots(headers),
        "canonical": canon,
        "canonicais": canonicais,
        "lang": p.lang,
        "viewport": meta("viewport") is not None,
        "og_title": meta("og:title"), "og_image": meta("og:image"),
        "h1": [t for n, t in p.headings if n == "h1"],
        "h2": [t for n, t in p.headings if n == "h2"],
        "h3": [t for n, t in p.headings if n == "h3"],
        "palavras": len(p.texto.split()),
        "palavras_main": p.palavras_main,
        "imagens": len(p.imgs),
        "imagens_sem_atributo_alt": sum(1 for i in p.imgs if "alt" not in i),
        "imagens_alt_vazio": sum(1 for i in p.imgs if "alt" in i and not (i.get("alt") or "").strip()),
        "links_internos": sorted(internos),
        "links_externos": sorted(externos),
        "ancoras_internas": ancoras_internas,
        "links_whatsapp": sum(1 for e in externos if _eh_whatsapp(e)),
        "links_tel": len(tels),
        "schema_tipos": tipos, "schema_blocos_invalidos": erros_ld,
        "medicao_detectada": _medicao_detectada(sinais_medicao),
        "host_parece_teste": host.endswith(HOSTS_DE_TESTE) or host.startswith(PREFIXOS_DE_TESTE),
        "datas": _extrair_datas(p, meta),
        "lista_termos": lista_longa_de_termos(p.texto_corpo),
    }


def trocar_host(url, host):
    if not host:
        return url
    host = host.strip().rstrip("/")
    u = urlparse(url)
    if "://" in host:
        ph = urlparse(host)
        return u._replace(scheme=ph.scheme or u.scheme, netloc=ph.netloc).geturl()
    return u._replace(netloc=host.split("/")[0]).geturl()


def _tag_local(tag):
    return tag.rsplit("}", 1)[-1].lower()


def urls_e_lastmods_do_sitemap(url, limite, host_real=None, visitados=None, sitemaps_lidos=None):
    """Lê URLs e mapa opcional URL -> lastmod (AAAA-MM-DD) de um sitemap ou índice XML."""
    if visitados is None:
        visitados = set()
    alvo = trocar_host(url, host_real)
    if alvo in visitados or limite <= 0:
        return [], {}
    visitados.add(alvo)
    status, headers, raw, final = baixar_bruto(alvo)
    if status >= 400:
        raise RuntimeError(f"HTTP {status} ao baixar sitemap")
    content_enc = (headers.get("Content-Encoding", "") if headers else "").lower()
    if urlparse(final).path.lower().endswith(".gz") or "gzip" in content_enc or raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    root = ET.fromstring(raw)
    if sitemaps_lidos is not None:
        sitemaps_lidos.append(alvo)
    # Só o <loc> filho direto de <url>/<sitemap>: <image:loc> e <video:loc> não são páginas.
    locs = []
    lastmods = {}
    for item in root:
        tipo_item = _tag_local(item.tag)
        if tipo_item not in ("url", "sitemap"):
            continue
        loc_val = None
        lastmod_val = None
        for el in item:
            tag_loc = _tag_local(el.tag)
            if tag_loc == "loc" and el.text and el.text.strip() and loc_val is None:
                loc_val = trocar_host(el.text.strip(), host_real)
            elif tag_loc == "lastmod" and el.text and el.text.strip() and lastmod_val is None:
                lastmod_val = _extrair_data_iso(el.text.strip())
        if loc_val is not None:
            locs.append(loc_val)
            if tipo_item == "url" and lastmod_val is not None:
                lastmods[loc_val] = lastmod_val
    if _tag_local(root.tag) == "sitemapindex":
        todas = []
        todos_lastmods = {}
        for sub in locs:
            sub_urls, sub_lastmods = urls_e_lastmods_do_sitemap(
                sub, limite - len(todas), host_real, visitados, sitemaps_lidos
            )
            todas += sub_urls
            todos_lastmods.update(sub_lastmods)
            if len(todas) >= limite:
                break
        todas = todas[:limite]
        finais_set = set(todas)
        return todas, {u: d for u, d in todos_lastmods.items() if u in finais_set}
    finais = locs[:limite]
    finais_set = set(finais)
    return finais, {u: d for u, d in lastmods.items() if u in finais_set}


def urls_do_sitemap(url, limite, host_real=None, visitados=None, sitemaps_lidos=None):
    urls, _ = urls_e_lastmods_do_sitemap(
        url, limite, host_real=host_real, visitados=visitados, sitemaps_lidos=sitemaps_lidos
    )
    return urls


def _normalizar_url_listar(alvo):
    alvo = alvo.strip()
    if "://" not in alvo:
        alvo = "https://" + alvo.lstrip("/")
    return alvo


def _detectar_gerador_e_powered(headers, corpo):
    x_powered_by = None
    if headers:
        for k, v in headers.items():
            if k.lower() == "x-powered-by" and v and str(v).strip():
                x_powered_by = str(v).strip()
                break
    p = Extrator()
    p.feed(corpo)
    gerador = next(
        (
            (m.get("content") or "").strip()
            for m in p.metas
            if (m.get("name") or "").lower() == "generator" and (m.get("content") or "").strip()
        ),
        None,
    )
    corpo_lower = corpo.lower()
    if not gerador and ("/wp-content/" in corpo_lower or "/wp-includes/" in corpo_lower):
        gerador = "WordPress"
    return gerador, x_powered_by


def _agrupar_por_segmento(urls):
    contagem = {}
    for u in urls:
        caminho = urlparse(u).path
        segmentos = [s for s in caminho.split("/") if s]
        if not segmentos:
            grupo = "/"
        elif len(segmentos) == 1:
            grupo = "(raiz)"
        else:
            grupo = f"/{segmentos[0]}/"
        contagem[grupo] = contagem.get(grupo, 0) + 1
    return dict(sorted(contagem.items(), key=lambda kv: (-kv[1], kv[0])))


def listar_site(alvo, limite=2000):
    url = _normalizar_url_listar(alvo)
    p = urlparse(url)
    if p.scheme.lower() not in ("http", "https") or not p.netloc:
        raise ValueError(f"URL inválida: {alvo}")
    site = f"{p.scheme.lower()}://{p.netloc}"
    home_url = f"{site}/"

    _, headers, corpo_home, _ = baixar(home_url)
    gerador, x_powered_by = _detectar_gerador_e_powered(headers, corpo_home)

    sitemaps_usados = []
    urls = []
    lastmods = {}
    eh_sitemap = p.path.lower().endswith((".xml", ".xml.gz"))
    if eh_sitemap:
        urls, lastmods = urls_e_lastmods_do_sitemap(url, limite, sitemaps_lidos=sitemaps_usados)
    else:
        robots_info = analisar_robots_url(site)
        sitemaps_robots = robots_info.get("sitemaps") or []
        if sitemaps_robots:
            for sm in sitemaps_robots:
                if len(urls) >= limite:
                    break
                sub_urls, sub_lastmods = urls_e_lastmods_do_sitemap(
                    sm, limite - len(urls), sitemaps_lidos=sitemaps_usados
                )
                urls += sub_urls
                lastmods.update(sub_lastmods)
        else:
            for sufixo in SITEMAPS_PADRAO:
                cand = f"{site}{sufixo}"
                try:
                    urls, lastmods = urls_e_lastmods_do_sitemap(
                        cand, limite, sitemaps_lidos=sitemaps_usados
                    )
                    break
                except (RuntimeError, ET.ParseError, gzip.BadGzipFile):
                    continue

    return {
        "site": site,
        "sitemaps_usados": sitemaps_usados,
        "gerador": gerador,
        "x_powered_by": x_powered_by,
        "total": len(urls),
        "por_grupo": _agrupar_por_segmento(urls),
        "urls": urls,
        "lastmods": lastmods,
        "enderecos": resumir_enderecos(urls),
    }


def analisar_robots_texto(texto, status=None):
    # Segue o Google, não o robotparser do Python: 4xx (inclusive 401/403) = sem
    # robots.txt, tudo liberado; 429 e 5xx = o Google para de rastrear por enquanto.
    rp = urllib.robotparser.RobotFileParser()
    aviso = None
    if status is not None and (status == 429 or status >= 500):
        rp.disallow_all = True
        aviso = (f"robots.txt respondeu HTTP {status}: o Google trata como bloqueio "
                 "temporário do site inteiro enquanto o erro durar")
    elif status is not None and 400 <= status < 500:
        rp.allow_all = True
        aviso = f"robots.txt respondeu HTTP {status}: o Google trata como se não existisse (tudo liberado)"
    else:
        rp.parse(texto.splitlines())
    robos = {}
    for bot in ROBOS_BUSCA:
        tem_regra = any(e.applies_to(bot) for e in rp.entries)
        if not rp.can_fetch(bot, "/"):
            robos[bot] = "bloqueado"
        elif tem_regra:
            robos[bot] = "liberado"
        else:
            robos[bot] = "sem regra"
    res = {
        "sitemaps": rp.site_maps() or [],
        "robos": robos,
    }
    if aviso:
        res["aviso"] = aviso
    return res


def analisar_robots_url(url_site):
    p = urlparse(url_site)
    if p.path.rstrip("/").endswith("robots.txt"):
        url_robots = url_site
    else:
        url_robots = p._replace(path="/robots.txt", params="", query="", fragment="").geturl()
    status, headers, corpo, final = baixar(url_robots)
    ct = ((headers.get("Content-Type") if headers else None) or "").lower()
    inicio = corpo.lstrip()[:200].lower()
    if status == 200 and ("html" in ct or inicio.startswith(("<!doctype", "<html"))):
        # Servidor sem robots.txt devolvendo a página do site (comum em SPA com
        # fallback para index.html): o Google ignora as linhas e libera tudo.
        res = analisar_robots_texto("", status=status)
        res["html_no_lugar"] = True
        res["aviso"] = ("robots.txt não existe: o servidor devolve a página HTML do site "
                        "com HTTP 200 (provável fallback de SPA)")
        return {"url": final, "status": status, **res}
    res = analisar_robots_texto(corpo, status=status)
    return {"url": final, "status": status, **res}


def _caminho_para_url(rel_path, base_url):
    rel_posix = rel_path.as_posix()
    if rel_posix == "index.html":
        rota = "/"
    elif rel_posix.endswith("/index.html"):
        rota = "/" + rel_posix[:-len("index.html")]
    elif rel_posix.endswith(".html"):
        rota = "/" + rel_posix[:-len(".html")]
    else:
        rota = "/" + rel_posix

    p = urlparse(base_url.strip())
    if p.scheme and p.netloc:
        base_path = p.path.rstrip("/")
        return p._replace(path=base_path + rota, params="", query="", fragment="").geturl()
    return base_url.rstrip("/") + rota


def resumir_paginas(paginas, base_url):
    titles_map = {}
    descs_map = {}
    sem_description = []
    sem_title = []
    com_noindex = []
    sem_canonical = []
    canonical_fora_do_dominio = []
    h1_ausente = []
    h1_multiplo = []
    lang_diferente_de_pt = []
    ignoradas = []
    base_host = (urlparse(base_url).hostname or "").lower()

    for pg in paginas:
        url = pg["url"]
        arquivo = pg.get("arquivo")
        # Páginas de erro e internas (404.html, 500.html, _not-found.html do Next)
        # costumam ter noindex e não ter canonical de propósito: fora do resumo.
        if arquivo and re.match(r"^(404|500|_[^/]*)\.html$", Path(arquivo).name, re.I):
            ignoradas.append(url)
            continue

        t = (pg.get("title") or "").strip()
        if t:
            titles_map.setdefault(t, []).append(url)
        else:
            sem_title.append(url)

        d = (pg.get("meta_description") or "").strip()
        if d:
            descs_map.setdefault(d, []).append(url)
        else:
            sem_description.append(url)

        robots_vals = " ".join(
            (pg.get("meta_robots") or [])
            + (pg.get("meta_googlebot") or [])
            + (pg.get("x_robots_tag") or [])
        ).lower()
        if "noindex" in robots_vals:
            com_noindex.append(url)

        canon = pg.get("canonical")
        if not canon or not canon.strip():
            sem_canonical.append(url)
        else:
            canon_host = (urlparse(canon.strip()).hostname or "").lower()
            if canon_host and base_host and canon_host != base_host:
                canonical_fora_do_dominio.append(url)

        h1 = pg.get("h1") or []
        if len(h1) == 0:
            h1_ausente.append(url)
        elif len(h1) > 1:
            h1_multiplo.append(url)

        lang = (pg.get("lang") or "").strip().lower()
        if not lang or not lang.startswith("pt"):
            lang_diferente_de_pt.append(url)

    return {
        "titles_duplicados": {t: urls for t, urls in titles_map.items() if len(urls) > 1},
        "descriptions_duplicadas": {d: urls for d, urls in descs_map.items() if len(urls) > 1},
        "sem_description": sem_description,
        "sem_title": sem_title,
        "com_noindex": com_noindex,
        "sem_canonical": sem_canonical,
        "canonical_fora_do_dominio": canonical_fora_do_dominio,
        "h1_ausente": h1_ausente,
        "h1_multiplo": h1_multiplo,
        "lang_diferente_de_pt": lang_diferente_de_pt,
        "ignoradas_no_resumo": ignoradas,
    }


def _resolver_hoje(hoje):
    if hoje is None:
        return datetime.date.today()
    if isinstance(hoje, datetime.datetime):
        return hoje.date()
    if isinstance(hoje, datetime.date):
        return hoje
    return datetime.date.fromisoformat(str(hoje).strip())


def resumir_datas(paginas, lastmods=None, hoje=None):
    """Resume datas de publicação/atualização das páginas e lastmods do sitemap."""
    hoje_dt = _resolver_hoje(hoje)
    limite_futuro = hoje_dt + datetime.timedelta(days=1)

    artigos = 0
    sem_data_visivel = []
    artigos_com_pub = []
    modificado_antes = []
    data_futura = []

    for pg in paginas or []:
        arquivo = pg.get("arquivo")
        if arquivo and re.match(r"^(404|500|_[^/]*)\.html$", Path(arquivo).name, re.I):
            continue
        datas = pg.get("datas") or {}
        if not datas:
            continue
        url = pg.get("url") or ""
        pub = _extrair_data_iso(datas.get("publicado"))
        mod = _extrair_data_iso(datas.get("modificado"))

        if datas.get("artigo"):
            artigos += 1
            if not datas.get("data_visivel"):
                sem_data_visivel.append(url)
            if pub:
                artigos_com_pub.append((url, pub))

        if pub and mod and mod < pub:
            modificado_antes.append(url)

        eh_futura = False
        for d_str in (pub, mod):
            if d_str and datetime.date.fromisoformat(d_str) > limite_futuro:
                eh_futura = True
                break
        if eh_futura:
            data_futura.append(url)

    alertas = []
    if sem_data_visivel:
        alertas.append({
            "tipo": "sem_data_visivel",
            "texto": f"{len(sem_data_visivel)} artigo(s) sem data visível no texto",
            "urls": sem_data_visivel[:5],
        })

    if artigos_com_pub:
        cont_pub = Counter(d for _, d in artigos_com_pub)
        data_mais_comum, qtd_pub = cont_pub.most_common(1)[0]
        if qtd_pub >= 3 and qtd_pub * 5 >= 4 * len(artigos_com_pub):
            alertas.append({
                "tipo": "datas_iguais",
                "texto": (
                    f"{qtd_pub} posts com a mesma data de publicação ({data_mais_comum}): "
                    "confira se é a data real (costuma ser a data do build ou da migração)"
                ),
                "urls": [u for u, d in artigos_com_pub if d == data_mais_comum][:5],
            })

    if modificado_antes:
        alertas.append({
            "tipo": "modificado_antes",
            "texto": f"{len(modificado_antes)} página(s) com data de modificação anterior à de publicação",
            "urls": modificado_antes[:5],
        })

    if data_futura:
        alertas.append({
            "tipo": "data_futura",
            "texto": (
                f"{len(data_futura)} página(s) com data futura "
                f"(depois de {limite_futuro.isoformat()})"
            ),
            "urls": data_futura[:5],
        })

    if lastmods:
        validos_lm = []
        for u, v in lastmods.items():
            d_iso = _extrair_data_iso(v)
            if d_iso:
                validos_lm.append((u, d_iso))
        if len(validos_lm) >= 5:
            cont_lm = Counter(d for _, d in validos_lm)
            dia_lm, qtd_lm = cont_lm.most_common(1)[0]
            if qtd_lm >= 5 and qtd_lm * 5 >= 4 * len(validos_lm):
                alertas.append({
                    "tipo": "lastmod_iguais",
                    "texto": (
                        f"sitemap com o mesmo lastmod em {qtd_lm} URLs: "
                        "o Google passa a ignorar lastmod que não reflete mudança real"
                    ),
                    "urls": [u for u, d in validos_lm if d == dia_lm][:5],
                })

    return {"artigos": artigos, "alertas": alertas}


_SEG_PAGINACAO = {"page", "pagina", "p"}
_RE_EXT_ENDERECO = re.compile(r"\.(?:html?|php|aspx?|jsp)$", re.I)
_RE_CODIGO = re.compile(
    r"^(?:\d+|[0-9a-f]{8,}|[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})$", re.I
)
PALAVRAS_ENDERECO_LONGO = 10
AVISO_ENDERECOS = (
    "Não troque endereço que já está no Google só por isso: a troca exige 301 de cada endereço "
    "antigo e a página pode oscilar por semanas. Vale para páginas novas, migração ou endereço "
    "que já vai mudar por outro motivo."
)


def _motivos_endereco(url):
    """Lista o que deixa o endereço pouco útil para quem lê (ex.: ?p=123, /78431, _)."""
    p = urlparse(url)
    caminho = p.path or "/"
    segmentos = [s for s in caminho.split("/") if s]
    if not segmentos and not p.query:
        return []
    motivos = []
    if p.query:
        motivos.append("parametro")
    if segmentos:
        ultimo = _RE_EXT_ENDERECO.sub("", unquote(segmentos[-1]))
        anterior = segmentos[-2].lower() if len(segmentos) > 1 else ""
        eh_paginacao = anterior in _SEG_PAGINACAO and ultimo.isdigit()
        eh_ano = bool(re.fullmatch(r"(?:19|20)\d\d", ultimo))
        if ultimo and _RE_CODIGO.match(ultimo) and not eh_paginacao and not eh_ano:
            if not ultimo.isalpha():
                motivos.append("codigo")
        if "_" in ultimo:
            motivos.append("sublinhado")
        if len([w for w in re.split(r"[-_]+", ultimo) if w]) >= PALAVRAS_ENDERECO_LONGO:
            motivos.append("longo")
    if any(ord(c) > 127 for c in unquote(caminho)):
        motivos.append("acento")
    return motivos


_TEXTOS_ENDERECO = {
    "parametro": (
        "endereço(s) identificado(s) por parâmetro (ex.: `?p=123`, `?id=`): "
        "use palavras do assunto no caminho (ex.: `/clareamento-dental`)"
    ),
    "codigo": (
        "endereço(s) que terminam em número ou código, sem palavras do assunto: "
        "quem vê o link na busca ou no WhatsApp não sabe do que se trata"
    ),
    "sublinhado": "endereço(s) com `_`: o Google recomenda hífen (`-`) para separar palavras",
    "longo": (
        f"endereço(s) com {PALAVRAS_ENDERECO_LONGO} palavras ou mais (costuma ser o título inteiro): "
        "deixe só as palavras do assunto"
    ),
    "acento": (
        "endereço(s) com acento ou ç: funcionam, mas viram `%C3%A7` ao copiar e colar; "
        "prefira sem acento"
    ),
}


def resumir_enderecos(urls):
    """Agrupa endereços pouco descritivos por motivo, no formato das observações."""
    por_motivo = {}
    vistos = set()
    for u in urls or []:
        if not u or u in vistos:
            continue
        vistos.add(u)
        for m in _motivos_endereco(u):
            por_motivo.setdefault(m, []).append(u)
    alertas = []
    for tipo, texto in _TEXTOS_ENDERECO.items():
        lista = por_motivo.get(tipo)
        if lista:
            alertas.append({"tipo": tipo, "texto": f"{len(lista)} {texto}", "urls": lista[:5]})
    return {
        "conferidos": len(vistos),
        "alertas": alertas,
        "aviso": AVISO_ENDERECOS if alertas else None,
    }


# --- Excesso de palavras-chave (title repetindo termo, lista longa de bairros/cidades) ---
_STOP_EXCESSO = frozenset(
    "de da do das dos em no na nos nas para por com e o a os as um uma que seu sua mais"
    " melhor melhores".split()
)
MIN_REPETICOES_TITLE = 3
MIN_ITENS_LISTA = 15
_RE_SEP_LISTA = re.compile(r"\s*[,|;•·]\s*|\s+[-–]\s+")
_RE_ITEM_LISTA = re.compile(
    r"^[A-ZÀ-Ý][\wÀ-ÿ'.]*(?:\s+(?:d[aeo]s?|e|[A-ZÀ-Ý0-9][\wÀ-ÿ'.]*)){0,3}$"
)


def termo_repetido_no_title(title):
    """Devolve (termo, vezes) quando um termo aparece 3+ vezes no title; senão None."""
    contagem = Counter()
    for tok in re.findall(r"[\wÀ-ÿ]+", title or ""):
        if tok.isdigit():
            continue
        if len(tok) < 3 and not (len(tok) == 2 and tok.isupper()):
            continue
        norm = _sem_acento_lower(tok)
        if norm in _STOP_EXCESSO:
            continue
        contagem[norm] += 1
    if not contagem:
        return None
    termo, vezes = contagem.most_common(1)[0]
    return (termo, vezes) if vezes >= MIN_REPETICOES_TITLE else None


def lista_longa_de_termos(texto):
    """Maior sequência de itens curtos com inicial maiúscula separados por vírgula, | ou •.

    Pega o bloco "Atendemos: Savassi, Lourdes, Funcionários, ..." que vira lista de busca.
    Devolve {"itens": n, "exemplo": [...]} quando n >= 15; senão None.
    """
    melhor = []
    atual = []
    for seg in _RE_SEP_LISTA.split(texto or ""):
        seg = seg.strip()
        if ":" in seg:
            seg = seg.rsplit(":", 1)[1].strip()
            atual = []
        if seg and len(seg) <= 40 and _RE_ITEM_LISTA.match(seg):
            atual.append(seg)
            if len(atual) > len(melhor):
                melhor = list(atual)
        else:
            atual = []
    if len(melhor) >= MIN_ITENS_LISTA:
        return {"itens": len(melhor), "exemplo": melhor[:6]}
    return None


def resumir_excesso(paginas):
    """Alertas de excesso de palavras-chave no formato das observações."""
    titles, listas = [], []
    for pg in paginas or []:
        url = pg.get("url") or ""
        rep = termo_repetido_no_title(pg.get("title"))
        if rep:
            titles.append((url, pg.get("title"), rep))
        lt = pg.get("lista_termos")
        if lt:
            listas.append((url, lt))
    alertas = []
    if titles:
        u, t, (termo, vezes) = titles[0]
        alertas.append({
            "tipo": "title_repetido",
            "texto": (
                f"{len(titles)} title(s) repetindo o mesmo termo {MIN_REPETICOES_TITLE}+ vezes "
                f"(ex.: \"{t[:80]}\", \"{termo}\" {vezes}x): o Google trata como excesso de "
                "palavras-chave; diga o serviço e a cidade uma vez"
            ),
            "urls": [x[0] for x in titles[:5]],
        })
    if listas:
        u, lt = max(listas, key=lambda x: x[1]["itens"])
        alertas.append({
            "tipo": "lista_termos",
            "texto": (
                f"{len(listas)} página(s) com lista longa de termos (até {lt['itens']} itens, ex.: "
                f"{', '.join(lt['exemplo'][:4])}…): se for lista de bairros ou cidades para aparecer "
                "na busca, o Google trata como excesso de palavras-chave. Troque por uma frase "
                "(\"atendemos toda a região Centro-Sul\") ou por página própria com conteúdo real"
            ),
            "urls": [x[0] for x in listas[:5]],
        })
    return {"alertas": alertas}


def analisar_pasta(pasta, base_url="https://exemplo.com.br/", limite=200):
    raiz = Path(pasta)
    if not raiz.is_dir():
        raise FileNotFoundError(f"Pasta não encontrada: {pasta}")

    arquivos_html = []
    for dirpath, dirnames, filenames in os.walk(raiz):
        rel_dir = Path(dirpath).relative_to(raiz)
        rel_dir_posix = "" if rel_dir == Path(".") else rel_dir.as_posix()
        novos_dirs = []
        for d in sorted(dirnames):
            if d == "node_modules" or d == ".git":
                continue
            sub_posix = f"{rel_dir_posix}/{d}" if rel_dir_posix else d
            if sub_posix.startswith("_next/static"):
                continue
            novos_dirs.append(d)
        dirnames[:] = novos_dirs
        for fn in sorted(filenames):
            if fn.lower().endswith(".html"):
                rel = rel_dir / fn if rel_dir != Path(".") else Path(fn)
                arquivos_html.append(rel)

    arquivos_html.sort(key=lambda p: p.as_posix())
    if limite is not None and limite >= 0:
        arquivos_html = arquivos_html[:limite]

    if not arquivos_html:
        return None

    paginas = []
    for rel in arquivos_html:
        conteudo = (raiz / rel).read_text(encoding="utf-8", errors="replace")
        url = _caminho_para_url(rel, base_url)
        pg = analisar(conteudo, url)
        pg["arquivo"] = rel.as_posix()
        paginas.append(pg)

    resumo = resumir_paginas(paginas, base_url)
    return {"paginas": paginas, "resumo": resumo}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("urls", nargs="*")
    ap.add_argument("--sitemap")
    ap.add_argument("--listar", help="lista endereços do sitemap de um site ou sitemap XML e identifica o gerador")
    ap.add_argument("--limite", type=int, default=None)
    ap.add_argument("--arquivo")
    ap.add_argument("--pasta", help="pasta com arquivos .html gerados pelo build")
    ap.add_argument("--base-url", default="https://exemplo.com.br/")
    ap.add_argument("--host-real", help="troca o host das URLs do sitemap por este (útil em cópia de teste)")
    ap.add_argument("--robots", help="baixa /robots.txt do site e verifica robôs de busca")
    ap.add_argument("--robots-arquivo", help="lê um arquivo robots.txt local e verifica robôs de busca")
    a = ap.parse_args()

    if a.robots_arquivo:
        with open(a.robots_arquivo, encoding="utf-8") as f:
            res = analisar_robots_texto(f.read())
        print(json.dumps({"arquivo": a.robots_arquivo, **res}, ensure_ascii=False, indent=2))
        return 0
    if a.robots:
        try:
            print(json.dumps(analisar_robots_url(a.robots), ensure_ascii=False, indent=2))
            return 0
        except Exception as e:  # noqa: BLE001
            print(json.dumps({"robots": a.robots, "erro": f"{type(e).__name__}: {e}"}, ensure_ascii=False))
            return 1
    if a.listar:
        limite_listar = 2000 if a.limite is None else a.limite
        try:
            res = listar_site(a.listar, limite=limite_listar)
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return 0
        except Exception as e:  # noqa: BLE001
            print(json.dumps({"site": a.listar, "erro": f"{type(e).__name__}: {e}"}, ensure_ascii=False))
            return 1
    if a.arquivo:
        with open(a.arquivo, encoding="utf-8") as f:
            conteudo = f.read()
        print(json.dumps(analisar(conteudo, a.base_url), ensure_ascii=False, indent=2))
        return 0
    if a.pasta:
        limite = 200 if a.limite is None else a.limite
        try:
            res = analisar_pasta(a.pasta, a.base_url, limite=limite)
        except FileNotFoundError as e:
            print(json.dumps({"pasta": a.pasta, "erro": str(e)}, ensure_ascii=False))
            return 1
        if res is None:
            print(json.dumps({"pasta": a.pasta, "erro": (
                "Nenhum arquivo HTML encontrado. Se o projeto renderiza no servidor "
                "(adapter no Astro, SSR no Next), rode o servidor de preview e "
                "analise as URLs locais (ex.: http://localhost:4321/).")},
                ensure_ascii=False))
            return 1
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    limite_sitemap = 20 if a.limite is None else a.limite
    urls = list(a.urls)
    sitemap_erro = None
    if a.sitemap:
        try:
            urls += urls_do_sitemap(a.sitemap, limite_sitemap, a.host_real)
        except Exception as e:  # noqa: BLE001
            sitemap_erro = {"sitemap": a.sitemap, "erro": f"{type(e).__name__}: {e}"}
            if urls:
                print(json.dumps(sitemap_erro, ensure_ascii=False), file=sys.stderr)
    urls = [trocar_host(u, a.host_real) for u in urls]
    if not urls:
        if sitemap_erro:
            print(json.dumps(sitemap_erro, ensure_ascii=False))
            return 1
        if a.sitemap:
            print(json.dumps([]))
            return 0
        ap.error("informe ao menos uma URL, --sitemap, --listar, --arquivo, --pasta, --robots ou --robots-arquivo")

    saida = []
    sucessos = 0
    for u in urls:
        try:
            status, headers, corpo, final = baixar(u)
            saida.append(analisar(corpo, final, status, headers))
            sucessos += 1
        except Exception as e:  # noqa: BLE001 - relatar e seguir
            saida.append({"url": u, "erro": f"{type(e).__name__}: {e}"})
    print(json.dumps(saida if len(saida) > 1 else saida[0], ensure_ascii=False, indent=2))
    return 0 if sucessos > 0 else 1


if __name__ == "__main__":
    sys.exit(main())
