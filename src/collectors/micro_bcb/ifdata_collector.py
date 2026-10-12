"""
collectors/micro_bcb/ifdata_collector.py

Coleta dados do IF.data (BCB) via biblioteca ifdata_bcb.

NOTA DE INTEGRACAO: diferente do macro_bcb (que usa core.http_client para
bater na API do BCB via httpx), o IF.data e coletado atraves da lib
ifdata_bcb, que faz suas proprias chamadas HTTP internamente -- por isso
este collector NAO usa core.http_client diretamente. Se isso for um
problema para instrumentacao/observabilidade centralizada, a alternativa
seria abandonar a lib e reimplementar as chamadas OData direto com
core.http_client (mais trabalho, mais controle).

TODO: ainda nao vi collectors/micro_bcb/abc.py -- se houver uma classe base
comum (tipo BaseCollector com um metodo fetch() abstrato), este modulo deve
implementar essa interface. Ajustar assim que o arquivo for compartilhado.
"""

import asyncio
import csv
from pathlib import Path

import ifdata_bcb as bcb
from loguru import logger

from core.config import settings
# from utils.timed import timed  # TODO: reaplicar quando eu souber a assinatura certa

# Raiz do projeto = 3 niveis acima deste arquivo
# (ifdata_collector.py -> micro_bcb -> collectors -> src -> RAIZ)
_PROJECT_ROOT = Path(__file__).resolve().parents[3]

# TODO: confirmar caminho real do seed dentro da estrutura em src/ --
# assumindo <raiz>/data/seeds/ por enquanto (ajustar para settings.SEED_DIR
# se essa flag existir em core.config). Ancorado em _PROJECT_ROOT para
# funcionar independente de onde o comando e executado (src/ ou raiz).
SEED_PATH = Path(getattr(settings, "SEED_DIR", _PROJECT_ROOT /'src'/ "data" / "seeds")) / "dim_bank_seed.csv"

CONTAS_PADRAO = ["Lucro Liquido", "Ativo Total", "Indice de Basileia"]

_SEMAPHORE = asyncio.Semaphore(4)

# Competencia a partir da qual o IF.data esta instavel (ver README /
# discussao no chat). Falha aqui e esperada, nao derruba a coleta.
COMPETENCIA_INSTAVEL_DESDE = "2025-01"


def _competencia_anterior(competencia: str) -> str:
    ano, mes = map(int, competencia.split("-"))
    if mes == 1:
        return f"{ano - 1}-12"
    return f"{ano}-{mes - 1:02d}"


def _dividir_range(start: str, end: str) -> tuple[tuple[str, str] | None, tuple[str, str] | None]:
    if end < COMPETENCIA_INSTAVEL_DESDE:
        return (start, end), None
    if start >= COMPETENCIA_INSTAVEL_DESDE:
        return None, (start, end)
    return (start, _competencia_anterior(COMPETENCIA_INSTAVEL_DESDE)), (COMPETENCIA_INSTAVEL_DESDE, end)


def carregar_mapa_bancos() -> dict[str, str]:
    """Le o seed local e devolve {bank_code: cnpj_8}."""
    if not SEED_PATH.exists():
        raise FileNotFoundError(
            f"Seed nao encontrado em {SEED_PATH}. "
            "Rode o script de descoberta de bancos e revise o CSV antes de coletar."
        )
    mapa = {}
    with open(SEED_PATH, newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            mapa[row["bank_code"]] = row["cnpj_8"]
    return mapa


def _fetch_sync(cnpj_8: str, start: str, end: str, escopo: str, contas: list[str], data_quality: str) -> list[dict]:
    df = bcb.ifdata.read(
        start, end,
        instituicao=cnpj_8,
        escopo=escopo,
        conta=contas,
        cadastro=["segmento", "uf"],
    )
    registros = df.reset_index().to_dict(orient="records")
    for r in registros:
        r["data_quality"] = data_quality
    return registros


async def _fetch_range(cnpj_8: str, start: str, end: str, escopo: str, contas: list[str], data_quality: str) -> list[dict]:
    async with _SEMAPHORE:
        return await asyncio.to_thread(_fetch_sync, cnpj_8, start, end, escopo, contas, data_quality)


async def fetch_one_bank(bank_code: str, cnpj_8: str, start: str, end: str, escopo: str, contas: list[str]) -> dict:
    """
    Busca um banco, dividindo o range em estavel/instavel.

    Falha no range ESTAVEL (< 2025-01) propaga como excecao -- e erro real.
    Falha no range INSTAVEL (>= 2025-01) e capturada aqui e reportada via
    unstable_status/unstable_error, sem interromper a coleta dos demais bancos.
    """
    range_estavel, range_instavel = _dividir_range(start, end)
    registros: list[dict] = []
    unstable_status = None
    unstable_error = None

    if range_estavel is not None:
        registros += await _fetch_range(cnpj_8, *range_estavel, escopo, contas, "confiavel")

    if range_instavel is not None:
        try:
            novos = await _fetch_range(cnpj_8, *range_instavel, escopo, contas, "pendente_upstream_2025")
            registros += novos
            unstable_status = "ok" if novos else "skipped_no_range"
        except Exception as exc:  # noqa: BLE001 -- intencional, so aqui engolimos erro
            logger.warning(
                "IF.data instavel (>= {}) para cnpj_8={}: {} -- marcando como pendente.",
                COMPETENCIA_INSTAVEL_DESDE, cnpj_8, exc,
            )
            unstable_status = "failed"
            unstable_error = str(exc)

    return {
        "bank_code": bank_code,
        "records": registros,
        "unstable_status": unstable_status,
        "unstable_error": unstable_error,
    }


async def fetch_bank_financials(
    bank_codes: list[str],
    start: str,
    end: str,
    escopo: str = "prudencial",
    contas: list[str] | None = None,
) -> dict[str, dict | Exception]:
    """
    Busca IF.data para varios bancos em paralelo.
    Retorna {bank_code: dict-de-resultado} ou {bank_code: Exception} se a
    parte estavel falhar de verdade para aquele banco.
    """
    contas = contas or CONTAS_PADRAO
    mapa_bancos = carregar_mapa_bancos()

    tarefas = {}
    for code in bank_codes:
        cnpj_8 = mapa_bancos.get(code)
        if cnpj_8 is None:
            tarefas[code] = asyncio.sleep(0, result=ValueError(f"bank_code '{code}' nao esta no seed"))
        else:
            tarefas[code] = fetch_one_bank(code, cnpj_8, start, end, escopo, contas)

    resultados = await asyncio.gather(*tarefas.values(), return_exceptions=True)
    return dict(zip(tarefas.keys(), resultados))


def normalize_ifdata_record(bank_code: str, source: str = "bcb_ifdata", **record) -> dict:
    return {
        "source": source,
        "bank_code": bank_code,
        "cnpj_8": record.get("cnpj_8"),
        "date": str(record.get("date")),
        "escopo": record.get("escopo"),
        "conta": record.get("conta"),
        "valor": record.get("valor"),
        "segmento": record.get("segmento"),
        "uf": record.get("uf"),
        "data_quality": record.get("data_quality", "confiavel"),
    }