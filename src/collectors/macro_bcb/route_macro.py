from fastapi import APIRouter, status, HTTPException
from loguru import logger

from schemas.macro_schema import IngestMacroRequest, IngestMacroResponse, SeriesResult
from services.macro_services import execute_macro_ingestion
from typing import Any, Optional



#------------------------------------------------------------------------
# Dicionário de séries padrão da sua aplicação
DEFAULT_SERIES_MAP = [
        # --- 1. Juros e Política Monetária ---
        {"nome_serie": "taxa_selic_efetiva_diaria", "codigo_serie": 11},
        {"nome_serie": "taxa_cdi_diario", "codigo_serie": 12},
        {"nome_serie": "meta_taxa_selic_copom_diaria", "codigo_serie": 432},
        {"nome_serie": "taxa_selic_anualizada_base_252", "codigo_serie": 1178},
        {"nome_serie": "taxa_selic_acumulada_mes", "codigo_serie": 4390},
        {"nome_serie": "taxa_tr_diaria", "codigo_serie": 226},
        {"nome_serie": "taxa_tlp_mensal", "codigo_serie": 7805},

        # --- 2. Inflação (IPCA) ---
        {"nome_serie": "ipca_variacao_mensal", "codigo_serie": 433},
        {"nome_serie": "ipca_acumulado_12_meses", "codigo_serie": 13522},

        # --- 3. Câmbio (Dólar e Euro PTAX) ---
        {"nome_serie": "taxa_cambio_dolar_ptax_venda_diario", "codigo_serie": 1},
        {"nome_serie": "taxa_cambio_dolar_ptax_compra_diario", "codigo_serie": 10813},
        {"nome_serie": "taxa_cambio_euro_venda_diario", "codigo_serie": 21619},
        {"nome_serie": "taxa_cambio_euro_compra_diario", "codigo_serie": 21620},

        # --- 4. Atividade Econômica e Confiança ---
        {"nome_serie": "ibc_br_indice_atividade_economica", "codigo_serie": 24363},
        {"nome_serie": "emprego_formal_saldo_caged", "codigo_serie": 20541},
        {"nome_serie": "comprometimento_renda_familias_divida", "codigo_serie": 29034},

        # --- 5. Expectativas de Mercado (Focus) ---
        {"nome_serie": "expectativa_ipca_12m_focus", "codigo_serie": 29043},
        {"nome_serie": "expectativa_selic_fim_ano_focus", "codigo_serie": 29040},

        # --- 6. Inadimplência e Risco de Crédito ---
        {"nome_serie": "taxa_inadimplencia_carteira_total_sistema_financeiro", "codigo_serie": 21082},
        {"nome_serie": "taxa_inadimplencia_carteira_pj", "codigo_serie": 21083},
        {"nome_serie": "taxa_inadimplencia_carteira_pf", "codigo_serie": 21084},
        {"nome_serie": "taxa_inadimplencia_pf_credito_livre", "codigo_serie": 21112},
        {"nome_serie": "taxa_inadimplencia_pj_credito_livre", "codigo_serie": 21086},
        {"nome_serie": "taxa_inadimplencia_credito_direcionado", "codigo_serie": 21132},

        # --- 7. Margem, Crédito e Provisões (DRE Bancária) ---
        {"nome_serie": "saldo_total_operacoes_credito_sistema_financeiro", "codigo_serie": 20539},
        {"nome_serie": "margem_financeira_bruta_concessoes_spread_bancario", "codigo_serie": 20783},
        {"nome_serie": "taxa_media_juros_operacoes_credito_livre", "codigo_serie": 20717},
        {"nome_serie": "pdd_provisao_devedores_duvidosos_carteira_total", "codigo_serie": 13645}
    ]



router = APIRouter(prefix="/v1/ingest", tags=["Ingestion"])



@router.post(
    "/macro-indicators",
    response_model=IngestMacroResponse,
    status_code=status.HTTP_200_OK,
    summary="Ingestão concorrente de indicadores macroeconômicos do BCB"
)
async def ingest_macro_indicators(payload: Optional[IngestMacroRequest] = None):
    """
    Dispara a coleta assíncrona paralela de todas as séries macroeconômicas configuradas
    no Banco Central via httpx + asyncio.gather.
    """
    meses = payload.meses if payload else 12

    try:
        logger.info(f"API Request: Ingestão macro solicitada para janela de {meses} meses.")
        
        # Executa o serviço de coleta (retorna a tupla ajustada)
        structured_data, total_erros = await execute_macro_ingestion(
            series_map=DEFAULT_SERIES_MAP
        )

        total_solicitado = len(DEFAULT_SERIES_MAP)
        total_coletado = total_solicitado - total_erros

        # Define o status da resposta (success se 0 erros, partial_success se algum falhar)
        status_resposta = "success" if total_erros == 0 else "partial_success"

        return IngestMacroResponse(
            status=status_resposta,
            total_coletado=total_coletado,
            total_erros=total_erros,
            resultados={
                chave: SeriesResult(**dados)
                for chave, dados in structured_data.items()
            }
        )

    except Exception as exc:
        logger.exception("Erro crítico no endpoint de ingestão macro")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Falha interna durante a ingestão: {str(exc)}"
        )

    