#!/usr/bin/env python3
"""Mede o peso do JavaScript e CSS iniciais referenciados no HTML de um build.

Uso:
  python3 peso_js.py <pasta_build> [--pagina index.html] [--limite-kb 170]

Só biblioteca padrão. Lê o HTML e os arquivos estáticos dentro da pasta de build;
não executa código do projeto nem acessa a rede.
"""
import argparse
import gzip
import json
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

BIBLIOTECAS_PESADAS = (
    ("three.js", ("WebGLRenderer",)),
    ("Rapier", ("RAPIER", "rapier3d")),
    ("Mapbox", ("mapboxgl",)),
    ("Leaflet", ("L.map(", "leaflet")),
    ("Chart.js", ("Chart.register",)),
)

TIPOS_JS = {"script", "modulepreload", "preload"}


class ColetorAssets(HTMLParser):
    """Coleta scripts e links de preload/stylesheet de um documento HTML."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.itens = []

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        attr_map = {}
        for k, v in attrs:
            key = k.lower()
            if key not in attr_map:
                attr_map[key] = v

        if tag == "script":
            src = (attr_map.get("src") or "").strip()
            if not src:
                return
            atributos = []
            tipo_script = (attr_map.get("type") or "").strip().lower()
            if tipo_script == "module":
                atributos.append("module")
            elif tipo_script:
                atributos.append(f"type={tipo_script}")
            for flag in ("async", "defer", "nomodule"):
                if flag in attr_map:
                    atributos.append(flag)
            self.itens.append({"caminho": src, "tipo": "script", "atributos": atributos})
            return

        if tag == "link":
            href = (attr_map.get("href") or "").strip()
            if not href:
                return
            rels = [r.lower() for r in (attr_map.get("rel") or "").split()]
            as_val = (attr_map.get("as") or "").strip().lower()
            if "modulepreload" in rels:
                self.itens.append(
                    {"caminho": href, "tipo": "modulepreload", "atributos": []}
                )
            elif "preload" in rels and as_val == "script":
                self.itens.append(
                    {"caminho": href, "tipo": "preload", "atributos": ["as=script"]}
                )
            elif "stylesheet" in rels:
                atributos = []
                media = (attr_map.get("media") or "").strip()
                if media and media.lower() != "all":
                    atributos.append(f"media={media}")
                self.itens.append(
                    {"caminho": href, "tipo": "stylesheet", "atributos": atributos}
                )


def _eh_url_externa(caminho):
    if caminho.startswith("//"):
        return True
    esquema = urlparse(caminho).scheme.lower()
    return esquema in ("http", "https")


def _detectar_bibliotecas(conteudo_bytes):
    texto = conteudo_bytes.decode("utf-8", "replace")
    encontradas = []
    for nome, assinaturas in BIBLIOTECAS_PESADAS:
        if any(assinatura in texto for assinatura in assinaturas):
            encontradas.append(nome)
    return encontradas


def _resolver_dentro_da_pasta(pasta_real, caminho_relativo):
    caminho_limpo = urlparse(caminho_relativo).path.lstrip("/")
    if not caminho_limpo:
        return None
    partes = Path(caminho_limpo).parts
    if ".." in partes:
        return None
    alvo = (pasta_real / caminho_limpo).resolve()
    try:
        alvo.relative_to(pasta_real)
    except ValueError:
        return None
    return alvo


def analisar_build(pasta_build, pagina="index.html", limite_kb=170.0):
    pasta = Path(pasta_build)
    if not pasta.is_dir():
        raise FileNotFoundError(f"Pasta de build não encontrada: {pasta_build}")

    pasta_real = pasta.resolve()
    pagina_limpa = pagina.lstrip("/")
    if ".." in Path(pagina_limpa).parts:
        raise ValueError(f"Caminho da página fora da pasta de build: {pagina}")
    arquivo_html = (pasta_real / pagina_limpa).resolve()
    try:
        arquivo_html.relative_to(pasta_real)
    except ValueError:
        raise ValueError(f"Caminho da página fora da pasta de build: {pagina}")
    if not arquivo_html.is_file():
        raise FileNotFoundError(f"Arquivo HTML não encontrado: {arquivo_html}")

    html = arquivo_html.read_text(encoding="utf-8", errors="replace")
    coletor = ColetorAssets()
    coletor.feed(html)
    coletor.close()

    arquivos = []
    avisos = []
    js_vistos = {}
    css_vistos = {}

    for item in coletor.itens:
        caminho = item["caminho"]
        tipo = item["tipo"]
        atributos = item["atributos"]

        if _eh_url_externa(caminho):
            arquivos.append(
                {
                    "caminho": caminho,
                    "tipo": tipo,
                    "atributos": atributos,
                    "externo": True,
                    "bytes": None,
                    "gzip_bytes": None,
                    "bibliotecas": [],
                }
            )
            continue

        alvo = _resolver_dentro_da_pasta(pasta_real, caminho)
        if alvo is None:
            avisos.append(f"Caminho ignorado por sair da pasta de build: {caminho}")
            continue

        if not alvo.is_file():
            avisos.append(f"Arquivo referenciado não encontrado no build: {caminho}")
            arquivos.append(
                {
                    "caminho": caminho,
                    "tipo": tipo,
                    "atributos": atributos,
                    "bytes": None,
                    "gzip_bytes": None,
                    "bibliotecas": [],
                }
            )
            continue

        conteudo = alvo.read_bytes()
        tamanho = len(conteudo)
        gzip_tamanho = len(gzip.compress(conteudo, compresslevel=9))
        bibliotecas = _detectar_bibliotecas(conteudo) if tipo in TIPOS_JS else []

        arquivos.append(
            {
                "caminho": caminho,
                "tipo": tipo,
                "atributos": atributos,
                "bytes": tamanho,
                "gzip_bytes": gzip_tamanho,
                "bibliotecas": bibliotecas,
            }
        )

        if tipo in TIPOS_JS:
            js_vistos[alvo] = gzip_tamanho
        elif tipo == "stylesheet":
            css_vistos[alvo] = gzip_tamanho

    total_js_gzip_kb = round(sum(js_vistos.values()) / 1024, 2)
    total_css_gzip_kb = round(sum(css_vistos.values()) / 1024, 2)

    resultado = {
        "pagina": str(arquivo_html.relative_to(pasta_real)),
        "arquivos": arquivos,
        "total_js_gzip_kb": total_js_gzip_kb,
        "total_css_gzip_kb": total_css_gzip_kb,
        "acima_do_limite": total_js_gzip_kb > limite_kb,
        "aviso": (
            "Tamanho transferível (bytes e gzip) dos arquivos referenciados no HTML "
            "inicial, não medição de velocidade real. Para LCP, INP e tempo de "
            "carregamento, use PageSpeed Insights ou Lighthouse."
        ),
    }
    if avisos:
        resultado["avisos"] = avisos
    return resultado


def main():
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("pasta_build", help="pasta de saída do build (ex.: dist)")
    ap.add_argument(
        "--pagina",
        default="index.html",
        help="arquivo HTML relativo à pasta de build (padrão: index.html)",
    )
    ap.add_argument(
        "--limite-kb",
        type=float,
        default=170.0,
        help="limite de JS inicial com gzip em KB (padrão: 170)",
    )
    args = ap.parse_args()

    try:
        resultado = analisar_build(
            args.pasta_build, pagina=args.pagina, limite_kb=args.limite_kb
        )
    except (FileNotFoundError, ValueError) as e:
        print(f"Erro: {e}", file=sys.stderr)
        return 2

    for aviso in resultado.get("avisos", []):
        print(f"Aviso: {aviso}", file=sys.stderr)

    print(json.dumps(resultado, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
