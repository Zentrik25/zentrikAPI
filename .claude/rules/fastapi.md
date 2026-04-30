# FastAPI Conventions

## Route Definition

- Use `APIRouter(prefix="/...", tags=["..."])`
- All routes are async (`async def`)
- Dependencies injected via `Depends()` from `app/shared/api/deps.py`
- Response model set explicitly via `response_model=`

## Response Envelope

Every endpoint returns:

```python
from app.shared.api.responses import success_response, error_response

@router.get("/items")
async def list_items(db: AsyncSession = Depends(get_db)):
    items = await service.get_items(db)
    return success_response(data=items)
```

Envelope shape: `{"success": true, "data": ..., "error": null, "meta": {...}}`

## Error Handling

- Raise exceptions from `app/shared/kernel/exceptions.py`
- Global exception handlers in `app/bootstrap/exception_handlers.py` map them to envelopes
- Never return error dicts directly from route handlers

## Schemas

- Pydantic v2 with `model_config = ConfigDict(from_attributes=True)` for ORM mode
- Separate schemas: `CreateXRequest`, `UpdateXRequest`, `XResponse`, `XListResponse`
- Use `pydantic.BaseModel`, not `dataclasses`

## Validation

- Validate at the schema level with Pydantic validators
- Business rule validation in application services
- DB constraints as final safety net

## Conventions

- Route files: `api/router.py`
- Schema files: `api/schemas.py`
- One router per module
- Prefix matches module: `/auth`, `/tenants`, `/whatsapp`, `/agents`, etc.
