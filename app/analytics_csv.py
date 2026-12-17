"""Spreadsheet-safe serialization for a campaign report."""

import csv
from datetime import datetime, timezone
from io import StringIO

from fastapi import Response

from app.schemas import BioAnalyticsOut, CampaignAnalyticsOut, SmartLinkAnalyticsOut


def _safe_cell(value: object) -> object:
    if isinstance(value, str) and (
        value.startswith(("\t", "\r", "\n"))
        or value.lstrip().startswith(("=", "+", "-", "@"))
    ):
        return "'" + value
    return value


def campaign_csv(report: CampaignAnalyticsOut, daily: list[tuple]) -> str:
    output = StringIO(newline="")
    writer = csv.writer(output)

    def row(*cells: object) -> None:
        writer.writerow(_safe_cell(cell) for cell in cells)

    row("# timezone", report.range.timezone)
    row("# generated_at", datetime.now(timezone.utc).isoformat())
    row("# campaign", report.campaign_name or "All campaigns")
    row("# date range", report.range.from_date, report.range.to_date)
    row("# bot filter", "Included" if report.include_bots else "Known bots excluded")
    row("# total clicks", report.total_clicks, report.definitions["total_clicks"])
    row("# retention", "Only retained events are included. Recent data may be incomplete.")
    row("# membership", report.definitions["campaign_membership"])
    row("# routing", report.definitions["success_estimate"])
    row("date", "link/page", "total_clicks", "unique_referrer_hosts", "top_source_app",
        "deep_link_success_estimate")
    for date, clicks, referrers, source, estimate in daily:
        row(date, report.campaign_name or "All campaigns", clicks, referrers, source, estimate)
    row()
    row("link_id", "short_code", "title", "campaign_id", "total_clicks")
    for link in report.links:
        row(link.id, link.short_code, link.title, link.campaign_id, link.clicks)
    return output.getvalue()


def report_csv(report: SmartLinkAnalyticsOut | BioAnalyticsOut, filename: str) -> Response:
    output = StringIO(newline="")
    writer = csv.writer(output)

    def row(*cells: object) -> None:
        writer.writerow(_safe_cell(cell) for cell in cells)

    row("# timezone", report.range.timezone)
    row("# generated_at", datetime.now(timezone.utc).isoformat())
    row("# date range", report.range.from_date, report.range.to_date)
    row("# bot filter", "Included" if report.include_bots else "Known bots excluded")
    if isinstance(report, BioAnalyticsOut):
        row("# page", report.username)
        row("date", "page_views", "block_clicks")
        for item in report.daily:
            row(item.date, item.page_views, item.block_clicks)
        row()
        row("block_id", "type", "title", "block_clicks")
        for block in report.blocks:
            row(block.id, block.type, block.title, block.clicks)
    else:
        row("date", "total_clicks", "app_routing_attempts")
        for item in report.daily:
            row(item.date, item.clicks, item.app_routing_attempts)

    return Response(
        output.getvalue(),
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )
