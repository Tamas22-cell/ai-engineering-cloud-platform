from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
import os
import json
from collections import defaultdict

import httpx
import structlog

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from core.database import get_db
from core.dependencies import get_current_user
from core.rbac import require_role
from core.token_accounting import configured_openai_rates

router = APIRouter(prefix="/finops", tags=["FinOps"])
logger = structlog.get_logger()


@router.get("/status")
async def get_finops_status():
    """Expose non-sensitive configuration status so the UI can explain coverage before sign-in."""
    pricing_configured = configured_openai_rates() is not None
    vercel_billing_configured = bool(
        os.getenv("VERCEL_ACCESS_TOKEN") and os.getenv("VERCEL_TEAM_ID")
    )
    return {
        "pricing_configured": pricing_configured,
        "pricing_model": "gpt-4.1-mini",
        "vercel_billing_configured": vercel_billing_configured,
        "render_billing_connected": False,
    }


@router.get("/cloud-billing")
async def get_cloud_billing(user=Depends(require_role("admin"))):
    """Fetch the last 30 days of Vercel FOCUS charges for admins only."""
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return await fetch_vercel_billing()


async def fetch_vercel_billing():
    token = os.getenv("VERCEL_ACCESS_TOKEN", "").strip()
    if token.lower().startswith("bearer "):
        token = token[7:].strip()
    team_id = os.getenv("VERCEL_TEAM_ID", "").strip()
    if not token or not team_id:
        raise HTTPException(status_code=503, detail="Vercel billing connection is not configured")

    now = datetime.now(timezone.utc)
    since = now - timedelta(days=30)
    params = {
        "from": since.isoformat().replace("+00:00", "Z"),
        "to": now.isoformat().replace("+00:00", "Z"),
        "teamId": team_id,
    }
    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            response = await client.get(
                "https://api.vercel.com/v1/billing/charges",
                params=params,
                headers={"Authorization": f"Bearer {token}", "Accept-Encoding": "gzip"},
            )
            if response.status_code == 404 and "costs_not_found" not in response.text.lower():
                for name, url in (
                    ("identity", "https://api.vercel.com/v2/user"),
                    ("team", f"https://api.vercel.com/v2/teams/{team_id}"),
                ):
                    try:
                        probe = await client.get(url, headers={"Authorization": f"Bearer {token}"}, timeout=4.0)
                        logger.info("vercel_billing_access_check", check=name, status=probe.status_code)
                    except httpx.HTTPError:
                        logger.warning("vercel_billing_access_check", check=name, status="unreachable")
            response.raise_for_status()
        totals = defaultdict(Decimal)
        daily = defaultdict(Decimal)
        services = defaultdict(Decimal)
        currencies = set()
        for line in response.text.splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            if not isinstance(row, dict) or row.get("BilledCost") is None:
                raise ValueError("Unexpected Vercel billing record")
            amount = Decimal(str(row["BilledCost"]))
            if not amount.is_finite():
                raise ValueError("Invalid billed cost")
            currency = str(row.get("BillingCurrency") or "USD")
            day = str(row.get("ChargePeriodStart") or row.get("BillingPeriodStart") or "")[:10] or "unknown"
            service = str(row.get("ServiceName") or row.get("ServiceCategory") or "Other")[:100]
            totals[currency] += amount
            daily[(day, currency)] += amount
            services[(service, currency)] += amount
            currencies.add(currency)
        return {
            "provider": "vercel",
            "window_days": 30,
            "from": params["from"],
            "to": params["to"],
            "totals": [{"currency": currency, "billed_cost": str(totals[currency])} for currency in sorted(currencies)],
            "daily": [{"date": day, "currency": currency, "billed_cost": str(amount)} for (day, currency), amount in sorted(daily.items())],
            "services": [{"service": service, "currency": currency, "billed_cost": str(amount)} for (service, currency), amount in sorted(services.items())],
            "render_billing": "not_available_via_connected_api",
        }
    except httpx.HTTPStatusError as exc:
        try:
            payload = exc.response.json()
        except ValueError:
            payload = {}
        error = payload.get("error", payload) if isinstance(payload, dict) else {}
        error = error if isinstance(error, dict) else {}
        error_code = str(error.get("code", "")).strip().lower()
        error_message = str(error.get("message", exc.response.text)).strip().lower().rstrip(".")
        if exc.response.status_code == 404 and (
            error_code == "costs_not_found"
            or error_message in {"costs not found", "costs_not_found"}
        ):
            return {
                "provider": "vercel",
                "status": "no_charges_returned",
                "window_days": 30,
                "from": params["from"],
                "to": params["to"],
                "totals": [],
                "daily": [],
                "services": [],
                "render_billing": "not_available_via_connected_api",
            }
        if exc.response.status_code == 404:
            logger.info("vercel_focus_billing_unavailable", reason="upstream_404")
            return {
                "provider": "vercel",
                "status": "billing_api_unavailable",
                "window_days": 30,
                "from": params["from"],
                "to": params["to"],
                "totals": [],
                "daily": [],
                "services": [],
                "render_billing": "not_available_via_connected_api",
            }
        upstream_status = exc.response.status_code
        logger.warning(
            "vercel_billing_request_failed",
            upstream_status=upstream_status,
            upstream_code=error_code if error_code in {"not_found", "team_not_found", "forbidden", "unauthorized", "invalid_token"} else "unknown",
        )
        code = {
            401: "vercel_token_invalid",
            403: "vercel_billing_forbidden",
            404: "vercel_billing_not_found",
            429: "vercel_rate_limited",
        }.get(upstream_status, "vercel_billing_unavailable")
        raise HTTPException(status_code=502, detail={"code": code}) from exc
    except httpx.TimeoutException as exc:
        logger.warning("vercel_billing_timeout")
        raise HTTPException(status_code=504, detail={"code": "vercel_billing_timeout"}) from exc
    except (httpx.HTTPError, InvalidOperation, ValueError) as exc:
        logger.warning("vercel_billing_unreadable", error_type=type(exc).__name__)
        raise HTTPException(status_code=502, detail={"code": "vercel_billing_unreadable"}) from exc



@router.get("/render-billing")
async def list_render_billing_entries(user=Depends(require_role("admin")), db: AsyncSession = Depends(get_db)):
    """List manually recorded Render invoices for admins."""
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    rows = (await db.execute(text("""
        SELECT id::text AS id, period_start, amount::text AS amount, currency,
               invoice_number, note, created_at
        FROM render_billing_entries
        ORDER BY period_start DESC, created_at DESC
    """))).mappings().all()
    return [{
        "id": row["id"],
        "period": row["period_start"].strftime("%Y-%m"),
        "amount": row["amount"],
        "currency": row["currency"],
        "invoice_number": row["invoice_number"],
        "note": row["note"],
        "created_at": row["created_at"].isoformat(),
    } for row in rows]


@router.post("/render-billing")
async def add_render_billing_entry(request: Request, user=Depends(require_role("admin")), db: AsyncSession = Depends(get_db)):
    """Record a Render invoice total from the Render Dashboard."""
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    try:
        payload = await request.json()
        if not isinstance(payload, dict):
            raise ValueError("Expected JSON object")
        period = datetime.strptime(str(payload.get("period", "")), "%Y-%m").date()
        amount = Decimal(str(payload.get("amount", "")))
        currency = str(payload.get("currency", "USD")).upper()
        invoice_number = str(payload.get("invoice_number", "")).strip() or None
        note = str(payload.get("note", "")).strip() or None
        if not amount.is_finite() or amount < 0:
            raise ValueError("Amount must be a non-negative number")
        if currency not in {"USD", "EUR", "HUF"}:
            raise ValueError("Currency must be USD, EUR, or HUF")
        if invoice_number and len(invoice_number) > 100:
            raise ValueError("Invoice number is too long")
        if note and len(note) > 500:
            raise ValueError("Note is too long")
    except (ValueError, InvalidOperation, TypeError) as exc:
        raise HTTPException(status_code=422, detail="Enter a valid YYYY-MM period, amount, and supported currency") from exc

    row = (await db.execute(text("""
        INSERT INTO render_billing_entries
            (period_start, amount, currency, invoice_number, note, created_by)
        VALUES (:period_start, :amount, :currency, :invoice_number, :note, :created_by)
        RETURNING id::text AS id, period_start, amount::text AS amount, currency,
                  invoice_number, note, created_at
    """), {
        "period_start": period,
        "amount": amount,
        "currency": currency,
        "invoice_number": invoice_number,
        "note": note,
        "created_by": str(user.id),
    })).mappings().one()
    await db.commit()
    return {
        "id": row["id"],
        "period": row["period_start"].strftime("%Y-%m"),
        "amount": row["amount"],
        "currency": row["currency"],
        "invoice_number": row["invoice_number"],
        "note": row["note"],
        "created_at": row["created_at"].isoformat(),
    }


@router.delete("/render-billing/{entry_id}")
async def delete_render_billing_entry(entry_id: str, user=Depends(require_role("admin")), db: AsyncSession = Depends(get_db)):
    """Delete a manually recorded Render invoice."""
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    try:
        result = await db.execute(
            text("DELETE FROM render_billing_entries WHERE id = CAST(:entry_id AS UUID)"),
            {"entry_id": entry_id},
        )
        await db.commit()
    except Exception as exc:
        await db.rollback()
        raise HTTPException(status_code=422, detail="Invalid Render invoice entry ID") from exc
    if result.rowcount == 0:
        raise HTTPException(status_code=404, detail="Render invoice entry not found")
    return {"deleted": True, "id": entry_id}

@router.get("/usage")
async def get_usage(user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """Return the authenticated user's measured RAG completion usage for 30 days."""
    since = datetime.now(timezone.utc) - timedelta(days=30)
    try:
        summary = (await db.execute(text("""
            SELECT COUNT(*) AS requests,
                   COALESCE(SUM(input_tokens), 0) AS input_tokens,
                   COALESCE(SUM(output_tokens), 0) AS output_tokens,
                   COALESCE(SUM(estimated_cost_usd), 0) AS priced_cost_usd,
                   COUNT(estimated_cost_usd) AS priced_requests
            FROM llm_usage_events
            WHERE user_id = :user_id AND created_at >= :since
        """), {"user_id": str(user.id), "since": since})).mappings().one()
        daily = (await db.execute(text("""
            SELECT CAST(created_at AT TIME ZONE 'UTC' AS DATE) AS day,
                   COUNT(*) AS requests,
                   COALESCE(SUM(CAST(input_tokens AS BIGINT) + CAST(output_tokens AS BIGINT)), 0) AS tokens,
                   COALESCE(SUM(estimated_cost_usd), 0) AS priced_cost_usd,
                   COUNT(estimated_cost_usd) AS priced_requests
            FROM llm_usage_events
            WHERE user_id = :user_id AND created_at >= :since
            GROUP BY CAST(created_at AT TIME ZONE 'UTC' AS DATE)
            ORDER BY day DESC
        """), {"user_id": str(user.id), "since": since})).mappings().all()
        return {
            "window_days": 30,
            "source": "measured_rag_completion_usage",
            "requests": int(summary["requests"]),
            "input_tokens": int(summary["input_tokens"]),
            "output_tokens": int(summary["output_tokens"]),
            "total_tokens": int(summary["input_tokens"] + summary["output_tokens"]),
            "priced_requests": int(summary["priced_requests"]),
            "estimated_cost_usd": str(Decimal(summary["priced_cost_usd"])),
            "daily": [{
                "date": row["day"].isoformat(),
                "requests": int(row["requests"]),
                "tokens": int(row["tokens"]),
                "priced_requests": int(row["priced_requests"]),
                "estimated_cost_usd": str(Decimal(row["priced_cost_usd"])),
            } for row in daily],
            "note": "Measured single-agent and multi-agent RAG answer-generation tokens only. Embeddings and provider invoices are shown separately in the admin cloud-billing view. Costs cover only priced requests; missing prices or token measurements are not evidence of zero cost. Historical provider labels may reflect the earlier OpenAI-only accounting implementation.",
        }
    except Exception as exc:
        await db.rollback()
        raise HTTPException(status_code=503, detail="FinOps usage data unavailable") from exc
