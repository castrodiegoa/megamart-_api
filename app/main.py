from fastapi import FastAPI
from app.routers import ventas, inventario, analytics

app = FastAPI(
    title="Supermercado API",
    description="API para gestionar ventas, inventario y analítica en un supermercado.",
    version="1.0.0",
)

# Conexión de routers
app.include_router(ventas.router, prefix="/ventas", tags=["Ventas"])
app.include_router(inventario.router, prefix="/inventario", tags=["Inventario"])
app.include_router(analytics.router, prefix="/analytics", tags=["Analytics"])


# Endpoint raíz
@app.get("/")
def home():
    return {
        "mensaje": "Bienvenido a la API del supermercado",
        "endpoints": {
            "ventas": "/ventas",
            "inventario": "/inventario",
            "analytics": "/analytics",
        },
    }
