import httpx
from core.http_client import http_client
from core.config import settings
from utils.timed import timed
import asyncio
from loguru import logger


from utils.setup_logging import setup_logging 


from collectors.macro_bcb.endpoints import fetch_bcb_series


#-----------------------------------------------------------------------------
# Mapeamento dos códigos que sua aplicação precisa
SERIES = [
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



async def collect_all_macro_indicators() -> dict:
    logger.info("Initializing BCB Series Collect, macro indicators ...")


    #------------------------------------------------------------------------------
    # 1. lista de tarefas pendentes (corrotinas)
    tasks = [
        fetch_bcb_series(dicionary_serie= dicionario)
        for dicionario in SERIES
        ]


    #------------------------------------------------------------------------------
    # 2. Execução concorrente em await asyncio.gather
    results = await asyncio.gather(*tasks)



    #------------------------------------------------------------------------------
    # 3. Mapeamento da lista de resultados em um dicionário estruturado
    structured_data = {}

    for result in results:
        codigo = result["serie"]
        structured_data[codigo] = result



    logger.success("Collect sucessfull macro indicators BCB Series.")
    return structured_data



if __name__ == "__main__":

    dados = asyncio.run(collect_all_macro_indicators())
    logger.info(dados)



