#!/usr/bin/env python3
"""Consulta PageSpeed Insights (API v5), Lighthouse local e Google Search Console (API v3).

Uso:
  python3 google_dados.py pagespeed <url> [--estrategia mobile|desktop] [--chave CHAVE]
  python3 google_dados.py lighthouse <url> [--estrategia mobile|desktop] [--permitir-npx] [--sem-sandbox]
  python3 google_dados.py search-console <propriedade> --inicio AAAA-MM-DD --fim AAAA-MM-DD [--dimensoes query,page] [--limite 1000] [--csv saida.csv]

Chave e token (opcionais para PageSpeed; obrigatório para Search Console):
  - PageSpeed: variável PAGESPEED_API_KEY ou --chave (sem chave funciona, com limite menor).
  - Search Console: variável GSC_ACCESS_TOKEN.

Como obter o token do Search Console com gcloud:
  gcloud auth application-default login --scopes=https://www.googleapis.com/auth/webmasters.readonly,https://www.googleapis.com/auth/cloud-platform
  export GSC_ACCESS_TOKEN=$(gcloud auth application-default print-access-token)

Só biblioteca padrão. Só aceita HTTPS nas chamadas de API e nunca imprime chave ou token.
"""
import argparse
import csv
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

PAGESPEED_ENDPOINT = "https://www.googleapis.com/pagespeedonline/v5/runPagespeed"
GSC_ENDPOINT_TEMPLATE = (
    "https://www.googleapis.com/webmasters/v3/sites/{propriedade}/searchAnalytics/query"
)
UA = "seo-br-google/0.7"
MAX_BYTES = 10 * 1024 * 1024
TIMEOUT_PADRAO = 60

COLUNAS_GSC_DIMENSOES = {
    "query": "Principais consultas",
    "page": "Principais páginas",
    "country": "País",
    "device": "Dispositivo",
    "date": "Data",
    "searchAppearance": "Aspecto da pesquisa",
}

TEXTO_GCLOUD = (
    "Como obter o token do Search Console com gcloud:\n"
    "  gcloud auth application-default login "
    "--scopes=https://www.googleapis.com/auth/webmasters.readonly,"
    "https://www.googleapis.com/auth/cloud-platform\n"
    "  export GSC_ACCESS_TOKEN=$(gcloud auth application-default print-access-token)"
)


class ErroAPI(RuntimeError):
    """Erro retornado por API HTTP ou por falta de credencial."""

    def __init__(self, status, mensagem):
        super().__init__(mensagem)
        self.status = status


class ErroAmbiente(RuntimeError):
    """Erro por dependência local ausente (Chrome ou Lighthouse)."""

    codigo_saida = 2


def sanitizar_segredos(texto, segredos=()):
    """Remove chaves, tokens e parâmetros sensíveis de qualquer texto."""
    resultado = str(texto)
    for segredo in segredos:
        if segredo:
            resultado = resultado.replace(segredo, "[oculto]")
    resultado = re.sub(r"([?&]key=)[^&\s\"']+", r"\1[oculto]", resultado, flags=re.I)
    resultado = re.sub(r"(Bearer\s+)\S+", r"\1[oculto]", resultado, flags=re.I)
    return resultado


def _validar_url_https(url):
    partes = urllib.parse.urlparse(url)
    if partes.scheme.lower() != "https" or not partes.netloc:
        raise ValueError("Apenas HTTPS é aceito para chamadas de API.")


def _validar_url_alvo(url):
    partes = urllib.parse.urlparse(url)
    if partes.scheme.lower() not in ("http", "https") or not partes.netloc:
        raise ValueError(
            f"URL inválida: {url!r}. Informe uma URL completa com http:// ou https://."
        )


def _validar_propriedade_gsc(propriedade):
    if not propriedade or not propriedade.strip():
        raise ValueError("Informe a propriedade do Search Console.")
    prop = propriedade.strip()
    if prop.startswith("sc-domain:"):
        dominio = prop[len("sc-domain:"):].strip()
        if not dominio or "/" in dominio or " " in dominio:
            raise ValueError(f"Propriedade sc-domain inválida: {propriedade!r}.")
        return prop
    partes = urllib.parse.urlparse(prop)
    if partes.scheme.lower() not in ("http", "https") or not partes.netloc:
        raise ValueError(
            f"Propriedade inválida: {propriedade!r}. Use https://site.com.br/ ou sc-domain:site.com.br."
        )
    return prop


def _validar_data(valor, nome_campo):
    try:
        return datetime.date.fromisoformat(valor)
    except (TypeError, ValueError) as e:
        raise ValueError(
            f"Data inválida em {nome_campo}: {valor!r}. Use o formato AAAA-MM-DD."
        ) from e


def _extrair_mensagem_erro_google(raw_bytes):
    if not raw_bytes:
        return ""
    texto = raw_bytes.decode("utf-8", "replace").strip()
    try:
        dados = json.loads(texto)
    except ValueError:
        return texto[:300]
    erro = dados.get("error")
    if isinstance(erro, dict) and erro.get("message"):
        return str(erro["message"])
    if isinstance(erro, str):
        return erro
    return texto[:300]


def _requisitar_json(
    url, metodo="GET", headers=None, payload=None, timeout=TIMEOUT_PADRAO, segredos=()
):
    _validar_url_https(url)
    req_headers = {"User-Agent": UA}
    if headers:
        req_headers.update(headers)
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=req_headers, method=metodo)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            bruto = resp.read(MAX_BYTES)
    except urllib.error.HTTPError as e:
        detalhe = ""
        try:
            detalhe = _extrair_mensagem_erro_google(e.read(MAX_BYTES))
        except Exception:  # noqa: BLE001
            detalhe = ""
        msg = f"Erro HTTP {e.code}"
        if detalhe:
            msg = f"{msg}: {detalhe}"
        raise ErroAPI(e.code, sanitizar_segredos(msg, segredos)) from None
    except urllib.error.URLError as e:
        raise ErroAPI(
            None, sanitizar_segredos(f"Falha de rede: {e.reason}", segredos)
        ) from None
    try:
        return json.loads(bruto.decode("utf-8", "replace"))
    except ValueError as e:
        raise ErroAPI(None, "Resposta da API não é um JSON válido.") from e


def _arredondar(valor, casas):
    if valor is None:
        return None
    return round(float(valor), casas)


def extrair_pagespeed(dados, url, estrategia):
    """Extrai métricas de campo (CrUX) e laboratório (Lighthouse) do retorno da API v5."""
    loading_exp = dados.get("loadingExperience") or {}
    metricas_campo = loading_exp.get("metrics") or {}

    lcp_raw = metricas_campo.get("LARGEST_CONTENTFUL_PAINT_MS")
    inp_raw = metricas_campo.get("INTERACTION_TO_NEXT_PAINT")
    cls_raw = metricas_campo.get("CUMULATIVE_LAYOUT_SHIFT_SCORE")

    if any((lcp_raw, inp_raw, cls_raw)):
        def _formatar_campo(metrica, divisor=1):
            if not isinstance(metrica, dict):
                return None
            p75 = metrica.get("percentile")
            if p75 is not None and divisor != 1:
                p75 = round(p75 / divisor, 4)
            return {"p75": p75, "category": metrica.get("category")}

        campo = {
            "lcp_ms": _formatar_campo(lcp_raw),
            "inp_ms": _formatar_campo(inp_raw),
            "cls": _formatar_campo(cls_raw, divisor=100),
        }
    else:
        campo = None

    lh = dados.get("lighthouseResult") or {}
    score = ((lh.get("categories") or {}).get("performance") or {}).get("score")
    audits = lh.get("audits") or {}

    lcp_lab = (audits.get("largest-contentful-paint") or {}).get("numericValue")
    tbt_lab = (audits.get("total-blocking-time") or {}).get("numericValue")
    cls_lab = (audits.get("cumulative-layout-shift") or {}).get("numericValue")

    laboratorio = {
        "nota_performance": round(score * 100) if score is not None else None,
        "lcp_ms": _arredondar(lcp_lab, 1),
        "tbt_ms": _arredondar(tbt_lab, 1),
        "cls": _arredondar(cls_lab, 4),
    }

    return {
        "url": url,
        "estrategia": estrategia,
        "campo": campo,
        "laboratorio": laboratorio,
    }


def consultar_pagespeed(url, estrategia="mobile", chave=None, timeout=TIMEOUT_PADRAO):
    """Consulta a API v5 do PageSpeed Insights."""
    _validar_url_alvo(url)
    if estrategia not in ("mobile", "desktop"):
        raise ValueError("Estratégia deve ser 'mobile' ou 'desktop'.")
    if chave is None:
        chave = os.environ.get("PAGESPEED_API_KEY", "").strip() or None
    else:
        chave = chave.strip() or None

    params = [
        ("url", url),
        ("strategy", estrategia),
        ("category", "performance"),
    ]
    if chave:
        params.append(("key", chave))

    endpoint = f"{PAGESPEED_ENDPOINT}?{urllib.parse.urlencode(params)}"
    segredos = [chave] if chave else ()
    try:
        dados = _requisitar_json(endpoint, timeout=timeout, segredos=segredos)
    except ErroAPI as e:
        if e.status == 429:
            raise ErroAPI(
                429,
                "Limite de requisições do PageSpeed Insights atingido (HTTP 429). "
                "Crie uma chave gratuita da PageSpeed Insights API (PAGESPEED_API_KEY ou --chave) "
                "ou abra https://pagespeed.web.dev/ no navegador e cole os números.",
            ) from None
        raise
    return extrair_pagespeed(dados, url, estrategia)


def _versao_chromium_playwright(caminho):
    for parte in caminho.parts:
        m = re.match(r"chromium-(\d+)", parte)
        if m:
            return int(m.group(1))
    return 0


def encontrar_chrome():
    """Encontra o binário do Chrome/Chromium para o Lighthouse local."""
    env_chrome = os.environ.get("CHROME_PATH", "").strip()
    if env_chrome:
        if Path(env_chrome).is_file() or shutil.which(env_chrome):
            return env_chrome
        raise ErroAmbiente(f"CHROME_PATH configurado não foi encontrado: {env_chrome}")

    for nome in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
        achado = shutil.which(nome)
        if achado:
            return achado

    for fixo in (
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
    ):
        if Path(fixo).is_file():
            return fixo

    cache_pw = Path.home() / ".cache" / "ms-playwright"
    if cache_pw.is_dir():
        candidatos = [
            p
            for p in cache_pw.glob("chromium-*/chrome-linux*/chrome")
            if p.is_file() and os.access(p, os.X_OK)
        ]
        if candidatos:
            candidatos.sort(
                key=lambda p: (_versao_chromium_playwright(p), p.stat().st_mtime),
                reverse=True,
            )
            return str(candidatos[0])

    raise ErroAmbiente(
        "Chrome/Chromium não encontrado. Defina CHROME_PATH ou instale google-chrome/chromium."
    )


def encontrar_lighthouse(permitir_npx=False):
    """Encontra o executável do Lighthouse ou monta chamada via npx."""
    lh = shutil.which("lighthouse")
    if lh:
        return [lh]
    if permitir_npx:
        npx = shutil.which("npx")
        if npx:
            return [npx, "-y", "lighthouse"]
        raise ErroAmbiente(
            "lighthouse não encontrado no PATH e npx também não está disponível."
        )
    raise ErroAmbiente(
        "lighthouse não encontrado no PATH. Instale com 'npm install -g lighthouse' "
        "ou rode com --permitir-npx (baixa o pacote do npm)."
    )


def extrair_lighthouse_local(dados_lhr, url, estrategia):
    """Adapta o JSON na raiz do Lighthouse CLI para o formato do PageSpeed."""
    resultado = extrair_pagespeed({"lighthouseResult": dados_lhr}, url, estrategia)
    resultado["fonte"] = "lighthouse_local"
    resultado["dados_reais"] = None
    resultado["aviso"] = (
        "medição de laboratório nesta máquina; não são dados de usuários reais"
    )
    return resultado


def consultar_lighthouse(
    url, estrategia="mobile", permitir_npx=False, sem_sandbox=False, timeout=180
):
    """Executa o Lighthouse localmente via CLI e extrai métricas de laboratório."""
    _validar_url_alvo(url)
    if estrategia not in ("mobile", "desktop"):
        raise ValueError("Estratégia deve ser 'mobile' ou 'desktop'.")

    chrome = encontrar_chrome()
    lh_cmd = encontrar_lighthouse(permitir_npx=permitir_npx)

    cmd = [
        *lh_cmd,
        url,
        "--only-categories=performance",
        "--output=json",
        "--quiet",
        "--chrome-flags=--headless=new" + (" --no-sandbox" if sem_sandbox else ""),
    ]
    if estrategia == "desktop":
        cmd.extend(
            [
                "--preset=desktop",
                "--form-factor=desktop",
                "--screenEmulation.mobile=false",
            ]
        )
    else:
        cmd.extend(["--form-factor=mobile", "--screenEmulation.mobile=true"])

    env = os.environ.copy()
    env["CHROME_PATH"] = chrome

    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            env=env,
        )
    except subprocess.TimeoutExpired:
        raise ErroAPI(
            None, f"Lighthouse local excedeu o tempo limite de {timeout} s."
        ) from None

    if proc.returncode != 0:
        detalhe = (proc.stderr or proc.stdout or "").strip()[:400]
        msg = f"Lighthouse falhou (código {proc.returncode})"
        if detalhe:
            msg = f"{msg}: {detalhe}"
        if not sem_sandbox and "debugging port" in detalhe:
            msg += (
                " | O Chrome não abriu com o sandbox (comum em VPS/contêiner). "
                "Com autorização do dev, rode de novo com --sem-sandbox."
            )
        raise ErroAPI(None, msg)

    saida = (proc.stdout or "").strip()
    try:
        dados = json.loads(saida)
    except ValueError:
        inicio = saida.find("{")
        fim = saida.rfind("}")
        if inicio != -1 and fim > inicio:
            try:
                dados = json.loads(saida[inicio : fim + 1])
            except ValueError as e:
                raise ErroAPI(None, "Saída do Lighthouse não é um JSON válido.") from e
        else:
            raise ErroAPI(None, "Saída do Lighthouse não é um JSON válido.") from None

    return extrair_lighthouse_local(dados, url, estrategia)


def consultar_search_console(
    propriedade,
    inicio,
    fim,
    dimensoes=None,
    limite=1000,
    token=None,
    timeout=TIMEOUT_PADRAO,
):
    """Consulta a API searchAnalytics/query do Google Search Console."""
    prop = _validar_propriedade_gsc(propriedade)
    dt_inicio = _validar_data(inicio, "--inicio")
    dt_fim = _validar_data(fim, "--fim")
    if dt_inicio > dt_fim:
        raise ValueError("--inicio não pode ser posterior a --fim.")

    if dimensoes is None:
        lista_dimensoes = ["query", "page"]
    elif isinstance(dimensoes, str):
        lista_dimensoes = [d.strip() for d in dimensoes.split(",") if d.strip()]
    else:
        lista_dimensoes = [str(d).strip() for d in dimensoes if str(d).strip()]
    if not lista_dimensoes:
        raise ValueError("Informe ao menos uma dimensão em --dimensoes.")

    if limite <= 0 or limite > 25000:
        raise ValueError("--limite deve ficar entre 1 e 25000.")

    if token is None:
        token = os.environ.get("GSC_ACCESS_TOKEN", "").strip() or None
    else:
        token = token.strip() or None
    if not token:
        raise ErroAPI(
            401,
            "Token do Search Console ausente na variável GSC_ACCESS_TOKEN.\n"
            + TEXTO_GCLOUD,
        )

    prop_codificada = urllib.parse.quote(prop, safe="")
    endpoint = GSC_ENDPOINT_TEMPLATE.format(propriedade=prop_codificada)
    payload = {
        "startDate": inicio,
        "endDate": fim,
        "dimensions": lista_dimensoes,
        "rowLimit": limite,
    }
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json; charset=utf-8",
    }

    try:
        dados = _requisitar_json(
            endpoint,
            metodo="POST",
            headers=headers,
            payload=payload,
            timeout=timeout,
            segredos=[token],
        )
    except ErroAPI as e:
        if e.status in (401, 403):
            raise ErroAPI(
                e.status,
                f"Acesso negado pelo Search Console (HTTP {e.status}): "
                f"token vencido/inválido ou sem acesso à propriedade {prop!r}. "
                "Gere um novo token em GSC_ACCESS_TOKEN.",
            ) from None
        raise

    linhas = []
    for row in dados.get("rows") or []:
        chaves = row.get("keys") or []
        item = {}
        for idx, dim in enumerate(lista_dimensoes):
            item[dim] = chaves[idx] if idx < len(chaves) else ""
        item["clicks"] = row.get("clicks", 0)
        item["impressions"] = row.get("impressions", 0)
        item["ctr"] = row.get("ctr", 0.0)
        item["position"] = row.get("position", 0.0)
        linhas.append(item)

    return {
        "propriedade": prop,
        "inicio": inicio,
        "fim": fim,
        "dimensoes": lista_dimensoes,
        "total_linhas": len(linhas),
        "linhas": linhas,
    }


def gravar_csv_gsc(caminho, dimensoes, linhas):
    """Grava os resultados do Search Console com as colunas do export em pt-BR."""
    destino = Path(caminho)
    destino.parent.mkdir(parents=True, exist_ok=True)
    cabecalho = [COLUNAS_GSC_DIMENSOES.get(d, d) for d in dimensoes] + [
        "Cliques",
        "Impressões",
        "CTR",
        "Posição",
    ]
    with open(destino, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(cabecalho)
        for linha in linhas:
            valores_dim = [linha.get(d, "") for d in dimensoes]
            cliques = linha.get("clicks", 0)
            impressoes = linha.get("impressions", 0)
            ctr_pct = f"{float(linha.get('ctr', 0.0)) * 100:.2f}%"
            pos = round(float(linha.get("position", 0.0)), 2)
            writer.writerow(valores_dim + [cliques, impressoes, ctr_pct, pos])
    return str(destino)


def _segredos_do_ambiente(chave_cli=None):
    return [
        s
        for s in (
            chave_cli,
            os.environ.get("PAGESPEED_API_KEY", "").strip(),
            os.environ.get("GSC_ACCESS_TOKEN", "").strip(),
        )
        if s
    ]


def _construir_parser():
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = ap.add_subparsers(dest="comando", required=True)

    p_psi = sub.add_parser(
        "pagespeed",
        help="consulta PageSpeed Insights (API v5)",
        description="Consulta métricas de campo (CrUX) e laboratório (Lighthouse) via PageSpeed Insights API v5.",
    )
    p_psi.add_argument("url", help="URL da página (ex.: https://exemplo.com.br/)")
    p_psi.add_argument(
        "--estrategia",
        choices=("mobile", "desktop"),
        default="mobile",
        help="estratégia de análise (padrão: mobile)",
    )
    p_psi.add_argument(
        "--chave",
        default=None,
        help="chave da PageSpeed Insights API (opcional; usa PAGESPEED_API_KEY se omitida)",
    )

    p_lh = sub.add_parser(
        "lighthouse",
        help="executa Lighthouse local no Chrome/Chromium",
        description="Roda o Lighthouse localmente para obter métricas de laboratório de performance.",
    )
    p_lh.add_argument("url", help="URL da página (ex.: https://exemplo.com.br/)")
    p_lh.add_argument(
        "--estrategia",
        choices=("mobile", "desktop"),
        default="mobile",
        help="estratégia de análise (padrão: mobile)",
    )
    p_lh.add_argument(
        "--permitir-npx",
        action="store_true",
        help="usa 'npx -y lighthouse' se lighthouse não estiver no PATH (baixa o pacote do npm)",
    )
    p_lh.add_argument(
        "--sem-sandbox",
        action="store_true",
        help="abre o Chrome com --no-sandbox (só com autorização do dev, quando o sandbox não sobe)",
    )

    p_gsc = sub.add_parser(
        "search-console",
        help="consulta Google Search Console (API v3)",
        description="Consulta cliques, impressões, CTR e posição no Google Search Console.",
        epilog=TEXTO_GCLOUD,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p_gsc.add_argument(
        "propriedade",
        help="propriedade do Search Console (ex.: https://exemplo.com.br/ ou sc-domain:exemplo.com.br)",
    )
    p_gsc.add_argument("--inicio", required=True, help="data inicial AAAA-MM-DD")
    p_gsc.add_argument("--fim", required=True, help="data final AAAA-MM-DD")
    p_gsc.add_argument(
        "--dimensoes",
        default="query,page",
        help="dimensões separadas por vírgula (padrão: query,page)",
    )
    p_gsc.add_argument(
        "--limite",
        type=int,
        default=1000,
        help="máximo de linhas (padrão: 1000)",
    )
    p_gsc.add_argument(
        "--csv",
        default=None,
        help="caminho para salvar CSV com as colunas do export do Search Console",
    )
    return ap


def main(argv=None):
    ap = _construir_parser()
    a = ap.parse_args(argv)
    chave_cli = getattr(a, "chave", None)
    segredos = _segredos_do_ambiente(chave_cli)

    try:
        if a.comando == "pagespeed":
            res = consultar_pagespeed(
                a.url, estrategia=a.estrategia, chave=chave_cli
            )
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return 0

        if a.comando == "lighthouse":
            res = consultar_lighthouse(
                a.url,
                estrategia=a.estrategia,
                permitir_npx=a.permitir_npx,
                sem_sandbox=a.sem_sandbox,
            )
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return 0

        if a.comando == "search-console":
            res = consultar_search_console(
                a.propriedade,
                inicio=a.inicio,
                fim=a.fim,
                dimensoes=a.dimensoes,
                limite=a.limite,
            )
            if a.csv:
                caminho_csv = gravar_csv_gsc(a.csv, res["dimensoes"], res["linhas"])
                res["csv"] = caminho_csv
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return 0
    except ErroAmbiente as e:
        print(
            json.dumps(
                {"erro": sanitizar_segredos(str(e), segredos)},
                ensure_ascii=False,
            )
        )
        return e.codigo_saida
    except (ErroAPI, ValueError, OSError) as e:
        print(
            json.dumps(
                {"erro": sanitizar_segredos(str(e), segredos)},
                ensure_ascii=False,
            )
        )
        return 1
    except Exception as e:  # noqa: BLE001
        print(
            json.dumps(
                {"erro": sanitizar_segredos(f"{type(e).__name__}: {e}", segredos)},
                ensure_ascii=False,
            )
        )
        return 1
    return 1


if __name__ == "__main__":
    sys.exit(main())
