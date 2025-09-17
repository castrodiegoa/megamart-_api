from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta
from bson import ObjectId

from app.database.connection import inventarios


router = APIRouter()


# --------------------------
# Modelos Pydantic
# --------------------------
class TransferenciaInventario(BaseModel):
    inventario_origen_id: int = Field(
        ..., description="_id del documento de inventario origen"
    )
    sucursal_origen_id: int = Field(..., description="_id de la sucursal origen")
    inventario_destino_id: int = Field(
        ..., description="_id del documento de inventario destino"
    )
    sucursal_destino_id: int = Field(..., description="_id de la sucursal destino")
    cantidad: float = Field(..., gt=0, description="Cantidad a transferir (positivo)")


class AjusteStock(BaseModel):
    id_inventario: int
    id_sucursal: int
    cantidad: Optional[float] = 0
    stock_minimo: Optional[float] = None
    stock_maximo: Optional[float] = None


# --------------------------
# Helpers
# --------------------------
def _serialize_doc(doc: dict) -> dict:
    if not doc:
        return None
    d = dict(doc)
    if isinstance(d.get("_id"), ObjectId):
        d["_id"] = str(d["_id"])
    return d


# --------------------------
# Endpoints
# --------------------------
@router.get("/disponibilidad/{id_inventario}/{id_sucursal}")
async def verificar_stock(id_inventario: int, id_sucursal: int) -> Any:
    filtro = {"_id": id_inventario, "sucursal._id": id_sucursal}
    doc = await inventarios.find_one(filtro)

    if not doc:
        raise HTTPException(
            status_code=404, detail="Inventario no encontrado para ese id y sucursal"
        )

    return {"mensaje": "Inventario encontrado", "transaccion": _serialize_doc(doc)}


@router.post("/transferir")
async def transferir_stock(t: TransferenciaInventario):
    """
    Transfiere `cantidad` desde el inventario origen al inventario destino.
    - Verifica que el inventario origen exista y tenga stock >= cantidad.
    - Decrementa origen y suma destino. Si destino no existe, se crea un documento mínimo.
    """
    # validar cantidad
    if t.cantidad <= 0:
        raise HTTPException(status_code=400, detail="La cantidad debe ser mayor que 0")

    # Buscar documento origen (por _id y sucursal)
    filtro_origen = {
        "_id": t.inventario_origen_id,
        "sucursal._id": t.sucursal_origen_id,
    }
    origen = await inventarios.find_one(filtro_origen)
    if not origen:
        raise HTTPException(status_code=404, detail="Inventario origen no encontrado")

    origen_stock = float(origen.get("stock_actual", 0))
    if origen_stock <= 0 or origen_stock < t.cantidad:
        raise HTTPException(
            status_code=400, detail="Stock insuficiente en sucursal origen"
        )

    # Decrementar stock en origen (operación atómica)
    await inventarios.update_one(
        filtro_origen,
        {
            "$inc": {"stock_actual": -t.cantidad},
            "$set": {"fecha_actualizacion": datetime.utcnow()},
        },
    )

    # Buscar/actualizar destino
    filtro_destino = {
        "_id": t.inventario_destino_id,
        "sucursal._id": t.sucursal_destino_id,
    }
    destino = await inventarios.find_one(filtro_destino)

    if destino:
        # Si existe, incrementar stock
        await inventarios.update_one(
            filtro_destino,
            {
                "$inc": {"stock_actual": t.cantidad},
                "$set": {"fecha_actualizacion": datetime.utcnow()},
            },
        )
    else:
        # Si no existe, crear doc mínimo en destino copiando info del producto desde el origen
        nuevo_destino = {
            "_id": t.inventario_destino_id,
            "codigo_barras": origen.get("codigo_barras"),
            "sucursal": {
                "_id": t.sucursal_destino_id,
                "nombre": origen.get("sucursal", {}).get(
                    "nombre", f"Sucursal {t.sucursal_destino_id}"
                ),
            },
            "producto": origen.get("producto", {}),
            "promociones": origen.get("promociones", []),
            "stock_actual": t.cantidad,
            "stock_minimo": origen.get("stock_minimo", 0),
            "stock_maximo": origen.get("stock_maximo", 0),
            "estado": origen.get("estado", "disponible"),
            "fecha_vencimiento": origen.get("fecha_vencimiento"),
            "creado_el": datetime.utcnow(),
        }
        await inventarios.insert_one(nuevo_destino)

    # Leer estado actual de origen y destino para devolverlos en la respuesta
    origen_actual = await inventarios.find_one(filtro_origen)
    destino_actual = await inventarios.find_one(filtro_destino)

    return {
        "mensaje": "Transferencia realizada",
        "cantidad_transferida": t.cantidad,
        "origen": {
            "_id": origen_actual.get("_id"),
            "codigo_barras": origen_actual.get("codigo_barras"),
            "sucursal": origen_actual.get("sucursal"),
            "stock_actual": origen_actual.get("stock_actual"),
        },
        "destino": {
            "_id": destino_actual.get("_id"),
            "codigo_barras": destino_actual.get("codigo_barras"),
            "sucursal": destino_actual.get("sucursal"),
            "stock_actual": destino_actual.get("stock_actual"),
        },
    }


@router.get("/perecederos/vencimientos/{id_sucursal}")
async def productos_por_vencer(id_sucursal: int):
    """
    Devuelve productos de una sucursal que estén vencidos (esta_vencido = True).
    """
    filtro = {"sucursal._id": id_sucursal, "esta_vencido": True}

    docs = inventarios.find(filtro)
    productos = []
    async for d in docs:
        productos.append(_serialize_doc(d))

    if not productos:
        raise HTTPException(
            status_code=404,
            detail=f"No hay inventarios vencidos en la sucursal con id {id_sucursal}",
        )

    return {"mensaje": "Inventarios con productos vencidos encontrados", "inventarios": productos}


@router.put("/ajuste-stock")
async def ajustar_stock(aj: AjusteStock):
    filtro = {"_id": aj.id_inventario, "sucursal._id": aj.id_sucursal}
    doc = await inventarios.find_one(filtro)
    if not doc:
        raise HTTPException(
            status_code=404, detail="Producto no encontrado en esa sucursal"
        )

    update_data = {"$set": {"fecha_actualizacion": datetime.utcnow()}}

    if aj.cantidad != 0:
        update_data["$set"] = {"stock_actual": aj.cantidad}

    if aj.stock_minimo is not 0:
        update_data["$set"]["stock_minimo"] = aj.stock_minimo

    if aj.stock_maximo is not 0:
        update_data["$set"]["stock_maximo"] = aj.stock_maximo

    # Ejecutar update
    await inventarios.update_one(filtro, update_data)

    inventario_actualizado = await inventarios.find_one(filtro)

    return {
        "mensaje": "Ajuste realizado",
        "inventario": _serialize_doc(inventario_actualizado),
    }
