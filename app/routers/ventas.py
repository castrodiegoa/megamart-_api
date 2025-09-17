from fastapi import APIRouter
from pydantic import BaseModel
from typing import List, Optional

router = APIRouter()

# --------------------------
# Estructuras ficticias
# --------------------------
transacciones = {}  # Guardamos las transacciones en memoria


# --------------------------
# Modelos
# --------------------------
class Transaccion(BaseModel):
    id: str
    cliente_id: str
    sucursal_id: str
    productos: List[dict] = []
    promociones: List[str] = []
    total: float = 0.0
    finalizada: bool = False


class ProductoCarrito(BaseModel):
    codigo: str
    nombre: str
    cantidad: float
    precio_unitario: float


class Promocion(BaseModel):
    codigo: str
    descripcion: str


# --------------------------
# Endpoints
# --------------------------


@router.post("/iniciar-transaccion")
def iniciar_transaccion(transaccion: Transaccion):
    transacciones[transaccion.id] = transaccion.dict()
    return {
        "mensaje": "Transacción iniciada",
        "transaccion": transacciones[transaccion.id],
    }


@router.post("/agregar-producto")
def agregar_producto(id_transaccion: str, producto: ProductoCarrito):
    if id_transaccion not in transacciones:
        return {"error": "Transacción no encontrada"}

    transacciones[id_transaccion]["productos"].append(producto.dict())
    transacciones[id_transaccion]["total"] += (
        producto.cantidad * producto.precio_unitario
    )
    return {
        "mensaje": "Producto agregado",
        "transaccion": transacciones[id_transaccion],
    }


@router.post("/aplicar-promocion")
def aplicar_promocion(id_transaccion: str, promo: Promocion):
    if id_transaccion not in transacciones:
        return {"error": "Transacción no encontrada"}

    transacciones[id_transaccion]["promociones"].append(promo.descripcion)
    # ficticio: aplicar descuento fijo
    transacciones[id_transaccion]["total"] *= 0.9
    return {
        "mensaje": "Promoción aplicada",
        "transaccion": transacciones[id_transaccion],
    }


@router.post("/finalizar")
def finalizar_transaccion(id_transaccion: str):
    if id_transaccion not in transacciones:
        return {"error": "Transacción no encontrada"}

    transacciones[id_transaccion]["finalizada"] = True
    return {
        "mensaje": "Transacción finalizada",
        "resumen": transacciones[id_transaccion],
    }
