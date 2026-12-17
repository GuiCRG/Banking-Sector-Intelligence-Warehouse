import asyncio
from loguru import logger
from collectors.macro_bcb.endpoints import fetch_bcb_series
from utils.timed import timed
from core.kafka_producer import kafka_producer 




#-----------------------------------------------------------
# Mapeamento PadrÃ£o
SERIES = [
        # --- 1. Juros e PolÃ­tica MonetÃ¡ria ---
        {"nome_serie": "taxa_selic_efetiva_diaria", "codigo_serie": 11},
        {"nome_serie": "taxa_cdi_diario", "codigo_serie": 12},
        {"nome_serie": "meta_taxa_selic_copom_diaria", "codigo_serie": 432},
        {"nome_serie": "taxa_selic_anualizada_base_252", "codigo_serie": 1178},
        {"nome_serie": "taxa_selic_acumulada_mes", "codigo_serie": 4390},
        {"nome_serie": "taxa_tr_diaria", "codigo_serie": 226},
        {"nome_serie": "taxa_tlp_mensal", "codigo_serie": 7805},

        # --- 2. InflaÃ§Ã£o (IPCA) ---
        {"nome_serie": "ipca_variacao_mensal", "codigo_serie": 433},
        {"nome_serie": "ipca_acumulado_12_meses", "codigo_serie": 13522},

        # --- 3. CÃ¢mbio (DÃ³lar e Euro PTAX) ---
        {"nome_serie": "taxa_cambio_dolar_ptax_venda_diario", "codigo_serie": 1},
        {"nome_serie": "taxa_cambio_dolar_ptax_compra_diario", "codigo_serie": 10813},
        {"nome_serie": "taxa_cambio_euro_venda_diario", "codigo_serie": 21619},
        {"nome_serie": "taxa_cambio_euro_compra_diario", "codigo_serie": 21620},

        # --- 4. Atividade EconÃ´mica e ConfianÃ§a ---
        {"nome_serie": "ibc_br_indice_atividade_economica", "codigo_serie": 24363},
        {"nome_serie": "emprego_formal_saldo_caged", "codigo_serie": 20541},
        {"nome_serie": "comprometimento_renda_familias_divida", "codigo_serie": 19882},

        # --- 5. Expectativas de Mercado (Focus) ---
        {"nome_serie": "expectativa_ipca_12m_focus", "codigo_serie": 29043},
        {"nome_serie": "expectativa_selic_fim_ano_focus", "codigo_serie": 29040},

        # --- 6. InadimplÃªncia e Risco de CrÃ©dito ---
        {"nome_serie": "taxa_inadimplencia_carteira_total_sistema_financeiro", "codigo_serie": 21082},
        {"nome_serie": "taxa_inadimplencia_carteira_pj", "codigo_serie": 21083},
        {"nome_serie": "taxa_inadimplencia_carteira_pf", "codigo_serie": 21084},
        {"nome_serie": "taxa_inadimplencia_pf_credito_livre", "codigo_serie": 21085},
        {"nome_serie": "taxa_inadimplencia_pj_credito_livre", "codigo_serie": 21086},
        {"nome_serie": "taxa_inadimplencia_credito_direcionado", "codigo_serie": 21101},

        # --- 7. Margem, CrÃ©dito e ProvisÃµes (DRE BancÃ¡ria) ---
        {"nome_serie": "saldo_total_operacoes_credito_sistema_financeiro", "codigo_serie": 20631},
        {"nome_serie": "margem_financeira_bruta_concessoes_spread_bancario", "codigo_serie": 20714},
        {"nome_serie": "taxa_media_juros_operacoes_credito_livre", "codigo_serie": 20716},
        {"nome_serie": "pdd_provisao_devedores_duvidosos_carteira_total", "codigo_serie": 21088}
    ]



@timed('execute_macro_ingestion function ')
async def execute_macro_ingestion(series_map: dict[str, int]) -> tuple[dict[str, dict], int]:


    logger.info("Initializing BCB Series Collect, macro indicators ...")

    # ------------------------------------------------------------------------------
    # 1. Lista de tarefas pendentes (corrotinas) iterando sobre o series_map recebido
    tasks = [
        fetch_bcb_series(dicionary_serie=item)
        for item in series_map

    ]

    # ------------------------------------------------------------------------------
    # 2. ExecuÃ§Ã£o concorrente com await asyncio.gather
    results = await asyncio.gather(*tasks)

    # ------------------------------------------------------------------------------
    # 3. Mapeamento da lista de resultados e contagem de erros
    structured_data = {}
    total_erros = 0

    for result in results:
        # Usa o nome da sÃ©rie ("SELIC", "IPCA_12M") como chave do dicionÃ¡rio final
        nome_chave = result["nome_serie"]
        
        structured_data[nome_chave] = {
            "codigo": result["codigo_serie"],
            "data": result["data"],
            "error": result["error"]
        }

     


        if result["error"] is not None:
            total_erros += 1


        
        
    await kafka_producer.send("raw.macro_indicators", structured_data)
 
    logger.success(f"Collect successful macro indicators BCB Series. Total Errors: {total_erros}")
    
    # Retorna a tupla esperada pelo tipo de retorno da assinatura da funÃ§Ã£o
    return structured_data, total_erros

