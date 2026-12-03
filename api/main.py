"""FastAPI application: routers, CORS, errors, SQL counter."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import auth
import counter
import problem
import video_storage
from config import settings
from graphql_api import graphql_app
from logs import setup_logging
from routers import courses, lessons, people, system

setup_logging()

docs_enabled = not settings.is_production  # SEC-11: no /docs, /redoc, /openapi.json in production
app = FastAPI(
    title="Course Catalog API",
    version="1.0.0",
    docs_url="/docs" if docs_enabled else None,
    redoc_url="/redoc" if docs_enabled else None,
    openapi_url="/openapi.json" if docs_enabled else None,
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
app.include_router(graphql_app, prefix="/graphql", include_in_schema=False)
