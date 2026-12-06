"""FastAPI application: routers, CORS, errors, SQL counter."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import auth
import counter
import problem
import realtime
import video_processing
import video_storage
from config import settings
from graphql_api import graphql_app
from logs import setup_logging
from routers import ai, certificates, courses, features, lessons, people, system, transcripts

setup_logging()

@asynccontextmanager
async def lifespan(application: FastAPI):
    async with realtime.lifespan(application), video_processing.lifespan():
        yield


docs_enabled = not settings.is_production  # SEC-11: no /docs, /redoc, /openapi.json in production
app = FastAPI(
    title="Course Catalog API",
    version="1.0.0",
    docs_url="/docs" if docs_enabled else None,
    redoc_url="/redoc" if docs_enabled else None,
    openapi_url="/openapi.json" if docs_enabled else None,
    lifespan=lifespan,
)
problem.install(app)
video_storage.remove_stale_uploads()
counter.install(app)

# SEC-08: an exact origin, no cookies, only the methods and headers the browser needs.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "Range"],
    expose_headers=["X-Total-Count", "X-SQL-Queries"],
    max_age=600,
)

app.include_router(system.router)
app.include_router(auth.router)
app.include_router(people.router)
app.include_router(courses.router)
app.include_router(lessons.router)
app.include_router(features.router)
app.include_router(ai.router)
app.include_router(transcripts.router)
app.include_router(certificates.router)
app.include_router(realtime.router)
app.include_router(graphql_app, prefix="/graphql", include_in_schema=False)
