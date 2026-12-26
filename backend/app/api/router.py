from fastapi import APIRouter

from app.api import (
    assignments,
    auth,
    availability,
    brands,
    conflicts,
    coverage,
    dashboard,
    employees,
    holidays,
    leaves,
    operating_rules,
    pods,
    processes,
    reports,
    rosters,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(dashboard.router)
api_router.include_router(employees.router)
api_router.include_router(pods.router)
api_router.include_router(brands.router)
api_router.include_router(processes.router)
api_router.include_router(assignments.router)
api_router.include_router(operating_rules.router)
api_router.include_router(availability.router)
api_router.include_router(leaves.router)
api_router.include_router(holidays.router)
api_router.include_router(rosters.router)
api_router.include_router(coverage.router)
api_router.include_router(conflicts.router)
api_router.include_router(reports.router)
