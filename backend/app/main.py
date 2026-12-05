import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.db import Base, engine
from app import models
<<<<<<< Updated upstream
from app.routers import auth, conferences, papers, assignments, test_auth
=======
from app.routers import auth, conferences, papers, assignments, test_auth, chair_decisions, reviews
>>>>>>> Stashed changes


@asynccontextmanager
async def lifespan(app):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Paper CMS",
    lifespan=lifespan
)



app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "https://paper2podcast.vercel.app",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for r in (
    auth,
    conferences,
    papers,
    assignments,
<<<<<<< Updated upstream
    test_auth
=======
    test_auth,
    chair_decisions,
    reviews
>>>>>>> Stashed changes
):
    app.include_router(r.router)



@app.get("/health")
def health():
    return {
        "status": "ok"
    }
