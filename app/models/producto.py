from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime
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


class Producto(BaseModel):
    id: Optional[PyObjectId] = Field(default_factory=PyObjectId, alias="_id")
    sku: str = Field(..., description="Código único del producto")
    nombre: str = Field(..., description="Nombre del producto")
    marca: str = Field(..., description="Marca del producto")
    categoria: List[str] = Field(..., description="Categorías del producto")
    es_perecedero: bool = Field(
        default=False, description="Si el producto es perecedero"
    )
    es_por_peso: bool = Field(default=False, description="Si se vende por peso")
    precio_unitario_base: float = Field(
        ..., gt=0, description="Precio base del producto"
    )
    unidad: str = Field(..., description="Unidad de medida (kg, unidad, etc.)")
    activo: bool = Field(default=True, description="Si el producto está activo")
    creado_el: datetime = Field(default_factory=datetime.utcnow)
    actualizado_el: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        allow_population_by_field_name = True
        arbitrary_types_allowed = True
        json_encoders = {ObjectId: str, datetime: lambda v: v.isoformat()}
        schema_extra = {
            "example": {
                "sku": "PRD-00012345",
                "nombre": "Pechuga de pollo",
                "marca": "Pollos Felices",
                "categoria": ["Carnes"],
                "es_perecedero": True,
                "es_por_peso": True,
                "precio_unitario_base": 9.50,
                "unidad": "kg",
                "activo": True,
            }
        }


class ProductoCreate(BaseModel):
    sku: str
    nombre: str
    marca: str
    categoria: List[str]
    es_perecedero: bool = False
    es_por_peso: bool = False
    precio_unitario_base: float = Field(..., gt=0)
    unidad: str
    activo: bool = True


class ProductoUpdate(BaseModel):
    nombre: Optional[str] = None
    marca: Optional[str] = None
    categoria: Optional[List[str]] = None
    es_perecedero: Optional[bool] = None
    es_por_peso: Optional[bool] = None
    precio_unitario_base: Optional[float] = Field(None, gt=0)
    unidad: Optional[str] = None
    activo: Optional[bool] = None
