from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime, date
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


class EstadoInventario(str, Enum):
    disponible = "disponible"
    agotado = "agotado"
    descontinuado = "descontinuado"


class SucursalInventario(BaseModel):
    id: PyObjectId = Field(alias="_id")
    nombre: str


class ProductoInventario(BaseModel):
    id: PyObjectId = Field(alias="_id")
    sku: str
    nombre: str
    categoria: List[str]
    es_por_peso: bool
    precio_unitario: float
    unidad: str
    activo: bool


class Inventario(BaseModel):
    id: Optional[PyObjectId] = Field(default_factory=PyObjectId, alias="_id")
    codigo_barras: str = Field(..., description="Código de barras del producto")
    sucursal: SucursalInventario
    producto: ProductoInventario
    promociones: List[str] = Field(default_factory=list)
    stock_actual: float = Field(default=0, ge=0)
    stock_minimo: float = Field(default=0, ge=0)
    stock_maximo: float = Field(default=0, ge=0)
    ventas_ultimos_30_dias: float = Field(default=0, ge=0)
    estado: EstadoInventario = EstadoInventario.disponible
    fecha_vencimiento: Optional[date] = None
    esta_vencido: bool = Field(default=False)
    dias_vida_util: Optional[int] = Field(default=365, ge=0)
    creado_el: datetime = Field(default_factory=datetime.utcnow)
    actualizado_el: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        allow_population_by_field_name = True
        arbitrary_types_allowed = True
        json_encoders = {ObjectId: str, datetime: lambda v: v.isoformat()}
        use_enum_values = True


# Modelos para requests
class TransferirStockRequest(BaseModel):
    codigo_barras: str
    sucursal_origen_id: str
    sucursal_destino_id: str
    cantidad: float = Field(..., gt=0)
    motivo: Optional[str] = None


class AjusteStockRequest(BaseModel):
    codigo_barras: str
    sucursal_id: str
    cantidad_ajuste: float  # Puede ser positiva o negativa
    motivo: str
    tipo_ajuste: str = Field(..., pattern="^(merma|perdida|encontrado|correccion)$")


# Modelos de respuesta
class DisponibilidadResponse(BaseModel):
    codigo_barras: str
    producto: ProductoInventario
    sucursal: SucursalInventario
    stock_disponible: float
    estado: EstadoInventario
    precio_actual: float
    promociones_activas: List[str]
    fecha_vencimiento: Optional[date] = None
    dias_para_vencer: Optional[int] = None


class ProductoVencimiento(BaseModel):
    codigo_barras: str
    producto_nombre: str
    sucursal_nombre: str
    stock_actual: float
    fecha_vencimiento: date
    dias_para_vencer: int
    valor_inventario: float


class TransferenciaResponse(BaseModel):
    success: bool
    message: str
    transferencia_id: Optional[str] = None
    stock_origen_final: Optional[float] = None
    stock_destino_final: Optional[float] = None
