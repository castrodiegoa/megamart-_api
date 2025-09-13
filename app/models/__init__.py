# Importaciones de modelos para facilitar el uso
from .producto import Producto, ProductoCreate, ProductoUpdate
from .sucursal import Sucursal, SucursalCreate, SucursalUpdate
from .cliente import Cliente, ClienteCreate, ClienteUpdate
from .inventario import (
    Inventario,
    DisponibilidadResponse,
    TransferirStockRequest,
    AjusteStockRequest,
)
from .transaccion import (
    Transaccion,
    IniciarTransaccionRequest,
    AgregarProductoRequest,
    AplicarPromocionRequest,
    FinalizarVentaRequest,
    TransaccionResponse,
)

__all__ = [
    "Producto",
    "ProductoCreate",
    "ProductoUpdate",
    "Sucursal",
    "SucursalCreate",
    "SucursalUpdate",
    "Cliente",
    "ClienteCreate",
    "ClienteUpdate",
    "Inventario",
    "DisponibilidadResponse",
    "TransferirStockRequest",
    "AjusteStockRequest",
    "Transaccion",
    "IniciarTransaccionRequest",
    "AgregarProductoRequest",
    "AplicarPromocionRequest",
    "FinalizarVentaRequest",
    "TransaccionResponse",
]
