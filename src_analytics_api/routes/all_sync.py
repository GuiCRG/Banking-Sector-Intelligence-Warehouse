# app/routes/all_sync.py
"""
Endpoint unico de analytics: o usuario informa so o banco ("itau") e recebe,
numa chamada, o que as 4 rotas separadas devolvem -- tudo lido do Redis,
com as mesmas chaves e comandos de cada uma:

  macro_indicators -> zrange  macro:{serie}            (todas as series)
  bank_financials  -> zrange  bank_financials:{banco}
  stock_prices     -> zrange  stock:{ticker}           (todos os tickers do banco)
  news             -> lrange  news:{termo tratado}

O banco digitado e traduzido em ticker/codigo pelo seed (dim_bank_seed.csv).
"""

import asyncio
import csv
import re
import unicodedata
from typing import Annotated, Any

import redis.asyncio as redis
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import JSONResponse

from core.collector_service import garantir_dado
from core.config import ROOT_DIR
from core.deps import get_redis
from routes.news import tratar_texto

router = APIRouter()
RedisClient = Annotated[redis.Redis, Depends(get_redis)]

SEED_PATH = ROOT_DIR / "src" / "data" / "seeds" / "dim_bank_seed.csv"
_FRACIONARIO = re.compile(r"^[A-Z]{4}\d{1,2}F$")

# Retorno do bloco stock_prices quando o banco nao tem acao (sem ticker no seed,
# ou a BRAPI nao reconhece o ticker). No seed, banco sem ticker tem bank_code = CNPJ-8.
SEM_ACAO = {"disponivel": False, "motivo": "nao existe acao na brapi para este banco"}




def _norm(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", sem_acento).strip().lower()




def _resolver_banco(consulta: str) -> dict[str, Any]:
    """'itau' / 'Itaú' / 'ITUB4' / '60872504' -> bank_code + tickers do mesmo CNPJ."""
    if not SEED_PATH.exists():
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, f"Seed de bancos nao encontrado em {SEED_PATH}")

    with open(SEED_PATH, newline="", encoding="utf-8-sig") as f:
        linhas = list(csv.DictReader(f))

    q = _norm(consulta)
    # ticker ou CNPJ exatos tem prioridade; senao, o texto aparece no nome
    achadas = [l for l in linhas if q in (_norm(l["bank_code"]), l["cnpj_8"])] or [
        l for l in linhas if q in _norm(l["nome_ifdata"]) or q in _norm(l["nome_brapi"])
    ]
    if not achadas:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Banco '{consulta}' nao encontrado no seed.")

    cnpjs = {l["cnpj_8"] for l in achadas}
    if len(cnpjs) > 1:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            {
                "mensagem": f"'{consulta}' bate com mais de um banco. Seja mais especifico.",
                "candidatos": sorted({l["nome_ifdata"] for l in achadas}),
            },
        )

    cnpj_8 = cnpjs.pop()
    todos = [l for l in linhas if l["cnpj_8"] == cnpj_8]
    return {
        "consulta": consulta,
        "nome": achadas[0]["nome_ifdata"],
        "cnpj_8": cnpj_8,
        "bank_code": todos[0]["bank_code"],
        # "tickers": [l["bank_code"] for l in todos if not _FRACIONARIO.match(l["bank_code"])],   # ANTIGO
        # bank_code so com digitos e o CNPJ-8 de um banco sem ticker: nao e acao
        "tickers": [l["bank_code"] for l in todos if not _FRACIONARIO.match(l["bank_code"]) and not l["bank_code"].isdigit()],
    }




def _bloco(items: list[str]) -> dict[str, Any]:
    return {"count": len(items), "items": items}





# --- ESTRUTURA ANTIGA (so le do Redis, sem coleta sob demanda) ---
# @router.get("/")
# async def all_sync(
#     client: RedisClient,
#     banco: Annotated[str, Query(min_length=2, description="Nome, ticker ou CNPJ-8. Ex: itau")],
#     start: int = 0,
#     stop: int = -1,
#     ) -> dict[str, Any]:
#     info = _resolver_banco(banco)
#
#
#
#     macro = {}
#     async for chave in client.scan_iter("macro:*"):
#         itens = await client.zrange(chave, start, stop)
#         if itens:
#             macro[chave.removeprefix("macro:")] = _bloco(itens)
#
#
#     ##BANK FINANCIALS: apenas o zrange do banco, se existir
#     bank_financials = {}
#     itens = await client.zrange(f"bank_financials:{info['bank_code']}", start, stop)
#     if itens:
#         bank_financials[info["bank_code"]] = _bloco(itens)
#
#
#     # STOCK PRICES: todos os tickers do banco, cada um com seu zrange
#
#     stock_prices = {}
#     for ticker in info["tickers"]:
#         itens = await client.zrange(f"stock:{ticker}", start, stop)
#         if itens:
#             stock_prices[ticker] = _bloco(itens)
#
#
#     ## NEWS
#     termo = tratar_texto(banco)
#     itens = await client.lrange(f"news:{termo}", start, stop)
#     news = {termo: _bloco(itens)} if itens else {}
#
#
#
#     dados = {
#         "macro_indicators": macro,
#         "bank_financials": bank_financials,
#         "stock_prices": stock_prices,
#         "news": news,
#     }
#     vazias = [fonte for fonte, conteudo in dados.items() if not conteudo]
#     if len(vazias) == len(dados):
#         raise HTTPException(status.HTTP_404_NOT_FOUND, "Nada encontrado no Redis para esse banco.")
#
#
#
#     return {
#         "banco": {k: info[k] for k in ("consulta", "nome", "cnpj_8", "tickers")},
#         "sem_dados_no_redis": vazias,
#         **dados,
#     }


# --- NOVA ---------------------------------------------------------------

async def _ler_blocos(client: redis.Redis, info: dict[str, Any], banco: str, start: int, stop: int) -> dict[str, Any]:
    """A leitura de antes (macro, bank_financials, stock, news), agora numa funcao reutilizavel."""
    macro = {}
    async for chave in client.scan_iter("macro:*"):
        itens = await client.zrange(chave, start, stop)
        if itens:
            macro[chave.removeprefix("macro:")] = _bloco(itens)

    ##BANK FINANCIALS: apenas o zrange do banco, se existir
    bank_financials = {}
    itens = await client.zrange(f"bank_financials:{info['bank_code']}", start, stop)
    if itens:
        bank_financials[info["bank_code"]] = _bloco(itens)

    # STOCK PRICES: todos os tickers do banco, cada um com seu zrange
    stock_prices = {}
    for ticker in info["tickers"]:
        itens = await client.zrange(f"stock:{ticker}", start, stop)
        if itens:
            stock_prices[ticker] = _bloco(itens)

    ## NEWS
    termo = tratar_texto(banco)
    itens = await client.lrange(f"news:{termo}", start, stop)
    news = {termo: _bloco(itens)} if itens else {}

    return {
        "macro_indicators": macro,
        "bank_financials": bank_financials,
        "stock_prices": stock_prices,
        "news": news,
    }


async def _coletar_blocos_vazios(client: redis.Redis, info: dict[str, Any], banco: str, vazios: list[str]) -> dict[str, str]:
    """
    Garante (lock + Hub + polling) so os blocos que vieram vazios, todos em paralelo.
    Devolve {bloco: "ok" | "timeout" | "inexistente" | "falha_hub"}.
    """
    tarefas: dict[str, list] = {}   # bloco -> coroutines (stock tem uma por ticker)
    if "macro_indicators" in vazios:
        tarefas["macro_indicators"] = [garantir_dado(client, "macro", None)]
    if "bank_financials" in vazios:
        tarefas["bank_financials"] = [garantir_dado(client, "bank_financials", info["bank_code"])]
    if "stock_prices" in vazios:
        tarefas["stock_prices"] = [garantir_dado(client, "stock", t) for t in info["tickers"]]
    if "news" in vazios:
        tarefas["news"] = [garantir_dado(client, "news", tratar_texto(banco), termo=banco)]

    blocos = list(tarefas)
    resultados = await asyncio.gather(*[c for cs in tarefas.values() for c in cs], return_exceptions=True)

    estados: dict[str, str] = {}
    i = 0
    for bloco in blocos:
        parciais = []
        for _ in tarefas[bloco]:
            r = resultados[i]
            i += 1
            parciais.append("falha_hub" if isinstance(r, Exception) else r)
        # stock tem varios tickers: basta um "ok" para o bloco ter dado
        estados[bloco] = "ok" if "ok" in parciais else parciais[0]
    return estados


@router.get("/")
async def all_sync(
    client: RedisClient,
    banco: Annotated[str, Query(min_length=2, description="Nome, ticker ou CNPJ-8. Ex: itau")],
    start: int = 0,
    stop: int = -1,
    coletar: bool = True,   # coletar=false: so le o cache, nunca aciona o Hub
    ):
    info = _resolver_banco(banco)

    dados = await _ler_blocos(client, info, banco, start, stop)

    # Banco sem ticker no seed: nao ha acao para buscar (nem aciona o Hub por isso)
    sem_acao = not info["tickers"]

    # Blocos vazios -> aciona o Hub (com lock), espera o dado chegar e le de novo
    coleta: dict[str, str] = {}
    # vazios = [fonte for fonte, conteudo in dados.items() if not conteudo]   # ANTIGO
    vazios = [fonte for fonte, conteudo in dados.items() if not conteudo and not (fonte == "stock_prices" and sem_acao)]
    if coletar and vazios:
        coleta = await _coletar_blocos_vazios(client, info, banco, vazios)
        dados = await _ler_blocos(client, info, banco, start, stop)

    # Tinha ticker, mas a BRAPI nao reconhece (Hub respondeu not_found): tambem e "sem acao"
    if coleta.get("stock_prices") == "inexistente" and not dados["stock_prices"]:
        sem_acao = True

    # O bloco de acoes de quem nao tem acao nao conta como "dado faltando no Redis"
    # vazias = [fonte for fonte, conteudo in dados.items() if not conteudo]   # ANTIGO
    considerados = [f for f in dados if not (f == "stock_prices" and sem_acao)]
    vazias = [f for f in considerados if not dados[f]]
    # if len(vazias) == len(dados):   # ANTIGO
    if len(vazias) == len(considerados):
        # nada chegou: se ainda esta coletando e 202, senao 404 como antes
        if "timeout" in coleta.values():
            return JSONResponse(
                status_code=status.HTTP_202_ACCEPTED,
                content={"status": "coletando", "coleta": coleta, "detail": "Coleta em andamento; tente novamente em instantes."},
            )
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Nada encontrado no Redis para esse banco.")

    if sem_acao:
        dados["stock_prices"] = SEM_ACAO

    resposta = {
        "banco": {k: info[k] for k in ("consulta", "nome", "cnpj_8", "tickers")},
        "sem_dados_no_redis": vazias,
        **dados,
    }
    if coleta:
        resposta["coleta"] = coleta   # o que foi tentado e o resultado de cada bloco
    return resposta
