import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from app.config import settings
from app.routers import auth, employees, training, research, approvals, reports, users, master_data

app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],  # frontend URL
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

os.makedirs("uploads", exist_ok=True)
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")

# Register all routers
app.include_router(auth.router,        prefix="/api/v1")
app.include_router(employees.router,   prefix="/api/v1")
app.include_router(training.router,    prefix="/api/v1")
app.include_router(research.router,    prefix="/api/v1")
app.include_router(approvals.router,   prefix="/api/v1")
app.include_router(reports.router,     prefix="/api/v1")
app.include_router(users.router,       prefix="/api/v1")
app.include_router(master_data.router, prefix="/api/v1")

@app.get("/api/health")
async def health():
    return {"status": "ok"}



if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)