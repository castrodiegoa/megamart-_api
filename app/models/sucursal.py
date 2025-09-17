from pydantic import BaseModel, Field
from typing import Optional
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


class EstadoSucursal(str, Enum):
    activa = "activa"
    mantenimiento = "mantenimiento"
    cerrada_temporal = "cerrada_temporal"


class Sucursal(BaseModel):
    id: Optional[PyObjectId] = Field(default_factory=PyObjectId, alias="_id")
    nombre: str = Field(..., description="Nombre de la sucursal")
    ciudad: str = Field(..., description="Ciudad donde está ubicada")
    direccion: str = Field(..., description="Dirección completa")
    telefono: str = Field(..., description="Teléfono de la sucursal")
    gerente: str = Field(..., description="Nombre del gerente")
    estado: EstadoSucursal = EstadoSucursal.activa
    creado_el: datetime = Field(default_factory=datetime.utcnow)
    actualizado_el: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        allow_population_by_field_name = True
        arbitrary_types_allowed = True
        json_encoders = {ObjectId: str, datetime: lambda v: v.isoformat()}
        use_enum_values = True
        schema_extra = {
            "example": {
                "nombre": "Sucursal Centro",
                "ciudad": "Valledupar",
                "direccion": "Calle 123 #45-67",
                "telefono": "+57 123 4567890",
                "gerente": "Juan Perez",
                "estado": "activa",
            }
        }


class SucursalCreate(BaseModel):
    nombre: str
    ciudad: str
    direccion: str
    telefono: str
    gerente: str
    estado: EstadoSucursal = EstadoSucursal.activa


class SucursalUpdate(BaseModel):
    nombre: Optional[str] = None
    ciudad: Optional[str] = None
    direccion: Optional[str] = None
    telefono: Optional[str] = None
    gerente: Optional[str] = None
    estado: Optional[EstadoSucursal] = None
