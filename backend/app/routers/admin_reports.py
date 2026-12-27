from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response

from app.core.auth import AdminUser, SessionDep, require_admin
from app.schemas.payroll import (
    DashboardOut,
    FinalizeIn,
    Month,
    PayrollOut,
    PerformanceOut,
    ReopenIn,
)
from app.services import dashboard, finalize, payroll

router = APIRouter(prefix="/admin", tags=["reports"], dependencies=[Depends(require_admin)])

# This month when left out.
MonthQuery = Annotated[Month | None, Query()]


@router.get("/dashboard")
def overview(session: SessionDep, month: MonthQuery = None) -> DashboardOut:
    return dashboard.overview(session, payroll.month_of(session, month))


@router.get("/performance")
def performance(
    session: SessionDep,
    month: MonthQuery = None,
    outlet_id: int | None = None,
    sort: Literal["name", "overtime"] = "name",
) -> PerformanceOut:
    return dashboard.performance(
        session, payroll.month_of(session, month), outlet_id=outlet_id, sort=sort
    )


@router.get("/payroll")
def payroll_month(session: SessionDep, month: MonthQuery = None) -> PayrollOut:
    return dashboard.payroll_view(session, payroll.month_of(session, month))


@router.post("/payroll/finalize")
def finalize_month(body: FinalizeIn, admin: AdminUser, session: SessionDep) -> PayrollOut:
    month = payroll.month_of(session, body.month)
    finalize.finalize(session, actor_id=admin.id, month=month)
    return dashboard.payroll_view(session, month)


@router.post("/payroll/reopen")
def reopen_month(body: ReopenIn, admin: AdminUser, session: SessionDep) -> PayrollOut:
    month = payroll.month_of(session, body.month)
    finalize.reopen(session, actor_id=admin.id, month=month, reason=body.reason)
    return dashboard.payroll_view(session, month)


@router.get("/reports/monthly.csv", response_class=Response)
def monthly_csv(session: SessionDep, month: MonthQuery = None) -> Response:
    first = payroll.month_of(session, month)
    return Response(
        dashboard.monthly_csv(session, first),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="wafflesome-{first:%Y-%m}.csv"'
        },
    )
