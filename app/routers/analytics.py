from fastapi import APIRouter, HTTPException, status, Query
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
from bson import ObjectId
import asyncio

from app.database.connection import (
    get_transacciones_collection,
    get_inventario_collection,
    get_clientes_collection,
    get_productos_collection,
)

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get("/ventas/tiempo-real")
async def dashboard_ventas_tiempo_real(
    sucursal_id: Optional[str] = Query(None, description="ID de la sucursal")
):
    """Dashboard de ventas actuales - actualizado cada 5 minutos"""
    try:
        transacciones_col = get_transacciones_collection()

        # Fecha de hoy
        hoy = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)

        # Pipeline de agregación base
        pipeline = [{"$match": {"creado_el": {"$gte": hoy}, "estado": "completada"}}]

        # Filtrar por sucursal si se especifica
        if sucursal_id:
            pipeline[0]["$match"]["sucursal._id"] = ObjectId(sucursal_id)

        # Agregar facetas para diferentes métricas
        pipeline.append(
            {
                "$facet": {
                    "resumen_diario": [
                        {
                            "$group": {
                                "_id": None,
                                "total_ventas": {"$sum": "$total"},
                                "cantidad_transacciones": {"$sum": 1},
                                "ticket_promedio": {"$avg": "$total"},
                            }
                        }
                    ],
                    "ventas_por_hora": [
                        {
                            "$group": {
                                "_id": {"$hour": "$creado_el"},
                                "ventas": {"$sum": "$total"},
                                "transacciones": {"$sum": 1},
                            }
                        },
                        {"$sort": {"_id": 1}},
                    ],
                    "metodos_pago": [
                        {
                            "$group": {
                                "_id": "$metodo_pago",
                                "cantidad": {"$sum": 1},
                                "total": {"$sum": "$total"},
                            }
                        }
                    ],
                    "productos_vendidos": [
                        {"$unwind": "$productos"},
                        {
                            "$group": {
                                "_id": "$productos.sku",
                                "nombre": {"$first": "$productos.nombre"},
                                "cantidad_vendida": {"$sum": "$productos.cantidad"},
                                "ingresos": {"$sum": "$productos.total"},
                            }
                        },
                        {"$sort": {"cantidad_vendida": -1}},
                        {"$limit": 10},
                    ],
                }
            }
        )

        # Ejecutar agregación
        resultado = await transacciones_col.aggregate(pipeline).to_list(1)

        if not resultado:
            return {
                "timestamp": datetime.now().isoformat(),
                "resumen": {
                    "total_ventas": 0,
                    "cantidad_transacciones": 0,
                    "ticket_promedio": 0,
                },
                "ventas_por_hora": [],
                "metodos_pago": [],
                "top_productos": [],
            }

        data = resultado[0]

        # Procesar resumen
        resumen = (
            data["resumen_diario"][0]
            if data["resumen_diario"]
            else {"total_ventas": 0, "cantidad_transacciones": 0, "ticket_promedio": 0}
        )

        return {
            "timestamp": datetime.now().isoformat(),
            "resumen": {
                "total_ventas": resumen.get("total_ventas", 0),
                "cantidad_transacciones": resumen.get("cantidad_transacciones", 0),
                "ticket_promedio": round(resumen.get("ticket_promedio", 0), 2),
            },
            "ventas_por_hora": data["ventas_por_hora"],
            "metodos_pago": data["metodos_pago"],
            "top_productos": data["productos_vendidos"],
        }

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error interno del servidor: {str(e)}",
        )


@router.get("/productos/trending")
async def productos_trending():
    """Productos más vendidos hoy"""
    try:
        transacciones_col = get_transacciones_collection()

        # Fecha de hoy
        hoy = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)

        pipeline = [
            {"$match": {"creado_el": {"$gte": hoy}, "estado": "completada"}},
            {"$unwind": "$productos"},
            {
                "$group": {
                    "_id": "$productos.sku",
                    "nombre": {"$first": "$productos.nombre"},
                    "marca": {"$first": "$productos.marca"},
                    "cantidad_vendida": {"$sum": "$productos.cantidad"},
                    "ingresos_generados": {"$sum": "$productos.total"},
                    "precio_promedio": {"$avg": "$productos.precio_unitario"},
                    "transacciones": {"$sum": 1},
                }
            },
            {
                "$addFields": {
                    "tendencia_score": {
                        "$multiply": [
                            {"$log": {"$add": ["$cantidad_vendida", 1]}},
                            {"$log": {"$add": ["$transacciones", 1]}},
                        ]
                    }
                }
            },
            {"$sort": {"tendencia_score": -1}},
            {"$limit": 20},
        ]

        productos_trending = await transacciones_col.aggregate(pipeline).to_list(20)

        return {
            "timestamp": datetime.now().isoformat(),
            "productos_trending": [
                {
                    "sku": producto["_id"],
                    "nombre": producto["nombre"],
                    "marca": producto.get("marca", ""),
                    "cantidad_vendida": producto["cantidad_vendida"],
                    "ingresos_generados": round(producto["ingresos_generados"], 2),
                    "precio_promedio": round(producto["precio_promedio"], 2),
                    "numero_transacciones": producto["transacciones"],
                    "score_tendencia": round(producto["tendencia_score"], 2),
                }
                for producto in productos_trending
            ],
        }

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error interno del servidor: {str(e)}",
        )


@router.get("/prediccion-demanda/{producto_sku}")
async def prediccion_demanda(producto_sku: str):
    """Estimación de ventas para un producto específico"""
    try:
        transacciones_col = get_transacciones_collection()
        inventario_col = get_inventario_collection()

        # Obtener datos históricos de los últimos 30 días
        fecha_inicio = datetime.now() - timedelta(days=30)

        # Ventas históricas por día
        pipeline_historico = [
            {
                "$match": {
                    "creado_el": {"$gte": fecha_inicio},
                    "estado": "completada",
                    "productos.sku": producto_sku,
                }
            },
            {"$unwind": "$productos"},
            {"$match": {"productos.sku": producto_sku}},
            {
                "$group": {
                    "_id": {
                        "$dateToString": {"format": "%Y-%m-%d", "date": "$creado_el"}
                    },
                    "cantidad_vendida": {"$sum": "$productos.cantidad"},
                    "ingresos": {"$sum": "$productos.total"},
                }
            },
            {"$sort": {"_id": 1}},
        ]

        ventas_historicas = await transacciones_col.aggregate(
            pipeline_historico
        ).to_list(30)

        if not ventas_historicas:
            return {
                "producto_sku": producto_sku,
                "prediccion": {
                    "demanda_diaria_promedio": 0,
                    "demanda_semanal_estimada": 0,
                    "stock_recomendado": 0,
                    "dias_inventario_actual": 0,
                },
                "historico": [],
                "mensaje": "No hay datos históricos suficientes",
            }

        # Calcular métricas de predicción
        total_dias = len(ventas_historicas)
        total_vendido = sum(venta["cantidad_vendida"] for venta in ventas_historicas)
        demanda_diaria_promedio = total_vendido / total_dias if total_dias > 0 else 0
        demanda_semanal_estimada = demanda_diaria_promedio * 7

        # Obtener stock actual
        inventario = await inventario_col.find_one({"producto.sku": producto_sku})

        stock_actual = 0
        dias_inventario = 0
        if inventario:
            stock_actual = inventario["stock_actual"]
            if demanda_diaria_promedio > 0:
                dias_inventario = stock_actual / demanda_diaria_promedio

        # Calcular stock recomendado (14 días de inventario)
        stock_recomendado = max(demanda_diaria_promedio * 14, stock_actual * 1.2)

        # Detectar tendencias (últimos 7 días vs 7 días anteriores)
        ventas_recientes = (
            ventas_historicas[-7:] if len(ventas_historicas) >= 7 else ventas_historicas
        )
        ventas_anteriores = (
            ventas_historicas[-14:-7] if len(ventas_historicas) >= 14 else []
        )

        tendencia = "estable"
        if ventas_anteriores:
            promedio_reciente = sum(
                v["cantidad_vendida"] for v in ventas_recientes
            ) / len(ventas_recientes)
            promedio_anterior = sum(
                v["cantidad_vendida"] for v in ventas_anteriores
            ) / len(ventas_anteriores)

            if promedio_reciente > promedio_anterior * 1.2:
                tendencia = "creciente"
            elif promedio_reciente < promedio_anterior * 0.8:
                tendencia = "decreciente"

        return {
            "producto_sku": producto_sku,
            "timestamp": datetime.now().isoformat(),
            "prediccion": {
                "demanda_diaria_promedio": round(demanda_diaria_promedio, 2),
                "demanda_semanal_estimada": round(demanda_semanal_estimada, 2),
                "stock_actual": stock_actual,
                "stock_recomendado": round(stock_recomendado, 2),
                "dias_inventario_actual": round(dias_inventario, 1),
                "tendencia": tendencia,
            },
            "historico_30_dias": ventas_historicas,
            "periodo_analisis": {
                "fecha_inicio": fecha_inicio.isoformat(),
                "fecha_fin": datetime.now().isoformat(),
                "dias_analizados": total_dias,
            },
        }

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error interno del servidor: {str(e)}",
        )


@router.get("/cliente/{cliente_id}/recomendaciones")
async def recomendaciones_cliente(cliente_id: str):
    """Productos sugeridos para un cliente específico"""
    try:
        transacciones_col = get_transacciones_collection()
        productos_col = get_productos_collection()

        # Obtener historial de compras del cliente
        pipeline_historial = [
            {
                "$match": {
                    "cliente._id": ObjectId(cliente_id),
                    "estado": "completada",
                    "creado_el": {"$gte": datetime.now() - timedelta(days=90)},
                }
            },
            {"$unwind": "$productos"},
            {
                "$group": {
                    "_id": "$productos.sku",
                    "nombre": {"$first": "$productos.nombre"},
                    "categoria": {"$first": "$productos.categoria"},
                    "frecuencia_compra": {"$sum": 1},
                    "cantidad_total": {"$sum": "$productos.cantidad"},
                    "ultima_compra": {"$max": "$creado_el"},
                }
            },
            {"$sort": {"frecuencia_compra": -1}},
        ]

        historial_cliente = await transacciones_col.aggregate(
            pipeline_historial
        ).to_list(50)

        if not historial_cliente:
            # Cliente sin historial, devolver productos populares
            pipeline_populares = [
                {
                    "$match": {
                        "estado": "completada",
                        "creado_el": {"$gte": datetime.now() - timedelta(days=7)},
                    }
                },
                {"$unwind": "$productos"},
                {
                    "$group": {
                        "_id": "$productos.sku",
                        "nombre": {"$first": "$productos.nombre"},
                        "frecuencia": {"$sum": 1},
                    }
                },
                {"$sort": {"frecuencia": -1}},
                {"$limit": 10},
            ]

            productos_populares = await transacciones_col.aggregate(
                pipeline_populares
            ).to_list(10)

            return {
                "cliente_id": cliente_id,
                "timestamp": datetime.now().isoformat(),
                "tipo_recomendacion": "productos_populares",
                "recomendaciones": [
                    {
                        "sku": prod["_id"],
                        "nombre": prod["nombre"],
                        "razon": "Popular esta semana",
                        "score": prod["frecuencia"],
                    }
                    for prod in productos_populares
                ],
            }

        # Extraer categorías preferidas del cliente
        categorias_preferidas = {}
        for item in historial_cliente:
            if item.get("categoria"):
                for cat in item["categoria"]:
                    categorias_preferidas[cat] = (
                        categorias_preferidas.get(cat, 0) + item["frecuencia_compra"]
                    )

        # Obtener productos de categorías preferidas que el cliente no ha comprado
        skus_comprados = [item["_id"] for item in historial_cliente]

        pipeline_recomendaciones = [
            {
                "$match": {
                    "estado": "completada",
                    "creado_el": {"$gte": datetime.now() - timedelta(days=30)},
                }
            },
            {"$unwind": "$productos"},
            {"$match": {"productos.sku": {"$nin": skus_comprados}}},
            {
                "$group": {
                    "_id": "$productos.sku",
                    "nombre": {"$first": "$productos.nombre"},
                    "categoria": {"$first": "$productos.categoria"},
                    "popularidad": {"$sum": 1},
                }
            },
        ]

        productos_candidatos = await transacciones_col.aggregate(
            pipeline_recomendaciones
        ).to_list(100)

        # Calcular score de recomendación
        recomendaciones = []
        for producto in productos_candidatos:
            score = producto["popularidad"]
            razon = "Popular en general"

            # Bonus por categoría preferida
            if producto.get("categoria"):
                for cat in producto["categoria"]:
                    if cat in categorias_preferidas:
                        score += categorias_preferidas[cat] * 2
                        razon = f"Popular en categoría {cat}"

            recomendaciones.append(
                {
                    "sku": producto["_id"],
                    "nombre": producto["nombre"],
                    "razon": razon,
                    "score": score,
                    "categoria": producto.get("categoria", []),
                }
            )

        # Ordenar por score y tomar los top 10
        recomendaciones.sort(key=lambda x: x["score"], reverse=True)
        recomendaciones = recomendaciones[:10]

        return {
            "cliente_id": cliente_id,
            "timestamp": datetime.now().isoformat(),
            "tipo_recomendacion": "personalizada",
            "categorias_preferidas": categorias_preferidas,
            "productos_comprados_recientes": len(historial_cliente),
            "recomendaciones": recomendaciones,
        }

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error interno del servidor: {str(e)}",
        )
