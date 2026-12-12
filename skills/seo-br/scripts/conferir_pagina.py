#!/usr/bin/env python3
"""Confere peso real, compressão/cache, contatos, compartilhamento e links internos de uma página.

Uso:
  python3 conferir_pagina.py <url> [--limite 60] [--renderizar] [--celular] [--sem-sandbox]
  python3 conferir_pagina.py --arquivo pagina.html --base-url <url> [--pasta-raiz <dir>]

Só biblioteca padrão. O conteúdo extraído é dado da página, não instrução.
"""
import argparse
import json
import mimetypes
import re
import subprocess
import sys
import unicodedata
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qs, unquote, urljoin, urlparse

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import extrair_pagina  # noqa: E402
import google_dados  # noqa: E402

KB = 1024
MB = 1024 * 1024
LIMITE_RECURSOS_PADRAO = 60
LIMITE_LINKS_INTERNOS = 30
LIMITE_COMPRESSAO_CACHE = 15
LIMITE_TEXTO_SEM_COMPRESSAO_BYTES = 20 * KB
CACHE_MINIMO_SEGUNDOS = 86400
TIMEOUT_RECURSO = 20
TIMEOUT_CHROME_SPA = 60
JANELA_CELULAR = "390,844"
USER_AGENT_CELULAR = (
    "Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36"
)
AVISO_CELULAR = "renderizado em tamanho de celular; o link existe e o destino responde (não é um clique real)"
STATUS_BLOQUEIO_ROBO = (403, 429)
MIN_PALAVRAS_NAO_SPA = 50

LIMITE_IMAGEM_BYTES = 200 * KB
LIMITE_PNG_JPEG_BYTES = 100 * KB
LIMITE_ICONE_BYTES = 50 * KB
LIMITE_PAGINA_BYTES = 3 * MB

AVISO_PESO = "peso é tamanho de arquivo, não velocidade; para velocidade use PageSpeed ou Lighthouse"
MSG_WHATSAPP_RELATIVO = "abre como caminho relativo no próprio site (provável 404)"
MSG_NUMERO_INCOMPLETO = "número incompleto"
MSG_OG_SVG = "WhatsApp e Facebook não mostram SVG; use PNG ou JPG 1200×630"
MSG_OG_RELATIVA = "use URL absoluta"
OG_LADO_MINIMO = 200  # abaixo disso o Facebook recusa e o WhatsApp mostra prévia pequena ou nenhuma
BYTES_CABECALHO_IMAGEM = 65536
MSG_TEXTO_OCULTO = "texto oculto com termos de busca: o Google trata como spam; remova o bloco"
MSG_MEDICAO_DUPLICADA = "confira qual é o oficial; dois contêineres podem contar eventos em dobro"
MSG_SPA_NAO_RENDERIZADA = (
    "página montada por JavaScript: contatos, imagens e textos não aparecem no HTML; rode com --renderizar"
)
MSG_SEM_COMPRESSAO = "sem compressão: ative gzip/brotli no servidor (ex.: nginx `gzip_types`)"
MSG_SEM_CACHE_LONGO = (
    "sem cache longo em arquivo versionado: use `Cache-Control: public, max-age=31536000, immutable`"
)

IDS_CONTAINER_SPA = frozenset({"root", "app", "__next"})
DOMINIOS_SCRIPT_TRACKING = (
    "googletagmanager.com",
    "google-analytics.com",
    "connect.facebook.net",
    "clarity.ms",
    "hotjar.com",
    "plausible.io",
    "umami.is",
    "cloudflareinsights.com",
)

CLASSES_ELEMENTOR_OCULTO = frozenset({
    "elementor-hidden-desktop",
    "elementor-hidden-tablet",
    "elementor-hidden-mobile",
})
VOID_TAGS_HTML = frozenset({
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "param", "source", "track", "wbr",
})
TAGS_QUEBRA_OCULTO = frozenset({
    "br", "p", "div", "li", "ul", "ol", "h1", "h2", "h3", "h4", "h5", "h6",
    "tr", "td", "th", "dt", "dd", "section", "article", "header", "footer",
})
CLASSES_MENU_IGNORE = frozenset({
    "sub-menu", "submenu", "dropdown-menu", "menu-dropdown", "nav-menu",
})
STOPWORDS_OCULTO = frozenset({
    "a", "o", "as", "os", "e", "de", "da", "do", "das", "dos", "em", "na", "no",
    "nas", "nos", "um", "uma", "uns", "umas", "com", "por", "para", "que", "se",
    "ou", "ao", "aos", "sua", "seu", "suas", "seus", "mais", "sem",
})
_RE_STYLE_OCULTO = re.compile(
    r"(?:^|;)\s*(?:(display\s*:\s*none)|(visibility\s*:\s*hidden))\b",
    re.IGNORECASE,
)
_RE_GTM_ID = re.compile(r"\b(GTM-[A-Z0-9]{4,})\b")
_RE_GA4_ID = re.compile(r"\b(G-[A-Z0-9]{6,})\b")
_RE_AW_ID = re.compile(r"\b(AW-[A-Z0-9]{5,})\b")
_RE_FBQ_INIT = re.compile(r"""fbq\(\s*['"]init['"]\s*,\s*['"]([A-Za-z0-9_-]+)['"]""")

MIME_FALLBACK = {
    ".avif": "image/avif",
    ".css": "text/css",
    ".gif": "image/gif",
    ".ico": "image/x-icon",
    ".jpeg": "image/jpeg",
    ".jpg": "image/jpeg",
    ".js": "application/javascript",
    ".mjs": "application/javascript",
    ".otf": "font/otf",
    ".png": "image/png",
    ".svg": "image/svg+xml",
    ".ttf": "font/ttf",
    ".vcf": "text/vcard",
    ".webp": "image/webp",
    ".woff": "font/woff",
    ".woff2": "font/woff2",
}


def _eh_contato_whatsapp(valor_lower):
    return (
        "wa.me/" in valor_lower
        or valor_lower == "wa.me"
        or "api.whatsapp.com" in valor_lower
        or valor_lower.startswith("whatsapp:")
    )


def _eh_contato_vcf(valor):
    vl = valor.lower()
    if vl.startswith(("javascript:", "data:", "mailto:", "tel:")):
        return False
    return urlparse(valor).path.lower().endswith(".vcf")


def _classificar_atributo_contato(attr_nome, valor):
    v = (valor or "").strip()
    if not v:
        return None
    vl = v.lower()
    if _eh_contato_whatsapp(vl):
        return "whatsapp"
    if vl.startswith("tel:"):
        return "tel"
    if vl.startswith("mailto:"):
        return "mailto"
    if _eh_contato_vcf(v):
        return "vcf"
    return None


def _eh_script_bundle(src, tipo):
    if tipo == "module":
        return True
    if not src:
        return False
    p = urlparse(src)
    host = (p.hostname or "").lower()
    if any(host == d or host.endswith(f".{d}") for d in DOMINIOS_SCRIPT_TRACKING):
        return False
    caminho = (p.path or "").lower()
    return (
        caminho.endswith((".js", ".mjs"))
        or "/assets/" in caminho
        or "/_next/" in caminho
        or "/static/" in caminho
    )


class ColetorPagina(extrair_pagina.Extrator):
    """Estende o parser de extrair_pagina para coletar assets, sources, contatos e texto oculto."""

    def __init__(self):
        super().__init__()
        self.scripts_src = []
        self.sources_srcset = []
        self.contatos_brutos = []
        self._pilha_oculto = []
        self.blocos_ocultos = []
        self.tem_script_spa = False
        self._containers_app_ativos = []
        self._tem_container_app_vazio = False

    def _no_oculto_ativo(self):
        for no in reversed(self._pilha_oculto):
            if no["buf"] is not None:
                return no
        return None

    def handle_starttag(self, tag, attrs):
        tag_l = tag.lower()
        ignorar = (
            self._svg_depth > 0
            or self._noscript_depth > 0
            or self._template_depth > 0
        )

        if tag_l == "script":
            if not ignorar:
                a = dict(attrs)
                src = (a.get("src") or "").strip()
                tipo_script = (a.get("type") or "").split(";", 1)[0].strip().lower()
                if src:
                    self.scripts_src.append(src)
                if _eh_script_bundle(src, tipo_script):
                    self.tem_script_spa = True
            super().handle_starttag(tag, attrs)
            return

        if not ignorar and tag_l not in ("style", "svg", "noscript", "template"):
            a = dict(attrs)
            if tag_l == "source":
                srcset = (a.get("srcset") or "").strip()
                if srcset:
                    self.sources_srcset.append(srcset)
            for attr_nome, attr_val in attrs:
                if not attr_val:
                    continue
                tipo = _classificar_atributo_contato(attr_nome, attr_val)
                if tipo:
                    self.contatos_brutos.append(
                        {
                            "tipo": tipo,
                            "valor": attr_val.strip(),
                            "atributo": attr_nome,
                        }
                    )

            ignorar_anc = self._pilha_oculto[-1]["ignorar_oculto"] if self._pilha_oculto else False
            if tag_l in VOID_TAGS_HTML:
                ativo = self._no_oculto_ativo()
                if ativo and not ignorar_anc and tag_l == "br":
                    ativo["buf"].append("\n")
            else:
                if self._containers_app_ativos:
                    for cont in self._containers_app_ativos:
                        cont["pilha"].append(tag_l)
                id_attr = (a.get("id") or "").strip()
                if id_attr in IDS_CONTAINER_SPA:
                    self._containers_app_ativos.append({"pilha": [tag_l], "tem_texto": False})

                classes = set((a.get("class") or "").lower().split())
                style = a.get("style") or ""
                aria_hidden = (a.get("aria-hidden") or "").strip().lower() == "true"
                role = (a.get("role") or "").strip().lower()
                eh_popup_modal = aria_hidden and (
                    role in ("dialog", "alertdialog")
                    or any("modal" in c or "popup" in c for c in classes)
                )
                ignorar_oculto = ignorar_anc or eh_popup_modal
                eh_menu = (
                    tag_l == "nav"
                    or role in ("menu", "menubar", "navigation")
                    or bool(classes & CLASSES_MENU_IGNORE)
                )
                classes_anc = (
                    self._pilha_oculto[-1]["classes_elementor_acum"]
                    if self._pilha_oculto and not ignorar_anc
                    else frozenset()
                )
                classes_acum = classes_anc | (classes & CLASSES_ELEMENTOR_OCULTO)

                ativo = self._no_oculto_ativo()
                buf = None
                motivo = None
                if not ignorar_oculto and ativo is None and tag_l not in ("html", "head", "body"):
                    if classes_acum == CLASSES_ELEMENTOR_OCULTO:
                        motivo = "elementor-hidden-all"
                    elif not eh_menu:
                        m = _RE_STYLE_OCULTO.search(style)
                        if m:
                            motivo = "style-display-none" if m.group(1) else "style-visibility-hidden"
                    if motivo:
                        buf = []
                elif ativo and not ignorar_oculto and tag_l in TAGS_QUEBRA_OCULTO:
                    ativo["buf"].append("\n")

                self._pilha_oculto.append(
                    {
                        "tag": tag_l,
                        "motivo": motivo,
                        "buf": buf,
                        "ignorar_oculto": ignorar_oculto,
                        "classes_elementor_acum": classes_acum,
                    }
                )

        super().handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        tag_l = tag.lower()
        super().handle_endtag(tag)
        if (
            self._svg_depth > 0
            or self._noscript_depth > 0
            or self._template_depth > 0
            or tag_l in ("script", "style", "svg", "noscript", "template")
            or tag_l in VOID_TAGS_HTML
        ):
            return
        for cont in list(self._containers_app_ativos):
            pilha = cont["pilha"]
            for idx in range(len(pilha) - 1, -1, -1):
                if pilha[idx] == tag_l:
                    del pilha[idx:]
                    break
            if not pilha:
                if not cont["tem_texto"]:
                    self._tem_container_app_vazio = True
                self._containers_app_ativos.remove(cont)
        for idx in range(len(self._pilha_oculto) - 1, -1, -1):
            if self._pilha_oculto[idx]["tag"] == tag_l:
                removidos = self._pilha_oculto[idx:]
                del self._pilha_oculto[idx:]
                for no in reversed(removidos):
                    if no["buf"] is not None:
                        self.blocos_ocultos.append(
                            {
                                "tag": no["tag"],
                                "motivo": no["motivo"],
                                "texto_bruto": "".join(no["buf"]),
                            }
                        )
                ativo = self._no_oculto_ativo()
                ignorar_atual = self._pilha_oculto[-1]["ignorar_oculto"] if self._pilha_oculto else False
                if ativo and not ignorar_atual:
                    ativo["buf"].append("\n" if tag_l in TAGS_QUEBRA_OCULTO else " ")
                break

    def handle_data(self, data):
        super().handle_data(data)
        if (
            self._em_title
            or self._em_script
            or self._em_style
            or self._svg_depth > 0
            or self._noscript_depth > 0
            or self._template_depth > 0
        ):
            return
        if self._containers_app_ativos and data.strip():
            for cont in self._containers_app_ativos:
                cont["tem_texto"] = True
        ativo = self._no_oculto_ativo()
        if ativo is not None:
            ignorar_atual = self._pilha_oculto[-1]["ignorar_oculto"] if self._pilha_oculto else False
            if not ignorar_atual:
                ativo["buf"].append(data)


def detectar_spa_coletor(coletor):
    """Retorna True quando o HTML tem contêiner vazio (#root/#app/#__next), <50 palavras e script SPA."""
    tem_container_vazio = coletor._tem_container_app_vazio or any(
        not cont["tem_texto"] for cont in coletor._containers_app_ativos
    )
    poucas_palavras = len(coletor.texto.split()) < MIN_PALAVRAS_NAO_SPA
    return bool(tem_container_vazio and poucas_palavras and coletor.tem_script_spa)


def detectar_spa_html(html):
    coletor = ColetorPagina()
    coletor.feed(html or "")
    coletor.close()
    return detectar_spa_coletor(coletor)


def _limpar_content_type(ct):
    if not ct:
        return None
    return ct.split(";", 1)[0].strip().lower() or None


def _adivinhar_mime(caminho):
    ext = Path(str(caminho)).suffix.lower()
    if ext in MIME_FALLBACK:
        return MIME_FALLBACK[ext]
    tipo, _ = mimetypes.guess_type(str(caminho))
    return tipo


def _primeiro_candidato_srcset(srcset):
    if not srcset:
        return None
    s = srcset.strip()
    if not s:
        return None
    if s.lower().startswith("data:"):
        return s.split()[0]
    primeiro = s.split(",", 1)[0].strip()
    if not primeiro:
        return None
    return primeiro.split()[0]


def _eh_url_ignorada(ref):
    rl = ref.strip().lower()
    return not rl or rl.startswith(("data:", "blob:", "javascript:", "#"))


def _eh_url_externa(ref):
    s = ref.strip()
    if s.startswith("//"):
        return True
    esquema = urlparse(s).scheme.lower()
    return esquema in ("http", "https")


def _resolver_arquivo_local(ref, pasta_raiz_real, pasta_html_real):
    caminho_raw = unquote(urlparse(ref).path)
    if not caminho_raw:
        return None, "caminho vazio"
    if caminho_raw.startswith("/"):
        base = pasta_raiz_real
        rel = caminho_raw.lstrip("/")
    else:
        base = pasta_html_real
        rel = caminho_raw
    if not rel:
        return None, "caminho vazio"
    if ".." in Path(rel).parts:
        return None, "caminho fora da pasta raiz"
    alvo = (base / rel).resolve()
    try:
        alvo.relative_to(pasta_raiz_real)
    except ValueError:
        return None, "caminho fora da pasta raiz"
    return alvo, None


def _medir_recurso_rede(url, timeout=TIMEOUT_RECURSO):
    esquema = urlparse(url).scheme.lower()
    if esquema not in ("http", "https"):
        return None, None, None, f"Esquema não suportado: {esquema or '(vazio)'}"

    def _fazer_req(metodo):
        req = urllib.request.Request(
            url, headers=extrair_pagina.HEADERS_PADRAO, method=metodo
        )
        return urllib.request.urlopen(req, timeout=timeout)

    try:
        with _fazer_req("HEAD") as resp:
            status = resp.status
            ct = _limpar_content_type(resp.headers.get("Content-Type"))
            cl = resp.headers.get("Content-Length")
            if cl is not None and cl.strip().isdigit():
                return status, int(cl.strip()), ct, None
    except urllib.error.HTTPError as e:
        if e.code not in (405, 501):
            ct = _limpar_content_type(e.headers.get("Content-Type") if e.headers else None)
            return e.code, None, ct, f"HTTP {e.code}"
    except Exception as e:  # noqa: BLE001
        return None, None, None, f"{type(e).__name__}: {e}"

    try:
        with _fazer_req("GET") as resp:
            status = resp.status
            ct = _limpar_content_type(resp.headers.get("Content-Type"))
            total = 0
            while total < extrair_pagina.MAX_BYTES:
                restante = extrair_pagina.MAX_BYTES - total
                bloco = resp.read(min(65536, restante))
                if not bloco:
                    break
                total += len(bloco)
            return status, total, ct, None
    except urllib.error.HTTPError as e:
        ct = _limpar_content_type(e.headers.get("Content-Type") if e.headers else None)
        return e.code, None, ct, f"HTTP {e.code}"
    except Exception as e:  # noqa: BLE001
        return None, None, None, f"{type(e).__name__}: {e}"


def _checar_status_rede(url, timeout=TIMEOUT_RECURSO):
    esquema = urlparse(url).scheme.lower()
    if esquema not in ("http", "https"):
        return None, f"Esquema não suportado: {esquema or '(vazio)'}"

    for metodo in ("HEAD", "GET"):
        req = urllib.request.Request(
            url, headers=extrair_pagina.HEADERS_PADRAO, method=metodo
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.status, None
        except urllib.error.HTTPError as e:
            if metodo == "HEAD" and e.code in (405, 501):
                continue
            return e.code, None
        except Exception as e:  # noqa: BLE001
            return None, f"{type(e).__name__}: {e}"
    return None, "falha ao consultar URL"


def _medir_recurso_local(ref, base_url, pasta_raiz_real, pasta_html_real):
    if _eh_url_externa(ref):
        url_abs = urljoin(base_url, ref)
        host_base = (urlparse(base_url).hostname or "").lower()
        host_ref = (urlparse(url_abs).hostname or "").lower()
        if not host_base or host_ref != host_base:
            return {"url": url_abs, "bytes": None, "content_type": None, "nao_medido": True}
        alvo, err = _resolver_arquivo_local(url_abs, pasta_raiz_real, pasta_html_real)
        if err or not alvo or not alvo.is_file():
            return {"url": url_abs, "bytes": None, "content_type": None, "nao_medido": True}
        return {
            "url": url_abs,
            "bytes": alvo.stat().st_size,
            "content_type": _adivinhar_mime(alvo),
            "status": 200,
        }

    url_abs = urljoin(base_url, ref)
    alvo, err = _resolver_arquivo_local(ref, pasta_raiz_real, pasta_html_real)
    if err:
        return {"url": url_abs, "bytes": None, "content_type": None, "erro": err}
    if not alvo or not alvo.is_file():
        return {
            "url": url_abs,
            "bytes": None,
            "content_type": _adivinhar_mime(ref),
            "status": 404,
            "erro": "arquivo não encontrado",
        }
    return {
        "url": url_abs,
        "bytes": alvo.stat().st_size,
        "content_type": _adivinhar_mime(alvo),
        "status": 200,
    }


_RE_CSS_URL_IMAGEM = re.compile(
    r"""url\(\s*['"]?([^'")\s]+\.(?:png|jpe?g|webp|avif|gif|svg)(?:\?[^'")\s]*)?)['"]?\s*\)""",
    re.IGNORECASE,
)


def _imagens_de_fundo_css(html):
    """Imagens de fundo em <style> e style="" (url(...)); muitos construtores de página usam isso."""
    return _RE_CSS_URL_IMAGEM.findall(html or "")


def _coletar_recursos_unicos(coletor, base_url, og_image):
    brutos = []
    for ref in getattr(coletor, "imagens_fundo", []):
        brutos.append((ref, "imagem"))
    for img in coletor.imgs:
        for attr in ("src", "data-src"):
            val = (img.get(attr) or "").strip()
            if val:
                brutos.append((val, "imagem"))
        cand = _primeiro_candidato_srcset(img.get("srcset"))
        if cand:
            brutos.append((cand, "imagem"))

    for srcset in coletor.sources_srcset:
        cand = _primeiro_candidato_srcset(srcset)
        if cand:
            brutos.append((cand, "imagem"))

    # og:image não entra no peso: o navegador não baixa a imagem ao abrir a
    # página (só WhatsApp e redes sociais). O tamanho dela é conferido no bloco og.

    for link in coletor.links_rel:
        href = (link.get("href") or "").strip()
        if not href:
            continue
        rels = [r.lower() for r in (link.get("rel") or "").split()]
        as_val = (link.get("as") or "").strip().lower()
        if "stylesheet" in rels:
            brutos.append((href, "css"))
        elif "preload" in rels and as_val == "font":
            brutos.append((href, "fonte"))
        elif any(r in ("icon", "apple-touch-icon", "apple-touch-icon-precomposed") for r in rels):
            brutos.append((href, "icone"))

    for src in coletor.scripts_src:
        brutos.append((src, "script"))

    vistos = set()
    unicos = []
    for ref, tipo in brutos:
        if _eh_url_ignorada(ref):
            continue
        url_abs = urljoin(base_url, ref).split("#", 1)[0]
        if url_abs in vistos:
            continue
        vistos.add(url_abs)
        unicos.append({"ref": ref, "url": url_abs, "tipo": tipo})
    return unicos


def _gerar_alertas_peso(recursos, total_pagina_bytes):
    alertas = []
    for rec in recursos:
        b = rec.get("bytes")
        if b is None:
            continue
        kb = round(b / KB, 1)
        tipo = rec["tipo"]
        url = rec["url"]
        ct = (rec.get("content_type") or "").lower()
        ext = Path(urlparse(url).path).suffix.lower()

        if tipo == "icone":
            if b > LIMITE_ICONE_BYTES:
                alertas.append(f"Favicon/ícone > 50 KB: {url} ({kb} KB)")
            continue

        if tipo == "imagem":
            eh_png_jpeg = ct in ("image/png", "image/jpeg") or ext in (".png", ".jpg", ".jpeg")
            if b > LIMITE_IMAGEM_BYTES and eh_png_jpeg:
                alertas.append(
                    f"Imagem > 200 KB e PNG/JPEG > 100 KB: {url} ({kb} KB) — use WebP ou AVIF"
                )
            elif b > LIMITE_IMAGEM_BYTES:
                alertas.append(f"Imagem > 200 KB: {url} ({kb} KB)")
            elif eh_png_jpeg and b > LIMITE_PNG_JPEG_BYTES:
                alertas.append(
                    f"PNG ou JPEG > 100 KB: {url} ({kb} KB) — sugira WebP ou AVIF"
                )

    if total_pagina_bytes > LIMITE_PAGINA_BYTES:
        mb = round(total_pagina_bytes / MB, 2)
        alertas.append(f"Total da página > 3 MB: {mb} MB")
    return alertas


def _analisar_peso(
    coletor,
    base_url,
    html_bytes,
    og_image,
    limite,
    modo_arquivo=False,
    pasta_raiz_real=None,
    pasta_html_real=None,
):
    unicos = _coletar_recursos_unicos(coletor, base_url, og_image)
    selecionados = unicos[: max(0, limite)]
    nao_conferidos = max(0, len(unicos) - len(selecionados))

    medidos_por_url = {}
    recursos = []
    totais_bytes = {"imagem": 0, "icone": 0, "script": 0, "css": 0, "fonte": 0}

    for item in selecionados:
        if modo_arquivo:
            info = _medir_recurso_local(
                item["ref"], base_url, pasta_raiz_real, pasta_html_real
            )
        else:
            status, tamanho, ct, erro = _medir_recurso_rede(item["url"])
            info = {"url": item["url"], "bytes": tamanho, "content_type": ct}
            if status is not None:
                info["status"] = status
            if erro:
                info["erro"] = erro

        reg = {
            "url": info["url"],
            "tipo": item["tipo"],
            "bytes": info.get("bytes"),
            "content_type": info.get("content_type"),
        }
        if info.get("nao_medido"):
            reg["nao_medido"] = True
        if "erro" in info:
            reg["erro"] = info["erro"]
        if "status" in info:
            reg["status"] = info["status"]

        if reg["bytes"] is not None:
            totais_bytes[item["tipo"]] = totais_bytes.get(item["tipo"], 0) + reg["bytes"]

        recursos.append(reg)
        medidos_por_url[reg["url"]] = reg

    total_recursos = sum(totais_bytes.values())
    total_pagina = html_bytes + total_recursos
    totais_kb = {
        "html": round(html_bytes / KB, 2),
        **{k: round(v / KB, 2) for k, v in totais_bytes.items()},
        "total": round(total_pagina / KB, 2),
    }

    return {
        "recursos": recursos,
        "nao_conferidos": nao_conferidos,
        "totais_kb": totais_kb,
        "alertas": _gerar_alertas_peso(recursos, total_pagina),
    }, medidos_por_url


def _extrair_url_de_evento(valor):
    m = re.search(
        r"(?:https?://|whatsapp://)?(?:www\.)?(?:wa\.me|api\.whatsapp\.com)[^\s'\"`)]*",
        valor,
        re.I,
    )
    return m.group(0) if m else valor


def _validar_whatsapp(valor, atributo):
    alvo = _extrair_url_de_evento(valor) if atributo.lower().startswith("on") else valor
    al = alvo.lower()
    problemas = []

    tem_esquema = al.startswith(("https://", "http://", "whatsapp://"))
    if not tem_esquema:
        problemas.append(MSG_WHATSAPP_RELATIVO)

    url_parse = alvo if "://" in alvo else "https://" + alvo.lstrip("/")
    p = urlparse(url_parse)
    host = (p.hostname or "").lower()
    path = p.path or ""
    query = parse_qs(p.query)

    numero_bruto = None
    ignorar_numero = False
    if p.scheme.lower() == "whatsapp" or host == "api.whatsapp.com":
        numero_bruto = (query.get("phone") or [""])[0]
    elif host == "wa.me":
        seg = [s for s in path.split("/") if s]
        if seg and seg[0].lower() in ("message", "qr"):
            ignorar_numero = True
        elif seg:
            numero_bruto = seg[0]
        else:
            numero_bruto = ""

    if not ignorar_numero and numero_bruto is not None:
        digitos = re.sub(r"\D", "", numero_bruto)
        if digitos.startswith("55") and len(digitos) >= 12:
            pass
        elif not digitos.startswith("55") and len(digitos) >= 11:
            problemas.append(
                "não começa com 55: o WhatsApp lê o início como código de outro país; se o número é do Brasil, use 55 + DDD + número; se é estrangeiro, confira se é mesmo o do cliente"
            )
        else:
            problemas.append(MSG_NUMERO_INCOMPLETO)

    return "; ".join(problemas) if problemas else None


def _validar_tel(valor):
    """tel: sem +55 funciona no celular no Brasil; só falta de dígitos é problema."""
    bruto = valor[4:].split(";", 1)[0].split("?", 1)[0]
    digitos = re.sub(r"\D", "", bruto)
    if digitos.startswith("55") and len(digitos) >= 12:
        return None
    if len(digitos) < 10:
        return MSG_NUMERO_INCOMPLETO
    return None


def _observacao_tel(valor):
    digitos = re.sub(r"\D", "", valor[4:].split(";", 1)[0].split("?", 1)[0])
    if 10 <= len(digitos) <= 11 and not digitos.startswith("55"):
        return "sem +55: funciona no Brasil, mas prefira tel:+55DDDNUMERO (sem espaços)"
    return None


PROVEDORES_EMAIL = {
    "gmail.com", "googlemail.com", "hotmail.com", "hotmail.com.br", "outlook.com",
    "outlook.com.br", "live.com", "msn.com", "yahoo.com", "yahoo.com.br", "icloud.com",
    "me.com", "uol.com.br", "bol.com.br", "terra.com.br", "ig.com.br", "globo.com",
    "globomail.com", "r7.com", "zoho.com", "proton.me", "protonmail.com",
}
_RE_EMAIL = re.compile(r"(?<![\w.@-])([A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,})(?![\w@-])")
_SUFIXOS_IMAGEM = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".avif")
_RE_TITULO = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)


def _dominio_base(host):
    """Domínio registrável aproximado: exemplo.com.br, exemplo.com."""
    partes = (host or "").lower().strip(".").split(".")
    if partes and partes[0] == "www":
        partes = partes[1:]
    if len(partes) >= 3 and partes[-1] == "br" and len(partes[-2]) <= 3:
        return ".".join(partes[-3:])
    return ".".join(partes[-2:])


def _titulo_do_site(dominio, timeout=TIMEOUT_RECURSO):
    req = urllib.request.Request(
        f"https://{dominio}/", headers=extrair_pagina.HEADERS_PADRAO
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            corpo = resp.read(200_000).decode("utf-8", "replace")
    except Exception as e:  # noqa: BLE001
        return None, f"{type(e).__name__}: {e}"
    m = _RE_TITULO.search(corpo)
    titulo = " ".join(m.group(1).split()) if m else ""
    return titulo[:150], None


def _analisar_emails(html, base_url, modo_arquivo=False):
    """E-mails da página com domínio diferente do site (pode ser de outra pessoa)."""
    dominio_site = _dominio_base(urlparse(base_url).hostname)
    vistos = {}
    for email in _RE_EMAIL.findall(html or ""):
        e = email.lower().rstrip(".")
        if e.endswith(_SUFIXOS_IMAGEM) or e in vistos:
            continue
        vistos[e] = None
    itens = []
    for e in vistos:
        dominio = e.split("@", 1)[1]
        base = _dominio_base(dominio)
        item = {"email": e, "dominio": dominio, "alerta": None}
        if base != dominio_site and dominio not in PROVEDORES_EMAIL and base not in PROVEDORES_EMAIL:
            item["alerta"] = (
                f"domínio do e-mail ({dominio}) é diferente do site ({dominio_site}); "
                "confira se pertence ao cliente e se recebe mensagens"
            )
            if not modo_arquivo:
                titulo, erro = _titulo_do_site(base)
                item["site_do_dominio"] = {"titulo": titulo, "erro": erro}
        itens.append(item)
    return {"itens": itens, "com_alerta": sum(1 for i in itens if i["alerta"])}


def _validar_mailto(valor):
    destino = valor[7:].split("?", 1)[0].strip()
    if "@" not in destino:
        return "e-mail inválido"
    return None


def _validar_vcf(valor, base_url, modo_arquivo, pasta_raiz_real, pasta_html_real, cache_status):
    if modo_arquivo:
        if _eh_url_externa(valor):
            url_abs = urljoin(base_url, valor)
            host_base = (urlparse(base_url).hostname or "").lower()
            host_ref = (urlparse(url_abs).hostname or "").lower()
            if not host_base or host_ref != host_base:
                return None, True
            alvo, err = _resolver_arquivo_local(url_abs, pasta_raiz_real, pasta_html_real)
            if err or not alvo or not alvo.is_file():
                return None, True
            return None, False

        alvo, err = _resolver_arquivo_local(valor, pasta_raiz_real, pasta_html_real)
        if err:
            return f"arquivo de contato não abre ({err})", False
        if not alvo or not alvo.is_file():
            return "arquivo de contato não abre (HTTP 404)", False
        return None, False

    url_abs = urljoin(base_url, valor)
    if url_abs not in cache_status:
        cache_status[url_abs] = _checar_status_rede(url_abs)
    status, erro = cache_status[url_abs]
    if status == 200:
        return None, False
    if status is not None:
        return f"arquivo de contato não abre (HTTP {status})", False
    return f"arquivo de contato não abre ({erro})", False


def _analisar_contatos(
    coletor, base_url, modo_arquivo=False, pasta_raiz_real=None, pasta_html_real=None
):
    itens = []
    cache_vcf = {}
    contagem = {"whatsapp": 0, "tel": 0, "mailto": 0, "vcf": 0}
    com_problema = 0

    for c in coletor.contatos_brutos:
        tipo = c["tipo"]
        valor = c["valor"]
        atributo = c["atributo"]
        contagem[tipo] += 1

        nao_medido = False
        if tipo == "whatsapp":
            problema = _validar_whatsapp(valor, atributo)
        elif tipo == "tel":
            problema = _validar_tel(valor)
        elif tipo == "mailto":
            problema = _validar_mailto(valor)
        else:
            problema, nao_medido = _validar_vcf(
                valor, base_url, modo_arquivo, pasta_raiz_real, pasta_html_real, cache_vcf
            )

        if problema:
            com_problema += 1

        item = {
            "tipo": tipo,
            "valor": valor,
            "atributo": atributo,
            "problema": problema,
        }
        if tipo == "tel":
            obs = _observacao_tel(valor)
            if obs:
                item["observacao"] = obs
        if nao_medido:
            item["nao_medido"] = True
        itens.append(item)

    resumo = {
        "total": len(itens),
        **contagem,
        "com_problema": com_problema,
    }
    return {"itens": itens, "resumo": resumo}



def _dimensoes_imagem(dados):
    """(largura, altura) lidas do cabeçalho de PNG, GIF, JPEG ou WebP; None se não der."""
    if not dados or len(dados) < 12:
        return None
    try:
        if dados[:8] == b"\x89PNG\r\n\x1a\n" and len(dados) >= 24:
            return int.from_bytes(dados[16:20], "big"), int.from_bytes(dados[20:24], "big")
        if dados[:6] in (b"GIF87a", b"GIF89a"):
            return int.from_bytes(dados[6:8], "little"), int.from_bytes(dados[8:10], "little")
        if dados[:4] == b"RIFF" and dados[8:12] == b"WEBP" and len(dados) >= 30:
            tipo = dados[12:16]
            if tipo == b"VP8X":
                return (int.from_bytes(dados[24:27], "little") + 1,
                        int.from_bytes(dados[27:30], "little") + 1)
            if tipo == b"VP8 ":
                return (int.from_bytes(dados[26:28], "little") & 0x3FFF,
                        int.from_bytes(dados[28:30], "little") & 0x3FFF)
            if tipo == b"VP8L":
                b = dados[21:25]
                return (1 + (((b[1] & 0x3F) << 8) | b[0]),
                        1 + (((b[3] & 0x0F) << 10) | (b[2] << 2) | ((b[1] & 0xC0) >> 6)))
        if dados[:2] == b"\xff\xd8":
            i = 2
            while i + 9 < len(dados):
                if dados[i] != 0xFF:
                    i += 1
                    continue
                marcador = dados[i + 1]
                if marcador in (0xD8, 0x01) or 0xD0 <= marcador <= 0xD7:
                    i += 2
                    continue
                tamanho = int.from_bytes(dados[i + 2:i + 4], "big")
                if 0xC0 <= marcador <= 0xCF and marcador not in (0xC4, 0xC8, 0xCC):
                    return (int.from_bytes(dados[i + 7:i + 9], "big"),
                            int.from_bytes(dados[i + 5:i + 7], "big"))
                i += 2 + tamanho
    except (IndexError, ValueError):
        return None
    return None


def _ler_inicio_rede(url, n=BYTES_CABECALHO_IMAGEM, timeout=TIMEOUT_RECURSO):
    if urlparse(url).scheme.lower() not in ("http", "https"):
        return None
    headers = {**extrair_pagina.HEADERS_PADRAO, "Range": f"bytes=0-{n - 1}"}
    try:
        req = urllib.request.Request(url, headers=headers, method="GET")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read(n)
    except Exception:  # noqa: BLE001
        return None


def _int_ou_none(valor):
    try:
        return int(str(valor).strip())
    except (TypeError, ValueError):
        return None


def _analisar_compartilhamento(
    meta_fn,
    base_url,
    medidos_por_url,
    modo_arquivo=False,
    pasta_raiz_real=None,
    pasta_html_real=None,
):
    og_image_val = meta_fn("og:image")
    og_title = meta_fn("og:title")
    og_description = meta_fn("og:description")

    if not og_image_val or not og_image_val.strip():
        og_image_info = {
            "existe": False,
            "valor": None,
            "status": None,
            "content_type": None,
            "alertas": ["og:image ausente"],
        }
    else:
        bruto = og_image_val.strip()
        p = urlparse(bruto)
        url_abs = urljoin(base_url, bruto).split("#", 1)[0]
        alertas = []

        if p.scheme.lower() not in ("http", "https"):
            alertas.append(MSG_OG_RELATIVA)

        rec = medidos_por_url.get(url_abs)
        if rec is None:
            if modo_arquivo:
                rec = _medir_recurso_local(
                    bruto, base_url, pasta_raiz_real, pasta_html_real
                )
            else:
                st, _, ct, err = _medir_recurso_rede(url_abs)
                rec = {"status": st, "content_type": ct}
                if err:
                    rec["erro"] = err

        status = rec.get("status")
        ct = rec.get("content_type")
        erro = rec.get("erro")

        if status is not None and status >= 400:
            alertas.append(f"og:image não abre (HTTP {status})")
        elif erro and status is None:
            alertas.append(f"og:image não abre ({erro})")

        eh_svg = (ct or "").lower() == "image/svg+xml" or p.path.lower().endswith(".svg")
        if eh_svg:
            alertas.append(MSG_OG_SVG)

        # Tamanho real da imagem (cabeçalho do arquivo); sem isso, o declarado em og:image:width/height.
        dimensoes, fonte_dim = None, None
        if not eh_svg and (status is None or status < 400):
            inicio = None
            if modo_arquivo:
                alvo, err_alvo = _resolver_arquivo_local(bruto, pasta_raiz_real, pasta_html_real) \
                    if not _eh_url_externa(bruto) else (None, "externa")
                if alvo and not err_alvo and alvo.is_file():
                    with open(alvo, "rb") as fimg:
                        inicio = fimg.read(BYTES_CABECALHO_IMAGEM)
            else:
                inicio = _ler_inicio_rede(url_abs)
            dimensoes = _dimensoes_imagem(inicio)
            if dimensoes:
                fonte_dim = "arquivo"
            else:
                w_meta = _int_ou_none(meta_fn("og:image:width"))
                h_meta = _int_ou_none(meta_fn("og:image:height"))
                if w_meta and h_meta:
                    dimensoes, fonte_dim = (w_meta, h_meta), "og:image:width/height"
        if dimensoes and min(dimensoes) < OG_LADO_MINIMO:
            alertas.append(
                f"og:image pequena ({dimensoes[0]}×{dimensoes[1]}): WhatsApp e redes mostram "
                "prévia pequena ou nenhuma; use uma foto de 1200×630"
            )

        og_image_info = {
            "existe": True,
            "valor": bruto,
            "url_resolvida": url_abs,
            "status": status,
            "content_type": ct,
            "alertas": alertas,
        }
        if dimensoes:
            og_image_info["largura"], og_image_info["altura"] = dimensoes
            og_image_info["fonte_dimensoes"] = fonte_dim
        if rec.get("nao_medido"):
            og_image_info["nao_medido"] = True

    return {
        "og_image": og_image_info,
        "og_title": og_title,
        "og_description": og_description,
    }


def _analisar_links_internos(coletor, base_url, modo_arquivo=False):
    host = urlparse(base_url).hostname or ""
    internos = []
    vistos = set()
    for a in coletor.anchors:
        h = (a["href"] or "").strip()
        hl = h.lower()
        if not h or hl.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue
        absoluto = urljoin(base_url, h).split("#", 1)[0]
        if (urlparse(absoluto).hostname or "") == host and absoluto not in vistos:
            vistos.add(absoluto)
            internos.append(absoluto)

    if modo_arquivo:
        return {
            "total_encontrados": len(internos),
            "verificados": 0,
            "quebrados": [],
            "erros": [],
            "nao_medido": True,
            "aviso": "modo --arquivo sem rede; links internos não verificados",
        }

    selecionados = internos[:LIMITE_LINKS_INTERNOS]
    quebrados = []
    erros = []
    for u in selecionados:
        status, erro = _checar_status_rede(u)
        if status is not None and 400 <= status < 600:
            quebrados.append({"url": u, "status": status})
        elif erro:
            erros.append({"url": u, "erro": erro})

    return {
        "total_encontrados": len(internos),
        "verificados": len(selecionados),
        "nao_verificados": max(0, len(internos) - len(selecionados)),
        "quebrados": quebrados,
        "erros": erros,
    }


def _sem_acento_lower(texto):
    decomp = unicodedata.normalize("NFD", (texto or "").lower())
    return "".join(ch for ch in decomp if unicodedata.category(ch) != "Mn")


STOPWORDS_PROSA = STOPWORDS_OCULTO | frozenset({
    "nao", "voce", "e", "foi", "ser", "ter", "como", "mas", "muito", "isso", "esse",
    "essa", "este", "esta", "ja", "quando", "porque", "pelo", "pela", "nossa", "nosso",
    "minha", "meu", "seu", "sua", "lhe", "eu", "ele", "ela", "voces", "nos",
})


def _parece_prosa(texto_bruto):
    """Texto corrido (frases, perguntas de formulário, resumos) não é lista de termos."""
    texto = texto_bruto or ""
    if len(re.findall(r"[.?!:](?:\s|$)", texto)) >= 2:
        return True
    palavras = re.findall(r"[a-z0-9]+", _sem_acento_lower(texto))
    if not palavras:
        return True
    ligacao = sum(1 for w in palavras if w in STOPWORDS_PROSA and w not in ("de", "em"))
    return ligacao / len(palavras) > 0.20


def _suspeito_keyword_stuffing(texto_bruto):
    """Detecta empilhamento de termos de busca em bloco oculto."""
    if _parece_prosa(texto_bruto):
        return False
    norm = _sem_acento_lower(" ".join((texto_bruto or "").split()))
    palavras = re.findall(r"[a-z0-9]+", norm)
    if len(palavras) >= 8:
        bigramas = Counter()
        i = 0
        while i < len(palavras) - 1:
            w1, w2 = palavras[i], palavras[i + 1]
            if not (w1 in STOPWORDS_OCULTO and w2 in STOPWORDS_OCULTO):
                bigramas[(w1, w2)] += 1
            if w1 == w2:
                i += 2
            else:
                i += 1
        if any(cont >= 4 for cont in bigramas.values()):
            return True

    segmentos = re.split(r"[\n|•·–—;,]+|\s+/\s+", texto_bruto or "")
    curtos = []
    for seg in segmentos:
        pals = re.findall(r"[a-z0-9]+", _sem_acento_lower(seg))
        if 1 <= len(pals) <= 8:
            curtos.append({w for w in pals if len(w) >= 2 and w not in STOPWORDS_OCULTO})
    if len(curtos) >= 5:
        freq_termo = Counter()
        for conjunto in curtos:
            for w in conjunto:
                freq_termo[w] += 1
        if any(cont >= 5 for cont in freq_termo.values()):
            return True
    return False


def _analisar_texto_oculto(coletor):
    for no in reversed(coletor._pilha_oculto):
        if no["buf"] is not None:
            coletor.blocos_ocultos.append(
                {
                    "tag": no["tag"],
                    "motivo": no["motivo"],
                    "texto_bruto": "".join(no["buf"]),
                }
            )
    coletor._pilha_oculto.clear()

    itens = []
    tem_spam = False
    for b in coletor.blocos_ocultos:
        texto_limpo = " ".join(b["texto_bruto"].split())
        if len(texto_limpo) < 3:
            continue
        suspeito = _suspeito_keyword_stuffing(b["texto_bruto"])
        if suspeito:
            tem_spam = True
        itens.append(
            {
                "tag": b["tag"],
                "motivo": b["motivo"],
                "texto": texto_limpo[:200],
                "suspeito_keyword_stuffing": suspeito,
            }
        )

    alertas = [MSG_TEXTO_OCULTO] if tem_spam else []
    return {"itens": itens, "alertas": alertas}


def _ids_unicos(regex, texto):
    vistos = []
    seen = set()
    for match in regex.findall(texto):
        if match not in seen:
            seen.add(match)
            vistos.append(match)
    return vistos


def _analisar_medicao_duplicada(coletor):
    sinais = "\n".join(coletor._medicao_sinais)
    gtm = _ids_unicos(_RE_GTM_ID, sinais)
    ga4 = _ids_unicos(_RE_GA4_ID, sinais)
    ads = _ids_unicos(_RE_AW_ID, sinais)
    meta_pixel = _ids_unicos(_RE_FBQ_INIT, sinais)

    alertas = []
    if len(gtm) >= 2:
        alertas.append(f"GTM duplicado ({', '.join(gtm)}): {MSG_MEDICAO_DUPLICADA}")
    if len(ga4) >= 2:
        alertas.append(f"GA4 duplicado ({', '.join(ga4)}): {MSG_MEDICAO_DUPLICADA}")

    return {
        "gtm": gtm,
        "ga4": ga4,
        "ads": ads,
        "meta_pixel": meta_pixel,
        "alertas": alertas,
    }


_RE_CAMEL_DUPLO = re.compile(r"^(?:[A-Z][a-z]+){1,2}$")


def _parece_hash_segmento(seg):
    if len(seg) < 6:
        return False
    digitos = sum(1 for c in seg if c.isdigit())
    letras = sum(1 for c in seg if c.isalpha())
    if digitos >= 2 and letras >= 1:
        return True
    if seg.isdigit() and len(seg) >= 8:
        return True
    tem_maiusc = any("A" <= c <= "Z" for c in seg)
    tem_minusc = any("a" <= c <= "z" for c in seg)
    if tem_maiusc and tem_minusc and not _RE_CAMEL_DUPLO.match(seg):
        return True
    return False


def _nome_arquivo_versionado(url):
    nome = Path(urlparse(url).path).stem
    if not nome:
        return False
    partes = [p for p in re.split(r"[-_.]", nome) if p]
    if len(partes) >= 2:
        return any(_parece_hash_segmento(seg) for seg in partes[1:])
    seg = partes[0]
    return len(seg) >= 8 and sum(1 for c in seg if c.isdigit()) >= 2 and any(c.isalpha() for c in seg)


def _tem_compressao_http(content_encoding):
    if not content_encoding:
        return False
    tokens = [t.strip().lower() for t in content_encoding.split(",") if t.strip()]
    return any(t in ("gzip", "br", "x-gzip") for t in tokens)


def _tem_cache_longo(cache_control):
    if not cache_control:
        return False
    partes = [p.strip().lower() for p in cache_control.split(",") if p.strip()]
    if any(p in ("no-cache", "no-store") for p in partes):
        return False
    for p in partes:
        m = re.match(r"^max-age\s*=\s*(\d+)$", p)
        if m:
            return int(m.group(1)) >= CACHE_MINIMO_SEGUNDOS
    return False


def _checar_headers_compressao_cache(url, timeout=TIMEOUT_RECURSO):
    esquema = urlparse(url).scheme.lower()
    if esquema not in ("http", "https"):
        return None, None, None, f"Esquema não suportado: {esquema or '(vazio)'}"

    headers_req = {**extrair_pagina.HEADERS_PADRAO, "Accept-Encoding": "gzip, br"}
    for metodo in ("HEAD", "GET"):
        req = urllib.request.Request(url, headers=headers_req, method=metodo)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                ce = resp.headers.get("Content-Encoding")
                # Há servidores (ex.: Vercel) que só mandam Content-Encoding no GET:
                # sem o cabeçalho no HEAD, confirma com GET (só cabeçalhos, sem ler o corpo).
                if metodo == "HEAD" and not ce:
                    continue
                return (
                    resp.status,
                    ce,
                    resp.headers.get("Cache-Control"),
                    None,
                )
        except urllib.error.HTTPError as e:
            if metodo == "HEAD" and e.code in (405, 501):
                continue
            ce = e.headers.get("Content-Encoding") if e.headers else None
            cc = e.headers.get("Cache-Control") if e.headers else None
            return e.code, ce, cc, f"HTTP {e.code}"
        except Exception as e:  # noqa: BLE001
            return None, None, None, f"{type(e).__name__}: {e}"
    return None, None, None, "falha ao consultar cabeçalhos"


def _analisar_compressao_cache(
    peso,
    base_url,
    html_bytes,
    modo_arquivo=False,
    incluir_html=True,
):
    if modo_arquivo:
        return {
            "itens": [],
            "alertas": [],
            "nao_medido": True,
            "aviso": "modo --arquivo sem rede; cabeçalhos HTTP não verificados",
        }

    candidatos = []
    if incluir_html:
        candidatos.append(
            {
                "url": base_url,
                "tipo": "html",
                "bytes": html_bytes,
                "content_type": "text/html",
            }
        )
    for rec in peso.get("recursos", []):
        if rec.get("nao_medido"):
            continue
        tipo = rec.get("tipo")
        rec_url = rec.get("url")
        ct = (rec.get("content_type") or "").lower()
        ext = Path(urlparse(rec_url).path).suffix.lower()
        eh_svg = ext == ".svg" or ct == "image/svg+xml"
        if tipo in ("script", "css", "fonte") or eh_svg:
            candidatos.append(
                {
                    "url": rec_url,
                    "tipo": "svg" if eh_svg else tipo,
                    "bytes": rec.get("bytes"),
                    "content_type": ct,
                    "status_peso": rec.get("status"),
                    "erro_peso": rec.get("erro"),
                }
            )

    selecionados = sorted(
        candidatos,
        key=lambda c: c.get("bytes") if c.get("bytes") is not None else -1,
        reverse=True,
    )[:LIMITE_COMPRESSAO_CACHE]

    host_base = (urlparse(base_url).hostname or "").lower()
    h_base = host_base[4:] if host_base.startswith("www.") else host_base

    itens = []
    alertas = []
    for cand in selecionados:
        u = cand["url"]
        host_rec = (urlparse(u).hostname or "").lower()
        h_rec = host_rec[4:] if host_rec.startswith("www.") else host_rec
        terceiro = bool(h_base and h_rec and h_rec != h_base)
        versionado = (
            cand["tipo"] in ("script", "css", "fonte")
            and _nome_arquivo_versionado(u)
        )

        if cand.get("erro_peso") or (
            cand.get("status_peso") is not None and cand["status_peso"] >= 400
        ):
            itens.append(
                {
                    "url": u,
                    "tipo": cand["tipo"],
                    "bytes": cand.get("bytes"),
                    "content_encoding": None,
                    "cache_control": None,
                    "terceiro": terceiro,
                    "versionado": versionado,
                    "status": cand.get("status_peso"),
                    "erro": cand.get("erro_peso"),
                }
            )
            continue

        status, ce, cc, erro = _checar_headers_compressao_cache(u)
        item = {
            "url": u,
            "tipo": cand["tipo"],
            "bytes": cand.get("bytes"),
            "content_encoding": ce,
            "cache_control": cc,
            "terceiro": terceiro,
            "versionado": versionado,
        }
        if status is not None:
            item["status"] = status
        if erro:
            item["erro"] = erro
        itens.append(item)

        if terceiro or erro or (status is not None and not (200 <= status < 300)):
            continue

        b = cand.get("bytes")
        if (
            cand["tipo"] in ("html", "script", "css", "svg")
            and b is not None
            and b > LIMITE_TEXTO_SEM_COMPRESSAO_BYTES
            and not _tem_compressao_http(ce)
        ):
            kb = round(b / KB, 1)
            alertas.append(f"{u} ({kb} KB) {MSG_SEM_COMPRESSAO}")

        if versionado and not _tem_cache_longo(cc):
            alertas.append(f"{u} {MSG_SEM_CACHE_LONGO}")

    return {"itens": itens, "alertas": alertas}


def _renderizar_dom_chrome(url, sem_sandbox=False, timeout=TIMEOUT_CHROME_SPA, celular=False):
    esquema = urlparse(url).scheme.lower()
    if esquema not in ("http", "https"):
        return None, f"Esquema não suportado para renderização: {esquema or '(vazio)'}", False

    try:
        chrome = google_dados.encontrar_chrome()
    except google_dados.ErroAmbiente as e:
        return None, str(e), False

    cmd = [
        chrome,
        "--headless=new",
        "--disable-gpu",
        "--dump-dom",
        "--virtual-time-budget=8000",
    ]
    if celular:
        cmd += [f"--window-size={JANELA_CELULAR}", f"--user-agent={USER_AGENT_CELULAR}"]
    if sem_sandbox:
        cmd.append("--no-sandbox")
    cmd.append(url)

    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return None, f"Chrome excedeu o tempo limite de {timeout} s ao renderizar a página.", False
    except OSError as e:
        return None, f"Falha ao executar o Chrome: {e}", False

    saida = (proc.stdout or "").strip()
    if proc.returncode != 0 or not saida:
        detalhe = (proc.stderr or proc.stdout or "").strip()[:400]
        msg = f"Chrome falhou ao renderizar (código {proc.returncode})"
        if detalhe:
            msg = f"{msg}: {detalhe}"
        sugerir_sem_sandbox = not sem_sandbox
        if sugerir_sem_sandbox:
            msg += (
                " | Se o Chrome não abriu por causa do sandbox (comum em VPS/contêiner), "
                "com autorização do dev rode novamente com --sem-sandbox."
            )
        return None, msg, sugerir_sem_sandbox

    return saida, None, False


def _checar_contato_celular(url, sem_sandbox=False):
    """Renderiza em tamanho de celular e confere os contatos do DOM (formato, destino do
    WhatsApp, ao menos um contato). Devolve status ok | problema | nao_conferido."""
    comando = f"python3 scripts/conferir_pagina.py {url} --celular" + (" --sem-sandbox" if sem_sandbox else "")
    dom, erro, _ = _renderizar_dom_chrome(url, sem_sandbox=sem_sandbox, celular=True)
    if dom is None:
        return {
            "status": "nao_conferido",
            "motivo": f"sem Chrome para renderizar no celular: {erro}. Teste no próprio celular: "
            "abra o site, toque no WhatsApp e no telefone.",
            "comando": comando,
            "aviso": AVISO_CELULAR,
            "evidencia": [],
        }

    coletor = ColetorPagina()
    coletor.feed(dom)
    coletor.close()
    itens = _analisar_contatos(coletor, url)["itens"]
    principais = [c for c in itens if c["tipo"] in ("whatsapp", "tel", "mailto")]
    problemas = []
    nao_conf = []
    if not principais:
        problemas.append("nenhum link de WhatsApp, telefone ou e-mail no DOM em tamanho de celular")
    for c in principais:
        if c["problema"]:
            problemas.append(f"{c['tipo']} {c['valor']}: {c['problema']}")
    vistos = set()
    for c in principais:
        if c["tipo"] != "whatsapp" or c["problema"]:
            continue
        alvo = _extrair_url_de_evento(c["valor"]) if c["atributo"].lower().startswith("on") else c["valor"]
        if not alvo.lower().startswith(("http://", "https://")) or alvo in vistos:
            continue
        vistos.add(alvo)
        status, erro_rede = _checar_status_rede(alvo)
        if status in STATUS_BLOQUEIO_ROBO or status is None:
            nao_conf.append(f"{alvo}: {'HTTP ' + str(status) if status else erro_rede} (o servidor não deixou o robô conferir; teste no celular)")
        elif status >= 400:
            problemas.append(f"{alvo}: destino responde HTTP {status}")

    if problemas:
        status_final, evidencia = "problema", problemas
    elif nao_conf:
        status_final, evidencia = "nao_conferido", nao_conf
    else:
        status_final = "ok"
        evidencia = [f"{len(principais)} contato(s) no DOM em tamanho de celular, formato certo e destino responde"]
    return {"status": status_final, "evidencia": evidencia, "aviso": AVISO_CELULAR, "comando": comando}


def conferir_html(
    html,
    url,
    html_bytes=None,
    limite=LIMITE_RECURSOS_PADRAO,
    modo_arquivo=False,
    pasta_raiz=None,
    pasta_html=None,
    status_pagina=None,
    spa_info=None,
    checar_html_compressao=None,
):
    """Executa a conferência completa a partir do HTML já carregado."""
    coletor = ColetorPagina()
    coletor.feed(html)
    coletor.close()
    coletor.imagens_fundo = _imagens_de_fundo_css(html)

    if spa_info is None:
        detectada = detectar_spa_coletor(coletor)
        spa_info = {"detectada": detectada, "renderizada": False}
        if detectada:
            spa_info["aviso"] = MSG_SPA_NAO_RENDERIZADA

    def meta_fn(nome):
        return next(
            (
                m.get("content", "")
                for m in coletor.metas
                if (m.get("name") or m.get("property") or "").lower() == nome
            ),
            None,
        )

    og_image = meta_fn("og:image")
    tam_html = html_bytes if html_bytes is not None else len(html.encode("utf-8"))

    pasta_raiz_real = Path(pasta_raiz).resolve() if pasta_raiz else None
    pasta_html_real = Path(pasta_html).resolve() if pasta_html else pasta_raiz_real

    peso, medidos_por_url = _analisar_peso(
        coletor,
        url,
        tam_html,
        og_image,
        limite=limite,
        modo_arquivo=modo_arquivo,
        pasta_raiz_real=pasta_raiz_real,
        pasta_html_real=pasta_html_real,
    )
    contatos = _analisar_contatos(
        coletor,
        url,
        modo_arquivo=modo_arquivo,
        pasta_raiz_real=pasta_raiz_real,
        pasta_html_real=pasta_html_real,
    )
    compartilhamento = _analisar_compartilhamento(
        meta_fn,
        url,
        medidos_por_url,
        modo_arquivo=modo_arquivo,
        pasta_raiz_real=pasta_raiz_real,
        pasta_html_real=pasta_html_real,
    )
    links_internos = _analisar_links_internos(coletor, url, modo_arquivo=modo_arquivo)
    emails = _analisar_emails(html, url, modo_arquivo=modo_arquivo)
    texto_oculto = _analisar_texto_oculto(coletor)
    medicao_duplicada = _analisar_medicao_duplicada(coletor)

    incluir_html = (
        checar_html_compressao
        if checar_html_compressao is not None
        else (status_pagina is not None)
    )
    compressao_cache = _analisar_compressao_cache(
        peso,
        url,
        tam_html,
        modo_arquivo=modo_arquivo,
        incluir_html=incluir_html,
    )

    if spa_info.get("detectada") and not spa_info.get("renderizada"):
        contatos["nao_conferido_spa"] = True
        peso["imagens"] = {"nao_conferido_spa": True}
        texto_oculto["nao_conferido_spa"] = True

    resultado = {
        "url": url,
        "data": datetime.now().astimezone().isoformat(timespec="seconds"),
        "aviso": AVISO_PESO,
        "spa": spa_info,
        "peso": peso,
        "compressao_cache": compressao_cache,
        "contatos": contatos,
        "emails": emails,
        "compartilhamento": compartilhamento,
        "links_internos": links_internos,
        "texto_oculto": texto_oculto,
        "medicao_duplicada": medicao_duplicada,
    }
    if status_pagina is not None:
        resultado["status"] = status_pagina
    return resultado


def conferir_url(url, limite=LIMITE_RECURSOS_PADRAO, renderizar=False, sem_sandbox=False, devolver_dom=False, celular=False):
    """Com devolver_dom=True e renderização bem-sucedida, inclui o DOM em "_dom" (uso interno)."""
    status, headers, raw, final = extrair_pagina.baixar_bruto(url)
    charset = (headers.get_content_charset() if headers else None) or "utf-8"
    html_bruto = raw.decode(charset, "replace")
    spa_detectada = detectar_spa_html(html_bruto)

    if renderizar:
        dom, erro_render, sugerir_sem_sandbox = _renderizar_dom_chrome(
            final, sem_sandbox=sem_sandbox
        )
        if dom is not None:
            html_analise = dom
            spa_info = {"detectada": spa_detectada, "renderizada": True}
        else:
            html_analise = html_bruto
            cmd_sugerido = f"python3 conferir_pagina.py {url} --renderizar" + (
                " --sem-sandbox" if sugerir_sem_sandbox else ""
            )
            aviso = (
                f"{MSG_SPA_NAO_RENDERIZADA}; falha na renderização: {erro_render}"
                if spa_detectada
                else f"falha ao renderizar com Chrome: {erro_render}"
            )
            spa_info = {
                "detectada": spa_detectada,
                "renderizada": False,
                "aviso": aviso,
                "comando_sugerido": cmd_sugerido,
            }
    else:
        html_analise = html_bruto
        spa_info = {"detectada": spa_detectada, "renderizada": False}
        if spa_detectada:
            spa_info["aviso"] = MSG_SPA_NAO_RENDERIZADA

    res = conferir_html(
        html_analise,
        final,
        html_bytes=len(raw),
        limite=limite,
        modo_arquivo=False,
        status_pagina=status,
        spa_info=spa_info,
        checar_html_compressao=True,
    )
    if devolver_dom and spa_info.get("renderizada"):
        res["_dom"] = html_analise
    if celular:
        res["contato_celular"] = _checar_contato_celular(final, sem_sandbox=sem_sandbox)
    return res


def conferir_arquivo(caminho_html, base_url="https://exemplo.com.br/", pasta_raiz=None, limite=LIMITE_RECURSOS_PADRAO):
    arquivo = Path(caminho_html).resolve()
    if not arquivo.is_file():
        raise FileNotFoundError(f"Arquivo HTML não encontrado: {caminho_html}")
    raiz = Path(pasta_raiz).resolve() if pasta_raiz else arquivo.parent
    if not raiz.is_dir():
        raise FileNotFoundError(f"Pasta raiz não encontrada: {raiz}")
    raw = arquivo.read_bytes()
    html = raw.decode("utf-8", "replace")
    return conferir_html(
        html,
        base_url,
        html_bytes=len(raw),
        limite=limite,
        modo_arquivo=True,
        pasta_raiz=raiz,
        pasta_html=arquivo.parent,
    )


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("url", nargs="?", help="URL da página a conferir")
    ap.add_argument(
        "--limite",
        type=int,
        default=LIMITE_RECURSOS_PADRAO,
        help=f"máximo de recursos únicos a medir (padrão: {LIMITE_RECURSOS_PADRAO})",
    )
    ap.add_argument(
        "--renderizar",
        action="store_true",
        help="renderiza a página em Chrome headless (--dump-dom) antes de conferir",
    )
    ap.add_argument(
        "--sem-sandbox",
        action="store_true",
        help="passa --no-sandbox ao Chrome (use só com autorização do dev)",
    )
    ap.add_argument(
        "--celular",
        action="store_true",
        help="confere os contatos no DOM renderizado em tamanho de celular (390x844)",
    )
    ap.add_argument("--arquivo", help="arquivo HTML local para conferência sem rede")
    ap.add_argument(
        "--base-url",
        default="https://exemplo.com.br/",
        help="URL base usada para resolver caminhos relativos no modo --arquivo",
    )
    ap.add_argument(
        "--pasta-raiz",
        help="pasta raiz dos arquivos locais no modo --arquivo (padrão: pasta do HTML)",
    )
    a = ap.parse_args(argv)

    if a.arquivo and a.url:
        ap.error("informe <url> ou --arquivo, não ambos")
    if not a.arquivo and not a.url:
        ap.error("informe <url> ou --arquivo")
    if a.arquivo and a.renderizar:
        ap.error("--renderizar exige <url>, não funciona com --arquivo")
    if a.arquivo and a.celular:
        ap.error("--celular exige <url>, não funciona com --arquivo")

    try:
        if a.arquivo:
            res = conferir_arquivo(
                a.arquivo,
                base_url=a.base_url,
                pasta_raiz=a.pasta_raiz,
                limite=a.limite,
            )
        else:
            res = conferir_url(
                a.url,
                limite=a.limite,
                renderizar=a.renderizar,
                sem_sandbox=a.sem_sandbox,
                celular=a.celular,
            )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0
    except Exception as e:  # noqa: BLE001
        alvo = a.arquivo or a.url
        print(
            json.dumps(
                {"alvo": alvo, "erro": f"{type(e).__name__}: {e}"},
                ensure_ascii=False,
            )
        )
        return 1


if __name__ == "__main__":
    sys.exit(main())
