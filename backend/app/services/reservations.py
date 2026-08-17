from datetime import datetime
from decimal import Decimal
from typing import Dict, Any, List

# Matches reservations.total_amount NUMERIC(10, 3); the third decimal is
# deliberate sub-cent precision, so totals are reported at the same scale.
AMOUNT_SCALE = Decimal('0.001')

async def calculate_monthly_revenue(property_id: str, tenant_id: str, month: int, year: int) -> Dict[str, Any]:
    """
    Calculates revenue for a specific month, in the property's own timezone.

    A month boundary is a local-time concept: a booking checking in at
    2024-03-01 00:30 Paris is March revenue to the client, even though it is
    2024-02-29 23:30 UTC. Bucketing on raw UTC timestamps moves those bookings
    into the wrong month, so the comparison is done after converting each
    check-in to the property's local time.
    """
    start_date = datetime(year, month, 1)
    if month < 12:
        end_date = datetime(year, month + 1, 1)
    else:
        end_date = datetime(year + 1, 1, 1)

    from app.core.database_pool import db_pool
    from sqlalchemy import text

    await db_pool.initialize()

    if not db_pool.session_factory:
        raise RuntimeError("Database pool not available")

    async with db_pool.get_session() as session:
        # `AT TIME ZONE p.timezone` renders each UTC check-in as local wall time
        # for that property, so the naive month bounds below compare
        # like-for-like and DST shifts are handled by Postgres.
        query = text("""
            SELECT
                COALESCE(SUM(r.total_amount), 0) AS total_revenue,
                COUNT(*) AS reservation_count
            FROM reservations r
            JOIN properties p
              ON p.id = r.property_id
             AND p.tenant_id = r.tenant_id
            WHERE r.property_id = :property_id
              AND r.tenant_id = :tenant_id
              AND (r.check_in_date AT TIME ZONE p.timezone) >= :start_date
              AND (r.check_in_date AT TIME ZONE p.timezone) < :end_date
        """)

        result = await session.execute(query, {
            "property_id": property_id,
            "tenant_id": tenant_id,
            "start_date": start_date,
            "end_date": end_date,
        })
        row = result.fetchone()

    return {
        "property_id": property_id,
        "tenant_id": tenant_id,
        "month": month,
        "year": year,
        # Kept as a string so the exact scale survives to the caller, and
        # normalised so an empty month reads "0.000" rather than "0".
        "total": str(Decimal(str(row.total_revenue)).quantize(AMOUNT_SCALE)),
        "currency": "USD",
        "count": row.reservation_count,
    }

async def calculate_total_revenue(property_id: str, tenant_id: str) -> Dict[str, Any]:
    """
    Aggregates revenue from database.
    """
    from app.core.database_pool import db_pool
    from sqlalchemy import text

    await db_pool.initialize()

    # A financial figure that cannot be computed must surface as an error.
    # Substituting placeholder revenue here previously let a misconfigured
    # connection pool masquerade as a working dashboard.
    if not db_pool.session_factory:
        raise RuntimeError("Database pool not available")

    async with db_pool.get_session() as session:
        query = text("""
            SELECT
                COALESCE(SUM(total_amount), 0) AS total_revenue,
                COUNT(*) AS reservation_count
            FROM reservations
            WHERE property_id = :property_id AND tenant_id = :tenant_id
        """)

        result = await session.execute(query, {
            "property_id": property_id,
            "tenant_id": tenant_id
        })
        row = result.fetchone()

    return {
        "property_id": property_id,
        "tenant_id": tenant_id,
        "total": str(Decimal(str(row.total_revenue)).quantize(AMOUNT_SCALE)),
        "currency": "USD",
        "count": row.reservation_count
    }
