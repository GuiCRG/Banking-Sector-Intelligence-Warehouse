import logging
from utils.get_api import get_api




from utils.setup_logging import setup_logging 
setup_logging()



if __name__ == '__main__':

   CODIGO_IPCA_ACUM_ANO = 7480
   log = logging.getLogger(__name__)

   log.debug('--'*30)
   log.warning('Capturando valores IPCA acumulados até o mês atual, janela fixa...')

   try:
      respose = get_api(f'https://api.bcb.gov.br/dados/serie/bcdata.sgs.{CODIGO_IPCA_ACUM_ANO}/dados/ultimos/10?formato=json')
      print(respose)
      log.warning('Valores IPCA acumulados até o mes atual capturados')

   except:
      log.critical('Valores IPCA acumulados não capturados!')
      
   

   

