import httpx
from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse

router = APIRouter()

# Service registry: add entries here when new api-services are added.
# Format: prefix → internal base URL
SERVICE_MAP: dict[str, str] = {
    "example": "http://example-api-service:8001",
}


@router.api_route("/{service}/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
async def proxy(service: str, path: str, request: Request) -> Response:
    base_url = SERVICE_MAP.get(service)
    if base_url is None:
        return JSONResponse(status_code=404, content={"status": "error", "error": {"code": "NOT_FOUND", "message": f"Unknown service: {service}"}})

    url = f"{base_url}/{path}"
    body = await request.body()

    async with httpx.AsyncClient(timeout=30.0) as client:
        upstream = await client.request(
            method=request.method,
            url=url,
            headers={k: v for k, v in request.headers.items() if k.lower() not in ("host", "content-length")},
            params=request.query_params,
            content=body,
        )

    return Response(
        content=upstream.content,
        status_code=upstream.status_code,
        headers=dict(upstream.headers),
        media_type=upstream.headers.get("content-type"),
    )
