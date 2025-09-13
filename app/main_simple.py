from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(
    title="MegaMart API",
    description="API para Sistema de Ventas de Supermercado MegaMart",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    return {"message": "MegaMart API funcionando correctamente"}


@app.get("/health")
async def health():
    return {"status": "healthy", "service": "MegaMart API", "version": "1.0.0"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main_simple:app", host="0.0.0.0", port=8000, reload=True)
