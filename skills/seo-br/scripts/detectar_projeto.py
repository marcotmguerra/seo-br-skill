#!/usr/bin/env python3
"""Inspeciona um projeto web local para auditoria de SEO pelo código-fonte.

Uso:
  python3 detectar_projeto.py [pasta]

Só biblioteca padrão. Não executa nada do projeto; apenas lê arquivos de
configuração e estrutura de pastas.
"""
import json
import os
import re
import sys
from pathlib import Path

DEPS_MONITORADAS = (
    "astro",
    "next",
    "react",
    "vite",
    "react-scripts",
    "nuxt",
    "@sveltejs/kit",
    "gatsby",
    "react-helmet",
    "react-helmet-async",
    "@astrojs/sitemap",
    "next-sitemap",
)

PLUGINS_PRERENDER = (
    "next",
    "astro",
    "gatsby",
    "vike",
    "vite-plugin-ssr",
    "vite-plugin-prerender",
    "@prerenderer/rollup-plugin",
    "react-snap",
    "@react-router/dev",
    "@remix-run/dev",
    "remix",
    "vite-ssg",
    "prerender-spa-plugin",
)

DIRS_IGNORADAS = {"node_modules", ".git", "dist", ".next", "out", "build"}

DOMINIOS_TERCEIROS = (
    "gmail.com", "hotmail.com", "outlook.com", "yahoo.com", "yahoo.com.br", "icloud.com",
    "live.com", "uol.com.br", "bol.com.br", "anthropic.com", "claude.ai", "claude.com",
    "openai.com", "jsdelivr.net", "unpkg.com", "cloudflareinsights.com", "workers.dev",
    "pages.dev", "vercel.app", "netlify.app", "github.io", "githubusercontent.com",
    "youtube.com", "linkedin.com", "twitter.com", "x.com", "tiktok.com", "mozilla.org",
    "developer.mozilla.org", "typescriptlang.org", "nodejs.org", "sentry.io",
    "schema.org",
    "w3.org",
    "google.com",
    "googleapis.com",
    "gstatic.com",
    "wa.me",
    "whatsapp.com",
    "facebook.com",
    "instagram.com",
    "github.com",
    "npmjs.com",
    "astro.build",
    "nextjs.org",
    "vercel.com",
    "cloudflare.com",
    "supabase.co",
    "unsplash.com",
    "example.com",
    "exemplo.com.br",
)


def _limpar_comentarios_js(texto):
    texto = re.sub(r"/\*[\s\S]*?\*/", "", texto)
    texto = re.sub(r"(?:^|[ \t])//[^\n]*", "", texto, flags=re.M)
    return texto


def _extrair_prop_str(texto, nome):
    """Valor literal da propriedade; se for expressão (constante, process.env...),
    devolve "(expressão) <código>"; None se a propriedade não aparece."""
    m = re.search(rf"\b{re.escape(nome)}\s*:\s*(['\"`])([^'\"`]+)\1", texto)
    if m:
        return m.group(2).strip()
    m = re.search(rf"(?<![\w.]){re.escape(nome)}\s*:\s*([^,\n}}]+)", texto)
    if m:
        return f"(expressão) {m.group(1).strip()}"
    if re.search(rf"[{{,]\s*{re.escape(nome)}\s*[,}}\n]", texto):
        return f"(expressão) {nome}"
    return None


def _extrair_adapter_astro(texto):
    m = re.search(r"\badapter\s*:\s*([A-Za-z_$][\w$]*)\s*\(", texto)
    if not m:
        return None
    nome = m.group(1)
    imp = re.search(rf"import\s+{re.escape(nome)}\s+from\s+['\"]([^'\"]+)['\"]", texto)
    return imp.group(1) if imp else nome


def _extrair_integracoes_astro(texto):
    imports = {}
    for m in re.finditer(
        r"import\s+([A-Za-z_$][\w$]*)\s+from\s+['\"]([^'\"]+)['\"]", texto
    ):
        imports[m.group(1)] = m.group(2)

    m = re.search(r"\bintegrations\s*:\s*\[", texto)
    if not m:
        return []
    pos = m.end()
    prof = 1
    inicio = pos
    while pos < len(texto) and prof > 0:
        ch = texto[pos]
        if ch == "[":
            prof += 1
        elif ch == "]":
            prof -= 1
            if prof == 0:
                break
        pos += 1
    bloco = texto[inicio:pos]

    # Extrai chamadas no nível superior da lista (fora de { ... } e ( ... ))
    itens = []
    paren = brace = 0
    buf = []
    for ch in bloco:
        if ch == "(":
            paren += 1
        elif ch == ")" and paren > 0:
            paren -= 1
        elif ch == "{":
            brace += 1
        elif ch == "}" and brace > 0:
            brace -= 1
        elif ch == "," and paren == 0 and brace == 0:
            itens.append("".join(buf).strip())
            buf = []
            continue
        if paren == 0 and brace == 0:
            buf.append(ch)
    if buf:
        itens.append("".join(buf).strip())

    resultado = []
    for item in itens:
        ident = re.match(r"([A-Za-z_$][\w$]*)", item)
        if ident:
            nome = ident.group(1)
            resultado.append(imports.get(nome, nome))
    return resultado


def _ler_astro_config(raiz):
    dados = {"site": None, "output": None, "trailingSlash": None, "integracoes": [],
             "adapter": None}
    for cand in sorted(raiz.glob("astro.config.*")):
        if not cand.is_file():
            continue
        try:
            bruto = cand.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        texto = _limpar_comentarios_js(bruto)
        dados["site"] = _extrair_prop_str(texto, "site")
        dados["output"] = _extrair_prop_str(texto, "output")
        dados["trailingSlash"] = _extrair_prop_str(texto, "trailingSlash")
        dados["integracoes"] = _extrair_integracoes_astro(texto)
        dados["adapter"] = _extrair_adapter_astro(texto)
        break
    return dados


def _ler_next_info(raiz):
    metadata_base = False
    for base in (raiz / "app", raiz / "src" / "app"):
        if not base.is_dir():
            continue
        for cand in sorted(base.glob("layout.*")):
            if not cand.is_file():
                continue
            try:
                texto = _limpar_comentarios_js(
                    cand.read_text(encoding="utf-8", errors="replace")
                )
            except OSError:
                continue
            if re.search(r"\bmetadataBase\b", texto):
                metadata_base = True
                break
        if metadata_base:
            break

    output = None
    for cand in sorted(raiz.glob("next.config.*")):
        if not cand.is_file():
            continue
        try:
            texto = _limpar_comentarios_js(
                cand.read_text(encoding="utf-8", errors="replace")
            )
        except OSError:
            continue
        output = _extrair_prop_str(texto, "output")
        break

    return {"metadataBase_encontrado": metadata_base, "output": output}


def _caminhos_curtos(raiz):
    """Lista arquivos respeitando limite de 2 níveis fora de src/ e app/."""
    encontrados = []
    for dirpath, dirnames, filenames in os.walk(raiz):
        dirnames[:] = sorted(d for d in dirnames if d not in DIRS_IGNORADAS)
        rel_dir = Path(dirpath).relative_to(raiz)
        parts = rel_dir.parts if rel_dir != Path(".") else ()
        em_src_ou_app = bool(parts and parts[0] in ("src", "app"))
        if not em_src_ou_app and len(parts) >= 2:
            # Permite descer em src/ ou app/ se ainda estamos na raiz, mas não além de 2 níveis fora deles
            dirnames[:] = [d for d in dirnames if len(parts) == 0 and d in ("src", "app")]
        for fn in sorted(filenames):
            encontrados.append(rel_dir / fn if parts else Path(fn))
    return encontrados


def _eh_terceiro(host):
    host = host.split(":", 1)[0].lower().rstrip(".")
    return any(host == dom or host.endswith("." + dom) for dom in DOMINIOS_TERCEIROS)


EXT_TEXTO = {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".astro", ".vue", ".svelte",
             ".md", ".mdx", ".json", ".jsonc", ".toml", ".yaml", ".yml", ".html", ".txt",
             ".php", ".xml", ".example"}
DIRS_SEM_DOMINIO = DIRS_IGNORADAS | {"coverage", "test-results", ".astro", ".wrangler",
                                     ".vercel", ".netlify", ".temp", "vendor", ".cache"}
ARQS_SEM_DOMINIO = {"package-lock.json", "pnpm-lock.yaml", "yarn.lock", "bun.lock"}


def _coletar_arquivos_dominio(raiz, max_arquivos=3000, max_bytes=512 * 1024):
    """Arquivos de texto do projeto inteiro (config, código, docs, testes), sem
    dependências, builds e lockfiles. O domínio oficial costuma aparecer em vários."""
    candidatos = []
    for dirpath, dirnames, filenames in os.walk(raiz):
        dirnames[:] = sorted(d for d in dirnames if d not in DIRS_SEM_DOMINIO)
        for fn in sorted(filenames):
            p = Path(dirpath) / fn
            if fn in ARQS_SEM_DOMINIO or (p.suffix.lower() not in EXT_TEXTO and fn != ".env.example"):
                continue
            try:
                if p.stat().st_size > max_bytes:
                    continue
            except OSError:
                continue
            candidatos.append(p)
            if len(candidatos) >= max_arquivos:
                return candidatos
    return candidatos


def _resolver_constante_url(raiz, expressao):
    """Para `site: SITE_URL`, procura `SITE_URL = "https://..."` no projeto."""
    m = re.match(r"\(expressão\)\s*([A-Za-z_$][\w$]*)$", expressao or "")
    if not m:
        return None
    nome = m.group(1)
    rx = re.compile(rf"\b{re.escape(nome)}\s*[:=]\s*['\"`](https?://[^'\"`\s]+)['\"`]")
    for arq in _coletar_arquivos_dominio(raiz, max_arquivos=1500):
        try:
            achou = rx.search(arq.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
        if achou:
            return achou.group(1).rstrip("/")
    return None


def _extrair_dominios_encontrados(raiz, pkg, site_configurado=None):
    contagem = {}
    textos = []
    for arq in _coletar_arquivos_dominio(raiz):
        try:
            textos.append(arq.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue

    if isinstance(pkg, dict) and isinstance(pkg.get("homepage"), str):
        textos.append(pkg["homepage"])

    for texto in textos:
        # E-mail de contato (contato@dominio) também indica o domínio próprio.
        for m in re.finditer(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+)", texto):
            host = m.group(1).lower()
            if "." in host and not _eh_terceiro(host) and not host.endswith(
                    (".png", ".jpg", ".svg", ".webp", ".invalid", ".test", ".example", ".local", ".localhost")):
                contagem[f"https://{host}"] = contagem.get(f"https://{host}", 0) + 1
        for m in re.finditer(r"https://([A-Za-z0-9.-]+(?::\d+)?)", texto, re.I):
            host_porta = m.group(1).lower().rstrip(".")
            host = host_porta.split(":", 1)[0]
            if not host or "." not in host or _eh_terceiro(host):
                continue
            if re.match(r"^\d+\.\d+\.\d+\.\d+$", host):
                continue
            if host.endswith((".invalid", ".test", ".example", ".local", ".localhost")):
                continue
            dom = f"https://{host_porta}"
            contagem[dom] = contagem.get(dom, 0) + 1

    ordenados = sorted(contagem.items(), key=lambda kv: (-kv[1], kv[0]))
    saida = [{"dominio": dom, "ocorrencias": qtd} for dom, qtd in ordenados]
    if site_configurado:
        alvo = re.sub(r"^(https?://[^/]+).*$", r"\1", site_configurado).lower()
        saida = [d for d in saida if d["dominio"] != alvo]
        saida.insert(0, {"dominio": alvo, "ocorrencias": contagem.get(alvo, 0),
                         "fonte": "configuração do framework"})
    return saida[:5]


def _ler_cloudflare(raiz):
    for nome in ("wrangler.toml", "wrangler.jsonc", "wrangler.json"):
        arq = raiz / nome
        if not arq.is_file():
            continue
        try:
            bruto = arq.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if nome.endswith(".toml"):
            texto = re.sub(r"(?:^|[ \t])#[^\n]*", "", bruto, flags=re.M)
        else:
            texto = _limpar_comentarios_js(bruto)

        m_wd = re.search(
            r'(?:^|[\s,{])["\']?workers_dev["\']?\s*[:=]\s*(true|false)\b',
            texto,
            re.I | re.M,
        )
        workers_dev = (m_wd.group(1).lower() == "true") if m_wd else None

        tem_rotas = bool(
            re.search(r"\[\[\s*routes\s*\]\]", texto, re.I)
            or re.search(
                r'(?:^|[\s,{])["\']?(?:routes|route|custom_domain)["\']?\s*[:=]\s*(?!\[\s*\]|null\b|false\b)',
                texto,
                re.I | re.M,
            )
        )
        return {"workers_dev": workers_dev, "rotas_ou_dominio": tem_rotas}
    return None


def _eh_tema_wp(raiz):
    candidatos = [raiz / "style.css"]
    wp_themes = raiz / "wp-content" / "themes"
    if wp_themes.is_dir():
        for tema in sorted(wp_themes.iterdir()):
            if tema.is_dir():
                candidatos.append(tema / "style.css")
    for arq in candidatos:
        if arq.is_file():
            try:
                cab = arq.read_text(encoding="utf-8", errors="replace")[:4096]
            except OSError:
                continue
            if re.search(r"^\s*Theme\s+Name\s*:", cab, re.I | re.M):
                return True
    return False


def detectar(pasta="."):
    raiz = Path(pasta).resolve()
    if not raiz.is_dir():
        raise FileNotFoundError(f"Pasta não encontrada: {pasta}")

    pkg = {}
    pkg_path = raiz / "package.json"
    if pkg_path.is_file():
        try:
            pkg = json.loads(pkg_path.read_text(encoding="utf-8", errors="replace"))
        except (OSError, json.JSONDecodeError):
            pkg = {}

    deps = {}
    if isinstance(pkg, dict):
        for secao in ("dependencies", "devDependencies"):
            bloco = pkg.get(secao)
            if isinstance(bloco, dict):
                for k, v in bloco.items():
                    if k not in deps and isinstance(v, str):
                        deps[k] = v

    frameworks = []
    vistos = set()

    def add_fw(nome, versao=None):
        if nome not in vistos:
            vistos.add(nome)
            frameworks.append({"nome": nome, "versao": versao})

    for dep in DEPS_MONITORADAS:
        if dep in deps:
            add_fw(dep, deps[dep])

    # Detecção por arquivos de configuração / tema
    configs_fw = (
        ("astro.config.*", "astro"),
        ("next.config.*", "next"),
        ("nuxt.config.*", "nuxt"),
        ("svelte.config.*", "@sveltejs/kit"),
        ("gatsby-config.*", "gatsby"),
    )
    for padrao, nome in configs_fw:
        if any(p.is_file() for p in raiz.glob(padrao)):
            add_fw(nome, deps.get(nome))

    if (raiz / "hugo.toml").is_file() or (raiz / "hugo.yaml").is_file() or (raiz / "hugo.json").is_file():
        add_fw("hugo", None)
    elif (raiz / "config.toml").is_file():
        try:
            cfg = (raiz / "config.toml").read_text(encoding="utf-8", errors="replace")
            if re.search(r"^\s*baseURL\s*=", cfg, re.I | re.M):
                add_fw("hugo", None)
        except OSError:
            pass

    if (raiz / "_config.yml").is_file():
        add_fw("jekyll", None)

    if _eh_tema_wp(raiz):
        add_fw("wordpress", None)

    # HTML estático na raiz ou numa subpasta comum (site/, public/, src/, www/)
    html_estatico = [
        d for d in (".", "site", "public", "src", "www")
        if (raiz / d / "index.html").is_file()
    ]
    html_estatico = ["index.html" if d == "." else f"{d}/index.html" for d in html_estatico]
    parece_site = bool(frameworks) or bool(html_estatico)

    # Next router
    next_router = None
    if "next" in vistos:
        tem_app = (raiz / "app").is_dir() or (raiz / "src" / "app").is_dir()
        tem_pages = (raiz / "pages").is_dir() or (raiz / "src" / "pages").is_dir()
        if tem_app and tem_pages:
            next_router = "ambos"
        elif tem_app:
            next_router = "app"
        elif tem_pages:
            next_router = "pages"

    astro_info = (
        _ler_astro_config(raiz)
        if "astro" in vistos
        else {"site": None, "output": None, "trailingSlash": None, "integracoes": [], "adapter": None}
    )
    site_configurado = None
    site_astro = astro_info.get("site")
    if site_astro and site_astro.startswith("http"):
        site_configurado = site_astro
    elif site_astro:
        site_configurado = _resolver_constante_url(raiz, site_astro)
        if site_configurado:
            astro_info["site_resolvido"] = site_configurado
    next_info = (
        _ler_next_info(raiz)
        if "next" in vistos
        else {"metadataBase_encontrado": False, "output": None}
    )

    tem_prerender = any(p in deps or p in vistos for p in PLUGINS_PRERENDER)
    spa_suspeita = (
        "react" in deps
        and ("vite" in deps or "react-scripts" in deps)
        and not tem_prerender
    )

    arquivos = _caminhos_curtos(raiz)
    arquivos_posix = [p.as_posix() for p in arquivos]

    # Layouts candidatos (até 20)
    layouts = []
    for p_str in arquivos_posix:
        if (
            re.match(r"^src/layouts/[^/]+$", p_str)
            or re.match(r"^(?:src/)?app/layout\.[^/]+$", p_str)
            or re.match(r"^(?:src/)?pages/_(?:app|document)\.[^/]+$", p_str)
            or p_str in ("header.php",)
            or p_str in html_estatico
        ):
            layouts.append(p_str)
    wp_themes = raiz / "wp-content" / "themes"
    if wp_themes.is_dir():
        for hdr in sorted(wp_themes.glob("*/header.php")):
            if hdr.is_file():
                rel = hdr.relative_to(raiz).as_posix()
                if rel not in layouts:
                    layouts.append(rel)
    layouts = layouts[:20]

    # Robots
    robots = [
        p_str
        for p_str in arquivos_posix
        if p_str in ("public/robots.txt", "robots.txt", "site/robots.txt", "www/robots.txt")
        or re.match(r"^(?:src/)?pages/robots\.txt\.[^/]+$", p_str)
        or re.match(r"^(?:src/)?app/robots\.[^/]+$", p_str)
    ]

    # Sitemap
    sitemap = []
    if "@astrojs/sitemap" in vistos or "@astrojs/sitemap" in astro_info["integracoes"]:
        sitemap.append("@astrojs/sitemap")
    if "next-sitemap" in vistos:
        sitemap.append("next-sitemap")
    for p_str in arquivos_posix:
        if (
            re.match(r"^(?:src/)?app/sitemap\.[^/]+$", p_str)
            or re.match(r"^(?:src/)?pages/sitemap.*\.xml\.[^/]+$", p_str)
            or re.match(r"^(?:public|site|www)/sitemap.*\.xml$", p_str)
            or p_str == "sitemap.xml"
        ):
            sitemap.append(p_str)

    # Hospedagem
    alvos_hosp = {
        "vercel.json",
        "netlify.toml",
        "public/_headers",
        "site/_headers",
        "site/_redirects",
        "public/_redirects",
        "wrangler.toml",
        "wrangler.jsonc",
        "wrangler.json",
    }
    hospedagem = [p_str for p_str in arquivos_posix if p_str in alvos_hosp]

    # Saída de build provável
    pasta_build = None
    if "astro" in vistos or "vite" in vistos or "nuxt" in vistos:
        pasta_build = "dist"
    elif "next" in vistos:
        pasta_build = "out" if next_info["output"] == "export" else ".next"
    elif "react-scripts" in vistos or "@sveltejs/kit" in vistos:
        pasta_build = "build"
    elif "hugo" in vistos or "gatsby" in vistos:
        pasta_build = "public"
    elif "jekyll" in vistos:
        pasta_build = "_site"

    saida_build = {
        "pasta": pasta_build,
        "existe": bool(pasta_build and (raiz / pasta_build).is_dir()),
    }

    # Gerenciador por lockfile
    gerenciador = None
    for lock, nome_mgr in (
        ("pnpm-lock.yaml", "pnpm"),
        ("yarn.lock", "yarn"),
        ("package-lock.json", "npm"),
        ("bun.lockb", "bun"),
        ("bun.lock", "bun"),
    ):
        if (raiz / lock).is_file():
            gerenciador = nome_mgr
            break

    scripts_npm = (
        list(pkg["scripts"].keys())
        if isinstance(pkg, dict) and isinstance(pkg.get("scripts"), dict)
        else []
    )

    return {
        "parece_site": parece_site,
        "frameworks": frameworks,
        "next_router": next_router,
        "astro": astro_info,
        "next": next_info,
        "spa_suspeita": spa_suspeita,
        "layouts": layouts,
        "html_estatico": html_estatico,
        "robots": robots,
        "sitemap": sitemap,
        "hospedagem": hospedagem,
        "cloudflare": _ler_cloudflare(raiz),
        "dominios_encontrados": _extrair_dominios_encontrados(raiz, pkg, site_configurado),
        "saida_build": saida_build,
        "dependencias_instaladas": (raiz / "node_modules").is_dir(),
        "gerenciador": gerenciador,
        "scripts_npm": scripts_npm,
    }


def main():
    if len(sys.argv) == 2 and sys.argv[1] in ("-h", "--help"):
        print(__doc__.strip())
        return 0
    if len(sys.argv) > 2:
        print("Uso: python3 detectar_projeto.py [pasta]", file=sys.stderr)
        return 2
    pasta = sys.argv[1] if len(sys.argv) == 2 else "."
    try:
        resultado = detectar(pasta)
    except FileNotFoundError as e:
        print(json.dumps({"erro": str(e)}, ensure_ascii=False))
        return 1
    print(json.dumps(resultado, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
