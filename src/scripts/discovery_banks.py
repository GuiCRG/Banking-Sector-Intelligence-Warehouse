"""
scripts/discover_banks.py

Descobre, de forma assistida, quais instituicoes do IF.data (BCB) tem acao
negociada na B3, cruzando:

  1) brapi.dev  -> tickers do setor financeiro negociados na B3
  2) ifdata_bcb -> cadastro de instituicoes supervisionadas pelo BCB
                   (fuzzy match por nome + filtro de segmento bancario)

Saida: data/seeds/dim_bank_seed.csv (raiz do projeto).

Isso NAO deve ir direto para producao sem revisao humana -- o fuzzy match
pode casar nomes parecidos com a instituicao errada. Revise a coluna
`score` e as linhas com score baixo antes de commitar o seed.

Uso (rodar da raiz do projeto):
    python scripts/discover_banks.py --somente-bancos --min-score 80
"""

import argparse
import csv
import sys
from pathlib import Path

import requests
import ifdata_bcb as bcb
from loguru import logger

BRAPI_URL = "https://brapi.dev/api/quote/list"

# Segmentos do cadastro BCB que fazem sentido para "banco" no IF.data.
# Ajuste conforme a granularidade que voce quer cobrir.
SEGMENTOS_BANCARIOS = {"Banco Múltiplo", "Banco Comercial", "Banco de Investimento"}

# Raiz do projeto = 1 nivel acima deste arquivo (scripts/ -> RAIZ)
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_PATH = _PROJECT_ROOT / "data" / "seeds" / "dim_bank_seed.csv"

# Alguns CNPJs confirmados manualmente em fonte oficial do BCB, usados como
# fallback quando o fuzzy match falhar para os bancos mais conhecidos --
# evita depender 100% do score do fuzzy match para os pesos-pesados.
CNPJ_CONHECIDOS = {
    "ITUB4": "60872504",
    "BBDC4": "60746948",
    "BBAS3": "00000000",
    "SANB11": "90400888",
}


def buscar_tickers_financeiros(sector: str, limit: int = 100, token: str | None = None) -> list[dict]:
    params = {"sector": sector, "limit": limit}
    if token:
        params["token"] = token
    resp = requests.get(BRAPI_URL, params=params, timeout=30)
    resp.raise_for_status()
    return resp.json().get("stocks", [])


def resolver_cnpj(nome_brapi: str) -> dict | None:
    matches = bcb.cadastro.search(nome_brapi)
    if matches is None or len(matches) == 0:
        return None
    melhor = matches.iloc[0]
    return {
        "cnpj_8": melhor["cnpj_8"],
        "nome_ifdata": melhor["instituicao"],
        "score": melhor["score"],
    }


def filtrar_por_segmento(cnpj_8: str, cad_df) -> str | None:
    linha = cad_df[cad_df["cnpj_8"] == cnpj_8]
    if linha.empty:
        return None
    return linha.iloc[0].get("segmento")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sector", default="Finance", help="Setor na brapi (default: Finance)")
    parser.add_argument("--limit", type=int, default=100, help="Quantos tickers buscar na brapi")
    parser.add_argument("--min-score", type=int, default=80, help="Score minimo do fuzzy match para aceitar")
    parser.add_argument("--competencia", default="2024-12", help="Competencia do cadastro BCB a usar (YYYY-MM)")
    parser.add_argument("--brapi-token", default=None, help="Token da brapi, se necessario para o setor/limit escolhidos")
    parser.add_argument("--somente-bancos", action="store_true",
                         help="Restringe aos segmentos bancarios (Banco Multiplo/Comercial/Investimento)")
    args = parser.parse_args()

    logger.info("Coletando cadastro BCB para {} (roda uma vez, fica em cache local)...", args.competencia)
    bcb.cadastro.collect(args.competencia)
    cad_df = bcb.cadastro.read(args.competencia)

    logger.info("Buscando tickers do setor '{}' na brapi...", args.sector)
    tickers = buscar_tickers_financeiros(args.sector, args.limit, args.brapi_token)
    logger.info("{} tickers encontrados.", len(tickers))

    candidatos = []
    tickers_ja_resolvidos = set()

    # Fallback dos conhecidos primeiro, para nao depender do fuzzy match neles
    for bank_code, cnpj_8 in CNPJ_CONHECIDOS.items():
        segmento = filtrar_por_segmento(cnpj_8, cad_df)
        if args.somente_bancos and segmento not in SEGMENTOS_BANCARIOS:
            continue
        candidatos.append({
            "bank_code": bank_code,
            "cnpj_8": cnpj_8,
            "nome_ifdata": cad_df.loc[cad_df["cnpj_8"] == cnpj_8, "instituicao"].iloc[0] if not cad_df[cad_df["cnpj_8"] == cnpj_8].empty else "",
            "nome_brapi": bank_code,
            "segmento": segmento or "",
            "score": 100,
        })
        tickers_ja_resolvidos.add(bank_code)

    for t in tickers:
        nome_brapi = t.get("name", "")
        ticker = t.get("stock", "")
        if not nome_brapi or not ticker or ticker in tickers_ja_resolvidos:
            continue

        resolvido = resolver_cnpj(nome_brapi)
        if resolvido is None or resolvido["score"] < args.min_score:
            logger.warning("[sem match confiavel] {} ({})", ticker, nome_brapi)
            continue

        segmento = filtrar_por_segmento(resolvido["cnpj_8"], cad_df)
        if args.somente_bancos and segmento not in SEGMENTOS_BANCARIOS:
            logger.info("[fora do segmento bancario] {} -> segmento={}", ticker, segmento)
            continue

        candidatos.append({
            "bank_code": ticker,
            "cnpj_8": resolvido["cnpj_8"],
            "nome_ifdata": resolvido["nome_ifdata"],
            "nome_brapi": nome_brapi,
            "segmento": segmento or "",
            "score": resolvido["score"],
        })

    if not candidatos:
        logger.error("Nenhum candidato encontrado. Verifique --sector e --min-score.")
        sys.exit(1)

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_PATH, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=["bank_code", "cnpj_8", "nome_ifdata", "nome_brapi", "segmento", "score"])
        writer.writeheader()
        writer.writerows(sorted(candidatos, key=lambda r: r["score"], reverse=True))

    logger.success("{} candidatos gravados em {}", len(candidatos), OUTPUT_PATH)
    logger.warning("REVISE o arquivo antes de usar como seed definitivo -- confira os scores mais baixos.")


if __name__ == "__main__":
    main()