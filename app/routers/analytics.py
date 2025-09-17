from fastapi import APIRouter
from datetime import datetime
import random

router = APIRouter()

# --------------------------
# Datos ficticios
# --------------------------
ventas_tiempo_real = [
    {"codigo": "TXN-001", "producto": "Leche Entera", "cantidad": 2, "total": 6000},
    {
        "codigo": "TXN-002",
        "producto": "Pechuga de pollo",
        "cantidad": 1.2,
        "total": 11400,
    },
]

productos_vendidos = {
    "Leche Entera": 120,
    "Pechuga de pollo": 95,
    "Arroz Diana 1Kg": 150,
    "Galletas Festival": 80,
}

clientes = {
    1: {
        "nombre": "María González",
        "compras_recientes": ["Leche Entera", "Galletas Festival"],
    },
    2: {
        "nombre": "Carlos Pérez",
        "compras_recientes": ["Arroz Diana 1Kg", "Aceite Premier"],
    },
}

# --------------------------
# Endpoints
# --------------------------


@router.get("/ventas/tiempo-real")
def dashboard_ventas():
    return {
        "mensaje": "Ventas en tiempo real",
        "hora": datetime.now().isoformat(),
        "ventas": ventas_tiempo_real,
    }


@router.get("/productos/trending")
def productos_trending():
    top = sorted(productos_vendidos.items(), key=lambda x: x[1], reverse=True)[:3]
    return {
        "mensaje": "Top productos más vendidos hoy",
        "ranking": [{"producto": p[0], "ventas": p[1]} for p in top],
    }


@router.get("/prediccion-demanda/{producto}")
def prediccion_demanda(producto: str):
    # Simulación simple de predicción
    prediccion = random.randint(50, 200)
    return {
        "mensaje": f"Predicción de demanda para {producto}",
        "producto": producto,
        "ventas_estimadas_proxima_semana": prediccion,
    }


@router.get("/cliente/{id}/recomendaciones")
def recomendaciones_cliente(id: int):
    if id not in clientes:
        return {"error": "Cliente no encontrado"}

    historial = clientes[id]["compras_recientes"]

    # Reglas simples de recomendación ficticia
    sugerencias = []
    if "Leche Entera" in historial:
        sugerencias.append("Cereal Zucaritas")
    if "Arroz Diana 1Kg" in historial:
        sugerencias.append("Lentejas 500g")
    if not sugerencias:
        sugerencias = ["Pan Bimbo", "Jugo Hit"]

    return {
        "mensaje": f"Recomendaciones para {clientes[id]['nombre']}",
        "sugerencias": sugerencias,
    }
