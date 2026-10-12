"""
services/micro_services.py

Orquestra a coleta do IF.data e a publicacao no Kafka. Espelha o padrao de
services/macro_services.py::execute_macro_ingestion -- o router so chama
esta funcao, toda a logica fica aqui.

TODO: confirmar o import certo do producer Kafka (nao vi onde ele mora na
sua estrutura -- assumindo core.kafka_producer.kafka_producer por enquanto,
seguindo a mesma convencao de core.http_client).
"""

from loguru import logger

from core.kafka_producer import kafka_producer  # TODO: confirmar caminho real
from collectors.micro_bcb.ifdata_collector import fetch_bank_financials, normalize_ifdata_record
from schemas.micro_schema import BankFinancialResult, IngestBankFinancialsResponse


async def execute_ifdata_ingestion(
    identifiers: list[str],
    start: str,
    end: str,
    escopo: str = "prudencial",
) -> IngestBankFinancialsResponse:
    resultados = await fetch_bank_financials(identifiers, start, end, escopo=escopo)

    resultados_por_banco: list[BankFinancialResult] = []
    falhas: list[dict] = []

    for bank_code, resultado in resultados.items():
        if isinstance(resultado, Exception):
            logger.error("Falha ao coletar {} do IF.data (range estavel): {}", bank_code, resultado)
            falhas.append({"bank_code": bank_code, "erro": str(resultado)})
            continue

        publicados = 0
        for registro in resultado["records"]:
            payload = normalize_ifdata_record(bank_code=bank_code, **registro)
            await kafka_producer.send("raw.bank_financials", payload)
            publicados += 1

        resultados_por_banco.append(
            BankFinancialResult(
                bank_code=bank_code,
                events_published=publicados,
                unstable_status=resultado["unstable_status"],
                unstable_error=resultado["unstable_error"],
            )
        )

    return IngestBankFinancialsResponse(
        status="accepted",
        results=resultados_por_banco,
        failures=falhas,
    )