import json

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool

from app.analysis.models import AnalysisError, AnalysisRequest, AnalysisResponse
from app.analysis.parser import AnalysisFailure
from app.analysis.worker import run_analysis

router = APIRouter(prefix="/api/analysis", tags=["Static SQL analysis"])


@router.post(
    "/sql",
    response_model=AnalysisResponse,
    responses={code: {"model": AnalysisError} for code in (413, 415, 422, 503, 504)},
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {"application/json": {"schema": AnalysisRequest.model_json_schema()}},
        }
    },
)
async def analyze_sql(request: Request):
    headers = {"Cache-Control": "no-store"}
    try:
        if (
            request.headers.get("content-type", "").split(";")[0].strip().lower()
            != "application/json"
        ):
            return JSONResponse(
                status_code=415,
                headers=headers,
                content={"code": "content_type", "message": "Use application/json."},
            )
        data = bytearray()
        async for chunk in request.stream():
            if len(data) + len(chunk) > 65536:
                return JSONResponse(
                    status_code=413,
                    headers=headers,
                    content={"code": "body_limit", "message": "Request body exceeds 65,536 bytes."},
                )
            data.extend(chunk)
        try:
            body = AnalysisRequest.model_validate(json.loads(data))
        except (ValueError, ValidationError, RecursionError):
            raise AnalysisFailure(
                "invalid_request",
                "Provide only a nonempty sql string of at most 32,000 characters.",
            ) from None
        result = await run_in_threadpool(run_analysis, body.sql)
        return JSONResponse(
            content=AnalysisResponse.model_validate(result).model_dump(), headers=headers
        )
    except AnalysisFailure as error:
        status = {"busy": 503, "timeout": 504, "input_limit": 413, "analysis_failed": 503}.get(
            error.code, 422
        )
        return JSONResponse(
            status_code=status,
            headers=headers,
            content=AnalysisError(code=error.code, message=error.message).model_dump(),
        )
