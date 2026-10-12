from fastapi import FastAPI
from src.collectors.macro_bcb.route_macro import router as macro_router
from collectors.micro_bcb.endpoint import router as ifdata_router






app = FastAPI(title="Integration Hub API", version="1.0.0")

# Registra as rotas de ingestão
app.include_router(macro_router)
app.include_router(ifdata_router)


