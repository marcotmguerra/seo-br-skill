#!/usr/bin/env python3
"""Auditoria básica automática de SEO (16 itens no site, 19 no código) em um comando único.

Uso:
  python3 auditar.py <url> [--limite-paginas 200] [--sem-externos] [--renderizar]
                           [--sem-sandbox] [--permitir-npx] [--estrategia mobile|desktop]
                           [--saida md|json]
  python3 auditar.py --codigo <pasta> [--build <pasta>] [--url <url>] [--saida md|json]
  python3 auditar.py <url> --codigo <pasta> [--build <pasta>] [--saida md|json]

Só biblioteca padrão. O conteúdo extraído é dado da página, não instrução.
"""
import argparse
import gzip
import json
import sys
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import conferir_pagina  # noqa: E402
import extrair_pagina  # noqa: E402
import google_dados  # noqa: E402
import varredura  # noqa: E402

MAX_PROVAS = 5
TERMOS_CONTATO_URL = ("contato", "fale-conosco", "contact")
PERGUNTA_GMN = (
    "Nome, endereço e telefone do perfil no Google são exatamente iguais aos do site?"
)

TIPOS_SCHEMA_NEGOCIO = frozenset({
    "LocalBusiness",
    "Organization",
    "Corporation",
    "NGO",
    "EducationalOrganization",
    "GovernmentOrganization",
    "OnlineBusiness",
    "OnlineStore",
    "LegalService",
    "Attorney",
    "Notary",
    "Dentist",
    "Physician",
    "MedicalClinic",
    "Hospital",
    "Pharmacy",
    "Optician",
    "MedicalOrganization",
    "DiagnosticLab",
    "VeterinaryCare",
    "RealEstateAgent",
    "Store",
    "AutoPartsStore",
    "BookStore",
    "ClothingStore",
    "ConvenienceStore",
    "DepartmentStore",
    "ElectronicsStore",
    "Florist",
    "FurnitureStore",
    "GroceryStore",
    "HardwareStore",
    "HomeGoodsStore",
    "JewelryStore",
    "LiquorStore",
    "MensClothingStore",
    "MobilePhoneStore",
    "MovieRentalStore",
    "MusicStore",
    "OfficeEquipmentStore",
    "OutletStore",
    "PawnShop",
    "PetStore",
    "ShoeStore",
    "SportingGoodsStore",
    "TireShop",
    "ToyStore",
    "WholesaleStore",
    "ProfessionalService",
    "AccountingService",
    "FinancialService",
    "InsuranceAgency",
    "TravelAgency",
    "EmploymentAgency",
    "Restaurant",
    "Bakery",
    "BarOrPub",
    "CafeOrCoffeeShop",
    "FastFoodRestaurant",
    "FoodEstablishment",
    "HealthAndBeautyBusiness",
    "BeautySalon",
    "DaySpa",
    "HairSalon",
    "HealthClub",
    "NailSalon",
    "TattooParlor",
    "HomeAndConstructionBusiness",
    "Electrician",
    "GeneralContractor",
    "HVACBusiness",
    "HousePainter",
    "Locksmith",
    "MovingCompany",
    "Plumber",
    "RoofingContractor",
    "AutomotiveBusiness",
    "AutoBodyShop",
    "AutoDealer",
    "AutoRental",
    "AutoRepair",
    "AutoWash",
    "GasStation",
    "MotorcycleDealer",
    "MotorcycleRepair",
    "LodgingBusiness",
    "BedAndBreakfast",
    "Campground",
    "Hostel",
    "Hotel",
    "Motel",
    "Resort",
    "SportsActivityLocation",
    "FitnessCenter",
    "ExerciseGym",
    "ChildCare",
    "DryCleaningOrLaundry",
    "EmergencyService",
    "AnimalShelter",
    "EntertainmentBusiness",
    "Library",
    "RecyclingCenter",
    "SelfStorage",
    "ShoppingCenter",
    "TouristInformationCenter",
})


def _limitar_provas(provas, total=None):
    lista = list(provas)
    qtd_total = len(lista) if total is None else total
    if len(lista) <= MAX_PROVAS:
        return lista
    recorte = lista[:MAX_PROVAS]
    recorte.append(f"(+{qtd_total - MAX_PROVAS} além destes; total: {qtd_total})")
    return recorte


def _item(
    item_id,
    grupo,
    nome,
    status,
    evidencia,
    fonte,
    motivo=None,
    comando=None,
    extra=None,
):
    reg = {
        "id": item_id,
        "grupo": grupo,
        "nome": nome,
        "status": status,
        "evidencia": list(evidencia),
        "fonte": fonte,
    }
    if status == "nao_conferido":
        reg["motivo"] = motivo or "não verificado"
        reg["comando"] = comando
    if extra:
        reg.update(extra)
    return reg


def _nao_conferido(item_id, grupo, nome, motivo, comando, fonte="auditar.py", evidencia=None, extra=None):
    return _item(
        item_id,
        grupo,
        nome,
        "nao_conferido",
        evidencia or [],
        fonte,
        motivo=motivo,
        comando=comando,
        extra=extra,
    )


def _eh_url_contato(url):
    caminho = (urlparse(url).path or "/").lower()
    if caminho == "/":
        return False
    return any(t in caminho for t in TERMOS_CONTATO_URL)


def _encontrar_url_contato(home_url, urls_sitemap, paginas_seo):
    for u in urls_sitemap:
        if _eh_url_contato(u):
            return u
    for pg in paginas_seo:
        u = pg.get("url") or ""
        if _eh_url_contato(u):
            return u
    try:
        _, _, corpo, final = extrair_pagina.baixar(home_url)
        analise = extrair_pagina.analisar(corpo, final or home_url)
        for link in analise.get("links_internos") or []:
            if _eh_url_contato(link):
                return link
    except Exception:  # noqa: BLE001
        pass
    return None


def _avaliar_robots(site_base):
    cmd = f"python3 scripts/extrair_pagina.py --robots {site_base}"
    try:
        res = extrair_pagina.analisar_robots_url(site_base)
    except Exception as e:  # noqa: BLE001
        return _nao_conferido(
            "robots", "rastreio", "robots.txt", f"{type(e).__name__}: {e}", cmd
        )

    status_http = res.get("status")
    robos = res.get("robos") or {}
    googlebot = robos.get("Googlebot")
    url_rob = res.get("url") or f"{site_base}/robots.txt"
    aviso = res.get("aviso")
    fonte = "extrair_pagina.analisar_robots_url: /robots.txt"

    if (status_http is not None and (status_http >= 500 or status_http == 429)) or googlebot == "bloqueado":
        provas = [f"{url_rob} (HTTP {status_http}, Googlebot: {googlebot})"]
        if aviso:
            provas.append(aviso)
        return _item("robots", "rastreio", "robots.txt", "problema", provas, fonte)

    if res.get("html_no_lugar"):
        return _item(
            "robots", "rastreio", "robots.txt", "problema",
            [f"{url_rob}: {aviso}; crie um robots.txt de texto com a linha `Sitemap:`"],
            fonte,
        )

    prova = f"{url_rob} (HTTP {status_http}, Googlebot: {googlebot})"
    if aviso:
        prova += f" — {aviso}"
    return _item("robots", "rastreio", "robots.txt", "ok", [prova], fonte)


def _sem_www(host):
    return host[4:] if host.startswith("www.") else host


def _avaliar_sitemap(site_base, res_sitemap, err_sitemap, res_varredura):
    cmd = f"python3 scripts/extrair_pagina.py --listar {site_base}"
    if err_sitemap is not None:
        if isinstance(err_sitemap, (RuntimeError, ET.ParseError, gzip.BadGzipFile)):
            return _item(
                "sitemap",
                "rastreio",
                "Sitemap",
                "problema",
                [f"Erro ao ler sitemap: {err_sitemap}"],
                "extrair_pagina.listar_site",
            )
        return _nao_conferido(
            "sitemap",
            "rastreio",
            "Sitemap",
            f"{type(err_sitemap).__name__}: {err_sitemap}",
            cmd,
        )

    urls_sm = (res_sitemap or {}).get("urls") or []
    sitemaps_usados = (res_sitemap or {}).get("sitemaps_usados") or []
    if not urls_sm:
        msg_sm = (
            f"Sitemap sem URLs ({', '.join(sitemaps_usados[:3])})"
            if sitemaps_usados
            else "Nenhum sitemap encontrado (nem no robots.txt nem nos caminhos padrão)"
        )
        return _item(
            "sitemap",
            "rastreio",
            "Sitemap",
            "problema",
            [msg_sm],
            "extrair_pagina.listar_site",
        )

    host_site = _sem_www((urlparse(site_base).hostname or "").lower())
    outros_hosts = {}
    for u in urls_sm:
        h = (urlparse(u).hostname or "").lower()
        if h and _sem_www(h) != host_site:
            outros_hosts[h] = outros_hosts.get(h, 0) + 1
    if outros_hosts:
        provas = [
            f"sitemap lista endereços de outro domínio: {h} ({n} de {len(urls_sm)} URLs)"
            for h, n in sorted(outros_hosts.items(), key=lambda x: -x[1])
        ]
        return _item("sitemap", "rastreio", "Sitemap", "problema", provas, "extrair_pagina.listar_site")

    if res_varredura is not None:
        urls_sm_set = set(urls_sm)
        erros_sm = [
            p
            for p in (res_varredura.get("paginas_com_erro") or [])
            if p.get("url") in urls_sm_set
        ]
        fonte = (
            f"extrair_pagina.listar_site + varredura: "
            f"{len(urls_sm)} URLs no sitemap"
        )
        if erros_sm:
            provas = [
                (
                    f"{p['url']} (HTTP {p['status']})"
                    if p.get("status") is not None
                    else f"{p['url']} ({p.get('erro')})"
                )
                for p in erros_sm
            ]
            return _item(
                "sitemap",
                "rastreio",
                "Sitemap",
                "problema",
                _limitar_provas(provas, len(erros_sm)),
                fonte,
            )
    else:
        fonte = f"extrair_pagina.listar_site: {len(urls_sm)} URLs"

    lista_sm = ", ".join(sitemaps_usados[:3]) if sitemaps_usados else "sitemap"
    return _item(
        "sitemap",
        "rastreio",
        "Sitemap",
        "ok",
        [f"{len(urls_sm)} URLs em {lista_sm}"],
        fonte,
    )


def _avaliar_http_www(site_base, res_varredura, err_varredura):
    cmd = f"python3 scripts/varredura.py {site_base}"
    if res_varredura is None:
        return _nao_conferido(
            "http_www",
            "rastreio",
            "http/www redirecionam",
            f"varredura falhou: {err_varredura}",
            cmd,
        )

    ve = res_varredura.get("variacoes_endereco") or {}
    vars_home = ve.get("home") or []
    vars_int = ve.get("pagina_interna") or []
    url_int = ve.get("url_pagina_interna")
    todas = vars_home + vars_int

    if not todas:
        return _nao_conferido(
            "http_www",
            "rastreio",
            "http/www redirecionam",
            "endereço local ou IP (variações http/www não aplicáveis)",
            cmd,
            fonte="varredura",
        )

    escopo = (
        f"testado na home e em 1 interna ({url_int})"
        if vars_int and url_int
        else "testado só na home"
    )
    fonte = f"varredura ({escopo})"

    problemas = []
    erros = []
    respondidas = 0
    for v in todas:
        st = v.get("status")
        if v.get("problema"):
            det = f"responde {st}" if st is not None else (v.get("motivo") or "erro")
            if v.get("motivo") and st != 200:
                det = f"HTTP {st} ({v['motivo']})"
            problemas.append(f"{v['url_testada']} {det} ({escopo})")
            respondidas += 1
        elif st is not None:
            respondidas += 1
            if 300 <= st < 400 and st not in (301, 308):
                problemas.append(
                    f"{v['url_testada']} usa redirecionamento temporário HTTP {st} em vez de 301/308 ({escopo})"
                )
        elif v.get("motivo"):
            erros.append(f"{v['url_testada']}: {v['motivo']}")

    if problemas:
        return _item(
            "http_www",
            "rastreio",
            "http/www redirecionam",
            "problema",
            _limitar_provas(problemas),
            fonte,
        )

    if respondidas == 0 and erros:
        return _nao_conferido(
            "http_www",
            "rastreio",
            "http/www redirecionam",
            "; ".join(erros[:3]),
            cmd,
            fonte=fonte,
        )

    provas = [f"Variações http/www redirecionam com 301/308 ({escopo})"]
    if erros:
        provas.append(f"Sem resposta em: {erros[0]}")
    return _item("http_www", "rastreio", "http/www redirecionam", "ok", provas, fonte)


URL_INEXISTENTE = "/seo-br-pagina-que-nao-existe-7f3a9c/"


def _checar_soft_404(site_base):
    """Pede um endereço que não existe; HTTP 200 = soft 404 (o Google pode indexar lixo)."""
    url = site_base.rstrip("/") + URL_INEXISTENTE
    status, _, _, _ = extrair_pagina.baixar_bruto(url, timeout=20)
    return {"url": url, "status": status}


def _avaliar_links_quebrados(site_base, res_varredura, err_varredura, sem_externos, soft_404=None):
    cmd = f"python3 scripts/varredura.py {site_base}" + (" --sem-externos" if sem_externos else "")
    if res_varredura is None:
        return _nao_conferido(
            "links_quebrados",
            "rastreio",
            "Links quebrados",
            f"varredura falhou: {err_varredura}",
            cmd,
        )

    resumo = res_varredura.get("resumo") or {}
    quebrados_int = (res_varredura.get("links_internos") or {}).get("quebrados") or []
    mortos_ext = [] if sem_externos else ((res_varredura.get("links_externos") or {}).get("mortos") or [])

    n_int = resumo.get("links_internos_verificados", 0)
    n_ext = resumo.get("links_externos_verificados", 0)
    fonte = f"varredura: {n_int} links internos" + (
        " (externos pulados)" if sem_externos else f", {n_ext} externos"
    )

    provas = []
    for q in quebrados_int:
        orig = (q.get("paginas_de_origem") or ["?"])[0]
        provas.append(f"Interno HTTP {q.get('status')}: {q['url']} (origem: {orig})")
    for m in mortos_ext:
        orig = (m.get("paginas_de_origem") or ["?"])[0]
        provas.append(f"Externo ({m.get('motivo')}): {m['url']} (origem: {orig})")

    if soft_404 and soft_404.get("status") == 200:
        provas.append(
            f"Endereço inexistente responde HTTP 200 em vez de 404 ({soft_404['url']}): "
            "o servidor devolve a página para qualquer URL (soft 404); configure resposta 404"
        )
        fonte += " + teste de URL inexistente"

    if provas:
        return _item(
            "links_quebrados",
            "rastreio",
            "Links quebrados",
            "problema",
            _limitar_provas(provas),
            fonte,
        )

    return _item(
        "links_quebrados",
        "rastreio",
        "Links quebrados",
        "ok",
        [f"0 links quebrados ({n_int} internos" + ("" if sem_externos else f", {n_ext} externos") + ")"],
        fonte,
    )


def _exigir_paginas_seo(item_id, grupo, nome, site_base, paginas_seo, resumo_seo, err_varredura):
    if err_varredura is not None:
        return f"varredura falhou: {err_varredura}", f"python3 scripts/varredura.py {site_base}"
    if not paginas_seo or resumo_seo is None:
        return (
            "nenhuma página HTML 200 analisada na varredura",
            f"python3 scripts/varredura.py {site_base}",
        )
    return None, None


def _avaliar_noindex(site_base, paginas_seo, resumo_seo, err_varredura, res_varredura=None):
    links_teste = ((res_varredura or {}).get("links_externos") or {}).get("para_host_de_teste") or []
    motivo, cmd = _exigir_paginas_seo("noindex", "rastreio", "Indexação (noindex e canonical)", site_base, paginas_seo, resumo_seo, err_varredura)
    if motivo:
        return _nao_conferido("noindex", "rastreio", "Indexação (noindex e canonical)", motivo, cmd)

    total = len(paginas_seo)
    fonte = f"varredura + extrair_pagina.resumir_paginas: {total} páginas"
    com_noindex = resumo_seo.get("com_noindex") or []
    canon_fora = resumo_seo.get("canonical_fora_do_dominio") or []

    provas = [f"{u} (noindex via meta ou X-Robots-Tag)" for u in com_noindex]
    provas.extend(f"{u} (canonical aponta para outro domínio)" for u in canon_fora)
    if links_teste:
        hosts = sorted({urlparse(l["url"]).hostname for l in links_teste})
        ex = links_teste[0]
        provas.insert(0, (
            f"{len(links_teste)} links do site levam para cópia de teste ({', '.join(hosts)}), "
            f"ex.: {ex['url']} (origem: {(ex.get('paginas_de_origem') or ['?'])[0]}); "
            "o visitante sai do domínio oficial; confira se a cópia responde com noindex"
        ))
        fonte += " + links da varredura"
    if provas:
        return _item(
            "noindex",
            "rastreio",
            "Indexação (noindex e canonical)",
            "problema",
            _limitar_provas(provas),
            fonte,
        )
    return _item(
        "noindex",
        "rastreio",
        "Indexação (noindex e canonical)",
        "ok",
        [f"Nenhuma página com noindex nem canonical externo em {total} páginas"],
        fonte,
    )


def _avaliar_title_meta(site_base, paginas_seo, resumo_seo, err_varredura):
    motivo, cmd = _exigir_paginas_seo("title_meta", "pagina", "Title e meta description", site_base, paginas_seo, resumo_seo, err_varredura)
    if motivo:
        return _nao_conferido("title_meta", "pagina", "Title e meta description", motivo, cmd)

    total = len(paginas_seo)
    fonte = f"varredura + extrair_pagina.resumir_paginas: {total} páginas"
    sem_t = resumo_seo.get("sem_title") or []
    sem_d = resumo_seo.get("sem_description") or []
    dup_t = resumo_seo.get("titles_duplicados") or {}
    dup_d = resumo_seo.get("descriptions_duplicadas") or {}

    provas = []
    if sem_t:
        provas.append(f"{len(sem_t)} de {total} páginas sem title (ex.: {', '.join(sem_t[:2])})")
    if sem_d:
        provas.append(f"{len(sem_d)} de {total} páginas sem meta description (ex.: {', '.join(sem_d[:2])})")
    for titulo, urls in list(dup_t.items())[:2]:
        provas.append(f"Title duplicado em {len(urls)} páginas: '{titulo[:50]}' ({', '.join(urls[:2])})")
    if len(dup_t) > 2:
        provas.append(f"Total de titles duplicados: {len(dup_t)} grupos")
    for desc, urls in list(dup_d.items())[:2]:
        provas.append(f"Meta description duplicada em {len(urls)} páginas: '{desc[:50]}' ({', '.join(urls[:2])})")
    if len(dup_d) > 2:
        provas.append(f"Total de descriptions duplicadas: {len(dup_d)} grupos")

    if provas:
        return _item(
            "title_meta",
            "pagina",
            "Title e meta description",
            "problema",
            _limitar_provas(provas),
            fonte,
        )
    return _item(
        "title_meta",
        "pagina",
        "Title e meta description",
        "ok",
        [f"Titles e meta descriptions presentes e únicos em {total} páginas"],
        fonte,
    )


NOTA_H1_MULTIPLO = (
    "Não conta como problema: o Google diz que quantidade e ordem de títulos não importam para a "
    "Pesquisa. Ajuda leitor de tela; corrija se for barato."
)


def _avaliar_h1(site_base, paginas_seo, resumo_seo, err_varredura):
    motivo, cmd = _exigir_paginas_seo("h1", "pagina", "H1 por página", site_base, paginas_seo, resumo_seo, err_varredura)
    if motivo:
        return _nao_conferido("h1", "pagina", "H1 por página", motivo, cmd)

    total = len(paginas_seo)
    fonte = f"varredura + extrair_pagina.resumir_paginas: {total} páginas"
    aus = resumo_seo.get("h1_ausente") or []
    mult = resumo_seo.get("h1_multiplo") or []

    nota_mult = (
        f"{len(mult)} de {total} páginas com mais de um H1 (ex.: {', '.join(mult[:3])}). {NOTA_H1_MULTIPLO}"
        if mult else None
    )
    if aus:
        provas = [f"{len(aus)} de {total} páginas sem H1 (ex.: {', '.join(aus[:3])})"]
        if nota_mult:
            provas.append(nota_mult)
        return _item(
            "h1",
            "pagina",
            "H1 por página",
            "problema",
            _limitar_provas(provas),
            fonte,
        )
    return _item(
        "h1",
        "pagina",
        "H1 por página",
        "ok",
        [nota_mult or f"1 H1 por página em todas as {total} páginas"],
        fonte,
    )


def _avaliar_canonical(site_base, paginas_seo, resumo_seo, err_varredura):
    motivo, cmd = _exigir_paginas_seo("canonical", "pagina", "Canonical", site_base, paginas_seo, resumo_seo, err_varredura)
    if motivo:
        return _nao_conferido("canonical", "pagina", "Canonical", motivo, cmd)

    total = len(paginas_seo)
    fonte = f"varredura + extrair_pagina.resumir_paginas: {total} páginas"
    sem_can = resumo_seo.get("sem_canonical") or []
    if sem_can:
        provas = [f"{len(sem_can)} de {total} páginas sem canonical"]
        provas.extend(sem_can[:4])
        return _item(
            "canonical",
            "pagina",
            "Canonical",
            "problema",
            _limitar_provas(provas, len(sem_can)),
            fonte,
        )
    return _item(
        "canonical",
        "pagina",
        "Canonical",
        "ok",
        [f"Canonical presente em todas as {total} páginas"],
        fonte,
    )


def _msg_spa_nao_renderizada(home_url, sem_sandbox=False):
    cmd = f"python3 scripts/auditar.py {home_url} --renderizar"
    if sem_sandbox:
        cmd += " --sem-sandbox"
    return "site montado por JavaScript (SPA sem renderização)", cmd


def _avaliar_og_image(home_url, res_conf_home, err_conf_home, sem_sandbox=False):
    cmd_base = f"python3 scripts/conferir_pagina.py {home_url}"
    if res_conf_home is None:
        return _nao_conferido(
            "og_image",
            "pagina",
            "og:image na home",
            f"conferir_pagina falhou: {err_conf_home}",
            cmd_base,
        )

    spa = res_conf_home.get("spa") or {}
    if spa.get("detectada") and not spa.get("renderizada"):
        motivo, cmd = _msg_spa_nao_renderizada(home_url, sem_sandbox=sem_sandbox)
        return _nao_conferido(
            "og_image",
            "pagina",
            "og:image na home",
            motivo,
            cmd,
            fonte="conferir_pagina: home (SPA)",
        )

    og = (res_conf_home.get("compartilhamento") or {}).get("og_image") or {}
    alertas = og.get("alertas") or []
    fonte = "conferir_pagina: home"
    if not og.get("existe") or alertas:
        provas = list(alertas)
        url_og = og.get("url_resolvida") or og.get("valor")
        if url_og and not any(url_og in p for p in provas):
            provas.append(url_og)
        return _item(
            "og_image",
            "pagina",
            "og:image na home",
            "problema",
            _limitar_provas(provas or ["og:image ausente na home"]),
            fonte,
        )

    url_og = og.get("url_resolvida") or og.get("valor")
    return _item(
        "og_image",
        "pagina",
        "og:image na home",
        "ok",
        [f"{url_og} (HTTP {og.get('status')})"],
        fonte,
    )


def _avaliar_core_web_vitals(home_url, estrategia, permitir_npx, sem_sandbox):
    res = None
    err_ps = None
    try:
        res = google_dados.consultar_pagespeed(home_url, estrategia=estrategia)
    except Exception as e:  # noqa: BLE001
        err_ps = e

    if res is None:
        try:
            res = google_dados.consultar_lighthouse(
                home_url,
                estrategia=estrategia,
                permitir_npx=permitir_npx,
                sem_sandbox=sem_sandbox,
            )
        except Exception as e_lh:  # noqa: BLE001
            txt_lh = str(e_lh)
            cmd = f"python3 scripts/google_dados.py lighthouse {home_url}"
            if estrategia != "mobile":
                cmd += f" --estrategia {estrategia}"
            if permitir_npx or "--permitir-npx" in txt_lh:
                cmd += " --permitir-npx"
            if sem_sandbox or "--sem-sandbox" in txt_lh:
                cmd += " --sem-sandbox"
            motivo = f"PageSpeed falhou ({err_ps}); Lighthouse falhou ({e_lh})"
            return _nao_conferido(
                "core_web_vitals",
                "velocidade",
                "Velocidade (Core Web Vitals)",
                motivo,
                cmd,
                fonte="google_dados (pagespeed/lighthouse)",
            )

    campo = res.get("campo")
    lab = res.get("laboratorio") or {}
    eh_lh = res.get("fonte") == "lighthouse_local"
    if eh_lh:
        fonte = f"google_dados.consultar_lighthouse ({estrategia}, laboratório)"
    elif campo:
        fonte = f"google_dados.consultar_pagespeed ({estrategia}, CrUX + laboratório)"
    else:
        fonte = f"google_dados.consultar_pagespeed ({estrategia}, laboratório)"

    problemas = []
    metricas_texto = []

    if campo:
        lcp_c = (campo.get("lcp_ms") or {}).get("p75")
        inp_c = (campo.get("inp_ms") or {}).get("p75")
        cls_c = (campo.get("cls") or {}).get("p75")
        if lcp_c is not None:
            metricas_texto.append(f"LCP real {lcp_c / 1000:.2f}s")
            if lcp_c > 2500:
                problemas.append(f"LCP real {lcp_c / 1000:.2f}s (> 2,5s)")
        if inp_c is not None:
            metricas_texto.append(f"INP real {inp_c:.0f}ms")
            if inp_c > 200:
                problemas.append(f"INP real {inp_c:.0f}ms (> 200ms)")
        if cls_c is not None:
            metricas_texto.append(f"CLS real {cls_c:.2f}")
            if cls_c > 0.1:
                problemas.append(f"CLS real {cls_c:.2f} (> 0,1)")
    else:
        nota = lab.get("nota_performance")
        lcp_l = lab.get("lcp_ms")
        tbt_l = lab.get("tbt_ms")
        cls_l = lab.get("cls")
        if nota is not None:
            metricas_texto.append(f"nota {nota}")
        if lcp_l is not None:
            metricas_texto.append(f"LCP {lcp_l / 1000:.2f}s")
            if lcp_l > 2500:
                problemas.append(f"LCP {lcp_l / 1000:.2f}s (> 2,5s)")
        if tbt_l is not None:
            metricas_texto.append(f"TBT {tbt_l:.0f}ms")
            if tbt_l > 200:
                problemas.append(f"TBT {tbt_l:.0f}ms (> 200ms)")
        if cls_l is not None:
            metricas_texto.append(f"CLS {cls_l:.2f}")
            if cls_l > 0.1:
                problemas.append(f"CLS {cls_l:.2f} (> 0,1)")

    if not metricas_texto:
        cmd = f"python3 scripts/google_dados.py lighthouse {home_url}"
        return _nao_conferido(
            "core_web_vitals",
            "velocidade",
            "Velocidade (Core Web Vitals)",
            "resposta sem métricas de Core Web Vitals",
            cmd,
            fonte=fonte,
        )

    if problemas:
        return _item(
            "core_web_vitals",
            "velocidade",
            "Velocidade (Core Web Vitals)",
            "problema",
            _limitar_provas(problemas),
            fonte,
        )
    return _item(
        "core_web_vitals",
        "velocidade",
        "Velocidade (Core Web Vitals)",
        "ok",
        [", ".join(metricas_texto)],
        fonte,
    )


def _paginas_conferidas(home_url, res_conf_home, err_conf_home, contato_url, res_conf_contato, err_conf_contato):
    paginas = []
    if res_conf_home is not None:
        paginas.append(("home", home_url, res_conf_home))
    if res_conf_contato is not None and contato_url:
        paginas.append(("contato", contato_url, res_conf_contato))
    return paginas


def _fonte_conferir(contato_url, res_conf_contato, err_conf_contato):
    if contato_url and res_conf_contato is not None:
        return f"conferir_pagina: home e {contato_url}"
    if contato_url and err_conf_contato is not None:
        return f"conferir_pagina: home (contato {contato_url} falhou)"
    return "conferir_pagina: só home (página de contato não encontrada)"


def _tem_spa_sem_render(paginas):
    for _, _, res in paginas:
        spa = res.get("spa") or {}
        if spa.get("detectada") and not spa.get("renderizada"):
            return True
    return False


def _avaliar_peso(home_url, res_conf_home, err_conf_home, contato_url, res_conf_contato, err_conf_contato, sem_sandbox=False):
    cmd = f"python3 scripts/conferir_pagina.py {home_url}"
    paginas = _paginas_conferidas(
        home_url, res_conf_home, err_conf_home, contato_url, res_conf_contato, err_conf_contato
    )
    if not paginas:
        return _nao_conferido(
            "peso",
            "velocidade",
            "Peso da página",
            f"conferir_pagina falhou: {err_conf_home}",
            cmd,
        )

    fonte = _fonte_conferir(contato_url, res_conf_contato, err_conf_contato)
    if _tem_spa_sem_render(paginas):
        motivo, cmd_spa = _msg_spa_nao_renderizada(home_url, sem_sandbox=sem_sandbox)
        return _nao_conferido("peso", "velocidade", "Peso da página", motivo, cmd_spa, fonte=fonte)

    provas = []
    resumos_kb = []
    for rotulo, _, res in paginas:
        peso = res.get("peso") or {}
        for a in peso.get("alertas") or []:
            provas.append(f"[{rotulo}] {a}")
        tot = (peso.get("totais_kb") or {}).get("total")
        if tot is not None:
            resumos_kb.append(f"{rotulo}: {tot} KB")

    if provas:
        return _item("peso", "velocidade", "Peso da página", "problema", _limitar_provas(provas), fonte)
    return _item(
        "peso",
        "velocidade",
        "Peso da página",
        "ok",
        ["; ".join(resumos_kb) or "Sem alertas de peso"],
        fonte,
    )


def _avaliar_compressao_cache(home_url, res_conf_home, err_conf_home, contato_url, res_conf_contato, err_conf_contato):
    cmd = f"python3 scripts/conferir_pagina.py {home_url}"
    paginas = _paginas_conferidas(
        home_url, res_conf_home, err_conf_home, contato_url, res_conf_contato, err_conf_contato
    )
    if not paginas:
        return _nao_conferido(
            "compressao_cache",
            "velocidade",
            "Compressão e cache",
            f"conferir_pagina falhou: {err_conf_home}",
            cmd,
        )

    fonte = _fonte_conferir(contato_url, res_conf_contato, err_conf_contato)
    provas = []
    total_itens = 0
    for rotulo, _, res in paginas:
        cc = res.get("compressao_cache") or {}
        total_itens += len(cc.get("itens") or [])
        for a in cc.get("alertas") or []:
            provas.append(f"[{rotulo}] {a}")

    if provas:
        return _item(
            "compressao_cache",
            "velocidade",
            "Compressão e cache",
            "problema",
            _limitar_provas(provas),
            fonte,
        )
    return _item(
        "compressao_cache",
        "velocidade",
        "Compressão e cache",
        "ok",
        [f"{total_itens} recursos com compressão e cache adequados"],
        fonte,
    )


def _avaliar_contatos(home_url, res_conf_home, err_conf_home, contato_url, res_conf_contato, err_conf_contato, sem_sandbox=False):
    cmd = f"python3 scripts/conferir_pagina.py {home_url}"
    paginas = _paginas_conferidas(
        home_url, res_conf_home, err_conf_home, contato_url, res_conf_contato, err_conf_contato
    )
    if not paginas:
        return _nao_conferido(
            "contatos",
            "confianca",
            "Contatos (WhatsApp, tel, e-mail)",
            f"conferir_pagina falhou: {err_conf_home}",
            cmd,
        )

    fonte = _fonte_conferir(contato_url, res_conf_contato, err_conf_contato)
    if _tem_spa_sem_render(paginas):
        motivo, cmd_spa = _msg_spa_nao_renderizada(home_url, sem_sandbox=sem_sandbox)
        return _nao_conferido(
            "contatos",
            "confianca",
            "Contatos (WhatsApp, tel, e-mail)",
            motivo,
            cmd_spa,
            fonte=fonte,
        )

    provas = []
    total_contatos = 0
    total_emails = 0
    for rotulo, _, res in paginas:
        cont = res.get("contatos") or {}
        total_contatos += (cont.get("resumo") or {}).get("total", 0)
        for c in cont.get("itens") or []:
            if c.get("problema"):
                provas.append(f"[{rotulo}] {c['tipo']} {c['valor']}: {c['problema']}")
        em = res.get("emails") or {}
        emails_itens = em.get("itens") or []
        total_emails += len(emails_itens)
        for e in emails_itens:
            if e.get("alerta"):
                provas.append(f"[{rotulo}] e-mail {e['email']}: {e['alerta']}")

    if provas:
        return _item(
            "contatos",
            "confianca",
            "Contatos (WhatsApp, tel, e-mail)",
            "problema",
            _limitar_provas(provas),
            fonte,
        )

    if total_contatos == 0 and total_emails == 0:
        msg = "Nenhum link de WhatsApp, tel, vCard ou e-mail encontrado nas páginas conferidas"
    else:
        msg = f"{total_contatos} links de contato e {total_emails} e-mails conferidos sem erro"
    return _item("contatos", "confianca", "Contatos (WhatsApp, tel, e-mail)", "ok", [msg], fonte)


def _avaliar_schema_local(site_base, paginas_seo, err_varredura):
    if err_varredura is not None:
        return _nao_conferido(
            "schema_local",
            "confianca",
            "Schema (dados estruturados)",
            f"varredura falhou: {err_varredura}",
            f"python3 scripts/varredura.py {site_base}",
        )
    if not paginas_seo:
        return _nao_conferido(
            "schema_local",
            "confianca",
            "Schema (dados estruturados)",
            "nenhuma página HTML 200 analisada na varredura",
            f"python3 scripts/varredura.py {site_base}",
        )

    total = len(paginas_seo)
    fonte = f"varredura: {total} páginas"
    tipos_negocio = set()
    paginas_invalidas = []
    total_invalidos = 0

    for pg in paginas_seo:
        for t in pg.get("schema_tipos") or []:
            if t in TIPOS_SCHEMA_NEGOCIO:
                tipos_negocio.add(t)
        inv = pg.get("schema_blocos_invalidos") or 0
        if inv > 0:
            total_invalidos += inv
            paginas_invalidas.append(f"{pg['url']} ({inv} bloco(s) JSON-LD inválido(s))")

    provas = []
    if not tipos_negocio:
        provas.append("Nenhum schema LocalBusiness (ou subtipo) nem Organization encontrado no site")
    if total_invalidos > 0:
        provas.extend(paginas_invalidas)

    if provas:
        return _item(
            "schema_local",
            "confianca",
            "Schema (dados estruturados)",
            "problema",
            _limitar_provas(provas),
            fonte,
        )

    return _item(
        "schema_local",
        "confianca",
        "Schema (dados estruturados)",
        "ok",
        [f"Encontrado: {', '.join(sorted(tipos_negocio)[:5])}"],
        fonte,
    )


def _avaliar_google_meu_negocio():
    return _nao_conferido(
        "google_meu_negocio",
        "confianca",
        "Google Meu Negócio",
        "sem acesso ao perfil",
        None,
        fonte="manual",
        evidencia=[f'Perguntar ao cliente: "{PERGUNTA_GMN}"'],
        extra={"pergunta": PERGUNTA_GMN},
    )


def _avaliar_spam_medicao(site_base, res_varredura, err_varredura):
    if res_varredura is None:
        return _nao_conferido(
            "spam_medicao",
            "confianca",
            "Spam oculto e medição",
            f"varredura falhou: {err_varredura}",
            f"python3 scripts/varredura.py {site_base}",
        )

    paginas_varridas = (res_varredura.get("resumo") or {}).get("paginas_varridas", 0)
    fonte = f"varredura: {paginas_varridas} páginas"
    ocultos = (res_varredura.get("texto_oculto_spam") or {}).get("itens") or []
    medicao = res_varredura.get("medicao_duplicada") or []

    provas = [f"Texto oculto suspeito em {o['url']}: {o['texto'][:60]}" for o in ocultos]
    for m in medicao:
        provas.append(f"{m['alerta']} (em {m['total_paginas']} página(s))")

    if provas:
        return _item(
            "spam_medicao",
            "confianca",
            "Spam oculto e medição",
            "problema",
            _limitar_provas(provas),
            fonte,
        )

    return _item(
        "spam_medicao",
        "confianca",
        "Spam oculto e medição",
        "ok",
        [f"Sem texto oculto suspeito nem medição duplicada em {paginas_varridas} páginas"],
        fonte,
    )


def _se_spa_sem_render(item_id, grupo, nome, home_url, spa_sem_render, sem_sandbox, fn):
    if spa_sem_render:
        motivo, cmd = _msg_spa_nao_renderizada(home_url, sem_sandbox=sem_sandbox)
        return _nao_conferido(
            item_id, grupo, nome,
            motivo + ": o HTML baixado não tem o conteúdo da página",
            cmd,
        )
    return fn()


def _dominios_irmaos(host):
    """Variação .com <-> .com.br do domínio oficial, com e sem www."""
    base = host[4:] if host.startswith("www.") else host
    if base.endswith(".com.br"):
        irmao = base[: -len(".br")]
    elif base.endswith(".com"):
        irmao = base + ".br"
    else:
        return []
    return [irmao, f"www.{irmao}"]


def _checar_dominio_irmao(site_base, titulo_home, baixar=None):
    """Avisa quando o domínio irmão (.com/.com.br) mostra o mesmo site sem redirecionar.

    Só alerta se o irmão responde 200 no próprio host com o mesmo title da home oficial:
    domínio de outra empresa ou estacionado não entra.
    """
    baixar = baixar or extrair_pagina.baixar
    host_oficial = (urlparse(site_base).hostname or "").lower()
    sem_www = lambda h: h[4:] if h.startswith("www.") else h
    testados, alertas = [], []
    for host in _dominios_irmaos(host_oficial):
        url = f"https://{host}/"
        try:
            status, _headers, corpo, final = baixar(url, timeout=15)
        except Exception as e:  # noqa: BLE001
            testados.append({"url": url, "resultado": f"não respondeu ({type(e).__name__})"})
            continue
        host_final = (urlparse(final).hostname or "").lower()
        if sem_www(host_final) == sem_www(host_oficial):
            testados.append({"url": url, "resultado": f"redireciona para {final}"})
            continue
        if status != 200:
            testados.append({"url": url, "resultado": f"HTTP {status}"})
            continue
        pg = extrair_pagina.analisar(corpo, final, status)
        mesmo_title = bool(titulo_home) and pg.get("title") == titulo_home
        testados.append({"url": url, "resultado": "HTTP 200" + (" com o mesmo title" if mesmo_title else "")})
        if mesmo_title:
            canon = pg.get("canonical") or "sem canonical"
            alertas.append({
                "tipo": "copia_outro_dominio",
                "texto": (
                    f"{url} mostra o mesmo site com HTTP 200, sem redirecionar (canonical: {canon}); "
                    f"se o domínio é do cliente, redirecione com 301 para {site_base}/ mantendo o caminho"
                ),
                "urls": [url],
            })
    return {"testados": testados, "alertas": alertas}


def _executar_seguro(item_id, grupo, nome, cmd_padrao, fn):
    try:
        return fn()
    except Exception as e:  # noqa: BLE001
        return _nao_conferido(
            item_id,
            grupo,
            nome,
            f"erro inesperado ({type(e).__name__}: {e})",
            cmd_padrao,
        )


def auditar_site(
    url,
    limite_paginas=varredura.LIMITE_PAGINAS_PADRAO,
    sem_externos=False,
    renderizar=False,
    sem_sandbox=False,
    permitir_npx=False,
    estrategia="mobile",
    celular=False,
):
    """Executa a auditoria básica dos 16 itens e retorna o dicionário estruturado."""
    url_norm = extrair_pagina._normalizar_url_listar(url)
    p = urlparse(url_norm)
    if p.scheme.lower() not in ("http", "https") or not p.netloc:
        raise ValueError(f"URL inválida: {url}")

    site_inicial = f"{p.scheme.lower()}://{p.netloc}"

    res_varredura = None
    err_varredura = None
    try:
        res_varredura = varredura.varrer_site(
            url_norm,
            limite_paginas=limite_paginas,
            sem_externos=sem_externos,
        )
    except Exception as e:  # noqa: BLE001
        err_varredura = e

    site_base = (res_varredura or {}).get("site") or site_inicial
    home_url = f"{site_base}/"

    res_sitemap = None
    err_sitemap = None
    try:
        res_sitemap = extrair_pagina.listar_site(site_base)
    except Exception as e:  # noqa: BLE001
        err_sitemap = e

    paginas_seo = (res_varredura or {}).get("paginas_seo") or []
    resumo_seo = None
    if paginas_seo:
        try:
            resumo_seo = extrair_pagina.resumir_paginas(paginas_seo, site_base)
        except Exception as e:  # noqa: BLE001
            err_varredura = e

    soft_404 = None
    try:
        soft_404 = _checar_soft_404(site_base)
    except Exception:  # noqa: BLE001
        soft_404 = None

    urls_sitemap = (res_sitemap or {}).get("urls") or []
    contato_url = _encontrar_url_contato(home_url, urls_sitemap, paginas_seo)

    def _conferir_ou_erro(url):
        """conferir_url; página que responde 4xx/5xx vira erro (itens 'não conferido'),
        para não ler a página de bloqueio como se fosse o site (ex.: 'og:image ausente')."""
        try:
            res = conferir_pagina.conferir_url(
                url, renderizar=renderizar, sem_sandbox=sem_sandbox, devolver_dom=True,
                celular=celular and url == home_url,
            )
        except Exception as e:  # noqa: BLE001
            return None, e
        st = (res or {}).get("status")
        if isinstance(st, int) and st >= 400:
            return None, RuntimeError(
                f"{url} respondeu HTTP {st} ao script (firewall, limite de requisições ou "
                "bloqueio de robô?); confira no navegador e rode de novo mais tarde"
            )
        return res, None

    res_conf_home, err_conf_home = _conferir_ou_erro(home_url)

    res_conf_contato = None
    err_conf_contato = None
    if contato_url and contato_url.rstrip("/") != home_url.rstrip("/"):
        res_conf_contato, err_conf_contato = _conferir_ou_erro(contato_url)

    # SPA: o HTML que a varredura baixa vem vazio. Title, H1, canonical e schema só
    # valem sobre o DOM renderizado; com ele, esses itens passam a cobrir só as
    # páginas renderizadas (home e contato); sem ele, ficam "não conferido".
    spa_home = (res_conf_home or {}).get("spa") or {}
    doms = []
    for url_r, res_r in ((home_url, res_conf_home), (contato_url, res_conf_contato)):
        dom = (res_r or {}).pop("_dom", None)
        if dom:
            doms.append((url_r, dom))
    spa_sem_render = bool(spa_home.get("detectada") and not doms)
    paginas_seo_bruto, resumo_seo_bruto = paginas_seo, resumo_seo
    spa_renderizada = bool(spa_home.get("detectada") and doms)
    if spa_renderizada:
        try:
            paginas_seo = []
            for url_r, dom in doms:
                pg = extrair_pagina.analisar(dom, url_r)
                pg["fonte"] = "DOM renderizado no Chrome"
                paginas_seo.append(pg)
            resumo_seo = extrair_pagina.resumir_paginas(paginas_seo, site_base)
        except Exception as e:  # noqa: BLE001
            err_varredura = e

    cmd_var = f"python3 scripts/varredura.py {site_base}"
    cmd_conf = f"python3 scripts/conferir_pagina.py {home_url}"

    itens = [
        _executar_seguro(
            "robots",
            "rastreio",
            "robots.txt",
            f"python3 scripts/extrair_pagina.py --robots {site_base}",
            lambda: _avaliar_robots(site_base),
        ),
        _executar_seguro(
            "sitemap",
            "rastreio",
            "Sitemap",
            f"python3 scripts/extrair_pagina.py --listar {site_base}",
            lambda: _avaliar_sitemap(site_base, res_sitemap, err_sitemap, res_varredura),
        ),
        _executar_seguro(
            "http_www",
            "rastreio",
            "http/www redirecionam",
            cmd_var,
            lambda: _avaliar_http_www(site_base, res_varredura, err_varredura),
        ),
        _executar_seguro(
            "links_quebrados",
            "rastreio",
            "Links quebrados",
            cmd_var,
            lambda: _avaliar_links_quebrados(site_base, res_varredura, err_varredura, sem_externos, soft_404),
        ),
        _executar_seguro(
            "noindex",
            "rastreio",
            "Indexação (noindex e canonical)",
            cmd_var,
            lambda: _avaliar_noindex(site_base, paginas_seo_bruto, resumo_seo_bruto, err_varredura, res_varredura),
        ),
        _executar_seguro(
            "title_meta",
            "pagina",
            "Title e meta description",
            cmd_var,
            lambda: _se_spa_sem_render("title_meta", "pagina", "Title e meta description", home_url, spa_sem_render, sem_sandbox, lambda: _avaliar_title_meta(site_base, paginas_seo, resumo_seo, err_varredura)),
        ),
        _executar_seguro(
            "h1",
            "pagina",
            "H1 por página",
            cmd_var,
            lambda: _se_spa_sem_render("h1", "pagina", "H1 por página", home_url, spa_sem_render, sem_sandbox, lambda: _avaliar_h1(site_base, paginas_seo, resumo_seo, err_varredura)),
        ),
        _executar_seguro(
            "canonical",
            "pagina",
            "Canonical",
            cmd_var,
            lambda: _se_spa_sem_render("canonical", "pagina", "Canonical", home_url, spa_sem_render, sem_sandbox, lambda: _avaliar_canonical(site_base, paginas_seo, resumo_seo, err_varredura)),
        ),
        _executar_seguro(
            "og_image",
            "pagina",
            "og:image na home",
            cmd_conf,
            lambda: _avaliar_og_image(home_url, res_conf_home, err_conf_home, sem_sandbox=sem_sandbox),
        ),
        _executar_seguro(
            "core_web_vitals",
            "velocidade",
            "Velocidade (Core Web Vitals)",
            f"python3 scripts/google_dados.py lighthouse {home_url}",
            lambda: _avaliar_core_web_vitals(home_url, estrategia, permitir_npx, sem_sandbox),
        ),
        _executar_seguro(
            "peso",
            "velocidade",
            "Peso da página",
            cmd_conf,
            lambda: _avaliar_peso(
                home_url, res_conf_home, err_conf_home, contato_url, res_conf_contato, err_conf_contato, sem_sandbox=sem_sandbox
            ),
        ),
        _executar_seguro(
            "compressao_cache",
            "velocidade",
            "Compressão e cache",
            cmd_conf,
            lambda: _avaliar_compressao_cache(
                home_url, res_conf_home, err_conf_home, contato_url, res_conf_contato, err_conf_contato
            ),
        ),
        _executar_seguro(
            "contatos",
            "confianca",
            "Contatos (WhatsApp, tel, e-mail)",
            cmd_conf,
            lambda: _avaliar_contatos(
                home_url, res_conf_home, err_conf_home, contato_url, res_conf_contato, err_conf_contato, sem_sandbox=sem_sandbox
            ),
        ),
        _executar_seguro(
            "schema_local",
            "confianca",
            "Schema (dados estruturados)",
            cmd_var,
            lambda: _se_spa_sem_render("schema_local", "confianca", "Schema (dados estruturados)", home_url, spa_sem_render, sem_sandbox, lambda: _avaliar_schema_local(site_base, paginas_seo, err_varredura)),
        ),
        _executar_seguro(
            "google_meu_negocio",
            "confianca",
            "Google Meu Negócio",
            None,
            _avaliar_google_meu_negocio,
        ),
        _executar_seguro(
            "spam_medicao",
            "confianca",
            "Spam oculto e medição",
            cmd_var,
            lambda: _avaliar_spam_medicao(site_base, res_varredura, err_varredura),
        ),
    ]

    cel = (res_conf_home or {}).pop("contato_celular", None)
    if celular and cel:
        itens.append(
            _item(
                "contato_celular",
                "confianca",
                "Contato no celular",
                cel["status"],
                cel["evidencia"] + [cel["aviso"]],
                "conferir_pagina --celular: home",
                motivo=cel.get("motivo") or "; ".join(cel["evidencia"]),
                comando=cel.get("comando") if cel["status"] == "nao_conferido" else None,
            )
        )

    if spa_home.get("detectada"):
        for it in itens:
            if it["id"] == "links_quebrados" and it["status"] == "problema":
                it["evidencia"].append("SPA: os links montados por JavaScript não foram seguidos")
            if it["id"] == "links_quebrados" and it["status"] == "ok":
                it.update(
                    status="nao_conferido",
                    motivo="SPA: os links do menu e das páginas não estão no HTML e não foram seguidos; confira no navegador os links do menu e do rodapé",
                    comando=None,
                )

    if spa_renderizada:
        fonte_spa = (
            f"DOM renderizado no Chrome: {len(paginas_seo)} página(s) (home e contato); "
            "as demais rotas da SPA não foram renderizadas"
        )
        for it in itens:
            if it["id"] in ("title_meta", "h1", "canonical", "schema_local") and it["status"] != "nao_conferido":
                it["fonte"] = fonte_spa

    placar = {
        "ok": sum(1 for i in itens if i["status"] == "ok"),
        "problema": sum(1 for i in itens if i["status"] == "problema"),
        "nao_conferido": sum(1 for i in itens if i["status"] == "nao_conferido"),
    }

    resumo_var = (res_varredura or {}).get("resumo") or {}
    paginas_cobertas = resumo_var.get("paginas_varridas", len(paginas_seo))
    paginas_no_sitemap = resumo_var.get("paginas_no_sitemap", len(urls_sitemap))
    spa_detectada = bool(
        resumo_var.get("spa_detectada")
        or ((res_conf_home or {}).get("spa") or {}).get("detectada")
    )
    lastmods = (res_sitemap or {}).get("lastmods") or None
    resumo_datas = extrair_pagina.resumir_datas(paginas_seo, lastmods=lastmods)
    resumo_enderecos = extrair_pagina.resumir_enderecos(
        urls_sitemap or [pg.get("url") for pg in paginas_seo]
    )
    titulo_home = next(
        (pg.get("title") for pg in paginas_seo
         if (pg.get("url") or "").rstrip("/") == site_base.rstrip("/")),
        None,
    )
    try:
        outro_dominio = _checar_dominio_irmao(site_base, titulo_home)
    except Exception as e:  # noqa: BLE001
        outro_dominio = {"testados": [], "alertas": [], "erro": f"{type(e).__name__}: {e}"}

    return {
        "site": site_base,
        "medido_em": datetime.now().astimezone().isoformat(timespec="seconds"),
        "paginas_cobertas": paginas_cobertas,
        "paginas_no_sitemap": paginas_no_sitemap,
        "spa_detectada": spa_detectada,
        "placar": placar,
        "itens": itens,
        "observacoes": {
            "datas": resumo_datas,
            "outro_dominio": outro_dominio,
            "enderecos": resumo_enderecos,
            "excesso": extrair_pagina.resumir_excesso(paginas_seo),
        },
    }


def _escapar_celula(texto):
    return " ".join(str(texto).splitlines()).replace("|", "\\|").strip()


def linhas_observacoes(dados):
    """Seção "Observações" (datas, excesso de palavras-chave e endereços), fora do placar."""
    obs = dados.get("observacoes") or {}
    alertas = list((obs.get("datas") or {}).get("alertas") or [])
    alertas += (obs.get("outro_dominio") or {}).get("alertas") or []
    alertas += (obs.get("excesso") or {}).get("alertas") or []
    enderecos = obs.get("enderecos") or {}
    alertas += enderecos.get("alertas") or []
    if not alertas:
        return []
    linhas = ["", "## Observações", ""]
    for al in alertas:
        urls_txt = f" ({', '.join(al['urls'])})" if al.get("urls") else ""
        linhas.append(f"- {al['texto']}{urls_txt}")
    if enderecos.get("aviso"):
        linhas.append(f"- Endereços: {enderecos['aviso']}")
    return linhas


def formatar_markdown(dados):
    """Formata o resultado da auditoria como placar Markdown pronto para o relatório."""
    if dados.get("modo") in ("codigo", "comparacao"):
        import auditar_codigo  # noqa: E402
        return auditar_codigo.formatar_markdown(dados)
    placar = dados["placar"]
    n_ok = placar["ok"]
    n_prob = placar["problema"]
    n_nc = placar["nao_conferido"]
    total = len(dados["itens"])

    lbl_prob = "problema" if n_prob == 1 else "problemas"
    lbl_nc = "não conferido" if n_nc == 1 else "não conferidos"

    cobertas = dados["paginas_cobertas"]
    no_sitemap = dados["paginas_no_sitemap"]
    cob_txt = (
        f"{cobertas} de {no_sitemap} no sitemap"
        if no_sitemap > 0
        else f"{cobertas} (sem sitemap)"
    )

    linhas = [
        f"## Placar do básico: {n_ok} ok, {n_prob} {lbl_prob}, {n_nc} {lbl_nc} (de {total})",
        f"Site: {dados['site']} · Páginas cobertas: {cob_txt} · Medido em {dados['medido_em']}",
    ]

    spa_sem_render = dados.get("spa_detectada") and any(
        i["status"] == "nao_conferido" and "site montado por JavaScript" in (i.get("motivo") or "")
        for i in dados["itens"]
    )
    if spa_sem_render:
        linhas.append(
            "Aviso: site montado por JavaScript — rode com `--renderizar` para conferir title, H1, canonical, schema, contatos, peso e og:image."
        )

    linhas.extend(["", "| # | Item | Situação | Prova |", "|---|---|---|---|"])

    mapa_status = {
        "ok": "ok",
        "problema": "problema",
        "nao_conferido": "não conferido",
    }

    for idx, item in enumerate(dados["itens"], 1):
        situacao = mapa_status.get(item["status"], item["status"])
        if item["status"] == "nao_conferido":
            partes = [item.get("motivo") or "não conferido"]
            if item.get("evidencia"):
                partes.append("; ".join(item["evidencia"]))
            if item.get("comando"):
                partes.append(f"Rode: `{item['comando']}`")
            prova = " — ".join(partes)
        else:
            prova = "; ".join(item.get("evidencia") or []) or item.get("fonte", "")
        linhas.append(
            f"| {idx} | {_escapar_celula(item['nome'])} | {situacao} | {_escapar_celula(prova)} |"
        )

    linhas.extend(linhas_observacoes(dados))

    return "\n".join(linhas)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("url_posicional", nargs="?", metavar="url", help="URL ou domínio do site a auditar")
    ap.add_argument("--url", dest="url_flag", help="URL do site publicado (para comparar com --codigo)")
    ap.add_argument("--codigo", help="pasta raiz do projeto local para auditar pelo código-fonte")
    ap.add_argument("--sem-rede", action="store_true", help="modo código: não consulta o domínio oficial no ar")
    ap.add_argument("--build", help="pasta do build pronto (opcional, usado com --codigo)")
    ap.add_argument(
        "--limite-paginas",
        type=int,
        default=varredura.LIMITE_PAGINAS_PADRAO,
        help=f"máximo de páginas do sitemap a varrer (padrão: {varredura.LIMITE_PAGINAS_PADRAO})",
    )
    ap.add_argument(
        "--sem-externos",
        action="store_true",
        help="pula a verificação de links externos na varredura",
    )
    ap.add_argument(
        "--renderizar",
        action="store_true",
        help="renderiza home e contato em Chrome headless antes de conferir",
    )
    ap.add_argument(
        "--celular",
        action="store_true",
        help="confere os contatos da home renderizada em tamanho de celular (Chrome)",
    )
    ap.add_argument(
        "--sem-sandbox",
        action="store_true",
        help="passa --no-sandbox ao Chrome/Lighthouse (só com autorização do dev)",
    )
    ap.add_argument(
        "--permitir-npx",
        action="store_true",
        help="permite rodar 'npx -y lighthouse' se lighthouse não estiver no PATH",
    )
    ap.add_argument(
        "--estrategia",
        choices=("mobile", "desktop"),
        default="mobile",
        help="estratégia para PageSpeed/Lighthouse (padrão: mobile)",
    )
    ap.add_argument(
        "--saida",
        choices=("md", "json"),
        default="md",
        help="formato da saída: md (padrão) ou json",
    )
    a = ap.parse_args(argv)

    url = a.url_flag or a.url_posicional
    if not url and not a.codigo:
        ap.error("informe uma URL ou --codigo <pasta>")

    try:
        if a.codigo:
            import auditar_codigo  # noqa: E402
            res_cod = auditar_codigo.auditar_codigo(
                a.codigo, url=url, pasta_build=a.build, checar_no_ar=not a.sem_rede
            )
            if url:
                res_site = auditar_site(
                    url,
                    limite_paginas=a.limite_paginas,
                    sem_externos=a.sem_externos,
                    renderizar=a.renderizar,
                    sem_sandbox=a.sem_sandbox,
                    permitir_npx=a.permitir_npx,
                    estrategia=a.estrategia,
                    celular=a.celular,
                )
                res = auditar_codigo.comparar_codigo_e_site(
                    res_cod, res_site, auditar_codigo.detectar_outro_site(res_cod, url)
                )
            else:
                res = res_cod
        else:
            res = auditar_site(
                url,
                limite_paginas=a.limite_paginas,
                sem_externos=a.sem_externos,
                renderizar=a.renderizar,
                sem_sandbox=a.sem_sandbox,
                permitir_npx=a.permitir_npx,
                estrategia=a.estrategia,
                celular=a.celular,
            )
        if a.saida == "json":
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            print(formatar_markdown(res))
        return 0
    except Exception as e:  # noqa: BLE001
        err = {"erro": f"{type(e).__name__}: {e}"}
        if url:
            err["url"] = url
        if a.codigo:
            err["codigo"] = a.codigo
        print(json.dumps(err, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    sys.exit(main())
