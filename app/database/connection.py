import os
from motor.motor_asyncio import AsyncIOMotorClient
from pymongo.server_api import ServerApi
import logging

# Configuración del logger
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DatabaseManager:
    client: AsyncIOMotorClient = None
    database = None


database_manager = DatabaseManager()

# URL de conexión a MongoDB (ajusta según tu configuración)
MONGODB_URL = os.getenv("MONGODB_URL", "mongodb://localhost:27017")
DATABASE_NAME = os.getenv("DATABASE_NAME", "megamart_db")


async def connect_to_mongo():
    """Establece conexión con MongoDB"""
    try:
        database_manager.client = AsyncIOMotorClient(
            MONGODB_URL, server_api=ServerApi("1")
        )
        database_manager.database = database_manager.client[DATABASE_NAME]

        # Verificar conexión
        await database_manager.client.admin.command("ping")
        logger.info("Conexión exitosa a MongoDB")

        # Crear índices necesarios
        await create_indexes()

    except Exception as e:
        logger.error(f"Error conectando a MongoDB: {e}")
        raise


async def close_mongo_connection():
    """Cierra la conexión con MongoDB"""
    if database_manager.client:
        database_manager.client.close()
        logger.info("Conexión a MongoDB cerrada")


async def create_indexes():
    """Crear índices para optimizar consultas"""
    try:
        db = database_manager.database

        # Índices para productos
        await db.productos.create_index("sku", unique=True)
        await db.productos.create_index("categoria")
        await db.productos.create_index("activo")

        # Índices para inventario
        await db.inventario.create_index("codigo_barras")
        await db.inventario.create_index([("sucursal._id", 1), ("codigo_barras", 1)])
        await db.inventario.create_index("fecha_vencimiento")
        await db.inventario.create_index("estado")

        # Índices para transacciones
        await db.transacciones.create_index("codigo", unique=True)
        await db.transacciones.create_index("sucursal._id")
        await db.transacciones.create_index("cliente._id")
        await db.transacciones.create_index("creado_el")
        await db.transacciones.create_index("estado")

        # Índices para clientes
        await db.clientes.create_index("cedula", unique=True)

        # Índices para sucursales
        await db.sucursales.create_index("nombre")
        await db.sucursales.create_index("ciudad")

        logger.info("Índices creados correctamente")

    except Exception as e:
        logger.error(f"Error creando índices: {e}")


def get_database():
    """Obtiene la instancia de la base de datos"""
    return database_manager.database


# Colecciones
def get_productos_collection():
    return get_database().productos


def get_sucursales_collection():
    return get_database().sucursales


def get_inventario_collection():
    return get_database().inventario


def get_transacciones_collection():
    return get_database().transacciones


def get_clientes_collection():
    return get_database().clientes


def get_promociones_collection():
    return get_database().promociones
