from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import uvicorn
import logging
from contextlib import asynccontextmanager

# Imports locales
from app.database.connection import connect_to_mongo, close_mongo_connection
from app.routers import ventas, inventario, analytics
from app.utils.responses import error_response, ErrorCodes

# Configuración de logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


# Gestión del ciclo de vida de la aplicación
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    logger.info("Iniciando aplicación MegaMart API...")
    try:
        await connect_to_mongo()
        logger.info("Conexión a base de datos establecida")
    except Exception as e:
        logger.error(f"Error conectando a la base de datos: {e}")
        raise

    yield

    # Shutdown
    logger.info("Cerrando aplicación MegaMart API...")
    await close_mongo_connection()
    logger.info("Aplicación cerrada correctamente")


# Crear instancia de FastAPI
app = FastAPI(
    title="MegaMart API",
    description="API para Sistema de Ventas de Supermercado MegaMart",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# Configurar CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # En producción, especificar dominios específicos
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Manejador de excepciones global
@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    """Manejador personalizado para excepciones HTTP"""
    return JSONResponse(
        status_code=exc.status_code,
        content=error_response(
            message=exc.detail,
            error_code=f"HTTP_{exc.status_code}",
            details={"path": str(request.url)},
        ).dict(),
    )


@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    """Manejador para excepciones no controladas"""
    logger.error(f"Error no controlado: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content=error_response(
            message="Error interno del servidor",
            error_code=ErrorCodes.DATABASE_ERROR,
            details={"path": str(request.url)},
        ).dict(),
    )


# Incluir routers
app.include_router(ventas.router)
app.include_router(inventario.router)
app.include_router(analytics.router)


# Endpoint de salud
@app.get("/health", tags=["health"])
async def health_check():
    """Verificar estado de la aplicación"""
    return {
        "status": "healthy",
        "service": "MegaMart API",
        "version": "1.0.0",
        "timestamp": "2024-01-01T00:00:00Z",
    }


# Endpoint de información
@app.get("/", tags=["info"])
async def root():
    """Información básica de la API"""
    return {
        "message": "Bienvenido a MegaMart API",
        "version": "1.0.0",
        "docs": "/docs",
        "redoc": "/redoc",
        "health": "/health",
    }


# Endpoint para verificar conexión a base de datos
@app.get("/db-status", tags=["health"])
async def database_status():
    """Verificar estado de conexión a la base de datos"""
    try:
        from app.database.connection import get_database

        db = get_database()

        # Hacer un ping simple
        await db.command("ping")

        return {
            "database_status": "connected",
            "database_name": db.name,
            "timestamp": "2024-01-01T00:00:00Z",
        }
    except Exception as e:
        logger.error(f"Error verificando base de datos: {e}")
        raise HTTPException(status_code=503, detail="Base de datos no disponible")


if __name__ == "__main__":
    uvicorn.run(
        "app.main:app", host="0.0.0.0", port=8000, reload=True, log_level="info"
    )
