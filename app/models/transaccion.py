from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime
from enum import Enum
from bson import ObjectId


class PyObjectId(ObjectId):
    @classmethod
    def __get_validators__(cls):
        yield cls.validate

    @classmethod
    def validate(cls, v):
        if not ObjectId.is_valid(v):
            raise ValueError("Invalid objectid")
        return ObjectId(v)

    @classmethod
    def __get_pydantic_json_schema__(cls, field_schema):
        field_schema.update(type="string")


class MetodoPago(str, Enum):
    efectivo = "efectivo"
    tarjeta = "tarjeta"
    puntos = "puntos"
    mixto = "mixto"


class EstadoTransaccion(str, Enum):
    completada = "completada"
    cancelada = "cancelada"
    pendiente = "pendiente"


class SucursalInfo(BaseModel):
    id: PyObjectId = Field(alias="_id")
    nombre: str
    ciudad: str
    direccion: str

    class Config:
        allow_population_by_field_name = True
        arbitrary_types_allowed = True
        json_encoders = {ObjectId: str}


class ClienteInfo(BaseModel):
    id: PyObjectId = Field(alias="_id")
    cedula: str
    nombre: str

    class Config:
        allow_population_by_field_name = True
        arbitrary_types_allowed = True
        json_encoders = {ObjectId: str}


class ProductoTransaccion(BaseModel):
    id: PyObjectId = Field(alias="_id")
    sku: str
    nombre: str
    marca: str
    unidad: str
    cantidad: float = Field(..., gt=0)
    precio_unitario: float = Field(..., gt=0)
    total: float = Field(..., ge=0)

    class Config:
        allow_population_by_field_name = True
        arbitrary_types_allowed = True
        json_encoders = {ObjectId: str}


class Transaccion(BaseModel):
    id: Optional[PyObjectId] = Field(default_factory=PyObjectId, alias="_id")
    codigo: str = Field(..., description="Código único de la transacción")
    sucursal: SucursalInfo
    cliente: Optional[ClienteInfo] = None
    productos: List[ProductoTransaccion] = Field(default_factory=list)
    total: float = Field(default=0.0, ge=0)
    metodo_pago: MetodoPago
    estado: EstadoTransaccion = EstadoTransaccion.pendiente
    puntos_ganados: int = Field(default=0, ge=0)
    puntos_utilizados: int = Field(default=0, ge=0)
    creado_el: datetime = Field(default_factory=datetime.utcnow)
    finalizado_el: Optional[datetime] = None

    class Config:
        allow_population_by_field_name = True
        arbitrary_types_allowed = True
        json_encoders = {ObjectId: str, datetime: lambda v: v.isoformat()}
        use_enum_values = True


# Modelos para requests
class IniciarTransaccionRequest(BaseModel):
    sucursal_id: str
    cliente_id: Optional[str] = None


class AgregarProductoRequest(BaseModel):
    transaccion_id: str
    codigo_barras: str
    cantidad: float = Field(..., gt=0)


class AplicarPromocionRequest(BaseModel):
    transaccion_id: str
    codigo_promocion: str


class FinalizarVentaRequest(BaseModel):
    transaccion_id: str
    metodo_pago: MetodoPago
    puntos_utilizados: Optional[int] = Field(default=0, ge=0)


# Modelos de respuesta
class TransaccionResponse(BaseModel):
    success: bool
    message: str
    transaccion: Optional[Transaccion] = None
    total: Optional[float] = None
