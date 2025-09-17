from fastapi import APIRouter
from pydantic import BaseModel
from typing import Optional, List
from datetime import date

router = APIRouter()

# --------------------------
# Estructuras ficticias
# --------------------------
inventario = {
    "1": {
        "codigo_barras": "1",
        "producto": "Pechuga de pollo",
        "sucursal": "Sucursal Centro",
        "stock_actual": 50,
        "stock_minimo": 10,
        "stock_maximo": 200,
        "fecha_vencimiento": "2026-06-15",
    },
    "2": {
        "codigo_barras": "2",
        "producto": "Leche Entera",
        "sucursal": "Sucursal Norte",
        "stock_actual": 5,
        "stock_minimo": 20,
        "stock_maximo": 100,
        "fecha_vencimiento": "2025-09-20",
    },
}


# --------------------------
# Modelos
# --------------------------
class Transferencia(BaseModel):
    codigo_barras: str
    cantidad: int
    sucursal_origen: str
    sucursal_destino: str


class AjusteStock(BaseModel):
    codigo_barras: str
    cantidad: int
    motivo: str


# --------------------------
# Endpoints
# --------------------------


@router.get("/disponibilidad/{codigo}")
def verificar_stock(codigo: str):
    if codigo not in inventario:
        return {"error": "Producto no encontrado"}
    return {"mensaje": "Stock consultado", "producto": inventario[codigo]}


@router.post("/transferir")
def transferir_stock(transfer: Transferencia):
    if transfer.codigo_barras not in inventario:
        return {"error": "Producto no encontrado"}

    producto = inventario[transfer.codigo_barras]

    if producto["stock_actual"] < transfer.cantidad:
        return {"error": "Stock insuficiente en sucursal origen"}

    # Simulación: solo reducimos el stock en origen y mostramos destino
    producto["stock_actual"] -= transfer.cantidad

    return {
        "mensaje": "Transferencia realizada",
        "detalle": {
            "producto": producto["producto"],
            "cantidad_transferida": transfer.cantidad,
            "origen": transfer.sucursal_origen,
            "destino": transfer.sucursal_destino,
            "stock_restante_origen": producto["stock_actual"],
        },
    }


@router.get("/perecederos/vencimientos")
def productos_por_vencer():
    proximos = []
    for prod in inventario.values():
        proximos.append(
            {
                "producto": prod["producto"],
                "codigo_barras": prod["codigo_barras"],
                "fecha_vencimiento": prod["fecha_vencimiento"],
            }
        )
    return {"mensaje": "Consulta de perecederos", "productos": proximos}


@router.put("/ajuste-stock")
def ajustar_stock(ajuste: AjusteStock):
    if ajuste.codigo_barras not in inventario:
        return {"error": "Producto no encontrado"}

    inventario[ajuste.codigo_barras]["stock_actual"] += ajuste.cantidad

    return {
        "mensaje": "Ajuste realizado",
        "producto": inventario[ajuste.codigo_barras],
        "motivo": ajuste.motivo,
    }
