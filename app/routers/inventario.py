from fastapi import APIRouter, HTTPException, status, Query
from typing import List, Optional
from datetime import datetime, date, timedelta
from bson import ObjectId

from app.models.inventario import (
    TransferirStockRequest,
    AjusteStockRequest,
    DisponibilidadResponse,
    ProductoVencimiento,
    TransferenciaResponse,
    SucursalInventario,
    ProductoInventario,
    EstadoInventario,
)
from app.database.connection import (
    get_inventario_collection,
    get_sucursales_collection,
    get_productos_collection,
)

router = APIRouter(prefix="/api/inventario", tags=["inventario"])


@router.get("/disponibilidad/{codigo}", response_model=DisponibilidadResponse)
async def verificar_disponibilidad(
    codigo: str,
    sucursal_id: Optional[str] = Query(None, description="ID de la sucursal"),
):
    """Verificar stock en tiempo real de un producto"""
    try:
        inventario_col = get_inventario_collection()

        # Construir filtro de búsqueda
        filtro = {"codigo_barras": codigo}
        if sucursal_id:
            filtro["sucursal._id"] = ObjectId(sucursal_id)

        # Buscar en inventario
        inventario = await inventario_col.find_one(filtro)

        if not inventario:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Producto no encontrado en inventario",
            )

        # Calcular días para vencer si es perecedero
        dias_para_vencer = None
        if inventario.get("fecha_vencimiento"):
            fecha_venc = inventario["fecha_vencimiento"]
            if isinstance(fecha_venc, str):
                fecha_venc = datetime.strptime(fecha_venc, "%Y-%m-%d").date()
            dias_para_vencer = (fecha_venc - date.today()).days

        # Construir respuesta
        sucursal_info = SucursalInventario(
            _id=inventario["sucursal"]["_id"], nombre=inventario["sucursal"]["nombre"]
        )

        producto_info = ProductoInventario(
            _id=inventario["producto"]["_id"],
            sku=inventario["producto"]["sku"],
            nombre=inventario["producto"]["nombre"],
            categoria=inventario["producto"]["categoria"],
            es_por_peso=inventario["producto"]["es_por_peso"],
            precio_unitario=inventario["producto"]["precio_unitario"],
            unidad=inventario["producto"]["unidad"],
            activo=inventario["producto"]["activo"],
        )

        return DisponibilidadResponse(
            codigo_barras=codigo,
            producto=producto_info,
            sucursal=sucursal_info,
            stock_disponible=inventario["stock_actual"],
            estado=EstadoInventario(inventario["estado"]),
            precio_actual=inventario["producto"]["precio_unitario"],
            promociones_activas=inventario.get("promociones", []),
            fecha_vencimiento=inventario.get("fecha_vencimiento"),
            dias_para_vencer=dias_para_vencer,
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error interno del servidor: {str(e)}",
        )


@router.post("/transferir", response_model=TransferenciaResponse)
async def transferir_stock(request: TransferirStockRequest):
    """Transferir stock entre sucursales"""
    try:
        inventario_col = get_inventario_collection()
        sucursales_col = get_sucursales_collection()

        # Verificar que las sucursales existen
        sucursal_origen = await sucursales_col.find_one(
            {"_id": ObjectId(request.sucursal_origen_id)}
        )
        sucursal_destino = await sucursales_col.find_one(
            {"_id": ObjectId(request.sucursal_destino_id)}
        )

        if not sucursal_origen or not sucursal_destino:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Una o ambas sucursales no existen",
            )

        # Verificar stock disponible en sucursal origen
        inventario_origen = await inventario_col.find_one(
            {
                "codigo_barras": request.codigo_barras,
                "sucursal._id": ObjectId(request.sucursal_origen_id),
            }
        )

        if not inventario_origen:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Producto no encontrado en sucursal origen",
            )

        if inventario_origen["stock_actual"] < request.cantidad:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Stock insuficiente. Disponible: {inventario_origen['stock_actual']}",
            )

        # Verificar o crear inventario en sucursal destino
        inventario_destino = await inventario_col.find_one(
            {
                "codigo_barras": request.codigo_barras,
                "sucursal._id": ObjectId(request.sucursal_destino_id),
            }
        )

        # Generar ID de transferencia
        transferencia_id = f"TRANS-{datetime.now().strftime('%Y%m%d%H%M%S')}"

        # Realizar transferencia
        # Reducir stock en origen
        await inventario_col.update_one(
            {
                "codigo_barras": request.codigo_barras,
                "sucursal._id": ObjectId(request.sucursal_origen_id),
            },
            {
                "$inc": {"stock_actual": -request.cantidad},
                "$set": {"actualizado_el": datetime.now()},
            },
        )

        if inventario_destino:
            # Aumentar stock en destino existente
            await inventario_col.update_one(
                {
                    "codigo_barras": request.codigo_barras,
                    "sucursal._id": ObjectId(request.sucursal_destino_id),
                },
                {
                    "$inc": {"stock_actual": request.cantidad},
                    "$set": {"actualizado_el": datetime.now()},
                },
            )
        else:
            # Crear nuevo inventario en destino
            nuevo_inventario = {
                **inventario_origen,
                "_id": ObjectId(),
                "sucursal": {
                    "_id": ObjectId(request.sucursal_destino_id),
                    "nombre": sucursal_destino["nombre"],
                },
                "stock_actual": request.cantidad,
                "ventas_ultimos_30_dias": 0,
                "creado_el": datetime.now(),
                "actualizado_el": datetime.now(),
            }
            await inventario_col.insert_one(nuevo_inventario)

        # Obtener stocks finales
        inventario_origen_final = await inventario_col.find_one(
            {
                "codigo_barras": request.codigo_barras,
                "sucursal._id": ObjectId(request.sucursal_origen_id),
            }
        )

        inventario_destino_final = await inventario_col.find_one(
            {
                "codigo_barras": request.codigo_barras,
                "sucursal._id": ObjectId(request.sucursal_destino_id),
            }
        )

        return TransferenciaResponse(
            success=True,
            message=f"Transferencia completada exitosamente",
            transferencia_id=transferencia_id,
            stock_origen_final=inventario_origen_final["stock_actual"],
            stock_destino_final=inventario_destino_final["stock_actual"],
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error interno del servidor: {str(e)}",
        )


@router.get("/perecederos/vencimientos", response_model=List[ProductoVencimiento])
async def productos_proximos_vencer(
    dias: int = Query(7, description="Días hacia adelante para buscar vencimientos"),
    sucursal_id: Optional[str] = Query(None, description="ID de la sucursal"),
):
    """Obtener productos próximos a vencer"""
    try:
        inventario_col = get_inventario_collection()

        # Calcular fecha límite
        fecha_limite = date.today() + timedelta(days=dias)

        # Construir filtro
        filtro = {
            "producto.es_perecedero": True,
            "fecha_vencimiento": {"$lte": fecha_limite, "$gte": date.today()},
            "stock_actual": {"$gt": 0},
        }

        if sucursal_id:
            filtro["sucursal._id"] = ObjectId(sucursal_id)

        # Buscar productos próximos a vencer
        cursor = inventario_col.find(filtro).sort("fecha_vencimiento", 1)
        productos_vencimiento = []

        async for inventario in cursor:
            fecha_venc = inventario["fecha_vencimiento"]
            if isinstance(fecha_venc, str):
                fecha_venc = datetime.strptime(fecha_venc, "%Y-%m-%d").date()

            dias_para_vencer = (fecha_venc - date.today()).days
            valor_inventario = (
                inventario["stock_actual"] * inventario["producto"]["precio_unitario"]
            )

            producto_vencimiento = ProductoVencimiento(
                codigo_barras=inventario["codigo_barras"],
                producto_nombre=inventario["producto"]["nombre"],
                sucursal_nombre=inventario["sucursal"]["nombre"],
                stock_actual=inventario["stock_actual"],
                fecha_vencimiento=fecha_venc,
                dias_para_vencer=dias_para_vencer,
                valor_inventario=valor_inventario,
            )

            productos_vencimiento.append(producto_vencimiento)

        return productos_vencimiento

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error interno del servidor: {str(e)}",
        )


@router.put("/ajuste-stock")
async def ajustar_stock(request: AjusteStockRequest):
    """Ajustar inventario por pérdidas/mermas"""
    try:
        inventario_col = get_inventario_collection()

        # Verificar que el inventario existe
        inventario = await inventario_col.find_one(
            {
                "codigo_barras": request.codigo_barras,
                "sucursal._id": ObjectId(request.sucursal_id),
            }
        )

        if not inventario:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Producto no encontrado en esta sucursal",
            )

        # Validar que el ajuste no resulte en stock negativo
        nuevo_stock = inventario["stock_actual"] + request.cantidad_ajuste
        if nuevo_stock < 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="El ajuste resultaría en stock negativo",
            )

        # Realizar ajuste
        await inventario_col.update_one(
            {
                "codigo_barras": request.codigo_barras,
                "sucursal._id": ObjectId(request.sucursal_id),
            },
            {
                "$inc": {"stock_actual": request.cantidad_ajuste},
                "$set": {"actualizado_el": datetime.now()},
                "$push": {
                    "historial_ajustes": {
                        "fecha": datetime.now(),
                        "cantidad_ajuste": request.cantidad_ajuste,
                        "motivo": request.motivo,
                        "tipo": request.tipo_ajuste,
                        "stock_anterior": inventario["stock_actual"],
                        "stock_nuevo": nuevo_stock,
                    }
                },
            },
        )

        return {
            "success": True,
            "message": "Ajuste de stock realizado exitosamente",
            "stock_anterior": inventario["stock_actual"],
            "stock_nuevo": nuevo_stock,
            "cantidad_ajustada": request.cantidad_ajuste,
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error interno del servidor: {str(e)}",
        )
