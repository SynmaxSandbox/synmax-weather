"""
Models endpoints - ML model management and execution.
"""

from typing import Optional, List
from datetime import datetime
from fastapi import APIRouter, Query, HTTPException, BackgroundTasks
import uuid

router = APIRouter()


# In-memory store for demo (would be database in production)
_runs = {}


@router.get("/")
async def list_models(
    model_type: Optional[str] = Query(None, enum=["earth2sim", "statistical", "ml"]),
):
    """List available weather forecasting models."""
    models = [
        {
            "id": "fourcastnet",
            "name": "FourCastNet",
            "type": "earth2sim",
            "description": "NVIDIA's global weather forecasting model",
            "variables": ["temperature", "humidity", "wind", "pressure"],
            "resolution": "0.25 degrees",
        },
        {
            "id": "graphcast",
            "name": "GraphCast",
            "type": "earth2sim",
            "description": "Google DeepMind's graph neural network model",
            "variables": ["temperature", "humidity", "wind", "pressure", "precipitation"],
            "resolution": "0.25 degrees",
        },
        {
            "id": "pangu",
            "name": "Pangu-Weather",
            "type": "earth2sim",
            "description": "Huawei's transformer-based model",
            "variables": ["temperature", "humidity", "wind", "pressure"],
            "resolution": "0.25 degrees",
        },
    ]

    if model_type:
        models = [m for m in models if m["type"] == model_type]

    return {"models": models, "count": len(models)}


@router.get("/{model_id}")
async def get_model(model_id: str):
    """Get details for a specific model."""
    # TODO: Fetch from database
    return {
        "model_id": model_id,
        "status": "available",
        "details": "Model details not yet implemented",
    }


@router.post("/runs")
async def create_run(
    model_id: str,
    start_date: datetime,
    forecast_hours: int = Query(default=24, ge=1, le=240),
    region_id: Optional[str] = None,
    variables: Optional[str] = None,
    background_tasks: BackgroundTasks = None,
):
    """
    Submit a new model run.

    The run will be queued and executed asynchronously.
    Returns a run_id to track the execution.
    """
    run_id = str(uuid.uuid4())

    run = {
        "run_id": run_id,
        "model_id": model_id,
        "start_date": start_date.isoformat(),
        "forecast_hours": forecast_hours,
        "region_id": region_id,
        "variables": variables.split(",") if variables else None,
        "status": "queued",
        "created_at": datetime.utcnow().isoformat(),
    }

    _runs[run_id] = run

    # TODO: Actually queue the run with Celery or similar
    # background_tasks.add_task(execute_model_run, run_id)

    return run


@router.get("/runs")
async def list_runs(
    model_id: Optional[str] = None,
    status: Optional[str] = Query(None, enum=["queued", "running", "completed", "failed"]),
    limit: int = Query(default=20, ge=1, le=100),
):
    """List recent model runs."""
    runs = list(_runs.values())

    if model_id:
        runs = [r for r in runs if r["model_id"] == model_id]
    if status:
        runs = [r for r in runs if r["status"] == status]

    return {"runs": runs[-limit:], "count": len(runs)}


@router.get("/runs/{run_id}")
async def get_run_status(run_id: str):
    """Get the status of a model run."""
    if run_id not in _runs:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")

    return _runs[run_id]


@router.get("/runs/{run_id}/results")
async def get_run_results(run_id: str):
    """Get the results of a completed model run."""
    if run_id not in _runs:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")

    run = _runs[run_id]
    if run["status"] != "completed":
        raise HTTPException(
            status_code=400,
            detail=f"Run {run_id} is not completed (status: {run['status']})",
        )

    return {
        "run_id": run_id,
        "results": None,
        "status": "not_implemented",
    }


@router.delete("/runs/{run_id}")
async def cancel_run(run_id: str):
    """Cancel a running or queued model run."""
    if run_id not in _runs:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")

    run = _runs[run_id]
    if run["status"] in ["completed", "failed", "cancelled"]:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot cancel run with status: {run['status']}",
        )

    run["status"] = "cancelled"
    return {"run_id": run_id, "status": "cancelled"}
