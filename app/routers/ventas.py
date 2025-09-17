# app/routers/ventas.py
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime
from pymongo.errors import DuplicateKeyError

from app.database.connection import transacciones

router = APIRouter()


# --------------------------
# Modelos Pydantic
# --------------------------
class Sucursal(BaseModel):
    id: int = Field(..., alias="_id")
    nombre: str
    ciudad: Optional[str] = None
    direccion: Optional[str] = None

    class Config:
        allow_population_by_field_name = True
        schema_extra = {
            "example": {
                "_id": 1,
                "nombre": "MegaMart Valledupar",
                "ciudad": "Valledupar",
                "direccion": "Calle 123 #45-67",
            }
        }


class Cliente(BaseModel):
    id: int = Field(..., alias="_id")
    cedula: Optional[str] = None
    nombre: str

    class Config:
        allow_population_by_field_name = True
        schema_extra = {
            "example": {"_id": 5, "cedula": "000127", "nombre": "Ana Torres"}
        }


class Producto(BaseModel):
    id: Optional[int] = Field(None, alias="_id")
    sku: str
    nombre: str
    marca: Optional[str] = None
    unidad: Optional[str] = None
    cantidad: float
    precio_unitario: float
    total: Optional[float] = None

    class Config:
        allow_population_by_field_name = True


class Transaccion(BaseModel):
    id: int = Field(..., alias="_id")
    codigo: str
    sucursal: Sucursal
    cliente: Cliente
    productos: List[Producto] = []
    total: float = 0.0
    metodo_pago: Optional[str] = None
    estado: str = "pendiente"
    puntos_ganados: int = 0
    puntos_utilizados: int = 0
    fecha_transaccion: Optional[datetime] = None

    class Config:
        allow_population_by_field_name = True
        schema_extra = {
            "example": {
                "_id": 113,
                "codigo": "TXN-VD-20240627-001",
                "sucursal": {
                    "_id": 1,
                    "nombre": "MegaMart Valledupar",
                    "ciudad": "Valledupar",
                    "direccion": "Calle 123 #45-67",
                },
                "cliente": {"_id": 5, "cedula": "000127", "nombre": "Ana Torres"},
                "productos": [],
                "total": 0.0,
            }
        }


class Promocion(BaseModel):
    descripcion: Optional[str] = None


# --------------------------
# Helpers
# --------------------------
def _serialize_doc(doc: dict) -> dict:
    if not doc:
        return None
    
    doc = dict(doc)
    return doc


# --------------------------
# Endpoints
# --------------------------
@router.post("/iniciar-transaccion")
async def iniciar_transaccion(transaccion: Transaccion):
    doc = transaccion.model_dump(by_alias=True)
    if not doc.get("fecha_transaccion"):
        doc["fecha_transaccion"] = datetime.utcnow()

    try:
        await transacciones.insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(
            status_code=409, detail="Ya existe una transacción con ese _id"
        )

    transaccion_creada = await transacciones.find_one({"_id": doc["_id"]})
    return {
        "mensaje": "Transacción iniciada",
        "transaccion": _serialize_doc(transaccion_creada),
    }


@router.post("/agregar-producto")
async def agregar_producto(id_transaccion: int, producto: Producto):
    transaccion = await transacciones.find_one({"_id": id_transaccion})
    if not transaccion:
        raise HTTPException(status_code=404, detail="Transacción no encontrada")

    if transaccion.get("estado") == "completada":
        raise HTTPException(
            status_code=409, detail="No se puede modificar una transacción completada"
        )

    doc_producto = producto.model_dump(by_alias=True)
    if not doc_producto.get("total"):
        doc_producto["total"] = round(
            doc_producto["cantidad"] * doc_producto["precio_unitario"], 2
        )

    update = {
        "$push": {"productos": doc_producto},
        "$inc": {"total": doc_producto["total"]},
        "$set": {
            "estado": transaccion.get("estado", "pendiente"),
            "fecha_transaccion": datetime.utcnow(),
        },
    }

    await transacciones.update_one({"_id": id_transaccion}, update)
    transaccion_actualizada = await transacciones.find_one({"_id": id_transaccion})
    return {
        "mensaje": "Producto agregado",
        "transaccion": _serialize_doc(transaccion_actualizada),
    }


@router.post("/aplicar-promocion")
async def aplicar_promocion(id_transaccion: int, promocion: Promocion):
    transaccion = await transacciones.find_one({"_id": id_transaccion})
    if not transaccion:
        raise HTTPException(status_code=404, detail="Transacción no encontrada")

    if transaccion.get("estado") == "completada":
        raise HTTPException(
            status_code=409,
            detail="No se puede aplicar promoción a una transacción completada",
        )

    promociones = transaccion.get("promociones", [])
    promociones.append(promocion.descripcion)

    await transacciones.update_one(
        {"_id": id_transaccion},
        {
            "$set": {
                "promociones": promociones,
                "fecha_transaccion": datetime.utcnow(),
            }
        },
    )

    transaccion_actualizada = await transacciones.find_one({"_id": id_transaccion})
    return {
        "mensaje": "Promoción añadida",
        "transaccion": _serialize_doc(transaccion_actualizada),
    }


@router.post("/finalizar")
async def finalizar_transaccion(id_transaccion: int, metodo_pago: Optional[str] = None):
    transaccion = await transacciones.find_one({"_id": id_transaccion})
    if not transaccion:
        raise HTTPException(status_code=404, detail="Transacción no encontrada")

    if transaccion.get("estado") == "completada":
        return {
            "mensaje": "Transacción ya estaba completada",
            "transaccion": _serialize_doc(transaccion),
        }

    campos_actualizados = {"estado": "completada", "fecha_transaccion": datetime.utcnow()}
    if metodo_pago:
        campos_actualizados["metodo_pago"] = metodo_pago

    await transacciones.update_one({"_id": id_transaccion}, {"$set": campos_actualizados})
    transaccion_actualizada = await transacciones.find_one({"_id": id_transaccion})
    return {"mensaje": "Transacción finalizada", "resumen": _serialize_doc(transaccion_actualizada)}
