#!/usr/bin/env python3
"""Auditoria básica automática de SEO pelo código-fonte (19 itens) e comparação com o site no ar.

Uso:
  python3 auditar_codigo.py <pasta> [--url <url>] [--build <pasta>] [--saida md|json]

Só biblioteca padrão. Nunca executa código do projeto auditado nem roda build/install.
"""
import argparse
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from urllib.parse import unquote, urlparse

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import auditar  # noqa: E402
import conferir_pagina  # noqa: E402
import detectar_projeto  # noqa: E402
import extrair_pagina  # noqa: E402
import peso_js  # noqa: E402

LIMITE_IMAGEM_CODIGO_BYTES = 200 * 1024
LIMITE_JS_GZIP_KB = 170.0
EXT_IMAGENS = frozenset({".png", ".jpg", ".jpeg", ".webp", ".avif", ".gif", ".svg", ".ico"})
EXT_CODIGO = frozenset({
    ".astro", ".tsx", ".ts", ".jsx", ".js", ".mjs", ".cjs",
    ".vue", ".svelte", ".html", ".htm", ".php", ".md", ".mdx",
    ".json", ".jsonc", ".toml", ".yaml", ".yml", ".conf", ".txt", ".xml",
})
NOMES_CONFIG_SEM_EXT = frozenset({"_headers", "_redirects"})
DIRS_IGNORADAS_CODIGO = frozenset({
    "node_modules", ".git", ".next", "dist", "out", "build",
    ".astro", ".wrangler", ".vercel", ".netlify", ".temp",
    "coverage", "test-results", "vendor", ".cache", "__pycache__",
})
DIRS_TESTE = frozenset({"tests", "__tests__", "test", "e2e", "playwright"})
DOMINIOS_PLACEHOLDER = frozenset({
    "exemplo.com", "teste.com", "email.com", "esm.sh", "picsum.photos",
    "impeccable.style", "localhost",
})

_RE_HTML_TAG = re.compile(r"<html\b([^>]*)>", re.I | re.S)
_RE_LANG_ATTR = re.compile(r"""\blang\s*=\s*(?:(['"])([^'"]*)\1|\{([^}]*)\})""", re.I)
_RE_H1_TAG = re.compile(r"<h1\b", re.I)
_RE_CANONICAL_CODE = re.compile(
    r"""(?:rel\s*=\s*['"]canonical['"]|alternates\s*:\s*\{[^}]*canonical|canonical\s*:)""",
    re.I | re.S,
)
_RE_META_TAG = re.compile(r"<meta\b[^>]*>", re.I | re.S)
_RE_META_ROBOTS_NOME = re.compile(
    r"""\bname\s*=\s*['"](?:robots|googlebot)['"]""", re.I
)
_RE_ENV_VAR = re.compile(
    r"(import\.meta\.env\.[A-Z0-9_]+|process\.env\.[A-Z0-9_]+)"
)
_RE_TITLE_TAG = re.compile(r"<title\b", re.I)
_RE_META_DESC = re.compile(r"""<meta\b[^>]*\bname\s*=\s*['"]description['"]""", re.I)
_RE_NEXT_META = re.compile(r"\b(?:export\s+const\s+metadata|generateMetadata)\b")
_RE_SCHEMA_LD = re.compile(r"""application/ld\+json""", re.I)
_RE_SCHEMA_TYPE = re.compile(r"""['"]?@type['"]?\s*:\s*['"]([A-Za-z0-9_]+)['"]""")
_RE_WA_CODE = re.compile(
    r"""(?:href|to|url|link)\s*[:=]\s*['"`]((?:https?:|whatsapp:|//)?(?:www\.)?(?:wa\.me|api\.whatsapp\.com)[^'"`\s>]*|whatsapp:[^'"`\s>]+)['"`]"""
    r"""|(https?://(?:www\.)?(?:wa\.me|api\.whatsapp\.com)[^\s'"`<>)]*)""",
    re.I,
)
_RE_TEL_CODE = re.compile(r"""['"`](tel:[^'"`\s>]+)['"`]""", re.I)
_RE_MAILTO_CODE = re.compile(r"""['"`](mailto:[^'"`\s>]+)['"`]""", re.I)
_RE_GTM_REAL = re.compile(r"\b(GTM-[A-Z0-9]{4,})\b")
_RE_GA4_REAL = re.compile(r"\b(G-[A-Z0-9]{6,})\b")
_RE_STYLE_OCULTO_CODE = re.compile(
    r"""(?:display\s*:\s*['"]?none['"]?|visibility\s*:\s*['"]?hidden['"]?|elementor-hidden-desktop[^'">]*elementor-hidden-mobile)""",
    re.I,
)
_RE_PREVIEW_HOST = re.compile(
    r"https?://([A-Za-z0-9.-]+\.(?:vercel\.app|pages\.dev|netlify\.app|workers\.dev|onrender\.com|herokuapp\.com))",
    re.I,
)


def _limpar_comentarios_js(texto):
    texto = re.sub(r"/\*[\s\S]*?\*/", "", texto)
    return re.sub(r"(?:^|[ \t])//[^\n]*", "", texto, flags=re.M)


def _limpar_comentarios_hash(texto):
    return re.sub(r"(?:^|[ \t])#[^\n]*", "", texto, flags=re.M)


def _sem_www(host):
    h = (host or "").lower().rstrip(".")
    return h[4:] if h.startswith("www.") else h


def _numero_linha(texto, pos):
    return texto[:pos].count("\n") + 1


def _eh_arquivo_teste(rel_path):
    partes = rel_path.parts
    if any(p in DIRS_TESTE for p in partes[:-1]):
        return True
    nome = rel_path.name.lower()
    return ".test." in nome or ".spec." in nome


def _coletar_arquivos_fonte(raiz):
    """Coleta arquivos de código e configuração sem executar nada e sem ler builds."""
    arquivos = []
    for dirpath, dirnames, filenames in os.walk(raiz):
        dirnames[:] = sorted(
            d for d in dirnames
            if d not in DIRS_IGNORADAS_CODIGO
            and not d.startswith(".")
            and d != "docs"
        )
        rel_dir = Path(dirpath).relative_to(raiz)
        for fn in sorted(filenames):
            rel = rel_dir / fn if rel_dir != Path(".") else Path(fn)
            if _eh_arquivo_teste(rel):
                continue
            if fn in detectar_projeto.ARQS_SEM_DOMINIO:
                continue
            suf = rel.suffix.lower()
            if suf not in EXT_CODIGO and fn not in NOMES_CONFIG_SEM_EXT:
                continue
            full = raiz / rel
            try:
                if full.stat().st_size > 512 * 1024:
                    continue
            except OSError:
                continue
            arquivos.append((rel, full))
    return arquivos


def _ler_cache_textos(arquivos):
    cache = {}
    for rel, full in arquivos:
        try:
            cache[rel.as_posix()] = full.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
    return cache


def _achar_trecho_codigo(textos, texto_busca):
    if not texto_busca:
        return None
    for rel_str, conteudo in sorted(textos.items()):
        if rel_str.endswith((".md", ".mdx")):
            continue
        idx = conteudo.find(texto_busca)
        if idx != -1:
            return f"{rel_str}:{_numero_linha(conteudo, idx)}"
    return None


def _eh_config_hospedagem(rel_str):
    p = Path(rel_str)
    nome = p.name.lower()
    partes_lower = [x.lower() for x in p.parts]
    if nome in ("_headers", "_redirects", "vercel.json", "netlify.toml"):
        return True
    if nome.startswith("wrangler.") and p.suffix.lower() in (".toml", ".json", ".jsonc"):
        return True
    if nome == "nginx.conf":
        return True
    if p.suffix.lower() == ".conf" and any(
        d in partes_lower for d in ("infra", "deploy", "docker", "nginx")
    ):
        return True
    if p.suffix.lower() == ".conf" and len(p.parts) == 1:
        return True
    return False


def _detectar_apps_monorepo(raiz):
    apps = []
    for base in ("apps", "packages"):
        d = raiz / base
        if not d.is_dir():
            continue
        for sub in sorted(d.iterdir()):
            if sub.is_dir() and not sub.name.startswith("."):
                apps.append(sub)
    return apps


def _ler_pkg(pasta):
    pkg_path = pasta / "package.json"
    if not pkg_path.is_file():
        return {}
    try:
        dados = json.loads(pkg_path.read_text(encoding="utf-8", errors="replace"))
        return dados if isinstance(dados, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _comando_build(raiz, info, build_dir=None):
    gerenciador = info.get("gerenciador") or "npm"
    prefixo = "npm run" if gerenciador == "npm" else (
        "bun run" if gerenciador == "bun" else gerenciador
    )
    scripts_raiz = info.get("scripts_npm") or []

    # Em monorepo, verifica o package.json do app quando o build é de um subprojeto
    if build_dir is not None:
        try:
            rel_build = build_dir.relative_to(raiz)
            if len(rel_build.parts) >= 3 and rel_build.parts[0] in ("apps", "packages"):
                app_dir = raiz / rel_build.parts[0] / rel_build.parts[1]
                pkg_app = _ler_pkg(app_dir)
                scripts_app = (pkg_app.get("scripts") or {}) if isinstance(pkg_app, dict) else {}
                if "build" in scripts_app and "build" not in scripts_raiz:
                    rel_app = app_dir.relative_to(raiz).as_posix()
                    return f"cd {rel_app} && {prefixo} build"
        except ValueError:
            pass

    if "build" in scripts_raiz:
        return f"{prefixo} build"
    for s in scripts_raiz:
        if "build" in s.lower():
            return f"{prefixo} {s}"
    return "npm run build"


def _mtime_mais_recente_codigo(raiz, app_root=None):
    alvos = []
    bases = [raiz]
    if app_root and app_root != raiz:
        bases.append(app_root)
    for base in bases:
        for pasta_nome in ("src", "app", "pages", "components", "public"):
            p = base / pasta_nome
            if p.is_dir():
                alvos.append(p)
        idx = base / "index.html"
        if idx.is_file():
            alvos.append(idx)

    mais_novo = 0.0
    for alvo in alvos:
        if alvo.is_file():
            try:
                mais_novo = max(mais_novo, alvo.stat().st_mtime)
            except OSError:
                pass
            continue
        for dirpath, dirnames, filenames in os.walk(alvo):
            dirnames[:] = [d for d in dirnames if d not in DIRS_IGNORADAS_CODIGO]
            for fn in filenames:
                try:
                    mais_novo = max(mais_novo, (Path(dirpath) / fn).stat().st_mtime)
                except OSError:
                    continue
    return mais_novo


def _encontrar_build(raiz, info, pasta_build=None):
    """Localiza a pasta de build sem jamais executá-lo."""
    candidato = None
    app_root = raiz
    if pasta_build:
        p = Path(pasta_build)
        candidato = p if p.is_absolute() else (raiz / p)
        candidato = candidato.resolve()
    else:
        sb = info.get("saida_build") or {}
        if sb.get("pasta") and sb.get("existe"):
            candidato = (raiz / sb["pasta"]).resolve()
        else:
            # Em monorepo, procura apps/*/dist, packages/*/dist com index.html
            for app_dir in _detectar_apps_monorepo(raiz):
                for sub_nome in ("dist", "build", "out"):
                    sub = app_dir / sub_nome
                    if sub.is_dir() and (sub / "index.html").is_file():
                        candidato = sub.resolve()
                        app_root = app_dir.resolve()
                        break
                if candidato is not None:
                    break

    cmd_build = _comando_build(raiz, info, candidato)
    if candidato is None or not candidato.is_dir():
        pasta_txt = None
        if pasta_build:
            pasta_txt = str(pasta_build)
        elif (info.get("saida_build") or {}).get("pasta"):
            pasta_txt = info["saida_build"]["pasta"]
        return {
            "pasta": pasta_txt,
            "pasta_abs": None,
            "pasta_html_abs": None,
            "existe": False,
            "desatualizado": False,
            "data": None,
            "comando": cmd_build,
            "tem_index": False,
            "eh_ssr_sem_html": False,
            "app_root": app_root,
        }

    try:
        pasta_rel = candidato.relative_to(raiz).as_posix()
    except ValueError:
        pasta_rel = str(candidato)

    # Astro SSR com adapter gera dist/client/ e dist/server/
    pasta_html = candidato
    if not (candidato / "index.html").is_file() and (candidato / "client").is_dir():
        pasta_html = candidato / "client"
    # Next.js padrão gera .next/server/app
    if candidato.name == ".next" and (candidato / "server" / "app").is_dir():
        pasta_html = candidato / "server" / "app"

    index_html = pasta_html / "index.html"
    tem_index = index_html.is_file()

    # Descobre arquivo de referência para data e verifica se há qualquer .html
    htmls = []
    for dp, dns, fns in os.walk(pasta_html):
        dns[:] = [d for d in dns if d not in ("node_modules", ".git")]
        for fn in fns:
            if fn.lower().endswith(".html"):
                htmls.append(Path(dp) / fn)
    ref_mtime = None
    if tem_index:
        ref_mtime = index_html.stat().st_mtime
    elif htmls:
        ref_mtime = max(h.stat().st_mtime for h in htmls)
    else:
        try:
            ref_mtime = candidato.stat().st_mtime
        except OSError:
            ref_mtime = None

    data_str = (
        datetime.fromtimestamp(ref_mtime).strftime("%d/%m/%Y")
        if ref_mtime is not None
        else None
    )
    mtime_codigo = _mtime_mais_recente_codigo(raiz, app_root=app_root)
    desatualizado = bool(
        ref_mtime is not None and mtime_codigo > 0 and mtime_codigo > ref_mtime
    )
    eh_ssr_sem_html = not htmls and not tem_index

    return {
        "pasta": pasta_rel,
        "pasta_abs": candidato,
        "pasta_html_abs": pasta_html,
        "existe": True,
        "desatualizado": desatualizado,
        "data": data_str,
        "comando": cmd_build,
        "tem_index": tem_index,
        "eh_ssr_sem_html": eh_ssr_sem_html,
        "app_root": app_root,
    }


def _resolver_dominio_oficial(raiz, info, textos, url_cli=None):
    """Resolve domínio oficial: astro.site, metadataBase, --url ou dominios_encontrados."""
    # 1. astro.site
    astro = info.get("astro") or {}
    site_astro = astro.get("site_resolvido") or astro.get("site")
    if isinstance(site_astro, str) and site_astro.startswith(("http://", "https://")):
        p = urlparse(site_astro)
        if p.netloc:
            cfg = next((c.name for c in sorted(raiz.glob("astro.config.*")) if c.is_file()), "astro.config")
            return f"{p.scheme.lower()}://{p.netloc}", cfg

    # 2. metadataBase do Next.js
    for rel_str, conteudo in sorted(textos.items()):
        if re.match(r"^(?:src/)?app/layout\.[^/]+$", rel_str):
            limpo = _limpar_comentarios_js(conteudo)
            m = re.search(
                r"\bmetadataBase\s*:\s*new\s+URL\(\s*['\"`](https?://[^'\"`\s]+)['\"`]",
                limpo,
            )
            if m:
                p = urlparse(m.group(1))
                if p.netloc:
                    return f"{p.scheme.lower()}://{p.netloc}", rel_str
            m_var = re.search(r"\bmetadataBase\s*:\s*new\s+URL\(\s*([A-Za-z_$][\w$]*)\s*\)", limpo)
            if m_var:
                resolvido = detectar_projeto._resolver_constante_url(
                    raiz, f"(expressão) {m_var.group(1)}"
                )
                if resolvido:
                    return resolvido, rel_str

    # 3. --url
    if url_cli:
        norm = extrair_pagina._normalizar_url_listar(url_cli)
        p = urlparse(norm)
        if p.scheme.lower() in ("http", "https") and p.netloc:
            return f"{p.scheme.lower()}://{p.netloc}", "--url"

    # 4. dominios_encontrados (ignorando placeholders comuns)
    for d in info.get("dominios_encontrados") or []:
        dom = d.get("dominio") or ""
        host = (urlparse(dom).hostname or "").lower()
        if not host or host in DOMINIOS_PLACEHOLDER:
            continue
        fonte = (d.get("fonte") or "achado em links do código") + " — provável, confirme com o dev qual é o domínio oficial"
        return dom, fonte

    return None, None


def _identificar_framework(raiz, info):
    nomes = [f["nome"] for f in (info.get("frameworks") or [])]
    if "astro" in nomes:
        return "Astro"
    if "next" in nomes:
        return "Next.js"
    if "nuxt" in nomes:
        return "Nuxt"
    if "@sveltejs/kit" in nomes:
        return "SvelteKit"
    if "gatsby" in nomes:
        return "Gatsby"
    if "hugo" in nomes:
        return "Hugo"
    if "jekyll" in nomes:
        return "Jekyll"
    if "wordpress" in nomes:
        return "WordPress"
    if "react" in nomes and "vite" in nomes:
        return "React + Vite"
    if "react" in nomes and "react-scripts" in nomes:
        return "React (CRA)"
    if "vite" in nomes:
        return "Vite"
    if info.get("html_estatico"):
        return "HTML estático"
    # Monorepo: tenta identificar pelo app
    for app_dir in _detectar_apps_monorepo(raiz):
        pkg = _ler_pkg(app_dir)
        deps = {**(pkg.get("dependencies") or {}), **(pkg.get("devDependencies") or {})}
        if "react" in deps and "vite" in deps:
            return "React + Vite"
        if "astro" in deps:
            return "Astro"
        if "next" in deps:
            return "Next.js"
    return "Projeto web"


# ---------------------------------------------------------------------------
# Avaliadores dos 19 itens
# ---------------------------------------------------------------------------


def _avaliar_robots_codigo(raiz, info, textos, build_info):
    provas = []
    fontes = []
    sem_sitemap_obs = False
    achou_algo = False

    robots_codigo = list(info.get("robots") or [])
    app_root = build_info.get("app_root")
    if app_root and app_root != raiz and (app_root / "public" / "robots.txt").is_file():
        rel = (app_root / "public" / "robots.txt").relative_to(raiz).as_posix()
        if rel not in robots_codigo:
            robots_codigo.append(rel)

    for rel_str in robots_codigo:
        achou_algo = True
        conteudo = textos.get(rel_str)
        if conteudo is None:
            try:
                conteudo = (raiz / rel_str).read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
        if rel_str.endswith(".txt"):
            res = extrair_pagina.analisar_robots_texto(conteudo)
            if res["robos"].get("Googlebot") == "bloqueado":
                m_dis = re.search(r"^\s*Disallow\s*:\s*/\s*$", conteudo, re.I | re.M)
                ln = _numero_linha(conteudo, m_dis.start()) if m_dis else 1
                provas.append(f"{rel_str}:{ln} bloqueia todo o site (`Disallow: /`)")
            elif not res.get("sitemaps"):
                sem_sitemap_obs = True
            fontes.append(f"{rel_str}:1")
        else:
            # Rota dinâmica (robots.txt.ts, app/robots.ts)
            limpo = _limpar_comentarios_js(conteudo)
            m_dis = re.search(
                r"""(?:Disallow\s*:\s*/(?:\s|\\n)|disallow\s*:\s*(?:\[\s*)?['"]\/['"])""",
                limpo,
                re.I,
            )
            if m_dis and "allow" not in limpo[max(0, m_dis.start() - 80):m_dis.start() + 80].lower():
                ln = _numero_linha(conteudo, m_dis.start())
                provas.append(f"{rel_str}:{ln} pode estar bloqueando `/` (`Disallow: /`)")
            if "sitemap" not in limpo.lower():
                sem_sitemap_obs = True
            fontes.append(f"{rel_str}:1")

    if build_info["existe"]:
        rob_build = build_info["pasta_html_abs"] / "robots.txt"
        if rob_build.is_file():
            achou_algo = True
            txt = rob_build.read_text(encoding="utf-8", errors="replace")
            res_b = extrair_pagina.analisar_robots_texto(txt)
            rel_b = f"{build_info['pasta']}/robots.txt"
            if res_b["robos"].get("Googlebot") == "bloqueado":
                m_dis = re.search(r"^\s*Disallow\s*:\s*/\s*$", txt, re.I | re.M)
                ln = _numero_linha(txt, m_dis.start()) if m_dis else 1
                provas.append(f"{rel_b}:{ln} bloqueia rastreamento (`Disallow: /`)")
            if not res_b.get("sitemaps"):
                sem_sitemap_obs = True
            if rel_b not in fontes:
                fontes.append(rel_b)

    if not achou_algo:
        return auditar._item(
            "robots",
            "rastreio",
            "robots.txt",
            "problema",
            ["Nenhum robots.txt nem rota robots encontrada no código nem no build"],
            "código + build" if build_info["existe"] else "código",
        )

    fonte = "código + build" if build_info["existe"] else "código"
    if provas:
        return auditar._item("robots", "rastreio", "robots.txt", "problema", auditar._limitar_provas(provas), fonte)

    msg = f"Encontrado em {', '.join(fontes[:2])} (Googlebot liberado)"
    if sem_sitemap_obs:
        msg += " — observação: sem linha `Sitemap:`"
    return auditar._item("robots", "rastreio", "robots.txt", "ok", [msg], fonte)


def _coletar_urls_e_lastmods_sitemap_local(build_html_dir):
    sitemaps = sorted(build_html_dir.glob("sitemap*.xml"))
    if not sitemaps:
        return [], [], [], {}
    urls = []
    erros = []
    arquivos_lidos = []
    lastmods = {}
    vistos = set()

    def ler_xml(arq):
        if arq in vistos or not arq.is_file():
            return
        vistos.add(arq)
        arquivos_lidos.append(arq.name)
        try:
            root = ET.fromstring(arq.read_bytes())
        except ET.ParseError as e:
            erros.append(f"{arq.name}: XML inválido ({e})")
            return
        locs = []
        for item in root:
            tipo_item = extrair_pagina._tag_local(item.tag)
            if tipo_item not in ("url", "sitemap"):
                continue
            loc_val = None
            lastmod_val = None
            for el in item:
                tag_loc = extrair_pagina._tag_local(el.tag)
                if tag_loc == "loc" and el.text and el.text.strip() and loc_val is None:
                    loc_val = el.text.strip()
                elif tag_loc == "lastmod" and el.text and el.text.strip() and lastmod_val is None:
                    lastmod_val = extrair_pagina._extrair_data_iso(el.text.strip())
            if loc_val is not None:
                locs.append(loc_val)
                if tipo_item == "url" and lastmod_val is not None:
                    lastmods[loc_val] = lastmod_val
        if extrair_pagina._tag_local(root.tag) == "sitemapindex":
            for sub_url in locs:
                nome_sub = Path(urlparse(sub_url).path).name
                if nome_sub:
                    ler_xml(build_html_dir / nome_sub)
        else:
            urls.extend(locs)

    for sm in sitemaps:
        if "index" in sm.name:
            ler_xml(sm)
    for sm in sitemaps:
        ler_xml(sm)
    return urls, erros, arquivos_lidos, lastmods


def _coletar_urls_sitemap_local(build_html_dir):
    urls, erros, arquivos_lidos, _ = _coletar_urls_e_lastmods_sitemap_local(build_html_dir)
    return urls, erros, arquivos_lidos


def _avaliar_sitemap_codigo(raiz, info, textos, build_info, dominio_oficial):
    provas = []
    sitemaps_codigo = list(info.get("sitemap") or [])
    app_root = build_info.get("app_root")
    if app_root and app_root != raiz:
        for p in sorted((app_root / "public").glob("sitemap*.xml")) if (app_root / "public").is_dir() else []:
            rel = p.relative_to(raiz).as_posix()
            if rel not in sitemaps_codigo:
                sitemaps_codigo.append(rel)

    # Astro com @astrojs/sitemap e sem `site`
    astro = info.get("astro") or {}
    usa_astro_sitemap = "@astrojs/sitemap" in sitemaps_codigo or "@astrojs/sitemap" in (astro.get("integracoes") or [])
    if usa_astro_sitemap and not astro.get("site"):
        cfg_rel = next((c.name for c in sorted(raiz.glob("astro.config.*")) if c.is_file()), "astro.config.mjs")
        cfg_txt = textos.get(cfg_rel, "")
        m_sm = re.search(r"sitemap|defineConfig", cfg_txt)
        ln = _numero_linha(cfg_txt, m_sm.start()) if m_sm else 1
        provas.append(f"{cfg_rel}:{ln} usa `@astrojs/sitemap` sem `site` definido (gera URLs sem domínio)")

    _RE_HOST_REQ = re.compile(r"\b(?:url\.origin|Astro\.url\.origin|Astro\.url\.host|new URL\(request\.url\)|request\.url|req\.headers\.host|headers\(\)\.get\(['\"]host)")
    for rel_str, conteudo in sorted(textos.items()):
        nome = Path(rel_str).name.lower()
        if not nome.startswith("sitemap") or Path(rel_str).suffix.lower() not in (".ts", ".js", ".mjs", ".tsx", ".jsx", ".astro"):
            continue
        m_h = _RE_HOST_REQ.search(conteudo)
        if m_h:
            provas.append(
                f"{rel_str}:{_numero_linha(conteudo, m_h.start())} monta as URLs com o host da requisição "
                f"(`{m_h.group(0)}`): acessado por *.workers.dev, preview ou IP, o sitemap lista o domínio errado; use o domínio oficial fixo"
            )

    urls_build, erros_xml, arqs_build = ([], [], [])
    if build_info["existe"]:
        urls_build, erros_xml, arqs_build = _coletar_urls_sitemap_local(build_info["pasta_html_abs"])
        for err in erros_xml:
            provas.append(f"{build_info['pasta']}/{err}")

    if not sitemaps_codigo and not arqs_build:
        return auditar._item(
            "sitemap",
            "rastreio",
            "Sitemap",
            "problema",
            ["Nenhuma geração de sitemap encontrada no código nem no build"],
            "código + build" if build_info["existe"] else "código",
        )

    host_oficial = _sem_www(urlparse(dominio_oficial).hostname) if dominio_oficial else ""
    for u in urls_build:
        p = urlparse(u)
        h = (p.hostname or "").lower()
        if h in ("localhost", "127.0.0.1") or h.endswith(extrair_pagina.HOSTS_DE_TESTE) or h.startswith(extrair_pagina.PREFIXOS_DE_TESTE):
            provas.append(f"{build_info['pasta']}/{arqs_build[0]} lista URL de teste/local: {u}")
            break
        if host_oficial and h and _sem_www(h) != host_oficial:
            provas.append(
                f"{build_info['pasta']}/{arqs_build[0]} lista domínio diferente do oficial ({h} != {host_oficial})"
            )
            break

    fonte = "código + build" if build_info["existe"] else "código"
    if provas:
        return auditar._item("sitemap", "rastreio", "Sitemap", "problema", auditar._limitar_provas(provas), fonte)

    if urls_build and not dominio_oficial:
        return auditar._nao_conferido(
            "sitemap",
            "rastreio",
            "Sitemap",
            "domínio oficial não identificado para validar URLs do sitemap",
            None,
            fonte=fonte,
            evidencia=[f"{len(urls_build)} URLs no sitemap"],
            extra={"pergunta": "qual é o domínio oficial?"},
        )

    detalhes = list(sitemaps_codigo[:2])
    if urls_build:
        detalhes.append(f"{len(urls_build)} URLs no build")
    return auditar._item("sitemap", "rastreio", "Sitemap", "ok", ["; ".join(detalhes)], fonte)


def _avaliar_http_www_codigo(textos, dominio_oficial):
    regras_encontradas = []
    problemas = []
    host_oficial = (urlparse(dominio_oficial).hostname or "").lower() if dominio_oficial else ""

    for rel_str, conteudo in sorted(textos.items()):
        if not _eh_config_hospedagem(rel_str) and not re.match(r"^(?:astro|next)\.config\.", Path(rel_str).name):
            continue
        for idx, linha in enumerate(conteudo.splitlines(), 1):
            l_strip = linha.strip()
            if not l_strip or l_strip.startswith(("#", "//")):
                continue
            # _redirects ou nginx return/rewrite ou netlify/vercel redirect envolvendo http/www/domínio
            m_redir = re.search(
                r"(?:return\s+(30[1278])\s+(https?://[^\s;]+)|"
                r"(?:^|\s)(https?://[^\s]+)\s+(https?://[^\s]+)\s+(30[1278])|"
                r"destination\s*['\"]?\s*[:=]\s*['\"](https?://[^'\"]+)['\"])",
                l_strip,
                re.I,
            )
            if not m_redir:
                continue
            status = m_redir.group(1) or m_redir.group(4)
            destino = m_redir.group(2) or m_redir.group(3) or m_redir.group(5)
            if not destino or "$" in destino:
                if "$" in (destino or "") and "https://" in destino and "301" in l_strip:
                    regras_encontradas.append(f"{rel_str}:{idx}")
                continue
            p_dest = urlparse(destino)
            h_dest = (p_dest.hostname or "").lower()
            if not h_dest or h_dest in ("localhost", "127.0.0.1"):
                continue
            regras_encontradas.append(f"{rel_str}:{idx}")
            if p_dest.scheme.lower() == "http":
                problemas.append(f"{rel_str}:{idx} redireciona para `http://` ({destino})")
            elif h_dest.endswith(extrair_pagina.HOSTS_DE_TESTE):
                problemas.append(f"{rel_str}:{idx} redireciona para host de teste ({destino})")
            elif host_oficial and _sem_www(h_dest) != _sem_www(host_oficial):
                problemas.append(
                    f"{rel_str}:{idx} redireciona para domínio diferente do oficial ({destino})"
                )
            elif host_oficial and h_dest != host_oficial and _sem_www(h_dest) == _sem_www(host_oficial):
                problemas.append(
                    f"{rel_str}:{idx} redireciona para `{h_dest}` em vez do oficial `{host_oficial}`"
                )
            elif status and status not in ("301", "308"):
                problemas.append(f"{rel_str}:{idx} usa redirecionamento temporário {status} para {destino}")

    if problemas:
        return auditar._item(
            "http_www",
            "rastreio",
            "http/www redirecionam",
            "problema",
            auditar._limitar_provas(problemas),
            "código",
        )

    if regras_encontradas:
        return auditar._item(
            "http_www",
            "rastreio",
            "http/www redirecionam",
            "ok",
            [f"Regra de redirecionamento em {', '.join(regras_encontradas[:2])}"],
            "código",
        )

    alvo_cmd = dominio_oficial or "<url>"
    return auditar._nao_conferido(
        "http_www",
        "rastreio",
        "http/www redirecionam",
        "costuma ficar no painel (Cloudflare, Vercel, nginx do servidor)",
        f"python3 scripts/auditar.py {alvo_cmd}",
        fonte="código",
        extra={"sem_regra_no_codigo": True},
    )


def _carregar_redirects_simples(raiz, textos):
    """Extrai origens cobertas por _redirects, vercel.json, netlify.toml e config."""
    origens = set()
    tem_catch_all = False
    for rel_str, conteudo in textos.items():
        nome = Path(rel_str).name.lower()
        if nome == "_redirects":
            for linha in conteudo.splitlines():
                l = linha.strip()
                if not l or l.startswith("#"):
                    continue
                partes = l.split()
                if len(partes) >= 2 and partes[0].startswith("/"):
                    origens.add(partes[0].rstrip("/") or "/")
                    if "*" in partes[0]:
                        tem_catch_all = True
        elif nome == "vercel.json":
            try:
                dados = json.loads(_limpar_comentarios_js(conteudo))
            except json.JSONDecodeError:
                continue
            for chave in ("redirects", "rewrites"):
                for r in dados.get(chave) or []:
                    if isinstance(r, dict) and isinstance(r.get("source"), str):
                        src = r["source"]
                        if "(.*)" in src or ":path*" in src:
                            tem_catch_all = True
                        origens.add(src.rstrip("/") or "/")
        elif nome == "netlify.toml":
            for m in re.finditer(r"""\bfrom\s*=\s*['"]([^'"]+)['"]""", conteudo):
                origens.add(m.group(1).rstrip("/") or "/")
                if "*" in m.group(1):
                    tem_catch_all = True
    return origens, tem_catch_all


def _caminho_existe_no_build(caminho_url, build_html_dir, public_dir, redirects_origens):
    limpo = unquote(caminho_url).split("#", 1)[0].split("?", 1)[0]
    rel = limpo.lstrip("/")
    if not rel:
        return (build_html_dir / "index.html").is_file()

    # Tenta arquivo direto, .html e /index.html (cobre trailingSlash always/never/ignore)
    candidatos = [
        build_html_dir / rel,
        build_html_dir / (rel.rstrip("/") + ".html"),
        build_html_dir / rel.rstrip("/") / "index.html",
    ]
    if public_dir and public_dir.is_dir():
        candidatos.extend([
            public_dir / rel,
            public_dir / rel.rstrip("/") / "index.html",
        ])

    for c in candidatos:
        try:
            c.resolve().relative_to((public_dir if public_dir and public_dir in c.parents else build_html_dir).resolve())
        except ValueError:
            continue
        if c.is_file():
            return True

    norm = "/" + rel.rstrip("/")
    return norm in redirects_origens or ("/" + rel) in redirects_origens


def _eh_build_ssr(info, build_info):
    astro = info.get("astro") or {}
    if astro.get("output") == "server" and not build_info["tem_index"]:
        return True
    nxt = info.get("next") or {}
    if any(f["nome"] == "next" for f in (info.get("frameworks") or [])) and nxt.get("output") != "export" and not build_info["tem_index"]:
        return True
    return build_info["eh_ssr_sem_html"]


def _detectar_fallback_spa(textos):
    """Regras que devolvem index.html (200) para qualquer endereço: soft 404."""
    achados = []
    for rel_str, conteudo in sorted(textos.items()):
        nome = Path(rel_str).name.lower()
        if nome == "vercel.json":
            m = re.search(r'"source"\s*:\s*"/\(\.\*\)"\s*,\s*"destination"\s*:\s*"/index\.html"', conteudo)
            if m:
                achados.append(f"{rel_str}:{_numero_linha(conteudo, m.start())} reescreve `/(.*)` para `/index.html`")
        elif nome.endswith(".conf") or nome == "nginx.conf":
            for idx, linha in enumerate(conteudo.splitlines(), 1):
                if re.search(r"^\s*try_files\b.*\s/index\.html\s*;", linha):
                    achados.append(f"{rel_str}:{idx} `{linha.strip()}`")
        elif nome == "_redirects":
            for idx, linha in enumerate(conteudo.splitlines(), 1):
                if re.match(r"^\s*/\*\s+/index\.html\s+200\b", linha):
                    achados.append(f"{rel_str}:{idx} `{linha.strip()}`")
        elif nome.startswith("wrangler.") and "single-page-application" in conteudo:
            idx = _numero_linha(conteudo, conteudo.find("single-page-application"))
            achados.append(f"{rel_str}:{idx} `not_found_handling: single-page-application`")
    return achados


def _avaliar_links_quebrados_codigo(raiz, info, textos, build_info, paginas_build):
    fallback = _detectar_fallback_spa(textos)
    if fallback:
        provas_fb = [
            f"{f} — endereço inexistente responde 200 com a página inicial (soft 404); "
            "responda 404 para rotas que não existem (e não sirva HTML no lugar de robots.txt/sitemap.xml)"
            for f in fallback[:3]
        ]
        if not build_info["existe"] or _eh_build_ssr(info, build_info) or not paginas_build:
            provas_fb.append("links internos do build não conferidos (sem HTML estático)")
            return auditar._item("links_quebrados", "rastreio", "Links quebrados", "problema", provas_fb, "código")
    else:
        provas_fb = []
    if not build_info["existe"]:
        return auditar._nao_conferido(
            "links_quebrados",
            "rastreio",
            "Links quebrados",
            "sem build",
            build_info["comando"],
            fonte="build",
        )
    if _eh_build_ssr(info, build_info) or not paginas_build:
        return auditar._nao_conferido(
            "links_quebrados",
            "rastreio",
            "Links quebrados",
            "build SSR sem rotas dinâmicas no HTML estático",
            f"python3 scripts/auditar.py <url>",
            fonte="build",
        )

    app_root = build_info.get("app_root") or raiz
    public_dir = app_root / "public"
    if not public_dir.is_dir() and (raiz / "public").is_dir():
        public_dir = raiz / "public"

    redirects_origens, _ = _carregar_redirects_simples(raiz, textos)
    build_html_dir = build_info["pasta_html_abs"]
    pasta_lbl = build_info["pasta"]
    quebrados = []
    total_verificados = 0

    for pg in paginas_build:
        arq_html = pg.get("arquivo") or "index.html"
        for link in pg.get("links_internos") or []:
            caminho = urlparse(link).path or "/"
            total_verificados += 1
            if not _caminho_existe_no_build(caminho, build_html_dir, public_dir, redirects_origens):
                onde_cod = _achar_trecho_codigo(textos, f'"{caminho}"') or _achar_trecho_codigo(
                    textos, f"'{caminho}'"
                )
                det = f"{pasta_lbl}/{arq_html} aponta para `{caminho}` (ausente no build)"
                if onde_cod:
                    det += f" [código: {onde_cod}]"
                quebrados.append(det)

    if quebrados or provas_fb:
        return auditar._item(
            "links_quebrados",
            "rastreio",
            "Links quebrados",
            "problema",
            provas_fb + auditar._limitar_provas(quebrados) if quebrados else provas_fb,
            "código + build" if provas_fb else "build",
        )

    msg = f"0 links internos quebrados no build ({total_verificados} verificados)"
    if info.get("spa_suspeita"):
        msg += " — rotas internas montadas via JS não são cobertas pelo HTML estático"
    return auditar._item("links_quebrados", "rastreio", "Links quebrados", "ok", [msg], "build")


def _eh_pagina_erro_nome(rel_str):
    nome = Path(rel_str).stem.lower()
    return nome in ("404", "500", "_not-found", "not-found", "error", "_error")


_RE_AREA_PRIVADA = re.compile(
    r"(?:^|[/_\-.])(inquilino|admin|login|entrar|sair|painel|conta|area-do-cliente|cliente|dashboard|"
    r"obrigado|privacidade|politica-de-privacidade|termos|termo-de-uso|cookies|404|500)(?:[/_\-.]|$)",
    re.I,
)


def _eh_area_privada(caminho):
    return bool(_RE_AREA_PRIVADA.search(caminho or ""))


def _avaliar_noindex_codigo(textos, build_info, resumo_build):
    provas = []
    intencionais = []

    for rel_str, conteudo in sorted(textos.items()):
        if _eh_pagina_erro_nome(rel_str):
            continue

        # 1. Meta robots / googlebot no código-fonte
        for m in _RE_META_TAG.finditer(conteudo):
            tag = m.group(0)
            if not _RE_META_ROBOTS_NOME.search(tag):
                continue
            if "noindex" not in tag.lower():
                continue
            ln = _numero_linha(conteudo, m.start())
            m_env = _RE_ENV_VAR.search(tag)
            if m_env:
                var = m_env.group(1)
                # Verifica inversão óbvia: PROD ? 'noindex' ou === 'production' ? 'noindex'
                invertido = bool(
                    re.search(r"PROD\s*\?\s*['\"][^'\"]*noindex", tag)
                    or re.search(r"===\s*['\"]production['\"]\s*\?\s*['\"][^'\"]*noindex", tag)
                )
                if invertido:
                    provas.append(
                        f"{rel_str}:{ln} `noindex` condicionado a `{var}` (lógica invertida: bloqueia produção)"
                    )
                else:
                    intencionais.append(
                        f"{rel_str}:{ln} `noindex` condicionado a `{var}` (confira se não ativa em produção)"
                    )
            else:
                # Ignora prop opcional padrão false: noindex ? 'noindex' : 'index'
                if re.search(r"\bnoindex\s*\?\s*['\"][^'\"]*noindex", tag, re.I):
                    if re.search(r"\bnoindex\s*=\s*false\b", conteudo):
                        continue
                # Condição JSX/Astro na mesma linha: {condicao && <meta ... noindex ...>}
                linha_atual = conteudo.splitlines()[ln - 1]
                m_cond = re.search(r"\{([A-Za-z0-9_$.!]+)\s*&&\s*<meta\b", linha_atual)
                if m_cond:
                    intencionais.append(
                        f"{rel_str}:{ln} `noindex` só quando `{m_cond.group(1)}` (confira se nunca vale em produção)"
                    )
                elif _eh_area_privada(rel_str):
                    intencionais.append(f"{rel_str}:{ln} `noindex` em área privada/legal (correto)")
                else:
                    provas.append(f"{rel_str}:{ln} contém diretiva `noindex`")

        # 2. Next.js metadata: robots: { index: false }
        if re.search(r"\.(?:tsx|ts|jsx|js)$", rel_str):
            limpo = _limpar_comentarios_js(conteudo)
            m_rob = re.search(r"\brobots\s*:\s*\{[^}]*\bindex\s*:\s*false\b", limpo, re.S)
            if m_rob:
                ln = _numero_linha(limpo, m_rob.start())
                provas.append(f"{rel_str}:{ln} `robots.index: false` no metadata")

        # 3. _headers / nginx com X-Robots-Tag noindex fora de contexto de preview
        nome_cfg = Path(rel_str).name.lower()
        if nome_cfg == "_headers" or nome_cfg == "nginx.conf" or rel_str.endswith(".conf"):
            for idx, linha in enumerate(conteudo.splitlines(), 1):
                if "x-robots-tag" in linha.lower() and "noindex" in linha.lower():
                    provas.append(f"{rel_str}:{idx} envia `X-Robots-Tag: noindex` (confira para quais caminhos)")

    if build_info["existe"] and resumo_build:
        for u in resumo_build.get("com_noindex") or []:
            caminho = urlparse(u).path or "/"
            if _eh_area_privada(caminho):
                intencionais.append(f"{build_info['pasta']}: `{caminho}` com `noindex` (área privada/legal)")
            else:
                provas.append(f"{build_info['pasta']}: página `{caminho}` tem `noindex`")

    fonte = "código + build" if build_info["existe"] else "código"
    if provas:
        if intencionais:
            provas.append("Intencional (não é erro): " + "; ".join(intencionais[:3]))
        return auditar._item(
            "noindex",
            "rastreio",
            "Indexação (noindex e canonical)",
            "problema",
            auditar._limitar_provas(provas),
            fonte,
        )
    ev_ok = ["Nenhum `noindex` bloqueando páginas públicas no código" + (" nem no build" if build_info["existe"] else "")]
    if intencionais:
        ev_ok.append("Intencional: " + "; ".join(intencionais[:4]))
    return auditar._item(
        "noindex",
        "rastreio",
        "Indexação (noindex e canonical)",
        "ok",
        ev_ok,
        fonte,
    )


def _avaliar_title_meta_codigo(info, textos, build_info, paginas_build, resumo_build):
    # Aponta o layout raiz no código
    layouts_info = []
    for lay in info.get("layouts") or []:
        txt = textos.get(lay, "")
        m_t = _RE_TITLE_TAG.search(txt) or _RE_NEXT_META.search(txt)
        m_d = _RE_META_DESC.search(txt)
        if m_t:
            layouts_info.append(f"{lay}:{_numero_linha(txt, m_t.start())}")
        elif m_d:
            layouts_info.append(f"{lay}:{_numero_linha(txt, m_d.start())}")
        elif txt:
            layouts_info.append(f"{lay}:1")

    if not build_info["existe"]:
        evid = []
        if layouts_info:
            evid.append(f"Layout raiz conferido no código: {', '.join(layouts_info[:2])}")
        return auditar._nao_conferido(
            "title_meta",
            "pagina",
            "Title e meta description",
            "sem build",
            build_info["comando"],
            fonte="código",
            evidencia=evid,
        )

    if _eh_build_ssr(info, build_info) or not resumo_build:
        evid = [f"Layout: {', '.join(layouts_info[:2])}"] if layouts_info else []
        return auditar._nao_conferido(
            "title_meta",
            "pagina",
            "Title e meta description",
            "build SSR sem páginas HTML estáticas",
            f"python3 scripts/auditar.py <url>",
            fonte="código + build",
            evidencia=evid,
        )

    total = len(paginas_build)
    sem_t = resumo_build.get("sem_title") or []
    sem_d = resumo_build.get("sem_description") or []
    dup_t = resumo_build.get("titles_duplicados") or {}
    dup_d = resumo_build.get("descriptions_duplicadas") or {}

    provas = []
    lay_ref = f" (layout: {layouts_info[0]})" if layouts_info else ""
    if sem_t:
        caminhos = [urlparse(u).path or "/" for u in sem_t[:3]]
        provas.append(f"{len(sem_t)} de {total} páginas sem `<title>` ({', '.join(caminhos)}){lay_ref}")
    if sem_d:
        caminhos = [urlparse(u).path or "/" for u in sem_d[:3]]
        provas.append(f"{len(sem_d)} de {total} páginas sem meta description ({', '.join(caminhos)}){lay_ref}")
    for t, urls in list(dup_t.items())[:2]:
        caminhos = [urlparse(u).path or "/" for u in urls[:3]]
        provas.append(f"Title duplicado em {len(urls)} páginas: '{t[:45]}' ({', '.join(caminhos)}){lay_ref}")
    for d, urls in list(dup_d.items())[:2]:
        caminhos = [urlparse(u).path or "/" for u in urls[:3]]
        provas.append(f"Meta description duplicada em {len(urls)} páginas: '{d[:45]}' ({', '.join(caminhos)}){lay_ref}")

    if provas:
        return auditar._item(
            "title_meta",
            "pagina",
            "Title e meta description",
            "problema",
            auditar._limitar_provas(provas),
            "código + build",
        )

    ok_msg = f"Titles e meta descriptions presentes e únicos em {total} página(s) do build"
    if layouts_info:
        ok_msg += f" ({layouts_info[0]})"
    return auditar._item("title_meta", "pagina", "Title e meta description", "ok", [ok_msg], "código + build")


def _avaliar_h1_codigo(info, textos, build_info, paginas_build, resumo_build):
    provas = []
    notas = []
    h1_em_codigo = []
    layouts_set = set(info.get("layouts") or [])

    for rel_str, conteudo in sorted(textos.items()):
        if Path(rel_str).suffix.lower() not in (".astro", ".tsx", ".jsx", ".vue", ".svelte", ".html", ".php"):
            continue
        for m in _RE_H1_TAG.finditer(conteudo):
            ln = _numero_linha(conteudo, m.start())
            loc = f"{rel_str}:{ln}"
            h1_em_codigo.append(loc)
            stem_l = Path(rel_str).stem.lower()
            eh_header_ou_logo = stem_l in (
                "header", "siteheader", "appheader", "mainheader",
                "navbar", "topbar", "logo",
            )
            if eh_header_ou_logo or rel_str in layouts_set:
                notas.append(f"{loc} coloca `<h1>` em cabeçalho/layout (repete em todas as páginas)")

    if build_info["existe"] and not _eh_build_ssr(info, build_info) and resumo_build:
        total = len(paginas_build)
        aus = resumo_build.get("h1_ausente") or []
        mult = resumo_build.get("h1_multiplo") or []
        # Numa SPA sem SSR, o build index.html vem vazio sem H1 por ser client-rendered
        if info.get("spa_suspeita") and total == 1 and aus:
            if not provas:
                return auditar._nao_conferido(
                    "h1",
                    "pagina",
                    "H1 por página",
                    "SPA: o HTML do build vem vazio; o H1 é montado por JavaScript",
                    None,
                    fonte="código + build",
                    evidencia=[f"H1 encontrados no código: {', '.join(h1_em_codigo[:3])}"] if h1_em_codigo else [],
                )
        if not info.get("spa_suspeita"):
            if mult:
                caminhos = [urlparse(u).path or "/" for u in mult[:3]]
                notas.append(f"{len(mult)} de {total} páginas no build com mais de um `<h1>` ({', '.join(caminhos)})")
            if aus:
                caminhos = [urlparse(u).path or "/" for u in aus[:3]]
                provas.append(f"{len(aus)} de {total} páginas no build sem `<h1>` ({', '.join(caminhos)})")

        if notas:
            notas.append(auditar.NOTA_H1_MULTIPLO)
        if provas:
            return auditar._item("h1", "pagina", "H1 por página", "problema",
                                 auditar._limitar_provas(provas + notas), "código + build")
        return auditar._item(
            "h1",
            "pagina",
            "H1 por página",
            "ok",
            auditar._limitar_provas(notas) if notas else [f"1 `<h1>` por página em {total} página(s) do build"],
            "código + build",
        )

    if notas:
        notas.append(auditar.NOTA_H1_MULTIPLO)

    if not h1_em_codigo:
        return auditar._nao_conferido(
            "h1",
            "pagina",
            "H1 por página",
            "sem build e sem `<h1>` achado no código",
            build_info["comando"] if not build_info["existe"] else None,
            fonte="código",
        )

    return auditar._item(
        "h1",
        "pagina",
        "H1 por página",
        "ok",
        [f"`<h1>` encontrados no código ({', '.join(h1_em_codigo[:3])}); sem build para conferir páginas"] + notas,
        "código",
    )


def _avaliar_canonical_codigo(raiz, info, textos, build_info, paginas_build, dominio_oficial):
    provas = []
    nomes_fw = {f["nome"] for f in (info.get("frameworks") or [])}
    astro = info.get("astro") or {}

    # Astro sem `site`
    if "astro" in nomes_fw and not astro.get("site"):
        cfg_rel = next((c.name for c in sorted(raiz.glob("astro.config.*")) if c.is_file()), "astro.config.mjs")
        cfg_txt = textos.get(cfg_rel, "")
        m_cfg = re.search(r"defineConfig|output", cfg_txt)
        ln_cfg = _numero_linha(cfg_txt, m_cfg.start()) if m_cfg else 1
        # Procura uso de Astro.site ou Astro.url no código
        usou_astro_url = None
        for rel_str, conteudo in sorted(textos.items()):
            if rel_str.endswith(".astro"):
                m_u = re.search(r"Astro\.(?:site|url)", conteudo)
                if m_u:
                    usou_astro_url = f"{rel_str}:{_numero_linha(conteudo, m_u.start())}"
                    break
        if usou_astro_url:
            provas.append(f"{cfg_rel}:{ln_cfg} sem `site` definido (afeta canonical em {usou_astro_url})")
        else:
            provas.append(f"{cfg_rel}:{ln_cfg} sem `site` definido para gerar canonical absoluto")

    # Next.js App Router sem metadataBase
    if "next" in nomes_fw and info.get("next_router") in ("app", "ambos"):
        nxt = info.get("next") or {}
        if not nxt.get("metadataBase_encontrado"):
            lay = next((l for l in (info.get("layouts") or []) if "layout" in l), "app/layout.tsx")
            txt_lay = textos.get(lay, "")
            m_l = _RE_NEXT_META.search(txt_lay)
            ln_l = _numero_linha(txt_lay, m_l.start()) if m_l else 1
            provas.append(f"{lay}:{ln_l} sem `metadataBase` (canonical e Open Graph ficam relativos)")

    # Presença de canonical nos layouts / código
    achou_canonical_codigo = False
    for rel_str, conteudo in sorted(textos.items()):
        if Path(rel_str).suffix.lower() not in (".astro", ".tsx", ".ts", ".jsx", ".js", ".html", ".php", ".vue", ".svelte"):
            continue
        m_c = _RE_CANONICAL_CODE.search(conteudo)
        if m_c:
            achou_canonical_codigo = True
            # Verifica se há localhost ou preview hard-coded na linha
            ln = _numero_linha(conteudo, m_c.start())
            trecho = conteudo[max(0, m_c.start() - 40):m_c.end() + 120]
            if re.search(r"https?://(?:localhost|127\.0\.0\.1)", trecho, re.I):
                provas.append(f"{rel_str}:{ln} canonical usa `localhost`")
            elif _RE_PREVIEW_HOST.search(trecho):
                provas.append(f"{rel_str}:{ln} canonical usa domínio de preview")

    if not achou_canonical_codigo:
        lay_ref = (info.get("layouts") or ["index.html"])[0]
        provas.append(f"Nenhum `<link rel=\"canonical\">` encontrado nos layouts ({lay_ref}:1)")

    if build_info["existe"] and not build_info["eh_ssr_sem_html"] and paginas_build:
        host_oficial = _sem_www(urlparse(dominio_oficial).hostname) if dominio_oficial else ""
        sem_can = []
        relativos = []
        hosts_errados = []
        tem_absoluto = False
        for pg in paginas_build:
            arq = pg.get("arquivo") or ""
            if arq and re.match(r"^(404|500|_[^/]*)\.html$", Path(arq).name, re.I):
                continue
            can = (pg.get("canonical") or "").strip()
            if not can:
                sem_can.append(arq or pg["url"])
                continue
            p_can = urlparse(can)
            if p_can.scheme.lower() not in ("http", "https") or not p_can.netloc:
                relativos.append(f"{arq} ({can})")
                continue
            tem_absoluto = True
            h_can = (p_can.hostname or "").lower()
            if h_can in ("localhost", "127.0.0.1") or h_can.endswith(extrair_pagina.HOSTS_DE_TESTE) or h_can.startswith(extrair_pagina.PREFIXOS_DE_TESTE):
                hosts_errados.append(f"{arq} ({can})")
            elif host_oficial and _sem_www(h_can) != host_oficial:
                hosts_errados.append(f"{arq} ({can})")

        if sem_can:
            provas.append(f"{build_info['pasta']}: {len(sem_can)} página(s) sem canonical ({', '.join(sem_can[:3])})")
        if relativos:
            provas.append(f"{build_info['pasta']}: canonical relativo ({', '.join(relativos[:2])})")
        if hosts_errados:
            provas.append(f"{build_info['pasta']}: canonical com host inválido/errado ({', '.join(hosts_errados[:2])})")

        if not provas and tem_absoluto and not dominio_oficial:
            return auditar._nao_conferido(
                "canonical",
                "pagina",
                "Canonical",
                "domínio oficial não identificado para validar o host do canonical",
                None,
                fonte="código + build",
                extra={"pergunta": "qual é o domínio oficial?"},
            )

    fonte = "código + build" if build_info["existe"] else "código"
    if provas:
        return auditar._item("canonical", "pagina", "Canonical", "problema", auditar._limitar_provas(provas), fonte)

    if not build_info["existe"] and not dominio_oficial:
        return auditar._nao_conferido(
            "canonical",
            "pagina",
            "Canonical",
            "sem build e sem domínio oficial identificado",
            build_info["comando"],
            fonte="código",
            extra={"pergunta": "qual é o domínio oficial?"},
        )

    return auditar._item(
        "canonical",
        "pagina",
        "Canonical",
        "ok",
        ["Canonical configurado" + (" e validado no build" if build_info["existe"] else " no código")],
        fonte,
    )


def _avaliar_og_image_codigo(textos, build_info, res_conf_home):
    if not build_info["existe"]:
        return auditar._nao_conferido(
            "og_image",
            "pagina",
            "og:image na home",
            "sem build",
            build_info["comando"],
            fonte="build",
        )
    if not build_info["tem_index"] or res_conf_home is None:
        return auditar._nao_conferido(
            "og_image",
            "pagina",
            "og:image na home",
            "build SSR sem index.html estático",
            build_info["comando"],
            fonte="build",
        )

    og = (res_conf_home.get("compartilhamento") or {}).get("og_image") or {}
    alertas = list(og.get("alertas") or [])
    if not og.get("existe") or alertas:
        provas = alertas or [f"{build_info['pasta']}/index.html sem `og:image`"]
        onde = _achar_trecho_codigo(textos, "og:image")
        if onde:
            provas.append(f"Referência no código: {onde}")
        return auditar._item(
            "og_image",
            "pagina",
            "og:image na home",
            "problema",
            auditar._limitar_provas(provas),
            "build",
        )

    val = og.get("valor") or og.get("url_resolvida")
    return auditar._item(
        "og_image",
        "pagina",
        "og:image na home",
        "ok",
        [f"{build_info['pasta']}/index.html: {val}"],
        "build",
    )


def _avaliar_cwv_codigo(dominio_oficial):
    dom = dominio_oficial or "<domínio>"
    extra = {"pergunta": "qual é o domínio oficial?"} if not dominio_oficial else None
    return auditar._nao_conferido(
        "core_web_vitals",
        "velocidade",
        "Velocidade (Core Web Vitals)",
        "medição exige o site publicado no ar",
        f"python3 scripts/google_dados.py pagespeed {dom}",
        fonte="código",
        extra=extra,
    )


def _listar_imagens_pesadas(raiz, pasta, prefixo_rel=None):
    pesadas = []
    total_imagens = 0
    if not pasta or not pasta.is_dir():
        return pesadas, total_imagens
    for dp, dns, fns in os.walk(pasta):
        dns[:] = sorted(d for d in dns if d not in ("node_modules", ".git"))
        for fn in sorted(fns):
            p = Path(dp) / fn
            if p.suffix.lower() not in EXT_IMAGENS:
                continue
            total_imagens += 1
            try:
                tam = p.stat().st_size
            except OSError:
                continue
            if tam > LIMITE_IMAGEM_CODIGO_BYTES:
                try:
                    rel = p.relative_to(raiz).as_posix()
                except ValueError:
                    rel = f"{prefixo_rel}/{p.relative_to(pasta).as_posix()}" if prefixo_rel else str(p)
                pesadas.append(f"{rel} ({round(tam / 1024, 1)} KB)")
    return pesadas, total_imagens


def _avaliar_peso_codigo(raiz, build_info):
    app_root = build_info.get("app_root") or raiz
    public_dirs = []
    for d in (raiz / "public", app_root / "public"):
        if d.is_dir() and d not in public_dirs:
            public_dirs.append(d)

    imgs_pesadas = []
    qtd_imgs_public = 0
    for pub in public_dirs:
        pes, tot = _listar_imagens_pesadas(raiz, pub)
        imgs_pesadas.extend(pes)
        qtd_imgs_public += tot

    provas = list(imgs_pesadas)
    resumo_js = None
    libs = []

    if build_info["existe"]:
        pes_b, qtd_b = _listar_imagens_pesadas(raiz, build_info["pasta_html_abs"], prefixo_rel=build_info["pasta"])
        for x in pes_b:
            if x not in provas:
                provas.append(x)

        if build_info["tem_index"]:
            res_js = peso_js.analisar_build(
                build_info["pasta_html_abs"], pagina="index.html", limite_kb=LIMITE_JS_GZIP_KB
            )
            resumo_js = f"JS inicial {res_js['total_js_gzip_kb']} KB gzip, CSS {res_js['total_css_gzip_kb']} KB gzip"
            for arq in res_js.get("arquivos") or []:
                for lib in arq.get("bibliotecas") or []:
                    if lib not in libs:
                        libs.append(lib)
            if res_js.get("acima_do_limite"):
                provas.insert(
                    0,
                    f"{build_info['pasta']}/index.html: JS inicial {res_js['total_js_gzip_kb']} KB gzip (> {int(LIMITE_JS_GZIP_KB)} KB)",
                )
            if libs:
                provas.insert(0 if not res_js.get("acima_do_limite") else 1, f"Biblioteca(s) pesada(s) no bundle: {', '.join(libs)}")

        fonte = "código + build"
        if provas:
            return auditar._item("peso", "velocidade", "Peso da página", "problema", auditar._limitar_provas(provas), fonte)
        if not build_info["tem_index"]:
            return auditar._nao_conferido(
                "peso",
                "velocidade",
                "Peso da página",
                "build SSR sem index.html para medir JS inicial; nenhuma imagem > 200 KB",
                build_info["comando"],
                fonte=fonte,
            )
        return auditar._item(
            "peso",
            "velocidade",
            "Peso da página",
            "ok",
            [f"{resumo_js}; sem imagens > 200 KB"],
            fonte,
        )

    # Sem build
    if provas:
        return auditar._item("peso", "velocidade", "Peso da página", "problema", auditar._limitar_provas(provas), "código")

    motivo = (
        "sem build e sem imagens em `public/`"
        if qtd_imgs_public == 0
        else f"sem build para medir JS inicial ({qtd_imgs_public} imagem(ns) em `public/` <= 200 KB)"
    )
    return auditar._nao_conferido(
        "peso",
        "velocidade",
        "Peso da página",
        motivo,
        build_info["comando"],
        fonte="código",
    )


def _checar_nginx_conf(rel_str, conteudo):
    limpo = _limpar_comentarios_hash(conteudo)
    problemas = []
    if not re.search(r"\bgzip\s+on\b", limpo, re.I):
        problemas.append(f"{rel_str}:1 nginx sem `gzip on`")
    else:
        m_gt = re.search(r"\bgzip_types\s+([^;]+);", limpo, re.I)
        tipos_txt = m_gt.group(1).lower() if m_gt else ""
        faltando = []
        if "javascript" not in tipos_txt:
            faltando.append("js")
        if "text/css" not in tipos_txt:
            faltando.append("css")
        if "image/svg+xml" not in tipos_txt:
            faltando.append("svg")
        if faltando:
            ln = _numero_linha(conteudo, m_gt.start()) if m_gt else 1
            problemas.append(f"{rel_str}:{ln} `gzip_types` sem {', '.join(faltando)}")

    tem_cache_assets = bool(
        re.search(r"Cache-Control[^;\n]*(?:immutable|max-age\s*=\s*(?:[89]\d{4,}|\d{6,}))", limpo, re.I)
        or re.search(r"\bexpires\s+(?:\d+[dmy]|max)\b", limpo, re.I)
    )
    if not tem_cache_assets:
        problemas.append(f"{rel_str}:1 nginx sem regra de `Cache-Control` longo para assets estáticos")
    return problemas


def _build_tem_assets_versionados(build_info):
    """True se o build tem arquivo com hash no nome dentro de `assets/`."""
    if not build_info or not build_info.get("existe"):
        return False
    pastas = {build_info.get("pasta_html_abs"), build_info.get("pasta_abs")}
    for base in pastas:
        if not base or not (base / "assets").is_dir():
            continue
        for _dp, _dns, fns in os.walk(base / "assets"):
            if any(conferir_pagina._nome_arquivo_versionado(fn) for fn in fns):
                return True
    return False


def _avaliar_compressao_cache_codigo(info, textos, dominio_oficial, build_info=None):
    # `/assets/` só acusa se o build tem arquivo com hash ali; sem hash, max-age=0 é correto.
    assets_versionados = _build_tem_assets_versionados(build_info)
    provas = []
    nginx_arqs = []
    headers_arqs = []
    hospedagem_auto = None

    for rel_str, conteudo in sorted(textos.items()):
        nome = Path(rel_str).name.lower()
        if _eh_config_hospedagem(rel_str) and (nome == "nginx.conf" or rel_str.endswith(".conf")):
            nginx_arqs.append(rel_str)
            provas.extend(_checar_nginx_conf(rel_str, conteudo))
        elif nome == "_headers":
            headers_arqs.append(rel_str)
            hospedagem_auto = hospedagem_auto or "Cloudflare Pages/Workers"
            # Se cita /assets/, /_astro/ ou /_next/static/, checa Cache-Control longo
            linhas = conteudo.splitlines()
            for idx, l in enumerate(linhas, 1):
                if any(seg in l for seg in ("/_astro/", "/_next/static/")) or (
                    "/assets/" in l and assets_versionados
                ):
                    bloco = "\n".join(linhas[idx - 1:idx + 5])
                    if not re.search(r"Cache-Control\s*:[^\n]*(?:immutable|max-age\s*=\s*(?:[89]\d{4,}|\d{6,}))", bloco, re.I):
                        provas.append(f"{rel_str}:{idx} regra de asset versionado sem `Cache-Control` longo")
        elif nome == "vercel.json":
            hospedagem_auto = hospedagem_auto or "Vercel"
            try:
                dados = json.loads(_limpar_comentarios_js(conteudo))
            except json.JSONDecodeError:
                dados = {}
            for reg in (dados.get("headers") or []):
                src = str(reg.get("source") or "")
                if any(seg in src for seg in ("_astro", "_next/static")) or (
                    "assets" in src and assets_versionados
                ):
                    hdrs = " ".join(str(h.get("value") or "") for h in (reg.get("headers") or []))
                    if not conferir_pagina._tem_cache_longo(hdrs):
                        provas.append(f"{rel_str}:1 regra de `{src}` sem `Cache-Control` longo")
        elif nome == "netlify.toml":
            hospedagem_auto = hospedagem_auto or "Netlify"
        elif nome.startswith("wrangler.") and Path(rel_str).suffix.lower() in (".toml", ".json", ".jsonc"):
            hospedagem_auto = hospedagem_auto or "Cloudflare Pages/Workers"
        elif nome == "_redirects":
            hospedagem_auto = hospedagem_auto or "Cloudflare Pages/Netlify"

    if not hospedagem_auto:
        astro = info.get("astro") or {}
        if "cloudflare" in (astro.get("adapter") or "").lower():
            hospedagem_auto = "Cloudflare"

    if provas:
        return auditar._item(
            "compressao_cache",
            "velocidade",
            "Compressão e cache",
            "problema",
            auditar._limitar_provas(provas),
            "código",
        )

    if nginx_arqs:
        return auditar._item(
            "compressao_cache",
            "velocidade",
            "Compressão e cache",
            "ok",
            [f"gzip e cache configurados em {', '.join(nginx_arqs[:2])}"],
            "código",
        )

    if hospedagem_auto:
        msg = f"{hospedagem_auto} faz compressão (gzip/brotli) e cache de assets automaticamente"
        if headers_arqs:
            msg += f" ({headers_arqs[0]})"
        return auditar._item(
            "compressao_cache",
            "velocidade",
            "Compressão e cache",
            "ok",
            [msg],
            "código",
            extra={"sem_regra_no_codigo": not bool(headers_arqs)},
        )

    alvo_cmd = dominio_oficial or "<url>"
    return auditar._nao_conferido(
        "compressao_cache",
        "velocidade",
        "Compressão e cache",
        "sem configuração de servidor ou hospedagem conhecida no repositório",
        f"python3 scripts/conferir_pagina.py {alvo_cmd}",
        fonte="código",
        extra={"sem_regra_no_codigo": True},
    )


def _avaliar_contatos_codigo(textos, build_info, res_conf_home, dominio_oficial):
    provas = []
    vistos = set()
    total_contatos = 0
    host_oficial = (urlparse(dominio_oficial).hostname or "").lower() if dominio_oficial else ""
    base_oficial = conferir_pagina._dominio_base(host_oficial) if host_oficial else ""

    for rel_str, conteudo in sorted(textos.items()):
        if Path(rel_str).suffix.lower() not in (".astro", ".tsx", ".ts", ".jsx", ".js", ".vue", ".svelte", ".html", ".php"):
            continue

        # WhatsApp
        for m in _RE_WA_CODE.finditer(conteudo):
            val = (m.group(1) or m.group(2) or "").strip()
            if not val or "${" in val or "{" in val:
                continue
            total_contatos += 1
            prob = conferir_pagina._validar_whatsapp(val, "href")
            if prob:
                ln = _numero_linha(conteudo, m.start())
                chave = (rel_str, ln, val)
                if chave not in vistos:
                    vistos.add(chave)
                    provas.append(f"{rel_str}:{ln} WhatsApp `{val}`: {prob}")

        # tel:
        for m in _RE_TEL_CODE.finditer(conteudo):
            val = m.group(1).strip()
            if "${" in val or "{" in val:
                continue
            total_contatos += 1
            prob = conferir_pagina._validar_tel(val)
            if prob:
                ln = _numero_linha(conteudo, m.start())
                chave = (rel_str, ln, val)
                if chave not in vistos:
                    vistos.add(chave)
                    provas.append(f"{rel_str}:{ln} `{val}`: {prob}")

        # mailto:
        for m in _RE_MAILTO_CODE.finditer(conteudo):
            val = m.group(1).strip()
            if "${" in val or "{" in val:
                continue
            total_contatos += 1
            destino = val[7:].split("?", 1)[0].strip().lower()
            ln = _numero_linha(conteudo, m.start())
            if "@" not in destino:
                provas.append(f"{rel_str}:{ln} `{val}`: e-mail inválido")
                continue
            dom = destino.split("@", 1)[1]
            if dom.endswith((".invalid", ".test", ".example")):
                continue
            base_em = conferir_pagina._dominio_base(dom)
            if (
                base_oficial
                and base_em != base_oficial
                and dom not in conferir_pagina.PROVEDORES_EMAIL
                and base_em not in conferir_pagina.PROVEDORES_EMAIL
            ):
                provas.append(
                    f"{rel_str}:{ln} `{val}` usa domínio `{dom}`, diferente do oficial `{host_oficial}`"
                )

    # Também confere o build da home via conferir_pagina
    if res_conf_home:
        cont = res_conf_home.get("contatos") or {}
        for c in cont.get("itens") or []:
            total_contatos += 1
            if c.get("problema"):
                val = c["valor"]
                onde = _achar_trecho_codigo(textos, val)
                if onde and any(onde in p for p in provas):
                    continue
                pref = f"{onde} " if onde else f"{build_info['pasta']}/index.html "
                provas.append(f"{pref}{c['tipo']} `{val}`: {c['problema']}")
        if base_oficial:
            for em in (res_conf_home.get("emails") or {}).get("itens") or []:
                if em.get("alerta") and not em["dominio"].endswith((".invalid", ".test", ".example")):
                    onde = _achar_trecho_codigo(textos, em["email"])
                    if onde and any(onde in p for p in provas):
                        continue
                    pref = f"{onde} " if onde else f"{build_info['pasta']}/index.html "
                    provas.append(f"{pref}e-mail `{em['email']}`: {em['alerta']}")

    fonte = "código + build" if build_info["existe"] else "código"
    if provas:
        return auditar._item(
            "contatos",
            "confianca",
            "Contatos (WhatsApp, tel, e-mail)",
            "problema",
            auditar._limitar_provas(provas),
            fonte,
        )

    msg = (
        f"{total_contatos} referência(s) de contato conferida(s) sem erro"
        if total_contatos > 0
        else "Nenhum link de WhatsApp, tel ou mailto encontrado no código"
    )
    return auditar._item("contatos", "confianca", "Contatos (WhatsApp, tel, e-mail)", "ok", [msg], fonte)


def _avaliar_schema_local_codigo(textos, build_info, paginas_build):
    tipos_codigo = []
    for rel_str, conteudo in sorted(textos.items()):
        if Path(rel_str).suffix.lower() not in (".astro", ".tsx", ".ts", ".jsx", ".js", ".html", ".php", ".vue", ".svelte"):
            continue
        if not (_RE_SCHEMA_LD.search(conteudo) or "schema.org" in conteudo):
            continue
        for m in _RE_SCHEMA_TYPE.finditer(conteudo):
            t = m.group(1)
            if t in auditar.TIPOS_SCHEMA_NEGOCIO:
                ln = _numero_linha(conteudo, m.start())
                tipos_codigo.append((t, f"{rel_str}:{ln}"))

    tipos_build = set()
    invalidos_build = []
    if build_info["existe"] and paginas_build:
        for pg in paginas_build:
            for t in pg.get("schema_tipos") or []:
                if t in auditar.TIPOS_SCHEMA_NEGOCIO:
                    tipos_build.add(t)
            inv = pg.get("schema_blocos_invalidos") or 0
            if inv > 0:
                invalidos_build.append(f"{build_info['pasta']}/{pg.get('arquivo', 'index.html')} ({inv} bloco(s) JSON-LD inválido(s))")

    provas = list(invalidos_build)
    if not tipos_codigo and not tipos_build:
        provas.append("Nenhum schema `LocalBusiness` (ou subtipo) nem `Organization` encontrado no código" + (" nem no build" if build_info["existe"] else ""))

    fonte = "código + build" if build_info["existe"] else "código"
    if provas:
        return auditar._item(
            "schema_local",
            "confianca",
            "Schema (dados estruturados)",
            "problema",
            auditar._limitar_provas(provas),
            fonte,
        )

    encontrados = [f"{t} ({loc})" for t, loc in tipos_codigo[:3]] or sorted(tipos_build)[:3]
    return auditar._item(
        "schema_local",
        "confianca",
        "Schema (dados estruturados)",
        "ok",
        [f"Encontrado: {', '.join(encontrados)}"],
        fonte,
    )


def _avaliar_spam_medicao_codigo(textos, build_info, res_conf_home):
    provas = []
    gtm_locs = {}
    ga4_locs = {}
    outras_medicoes = set()

    for rel_str, conteudo in sorted(textos.items()):
        if Path(rel_str).suffix.lower() not in (".astro", ".tsx", ".ts", ".jsx", ".js", ".html", ".php", ".vue", ".svelte"):
            continue
        for m in _RE_GTM_REAL.finditer(conteudo):
            cod = m.group(1)
            if set(cod.split("-", 1)[1]) == {"X"}:
                continue
            gtm_locs.setdefault(cod, f"{rel_str}:{_numero_linha(conteudo, m.start())}")
        for m in _RE_GA4_REAL.finditer(conteudo):
            cod = m.group(1)
            if set(cod.split("-", 1)[1]) == {"X"}:
                continue
            ga4_locs.setdefault(cod, f"{rel_str}:{_numero_linha(conteudo, m.start())}")
        for nome, regexes in extrair_pagina.MEDICAO.items():
            if nome not in ("Google Analytics 4", "Google Tag Manager"):
                if any(rx.search(conteudo) for rx in regexes):
                    outras_medicoes.add(nome)

        # Texto oculto suspeito no código HTML/Astro
        if Path(rel_str).suffix.lower() in (".astro", ".html", ".php"):
            m_oc = _RE_STYLE_OCULTO_CODE.search(conteudo)
            if m_oc:
                trecho = re.sub(r"<[^>]+>", " ", conteudo[m_oc.start():m_oc.start() + 1200])
                if conferir_pagina._suspeito_keyword_stuffing(trecho):
                    ln = _numero_linha(conteudo, m_oc.start())
                    provas.append(f"{rel_str}:{ln} bloco oculto com suspeita de empilhamento de termos")

    if len(gtm_locs) >= 2:
        locs = [f"{k} ({v})" for k, v in list(gtm_locs.items())[:3]]
        provas.append(f"GTM repetido no código: {', '.join(locs)}")
    if len(ga4_locs) >= 2:
        locs = [f"{k} ({v})" for k, v in list(ga4_locs.items())[:3]]
        provas.append(f"GA4 repetido no código: {', '.join(locs)}")

    if res_conf_home:
        to = res_conf_home.get("texto_oculto") or {}
        for item in to.get("itens") or []:
            if item.get("suspeito_keyword_stuffing"):
                txt = item.get("texto", "")[:50]
                onde = _achar_trecho_codigo(textos, txt[:25])
                pref = f"{onde} " if onde else f"{build_info['pasta']}/index.html "
                provas.append(f"{pref}texto oculto suspeito: {txt}")
        md_home = res_conf_home.get("medicao_duplicada") or {}
        for alerta in md_home.get("alertas") or []:
            if not any(alerta[:12] in p for p in provas):
                provas.append(f"{build_info['pasta']}/index.html: {alerta}")

    fonte = "código + build" if build_info["existe"] else "código"
    if provas:
        return auditar._item(
            "spam_medicao",
            "confianca",
            "Spam oculto e medição",
            "problema",
            auditar._limitar_provas(provas),
            fonte,
        )

    meds = list(gtm_locs.keys()) + list(ga4_locs.keys()) + sorted(outras_medicoes)
    if not meds:
        return auditar._item(
            "spam_medicao",
            "confianca",
            "Spam oculto e medição",
            "ok",
            ["nenhuma medição encontrada no código: confirme no painel"],
            fonte,
        )

    return auditar._item(
        "spam_medicao",
        "confianca",
        "Spam oculto e medição",
        "ok",
        [f"Sem texto oculto suspeito; medição: {', '.join(meds[:3])}"],
        fonte,
    )


def _avaliar_lang_codigo(info, textos, build_info, paginas_build, resumo_build):
    provas = []
    langs_ok = []
    dinamicos = []

    candidatos = list(info.get("layouts") or [])
    for rel_str in sorted(textos.keys()):
        if Path(rel_str).name.lower() == "index.html" and rel_str not in candidatos:
            candidatos.append(rel_str)

    for rel_str in candidatos:
        conteudo = textos.get(rel_str)
        if not conteudo:
            continue
        m_html = _RE_HTML_TAG.search(conteudo)
        if not m_html:
            continue
        ln = _numero_linha(conteudo, m_html.start())
        attrs = m_html.group(1)
        if "language_attributes" in attrs:
            dinamicos.append(f"{rel_str}:{ln} (`language_attributes()`)")
            continue
        m_lang = _RE_LANG_ATTR.search(attrs)
        if not m_lang:
            provas.append(f"{rel_str}:{ln} `<html>` sem atributo `lang`")
            continue
        if m_lang.group(2) is not None:
            val = m_lang.group(2).strip()
            if not val.lower().startswith("pt"):
                provas.append(f"{rel_str}:{ln} `<html lang=\"{val}\">` diferente de `pt`/`pt-BR`")
            else:
                langs_ok.append(f"{rel_str}:{ln} (`{val}`)")
        elif m_lang.group(3) is not None:
            dinamicos.append(f"{rel_str}:{ln} (`lang={{{m_lang.group(3)}}}`)")

    if build_info["existe"] and not _eh_build_ssr(info, build_info) and resumo_build:
        err_lang = resumo_build.get("lang_diferente_de_pt") or []
        if err_lang:
            provas.append(
                f"{build_info['pasta']}: {len(err_lang)} de {len(paginas_build)} página(s) sem `lang=\"pt...\"`"
            )

    fonte = "código + build" if build_info["existe"] else "código"
    if provas:
        return auditar._item("lang", "pagina", "Idioma (<html lang>)", "problema", auditar._limitar_provas(provas), fonte)

    evid = langs_ok[:2] or dinamicos[:2] or ["`<html lang=\"pt...\">` conferido"]
    return auditar._item("lang", "pagina", "Idioma (<html lang>)", "ok", evid, fonte)


def _avaliar_renderizacao_codigo(raiz, info, textos, build_info):
    provas = []
    # Verifica SPA pelo detectar_projeto e também em subprojetos de monorepo
    if info.get("spa_suspeita"):
        lay = next((l for l in (info.get("layouts") or []) if l.endswith("index.html")), "package.json")
        provas.append(
            f"{lay}:1 SPA (React/Vite/CRA): conteúdo só aparece com JavaScript; sugira pré-renderização/SSG"
        )
    else:
        for app_dir in _detectar_apps_monorepo(raiz):
            pkg = _ler_pkg(app_dir)
            deps = {**(pkg.get("dependencies") or {}), **(pkg.get("devDependencies") or {})}
            tem_prerender = any(p in deps for p in detectar_projeto.PLUGINS_PRERENDER)
            if "react" in deps and ("vite" in deps or "react-scripts" in deps) and not tem_prerender:
                rel_pkg = (app_dir / "package.json").relative_to(raiz).as_posix()
                provas.append(
                    f"{rel_pkg}:1 SPA (React/Vite/CRA): conteúdo só aparece com JavaScript; sugira pré-renderização/SSG"
                )

    if build_info["existe"] and build_info["tem_index"]:
        idx_path = build_info["pasta_html_abs"] / "index.html"
        html_idx = idx_path.read_text(encoding="utf-8", errors="replace")
        if conferir_pagina.detectar_spa_html(html_idx):
            msg = f"{build_info['pasta']}/index.html tem contêiner `#root`/`#app` vazio (conteúdo só aparece com JavaScript; sugira pré-renderização/SSG)"
            if msg not in provas:
                provas.append(msg)

    fonte = "código + build" if build_info["existe"] else "código"
    if provas:
        return auditar._item(
            "renderizacao",
            "rastreio",
            "Renderização (HTML / SPA)",
            "problema",
            auditar._limitar_provas(provas),
            fonte,
        )

    return auditar._item(
        "renderizacao",
        "rastreio",
        "Renderização (HTML / SPA)",
        "ok",
        ["HTML gerado no build/servidor (não depende de SPA vazia)"],
        fonte,
    )


def _avaliar_copia_teste_codigo(info, textos):
    provas = []
    cf = info.get("cloudflare")
    if cf is not None and cf.get("workers_dev") is not False:
        w_arq = next((h for h in (info.get("hospedagem") or []) if Path(h).name.startswith("wrangler.")), "wrangler.jsonc")
        txt = textos.get(w_arq, "")
        m_wd = re.search(r"workers_dev|name", txt)
        ln = _numero_linha(txt, m_wd.start()) if m_wd else 1
        provas.append(
            f"{w_arq}:{ln} `workers_dev` diferente de `false` (deixa `*.workers.dev` ativo e indexável)"
        )

    for rel_str, conteudo in sorted(textos.items()):
        nome = Path(rel_str).name.lower()
        if nome == "vercel.json":
            if "x-robots-tag" not in conteudo.lower() or "noindex" not in conteudo.lower():
                provas.append(
                    f"{rel_str}:1 Vercel sem regra `X-Robots-Tag: noindex` explícita para preview no repositório"
                )
        elif nome == "netlify.toml":
            if "x-robots-tag" not in conteudo.lower() or "noindex" not in conteudo.lower():
                provas.append(
                    f"{rel_str}:1 Netlify sem `X-Robots-Tag: noindex` para deploy-preview"
                )

        # Domínio de preview hard-coded em canonical / og / sitemap / config
        if Path(rel_str).suffix.lower() in (".astro", ".tsx", ".ts", ".jsx", ".js", ".mjs", ".html", ".xml", ".json", ".jsonc", ".toml"):
            for m_prev in _RE_PREVIEW_HOST.finditer(conteudo):
                pos = m_prev.start()
                ctx = conteudo[max(0, pos - 60):min(len(conteudo), m_prev.end() + 40)].lower()
                if any(k in ctx for k in ("canonical", "og:image", "og:url", "sitemap", "site:", "metadatabase", "href=")):
                    ln = _numero_linha(conteudo, pos)
                    provas.append(f"{rel_str}:{ln} domínio de preview hard-coded (`{m_prev.group(1)}`)")
                    break

    if provas:
        return auditar._item(
            "copia_teste",
            "rastreio",
            "Cópia de teste / preview",
            "problema",
            auditar._limitar_provas(provas),
            "código",
        )
    return auditar._item(
        "copia_teste",
        "rastreio",
        "Cópia de teste / preview",
        "ok",
        ["Sem cópia de teste exposta nem domínio de preview hard-coded no código"],
        "código",
    )


# ---------------------------------------------------------------------------
# Orquestração, comparação e formatação
# ---------------------------------------------------------------------------


def auditar_codigo(pasta, url=None, pasta_build=None, checar_no_ar=False):
    """Executa a auditoria básica dos 19 itens pelo código-fonte (e build pronto)."""
    raiz = Path(pasta).resolve()
    if not raiz.is_dir():
        raise FileNotFoundError(f"Pasta não encontrada: {pasta}")

    info = detectar_projeto.detectar(raiz)
    arquivos = _coletar_arquivos_fonte(raiz)
    textos = _ler_cache_textos(arquivos)
    build_info = _encontrar_build(raiz, info, pasta_build=pasta_build)
    dominio_oficial, dominio_fonte = _resolver_dominio_oficial(raiz, info, textos, url_cli=url)
    framework = _identificar_framework(raiz, info)

    base_analise = (dominio_oficial.rstrip("/") + "/") if dominio_oficial else "https://projeto-local.invalid/"
    pasta_res = None
    if build_info["existe"] and not build_info["eh_ssr_sem_html"]:
        pasta_res = extrair_pagina.analisar_pasta(
            build_info["pasta_html_abs"], base_url=base_analise, limite=2000
        )
    paginas_build = (pasta_res or {}).get("paginas") or []
    resumo_build = (pasta_res or {}).get("resumo")

    res_conf_home = None
    if build_info["existe"] and build_info["tem_index"]:
        res_conf_home = conferir_pagina.conferir_arquivo(
            build_info["pasta_html_abs"] / "index.html",
            base_url=base_analise,
            pasta_raiz=build_info["pasta_html_abs"],
        )

    cmd_padrao = build_info["comando"]
    itens = [
        auditar._executar_seguro("robots", "rastreio", "robots.txt", cmd_padrao,
                                 lambda: _avaliar_robots_codigo(raiz, info, textos, build_info)),
        auditar._executar_seguro("sitemap", "rastreio", "Sitemap", cmd_padrao,
                                 lambda: _avaliar_sitemap_codigo(raiz, info, textos, build_info, dominio_oficial)),
        auditar._executar_seguro("http_www", "rastreio", "http/www redirecionam", None,
                                 lambda: _avaliar_http_www_codigo(textos, dominio_oficial)),
        auditar._executar_seguro("links_quebrados", "rastreio", "Links quebrados", cmd_padrao,
                                 lambda: _avaliar_links_quebrados_codigo(raiz, info, textos, build_info, paginas_build)),
        auditar._executar_seguro("noindex", "rastreio", "Indexação (noindex e canonical)", cmd_padrao,
                                 lambda: _avaliar_noindex_codigo(textos, build_info, resumo_build)),
        auditar._executar_seguro("title_meta", "pagina", "Title e meta description", cmd_padrao,
                                 lambda: _avaliar_title_meta_codigo(info, textos, build_info, paginas_build, resumo_build)),
        auditar._executar_seguro("h1", "pagina", "H1 por página", cmd_padrao,
                                 lambda: _avaliar_h1_codigo(info, textos, build_info, paginas_build, resumo_build)),
        auditar._executar_seguro("canonical", "pagina", "Canonical", cmd_padrao,
                                 lambda: _avaliar_canonical_codigo(raiz, info, textos, build_info, paginas_build, dominio_oficial)),
        auditar._executar_seguro("og_image", "pagina", "og:image na home", cmd_padrao,
                                 lambda: _avaliar_og_image_codigo(textos, build_info, res_conf_home)),
        auditar._executar_seguro("core_web_vitals", "velocidade", "Velocidade (Core Web Vitals)", None,
                                 lambda: _avaliar_cwv_codigo(dominio_oficial)),
        auditar._executar_seguro("peso", "velocidade", "Peso da página", cmd_padrao,
                                 lambda: _avaliar_peso_codigo(raiz, build_info)),
        auditar._executar_seguro("compressao_cache", "velocidade", "Compressão e cache", None,
                                 lambda: _avaliar_compressao_cache_codigo(info, textos, dominio_oficial, build_info)),
        auditar._executar_seguro("contatos", "confianca", "Contatos (WhatsApp, tel, e-mail)", cmd_padrao,
                                 lambda: _avaliar_contatos_codigo(textos, build_info, res_conf_home, dominio_oficial)),
        auditar._executar_seguro("schema_local", "confianca", "Schema (dados estruturados)", cmd_padrao,
                                 lambda: _avaliar_schema_local_codigo(textos, build_info, paginas_build)),
        auditar._executar_seguro("google_meu_negocio", "confianca", "Google Meu Negócio", None,
                                 auditar._avaliar_google_meu_negocio),
        auditar._executar_seguro("spam_medicao", "confianca", "Spam oculto e medição", cmd_padrao,
                                 lambda: _avaliar_spam_medicao_codigo(textos, build_info, res_conf_home)),
        auditar._executar_seguro("lang", "pagina", "Idioma (<html lang>)", cmd_padrao,
                                 lambda: _avaliar_lang_codigo(info, textos, build_info, paginas_build, resumo_build)),
        auditar._executar_seguro("renderizacao", "rastreio", "Renderização (HTML / SPA)", cmd_padrao,
                                 lambda: _avaliar_renderizacao_codigo(raiz, info, textos, build_info)),
        auditar._executar_seguro("copia_teste", "rastreio", "Cópia de teste / preview", None,
                                 lambda: _avaliar_copia_teste_codigo(info, textos)),
    ]

    placar = {
        "ok": sum(1 for i in itens if i["status"] == "ok"),
        "problema": sum(1 for i in itens if i["status"] == "problema"),
        "nao_conferido": sum(1 for i in itens if i["status"] == "nao_conferido"),
    }

    home_pg = next((pg for pg in paginas_build if (pg.get("arquivo") or "") == "index.html"), None)
    aviso_sistema = _detectar_sistema_interno(raiz, textos)

    site_no_ar = None
    if checar_no_ar and dominio_oficial and not url:
        site_no_ar = _checar_site_no_ar(dominio_oficial, framework, home_pg)
        site_no_ar["dominio_provavel"] = "provável" in (dominio_fonte or "")

    lastmods_build = None
    if build_info["existe"] and not build_info["eh_ssr_sem_html"]:
        _, _, _, lm_map = _coletar_urls_e_lastmods_sitemap_local(build_info["pasta_html_abs"])
        if lm_map:
            lastmods_build = lm_map
    resumo_datas = extrair_pagina.resumir_datas(paginas_build, lastmods=lastmods_build)
    resumo_enderecos = extrair_pagina.resumir_enderecos(
        [pg.get("url") for pg in paginas_build
         if not re.match(r"^(404|500|_[^/]*)\.html$", Path(pg.get("arquivo") or "x").name, re.I)]
    )

    return {
        "modo": "codigo",
        "projeto": str(raiz),
        "framework": framework,
        "home_build": {"title": home_pg.get("title"), "canonical": home_pg.get("canonical")} if home_pg else None,
        "aviso_sistema_interno": aviso_sistema,
        "site_no_ar": site_no_ar,
        "build": {
            "pasta": build_info["pasta"],
            "existe": build_info["existe"],
            "desatualizado": build_info["desatualizado"],
            "data": build_info["data"],
            "comando": build_info["comando"],
        },
        "build_desatualizado": build_info["desatualizado"],
        "dominio_oficial": dominio_oficial,
        "dominio_fonte": dominio_fonte,
        "medido_em": datetime.now().astimezone().isoformat(timespec="seconds"),
        "placar": placar,
        "itens": itens,
        "observacoes": {
            "datas": resumo_datas,
            "enderecos": resumo_enderecos,
            "excesso": extrair_pagina.resumir_excesso(paginas_build),
        },
    }


GERADORES_OUTRO_SITE = ("wordpress", "elementor", "wix", "squarespace", "lovable", "webflow",
                        "greatpages", "joomla", "drupal", "shopify", "blogger", "framer")


def _detectar_sistema_interno(raiz, textos):
    """Projeto com cara de painel/sistema (login, admin) em vez de site público."""
    sinais = []
    for rel_str, conteudo in textos.items():
        if Path(rel_str).name.lower() == "index.html":
            m = re.search(r'<meta\s+name=["\']description["\']\s+content=["\']([^"\']*)', conteudo, re.I)
            if m and re.search(r"\b(sistema|gest[aã]o|painel|dashboard|admin|intranet|erp|crm)\b", m.group(1), re.I):
                sinais.append(f"{rel_str}: descrição \"{m.group(1)[:80]}\"")
                break
    rotas = set()
    for rel_str in textos:
        partes = [x.lower() for x in Path(rel_str).parts]
        for nome in ("admin", "login", "dashboard", "painel"):
            if nome in partes or any(pt.startswith(nome) for pt in partes[-1:]):
                rotas.add(nome)
    if rotas:
        sinais.append("rotas/pastas: " + ", ".join(sorted(rotas)))
    if len(sinais) >= 2 or (sinais and "descrição" in sinais[0]):
        return ("parece sistema interno, não site público (" + "; ".join(sinais) + "). "
                "Se for, o certo é bloquear a indexação (X-Robots-Tag: noindex), não otimizar SEO: confirme com o dev.")
    return None


def _checar_site_no_ar(dominio, framework, home_pg):
    """Uma requisição à home do domínio oficial: está no ar? é este projeto?"""
    url = dominio.rstrip("/") + "/"
    try:
        status, _, _, final = extrair_pagina.baixar(url, timeout=15)
    except Exception as e:  # noqa: BLE001
        return {"url": url, "status": None, "erro": f"{type(e).__name__}", "outro_site": None}
    outro = None
    if status and status < 400:
        outro = detectar_outro_site(
            {"framework": framework, "home_build": {"title": (home_pg or {}).get("title")}}, url
        )
    return {"url": url, "status": status, "outro_site": outro}


def detectar_outro_site(res_codigo, site_url):
    """Indica se o site no ar não é este projeto (migração). Faz 1 requisição."""
    motivos = []
    try:
        status, headers, corpo, final = extrair_pagina.baixar(site_url, timeout=20)
    except Exception:  # noqa: BLE001
        return None
    pg = extrair_pagina.analisar(corpo, final, status, headers)
    host_site = _sem_www((urlparse(site_url).hostname or "").lower())
    canon = (pg.get("canonical") or "").strip()
    h_canon = _sem_www((urlparse(canon).hostname or "").lower()) if canon else ""
    if h_canon and h_canon != host_site:
        motivos.append(f"canonical do site no ar aponta para outro domínio ({canon})")
    m_gen = re.search(r'<meta\s+name=["\']generator["\']\s+content=["\']([^"\']+)', corpo, re.I)
    fw = (res_codigo.get("framework") or "").lower()
    if m_gen:
        gen = m_gen.group(1)
        if any(g in gen.lower() for g in GERADORES_OUTRO_SITE) and not any(g in fw for g in ("wordpress",)):
            motivos.append(f"site no ar é gerado por {gen.split(';')[0]}, o projeto é {res_codigo.get('framework')}")
    if not motivos:
        return None
    return {"motivos": motivos, "title_no_ar": pg.get("title"),
            "title_build": (res_codigo.get("home_build") or {}).get("title")}


def comparar_codigo_e_site(res_codigo, res_site, outro_site=None):
    """Cruza os 16 itens comuns entre auditoria de código e site no ar."""
    cod_por_id = {i["id"]: i for i in res_codigo["itens"]}
    comparacao = []

    for it_ar in res_site["itens"]:
        item_id = it_ar["id"]
        it_cod = cod_por_id.get(item_id)
        if it_cod is None:
            continue
        st_cod = it_cod["status"]
        st_ar = it_ar["status"]

        if (
            item_id in ("http_www", "compressao_cache")
            and it_cod.get("sem_regra_no_codigo")
            and st_ar == "problema"
        ):
            leitura = "só no ar: configuração fora do repositório"
        elif st_cod == "nao_conferido" or st_ar == "nao_conferido":
            leitura = ""
        elif outro_site and st_cod != st_ar:
            leitura = "site no ar é outro (migração): não compare item a item"
        elif (
            item_id == "links_quebrados"
            and st_cod == "ok"
            and st_ar == "problema"
            and it_ar.get("evidencia")
            and all(str(e).startswith("Externo") for e in it_ar["evidencia"])
        ):
            leitura = "só no ar: link externo (o código só confere links internos)"
        elif st_cod == "ok" and st_ar == "problema":
            leitura = "só no ar: confira se o build publicado é o atual ou se vem do servidor/CDN"
        elif st_cod == "problema" and st_ar == "problema":
            leitura = "problema nos dois"
        elif st_cod == "problema" and st_ar == "ok":
            leitura = "só no código: ainda não publicado ou o servidor corrige"
        else:
            leitura = "ok nos dois"

        comparacao.append({
            "id": item_id,
            "nome": it_ar["nome"],
            "codigo": {
                "status": st_cod,
                "evidencia": it_cod.get("evidencia") or [],
                "motivo": it_cod.get("motivo"),
            },
            "no_ar": {
                "status": st_ar,
                "evidencia": it_ar.get("evidencia") or [],
                "motivo": it_ar.get("motivo"),
            },
            "leitura": leitura,
        })

    return {
        "modo": "comparacao",
        "projeto": res_codigo["projeto"],
        "site": res_site["site"],
        "codigo": res_codigo,
        "no_ar": res_site,
        "comparacao": comparacao,
        "site_no_ar_outro": outro_site,
    }


def _texto_prova_item(item):
    if item["status"] == "nao_conferido":
        partes = [item.get("motivo") or "não conferido"]
        if item.get("evidencia"):
            partes.append("; ".join(item["evidencia"]))
        if item.get("comando"):
            partes.append(f"Rode: `{item['comando']}`")
        return " — ".join(partes)
    return "; ".join(item.get("evidencia") or []) or item.get("fonte", "")


def _texto_celula_comp(bloco, mapa_status):
    st = mapa_status.get(bloco["status"], bloco["status"])
    ev = "; ".join(bloco.get("evidencia") or [])
    if bloco["status"] == "nao_conferido" and bloco.get("motivo"):
        det = bloco["motivo"]
    else:
        det = ev
    if det:
        return f"{st}: {det[:90]}"
    return st


def formatar_markdown(dados):
    """Formata placar do modo código ou comparação código × site no ar em Markdown."""
    mapa_status = {
        "ok": "ok",
        "problema": "problema",
        "nao_conferido": "não conferido",
    }
    if dados.get("modo") == "comparacao":
        rc = dados["codigo"]
        rs = dados["no_ar"]
        pc = rc["placar"]
        ps = rs["placar"]
        linhas = [
            "## Comparação código × site no ar",
            (
                f"Código: {pc['ok']} ok, {pc['problema']} problema(s), {pc['nao_conferido']} não conferido(s) (de {len(rc['itens'])}) · "
                f"No ar ({rs['site']}): {ps['ok']} ok, {ps['problema']} problema(s), {ps['nao_conferido']} não conferido(s) (de {len(rs['itens'])})"
            ),
            "",
        ]
        if dados.get("site_no_ar_outro"):
            linhas.append(
                "Aviso: o site no ar não parece ser este projeto ("
                + "; ".join(dados["site_no_ar_outro"]["motivos"])
                + "). Trate como migração: liste as URLs do site atual e planeje os 301 (references/codigo.md, Passo 1b)."
            )
            linhas.append("")
        if rc.get("aviso_sistema_interno"):
            linhas.extend([f"Aviso: {rc['aviso_sistema_interno']}", ""])
        if rc.get("build_desatualizado"):
            linhas.extend([f"Aviso: Build de {rc['build']['data']}, código alterado depois: a coluna Código pode não refletir o código atual.", ""])
        linhas += [
            "| # | Item | Código | No ar | Leitura |",
            "|---|---|---|---|---|",
        ]
        for idx, c in enumerate(dados["comparacao"], 1):
            cel_cod = auditar._escapar_celula(_texto_celula_comp(c["codigo"], mapa_status))
            cel_ar = auditar._escapar_celula(_texto_celula_comp(c["no_ar"], mapa_status))
            leitura = auditar._escapar_celula(c["leitura"] or "—")
            linhas.append(f"| {idx} | {auditar._escapar_celula(c['nome'])} | {cel_cod} | {cel_ar} | {leitura} |")

        extras = [i for i in rc["itens"] if i["id"] in ("lang", "renderizacao", "copia_teste")]
        if extras:
            linhas.extend(["", "Itens só do código:"])
            for it in extras:
                st = mapa_status.get(it["status"], it["status"])
                linhas.append(f"- **{it['nome']}**: {st} — {_texto_prova_item(it)}")
        return "\n".join(linhas)

    placar = dados["placar"]
    n_ok = placar["ok"]
    n_prob = placar["problema"]
    n_nc = placar["nao_conferido"]
    total = len(dados["itens"])
    lbl_prob = "problema" if n_prob == 1 else "problemas"
    lbl_nc = "não conferido" if n_nc == 1 else "não conferidos"

    b = dados["build"]
    build_txt = f"{b['pasta']} ({b['data']})" if b["existe"] else "ausente"
    dom_txt = (
        f"{dados['dominio_oficial']} ({dados['dominio_fonte']})"
        if dados.get("dominio_oficial")
        else "não identificado"
    )

    linhas = [
        f"## Placar do básico (código): {n_ok} ok, {n_prob} {lbl_prob}, {n_nc} {lbl_nc} (de {total})",
        f"Projeto: {dados['projeto']} · {dados['framework']} · Build: {build_txt} · Domínio oficial: {dom_txt}",
    ]
    sna = dados.get("site_no_ar")
    if sna:
        if sna.get("outro_site"):
            conclusao = (
                "Ou é migração (liste as URLs do site atual e planeje os 301, references/codigo.md, Passo 1b), "
                "ou este não é o domínio oficial: confirme com o dev."
                if sna.get("dominio_provavel")
                else "É migração: liste as URLs do site atual e planeje os 301 (references/codigo.md, Passo 1b)."
            )
            linhas.append(
                f"Site no ar ({sna['url']}): responde, mas NÃO parece ser este projeto ("
                + "; ".join(sna["outro_site"]["motivos"])
                + "). " + conclusao
            )
        elif sna.get("status") and sna["status"] < 400:
            pre = "Se este for mesmo o domínio oficial, compare" if sna.get("dominio_provavel") else "Compare"
            linhas.append(
                f"Site no ar ({sna['url']}): responde HTTP {sna['status']}. {pre} com: "
                f"`python3 scripts/auditar.py --codigo <pasta> --url {sna['url']}`"
            )
        else:
            linhas.append(f"Site no ar ({sna['url']}): não respondeu ({sna.get('status') or sna.get('erro')}); o projeto parece não publicado.")
    if dados.get("aviso_sistema_interno"):
        linhas.append(f"Aviso: {dados['aviso_sistema_interno']}")
    if dados.get("build_desatualizado"):
        linhas.append(
            f"Aviso: Build de {b['data']}, código alterado depois: pode não refletir o código atual."
        )
    if not b["existe"]:
        linhas.append(
            f"Sem build: rode `{b['comando']}` e audite de novo; a skill não roda build sozinha."
        )

    linhas.extend(["", "| # | Item | Situação | Prova |", "|---|---|---|---|"])
    for idx, item in enumerate(dados["itens"], 1):
        situacao = mapa_status.get(item["status"], item["status"])
        prova = _texto_prova_item(item)
        linhas.append(
            f"| {idx} | {auditar._escapar_celula(item['nome'])} | {situacao} | {auditar._escapar_celula(prova)} |"
        )
    linhas.extend(auditar.linhas_observacoes(dados))
    return "\n".join(linhas)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("pasta", help="pasta raiz do projeto web local")
    ap.add_argument("--url", help="URL do site publicado para comparar código × site no ar")
    ap.add_argument("--build", help="pasta do build pronto (opcional)")
    ap.add_argument("--sem-rede", action="store_true", help="não consulta o domínio oficial no ar")
    ap.add_argument("--saida", choices=("md", "json"), default="md")
    a = ap.parse_args(argv)

    try:
        res_cod = auditar_codigo(a.pasta, url=a.url, pasta_build=a.build, checar_no_ar=not a.sem_rede)
        if a.url:
            res_site = auditar.auditar_site(a.url)
            res = comparar_codigo_e_site(res_cod, res_site, detectar_outro_site(res_cod, a.url))
        else:
            res = res_cod
        if a.saida == "json":
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            print(formatar_markdown(res))
        return 0
    except Exception as e:  # noqa: BLE001
        print(json.dumps({"projeto": a.pasta, "erro": f"{type(e).__name__}: {e}"}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    sys.exit(main())
