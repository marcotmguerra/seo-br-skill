#!/usr/bin/env python3
"""Conta caracteres de títulos/descrições e palavras de um relatório.

Uso:
  python3 contar.py "Texto 1" "Texto 2" ...
  python3 contar.py --tipo title "Advogado Trabalhista em Barbacena/MG"
  python3 contar.py --tipo meta "Descrição..."
  python3 contar.py --arquivo resposta.md [--limite 1800] [--limite-resumo 250] [--sem-codigo]
  cat resposta.md | python3 contar.py --arquivo - [--limite 1800] [--sem-codigo]

Os limites de title e meta são aproximados (o Google corta por largura em pixels e
não publica limite): title ~60 caracteres, meta description ~155.

Com --arquivo, conta apenas tokens com letra ou número no texto inteiro e na seção
"Resumo para o cliente" (título ## a ######; o primeiro com "resumo para o cliente"
ou, se não houver, o primeiro com "resumo", até o próximo separador ---/***/___ ou
título de mesmo nível). Use --limite-resumo 0 para desligar a checagem do resumo.
Com --sem-codigo, remove blocos cercados por ``` ou ~~~ antes de contar palavras do
total e do resumo (útil em auditorias pelo código-fonte).
"""
import argparse
import re
import sys
import unicodedata

LIMITES = {"title": 60, "meta": 155, "h1": None}
TOKEN_RE = re.compile(r"[0-9A-Za-zÀ-ÿ]+(?:[-'][0-9A-Za-zÀ-ÿ]+)*")
SEPARADOR_RE = re.compile(r"^\s*(-{3,}|\*{3,}|_{3,})\s*$")


def remover_blocos_codigo(texto):
    """Remove blocos de código cercados por ``` ou ~~~ do texto Markdown."""
    saida = []
    cerca_char = None
    cerca_tam = 0
    for linha in texto.splitlines():
        if cerca_char is None:
            m = re.match(r"^[ \t]{0,3}(`{3,}|~{3,})", linha)
            if m:
                cerca_char = m.group(1)[0]
                cerca_tam = len(m.group(1))
                continue
            saida.append(linha)
        else:
            m = re.match(rf"^[ \t]{{0,3}}({re.escape(cerca_char)}{{{cerca_tam},}})[ \t]*$", linha)
            if m:
                cerca_char = None
                cerca_tam = 0
    return "\n".join(saida)


def palavras(texto):
    texto_nfc = unicodedata.normalize("NFC", texto)
    return len(TOKEN_RE.findall(texto_nfc))


def secao_resumo(texto):
    linhas = texto.splitlines()
    inicio = nivel = None
    for rx in (r"^(#{2,6})\s+.*resumo\s+para\s+o\s+cliente", r"^(#{2,6})\s+.*resumo"):
        for i, l in enumerate(linhas):
            m = re.match(rx, l, re.I)
            if m:
                inicio, nivel = i + 1, len(m.group(1))
                break
        if inicio is not None:
            break
    if inicio is None:
        return None
    fim = len(linhas)
    for j in range(inicio, len(linhas)):
        l = linhas[j]
        m = re.match(r"^(#+)\s", l)
        if SEPARADOR_RE.match(l) or (m and len(m.group(1)) <= nivel):
            fim = j
            break
    return "\n".join(linhas[inicio:fim])


def contar_arquivo(caminho, limite, limite_resumo, sem_codigo=False):
    if caminho == "-":
        texto = sys.stdin.read()
    else:
        with open(caminho, encoding="utf-8") as f:
            texto = f.read()
    if sem_codigo:
        texto = remover_blocos_codigo(texto)
    total = palavras(texto)
    ok = True
    print(f"Total: {total} palavras" + (f" (limite ~{limite})" if limite else ""))
    if limite and total > limite:
        excesso = total / limite - 1
        pct = f"{excesso:.1%}" if excesso < 0.01 else f"{excesso:.0%}"
        print(f"  <- passou {total - limite} palavras ({pct}). Corte antes de entregar.")
        ok = False
    if limite_resumo > 0:
        resumo = secao_resumo(texto)
        if resumo is None:
            print("Resumo para o cliente: seção não encontrada")
        else:
            n = palavras(resumo)
            print(f"Resumo para o cliente: {n} palavras (limite ~{limite_resumo})")
            if n > limite_resumo:
                print(f"  <- passou {n - limite_resumo} palavras. Encurte o resumo.")
                ok = False
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tipo", choices=LIMITES, help="title, meta ou h1 (opcional)")
    ap.add_argument("--arquivo", help="relatório em Markdown para contar palavras (use '-' para stdin)")
    ap.add_argument("--limite", type=int, help="limite de palavras do texto inteiro")
    ap.add_argument("--limite-resumo", type=int, default=250)
    ap.add_argument("--sem-codigo", action="store_true", help="ignora blocos cercados por ``` ou ~~~")
    ap.add_argument("textos", nargs="*")
    a = ap.parse_args()

    if a.arquivo:
        return contar_arquivo(a.arquivo, a.limite, a.limite_resumo, sem_codigo=a.sem_codigo)
    if not a.textos:
        ap.error("informe textos ou --arquivo")
    for t in a.textos:
        n = len(unicodedata.normalize("NFC", t))
        limite = LIMITES.get(a.tipo) if a.tipo else None
        aviso = f"  <- pode ser cortado (acima de ~{limite})" if limite and n > limite else ""
        print(f"{n:4d}  {t}{aviso}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
