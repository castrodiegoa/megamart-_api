from pydantic import BaseModel
from typing import Any, Optional, Dict
from datetime import datetime


class StandardResponse(BaseModel):
    """Respuesta estándar para todas las APIs"""

    success: bool
    message: str
    data: Optional[Any] = None
    timestamp: datetime = datetime.now()
    errors: Optional[Dict[str, Any]] = None


class ErrorResponse(BaseModel):
    """Respuesta de error estándar"""

    success: bool = False
    message: str
    error_code: Optional[str] = None
    timestamp: datetime = datetime.now()
    details: Optional[Dict[str, Any]] = None


def success_response(message: str, data: Any = None) -> StandardResponse:
    """Crear respuesta exitosa"""
    return StandardResponse(success=True, message=message, data=data)


def error_response(
    message: str, error_code: str = None, details: Dict[str, Any] = None
) -> ErrorResponse:
    """Crear respuesta de error"""
    return ErrorResponse(
        success=False, message=message, error_code=error_code, details=details
    )


# Códigos de error comunes
class ErrorCodes:
    VALIDATION_ERROR = "VALIDATION_ERROR"
    NOT_FOUND = "NOT_FOUND"
    INSUFFICIENT_STOCK = "INSUFFICIENT_STOCK"
    INVALID_TRANSACTION = "INVALID_TRANSACTION"
    DATABASE_ERROR = "DATABASE_ERROR"
    AUTHENTICATION_ERROR = "AUTHENTICATION_ERROR"
    AUTHORIZATION_ERROR = "AUTHORIZATION_ERROR"
    BUSINESS_RULE_VIOLATION = "BUSINESS_RULE_VIOLATION"
