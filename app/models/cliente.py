from pydantic import BaseModel, Field, EmailStr
from typing import Optional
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


class Cliente(BaseModel):
    id: Optional[PyObjectId] = Field(default_factory=PyObjectId, alias="_id")
    cedula: str = Field(..., description="Cédula única del cliente")
    nombre: str = Field(..., description="Nombre completo del cliente")
    email: Optional[EmailStr] = Field(None, description="Email del cliente")
    telefono: Optional[str] = Field(None, description="Teléfono del cliente")
    puntos_totales: int = Field(default=0, ge=0, description="Total de puntos ganados")
    puntos_actuales: int = Field(default=0, ge=0, description="Puntos disponibles")
    puntos_usados: int = Field(default=0, ge=0, description="Puntos ya utilizados")
    creado_el: datetime = Field(default_factory=datetime.utcnow)
    actualizado_el: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        allow_population_by_field_name = True
        arbitrary_types_allowed = True
        json_encoders = {ObjectId: str, datetime: lambda v: v.isoformat()}
        schema_extra = {
            "example": {
                "cedula": "000123",
                "nombre": "María González",
                "email": "maria@example.com",
                "telefono": "3115556677",
                "puntos_totales": 1240,
                "puntos_actuales": 500,
                "puntos_usados": 740,
            }
        }


class ClienteCreate(BaseModel):
    cedula: str
    nombre: str
    email: Optional[EmailStr] = None
    telefono: Optional[str] = None


class ClienteUpdate(BaseModel):
    nombre: Optional[str] = None
    email: Optional[EmailStr] = None
    telefono: Optional[str] = None
