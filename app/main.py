from fastapi import FastAPI
from app.routers import ventas, inventario

app = FastAPI(
    title="MegaMart API",
    description="API para gestionar ventas, inventario y analítica en un supermercado.",
    version="1.0.0",
)

# Conexión de routers
app.include_router(ventas.router, prefix="/ventas", tags=["Ventas"])
app.include_router(inventario.router, prefix="/inventario", tags=["Inventario"])


# Endpoint raíz
@app.get("/")
def home():
    return {
        "mensaje": "Bienvenido a la API del supermercado",
        "endpoints": {
            "ventas": "/ventas",
            "inventario": "/inventario"
        },
    }
