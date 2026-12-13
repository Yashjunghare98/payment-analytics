import logging
import time
import os

from fastapi_offline import FastAPIOffline as FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.database import Base, engine
import app.models.models  # noqa: registers tables``
from app.api import auth, analytics, insights, ml, upload, smart, assistant

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("api")

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Digital Payment Transaction Analytics API",
    version="1.0.0",
    description="Spending analytics, insights, anomaly detection and forecasting.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"]
              + [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "").split(",") if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def log_requests(request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    log.info("%s %s -> %s (%.0f ms)", request.method, request.url.path,
             response.status_code, (time.perf_counter() - start) * 1000)
    return response


@app.get("/", tags=["Health"])
def health():
    return {"status": "ok", "service": "payment-analytics"}


for r in (auth.router, analytics.router, insights.router, ml.router, upload.router, smart.router, assistant.router):
    app.include_router(r)