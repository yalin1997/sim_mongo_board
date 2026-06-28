"""Jobs API router (service injected via dependencies)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from app.dependencies import get_job_service, resolve_actor
from app.models.job import JobListResponse, SchemaResponse, UpdateJobRequest
from app.services.job_service import JobService

router = APIRouter(prefix="/api", tags=["jobs"])


class FilterRequest(BaseModel):
    filter: dict = Field(default_factory=dict)
    page: int = Field(1, ge=1)
    page_size: int = Field(20, ge=1)


@router.get("/schema", response_model=SchemaResponse)
async def get_schema(service: JobService = Depends(get_job_service)) -> SchemaResponse:
    keys = await service.get_schema()
    return SchemaResponse(keys=keys, sample_size=service._settings.schema_sample_size)


@router.get("/jobs", response_model=JobListResponse)
async def list_jobs(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1),
    service: JobService = Depends(get_job_service),
) -> JobListResponse:
    return JobListResponse(**await service.list_jobs(page, page_size))


@router.get("/jobs/search", response_model=JobListResponse)
async def search_jobs(
    q: str = Query(..., min_length=1),
    field: str = Query("all"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1),
    service: JobService = Depends(get_job_service),
) -> JobListResponse:
    return JobListResponse(**await service.search_jobs(q, field, page, page_size))


@router.post("/jobs/filter", response_model=JobListResponse)
async def filter_jobs(
    body: FilterRequest,
    service: JobService = Depends(get_job_service),
) -> JobListResponse:
    return JobListResponse(**await service.filter_jobs(body.filter, body.page, body.page_size))


@router.get("/jobs/{job_id}")
async def get_job(
    job_id: str, service: JobService = Depends(get_job_service)
) -> dict:
    return await service.get_job(job_id)


@router.put("/jobs/{job_id}")
async def update_job(
    job_id: str,
    body: UpdateJobRequest,
    service: JobService = Depends(get_job_service),
    actor: str = Depends(resolve_actor),
) -> dict:
    return await service.update_job(
        job_id, body.patch, body.expected_version, actor
    )


@router.get("/jobs/{job_id}/audit")
async def job_audit(
    job_id: str,
    limit: int = Query(50, ge=1, le=500),
    service: JobService = Depends(get_job_service),
) -> list[dict]:
    return await service.get_history(job_id, limit)
