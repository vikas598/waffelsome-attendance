from fastapi import APIRouter

router = APIRouter(tags=["system"])


@router.get("/health")
def health() -> dict[str, str]:
    # No database query on purpose: an uptime check must not wake Neon.
    return {"status": "ok"}
