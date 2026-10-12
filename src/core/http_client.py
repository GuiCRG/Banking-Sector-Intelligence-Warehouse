from contextlib import asynccontextmanager
import httpx
from fastapi import FastAPI


class HTTPClient:
    def __init__(self):
        self._client: httpx.AsyncClient | None = None

    @property
    def client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            # Cabeçalhos completos para emular um navegador real
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
                "Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7",
            }
            
            # Configuração explícita de Timeout (30 segundos para leitura/conexão)
            timeout = httpx.Timeout(30.0, connect=10.0)
            
            self._client = httpx.AsyncClient(
                headers=headers, 
                timeout=timeout,
                follow_redirects=True  # Garante redirecionamentos caso a API mude de HTTP para HTTPS
            )
        return self._client

    async def close(self):
        if self._client and not self._client.is_closed:
            await self._client.aclose()



    async def close(self):
        if self._client and not self._client.is_closed:
            await self._client.aclose()


http_client = HTTPClient()


@asynccontextmanager
async def lifespan(app: FastAPI):

    # Inicializa o cliente na subida da aplicação
    http_client.client = httpx.AsyncClient(
        timeout=httpx.Timeout(10.0, connect=2.0),
        limits=httpx.Limits(max_keepalive_connections=20, max_connections=100)
    )

    yield

    
    await http_client.client.aclose()