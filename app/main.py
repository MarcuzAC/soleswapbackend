from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routes import auth, cart, orders, saved, sneakers, uploads, reviews

app = FastAPI(
    title="SoleSwap API",
    description="Backend API for the SoleSwap sneaker marketplace",
    version="0.3.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(sneakers.router)
app.include_router(cart.router)
app.include_router(saved.router)
app.include_router(orders.router)
app.include_router(uploads.router)
app.include_router(reviews.router)


@app.get("/")
async def root():
    return {
        "message": "Welcome to SoleSwap API",
        "status": "online",
        "version": "0.3.0",
    }


@app.get("/health")
async def health():
    return {"status": "ok", "platform": "supabase"}