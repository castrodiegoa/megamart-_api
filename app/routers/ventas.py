from fastapi import APIRouter, HTTPException, status
from typing import Optional
from datetime import datetime
from bson import ObjectId
import uuid

from app.models.transaccion import (
    IniciarTransaccionRequest,
    AgregarProductoRequest,
    AplicarPromocionRequest,
    FinalizarVentaRequest,
    TransaccionResponse,
    Transaccion,
    SucursalInfo,
    ClienteInfo,
    ProductoTransaccion,
    EstadoTransaccion,
    MetodoPago,
)
from app.database.connection import (
    get_transacciones_collection,
    get_sucursales_collection,
    get_clientes_collection,
    get_inventario_collection,
    get_promociones_collection,
)

router = APIRouter(prefix="/api/ventas", tags=["ventas"])


@router.post("/iniciar-transaccion", response_model=TransaccionResponse)
async def iniciar_transaccion(request: IniciarTransaccionRequest):
    """Iniciar nueva transacción de venta"""
    try:
        transacciones_col = get_transacciones_collection()
        sucursales_col = get_sucursales_collection()
        clientes_col = get_clientes_collection()

        # Verificar que la sucursal existe
        sucursal = await sucursales_col.find_one({"_id": ObjectId(request.sucursal_id)})
        if not sucursal:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Sucursal no encontrada"
            )

        sucursal_info = SucursalInfo(
            _id=sucursal["_id"],
            nombre=sucursal["nombre"],
            ciudad=sucursal["ciudad"],
            direccion=sucursal["direccion"],
        )

        # Verificar cliente si se proporciona
        cliente_info = None
        if request.cliente_id:
            cliente = await clientes_col.find_one({"_id": ObjectId(request.cliente_id)})
            if not cliente:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Cliente no encontrado",
                )
            cliente_info = ClienteInfo(
                _id=cliente["_id"], cedula=cliente["cedula"], nombre=cliente["nombre"]
            )

        # Crear nueva transacción
        codigo_transaccion = (
            f"TXN-{datetime.now().strftime('%Y%m%d')}-{str(uuid.uuid4())[:8]}"
        )

        nueva_transaccion = Transaccion(
            codigo=codigo_transaccion,
            sucursal=sucursal_info,
            cliente=cliente_info,
            productos=[],
            total=0.0,
            metodo_pago=MetodoPago.efectivo,  # Default
            estado=EstadoTransaccion.pendiente,
            puntos_ganados=0,
            puntos_utilizados=0,
            creado_el=datetime.now(),
        )

        # Insertar en base de datos
        result = await transacciones_col.insert_one(
            nueva_transaccion.dict(by_alias=True)
        )
        nueva_transaccion.id = result.inserted_id

        return TransaccionResponse(
            success=True,
            message="Transacción iniciada exitosamente",
            transaccion=nueva_transaccion,
            total=0.0,
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error interno del servidor: {str(e)}",
        )


@router.post("/agregar-producto", response_model=TransaccionResponse)
async def agregar_producto(request: AgregarProductoRequest):
    """Agregar producto al carrito de la transacción"""
    try:
        transacciones_col = get_transacciones_collection()
        inventario_col = get_inventario_collection()

        # Verificar que la transacción existe y está pendiente
        transaccion = await transacciones_col.find_one(
            {"_id": ObjectId(request.transaccion_id), "estado": "pendiente"}
        )
        if not transaccion:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Transacción no encontrada o no está pendiente",
            )

        # Buscar producto en inventario
        inventario = await inventario_col.find_one(
            {
                "codigo_barras": request.codigo_barras,
                "sucursal._id": transaccion["sucursal"]["_id"],
                "estado": "disponible",
            }
        )

        if not inventario:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Producto no disponible en esta sucursal",
            )

        # Verificar stock disponible
        if inventario["stock_actual"] < request.cantidad:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Stock insuficiente. Disponible: {inventario['stock_actual']}",
            )

        # Crear producto para la transacción
        producto_transaccion = ProductoTransaccion(
            _id=inventario["producto"]["_id"],
            sku=inventario["producto"]["sku"],
            nombre=inventario["producto"]["nombre"],
            marca=inventario["producto"].get("marca", ""),
            unidad=inventario["producto"]["unidad"],
            cantidad=request.cantidad,
            precio_unitario=inventario["producto"]["precio_unitario"],
            total=request.cantidad * inventario["producto"]["precio_unitario"],
        )

        # Actualizar transacción agregando el producto
        await transacciones_col.update_one(
            {"_id": ObjectId(request.transaccion_id)},
            {
                "$push": {"productos": producto_transaccion.dict(by_alias=True)},
                "$inc": {"total": producto_transaccion.total},
                "$set": {"actualizado_el": datetime.now()},
            },
        )

        # Reservar stock temporalmente (opcional: implementar sistema de reservas)
        await inventario_col.update_one(
            {
                "codigo_barras": request.codigo_barras,
                "sucursal._id": transaccion["sucursal"]["_id"],
            },
            {"$inc": {"stock_actual": -request.cantidad}},
        )

        # Obtener transacción actualizada
        transaccion_actualizada = await transacciones_col.find_one(
            {"_id": ObjectId(request.transaccion_id)}
        )

        return TransaccionResponse(
            success=True,
            message="Producto agregado exitosamente",
            total=transaccion_actualizada["total"],
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error interno del servidor: {str(e)}",
        )


@router.post("/aplicar-promocion", response_model=TransaccionResponse)
async def aplicar_promocion(request: AplicarPromocionRequest):
    """Validar y aplicar descuentos promocionales"""
    try:
        transacciones_col = get_transacciones_collection()
        promociones_col = get_promociones_collection()

        # Verificar que la transacción existe
        transaccion = await transacciones_col.find_one(
            {"_id": ObjectId(request.transaccion_id), "estado": "pendiente"}
        )
        if not transaccion:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Transacción no encontrada o no está pendiente",
            )

        # Buscar promoción válida
        promocion = await promociones_col.find_one(
            {
                "codigo": request.codigo_promocion,
                "activa": True,
                "fecha_inicio": {"$lte": datetime.now()},
                "fecha_fin": {"$gte": datetime.now()},
            }
        )

        if not promocion:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Promoción no válida o expirada",
            )

        # Calcular descuento (lógica simplificada)
        descuento = 0.0
        total_actual = transaccion["total"]

        if promocion["tipo"] == "porcentaje":
            descuento = total_actual * (promocion["valor"] / 100)
        elif promocion["tipo"] == "monto_fijo":
            descuento = min(promocion["valor"], total_actual)

        nuevo_total = max(0, total_actual - descuento)

        # Actualizar transacción con promoción aplicada
        await transacciones_col.update_one(
            {"_id": ObjectId(request.transaccion_id)},
            {
                "$set": {
                    "promocion_aplicada": {
                        "codigo": request.codigo_promocion,
                        "descuento": descuento,
                    },
                    "total": nuevo_total,
                    "actualizado_el": datetime.now(),
                }
            },
        )

        return TransaccionResponse(
            success=True,
            message=f"Promoción aplicada. Descuento: ${descuento:.2f}",
            total=nuevo_total,
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error interno del servidor: {str(e)}",
        )


@router.post("/finalizar", response_model=TransaccionResponse)
async def finalizar_venta(request: FinalizarVentaRequest):
    """Procesar pago y finalizar venta"""
    try:
        transacciones_col = get_transacciones_collection()
        clientes_col = get_clientes_collection()

        # Verificar que la transacción existe y está pendiente
        transaccion = await transacciones_col.find_one(
            {"_id": ObjectId(request.transaccion_id), "estado": "pendiente"}
        )
        if not transaccion:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Transacción no encontrada o no está pendiente",
            )

        # Validar puntos si se van a utilizar
        if request.puntos_utilizados > 0:
            if not transaccion.get("cliente"):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Debe tener cliente registrado para usar puntos",
                )

            cliente = await clientes_col.find_one(
                {"_id": transaccion["cliente"]["_id"]}
            )
            if cliente["puntos_actuales"] < request.puntos_utilizados:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Puntos insuficientes",
                )

        # Calcular puntos ganados (1 punto por cada $1000)
        puntos_ganados = int(transaccion["total"] / 1000)

        # Actualizar transacción como completada
        await transacciones_col.update_one(
            {"_id": ObjectId(request.transaccion_id)},
            {
                "$set": {
                    "metodo_pago": request.metodo_pago.value,
                    "estado": "completada",
                    "puntos_ganados": puntos_ganados,
                    "puntos_utilizados": request.puntos_utilizados,
                    "finalizado_el": datetime.now(),
                }
            },
        )

        # Actualizar puntos del cliente si existe
        if transaccion.get("cliente"):
            await clientes_col.update_one(
                {"_id": transaccion["cliente"]["_id"]},
                {
                    "$inc": {
                        "puntos_actuales": puntos_ganados - request.puntos_utilizados,
                        "puntos_totales": puntos_ganados,
                        "puntos_usados": request.puntos_utilizados,
                    }
                },
            )

        return TransaccionResponse(
            success=True,
            message="Venta finalizada exitosamente",
            total=transaccion["total"],
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error interno del servidor: {str(e)}",
        )
