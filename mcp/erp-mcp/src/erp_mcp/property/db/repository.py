from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from typing import Any


@dataclass
class ListingRow:
    id: str
    number: str | None
    listing_type_eng: str | None
    scope_key: str
    payload_json: str
    synced_date: str


@dataclass
class DealRow:
    id: str
    number: str | None
    garden_id: str | None
    garden_name: str | None
    deal_time: str | None
    scope_key: str
    payload_json: str
    synced_date: str


@dataclass
class SyncLogRow:
    id: int | None
    biz_date: str
    scope_key: str
    listing_scope: str
    record_count: int
    page_count: int | None
    status: str
    started_at: str
    finished_at: str | None
    error_msg: str | None


class Repository:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def get_sync_log(
        self, biz_date: str, scope_key: str, listing_scope: str
    ) -> SyncLogRow | None:
        row = self._conn.execute(
            """
            SELECT id, biz_date, scope_key, listing_scope, record_count, page_count,
                   status, started_at, finished_at, error_msg
            FROM listing_sync_log
            WHERE biz_date = ? AND scope_key = ? AND listing_scope = ?
            """,
            (biz_date, scope_key, listing_scope),
        ).fetchone()
        if row is None:
            return None
        return _row_to_sync_log(row)

    def get_latest_sync_log(
        self, scope_key: str, listing_scope: str
    ) -> SyncLogRow | None:
        row = self._conn.execute(
            """
            SELECT id, biz_date, scope_key, listing_scope, record_count, page_count,
                   status, started_at, finished_at, error_msg
            FROM listing_sync_log
            WHERE scope_key = ? AND listing_scope = ?
            ORDER BY started_at DESC
            LIMIT 1
            """,
            (scope_key, listing_scope),
        ).fetchone()
        if row is None:
            return None
        return _row_to_sync_log(row)

    def upsert_sync_log(self, log: SyncLogRow) -> None:
        self._conn.execute(
            """
            INSERT INTO listing_sync_log (
                biz_date, scope_key, listing_scope, record_count, page_count,
                status, started_at, finished_at, error_msg
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(biz_date, scope_key, listing_scope) DO UPDATE SET
                record_count = excluded.record_count,
                page_count = excluded.page_count,
                status = excluded.status,
                started_at = excluded.started_at,
                finished_at = excluded.finished_at,
                error_msg = excluded.error_msg
            """,
            (
                log.biz_date,
                log.scope_key,
                log.listing_scope,
                log.record_count,
                log.page_count,
                log.status,
                log.started_at,
                log.finished_at,
                log.error_msg,
            ),
        )
        self._conn.commit()

    def upsert_listings_batch(
        self,
        items: list[dict[str, Any]],
        *,
        scope_key: str,
        synced_date: str,
    ) -> int:
        if not items:
            return 0
        sql = """
            INSERT INTO listing_cache (
                id, number, listing_type_eng, scope_key, payload_json, synced_date
            ) VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(id, scope_key) DO UPDATE SET
                number = excluded.number,
                listing_type_eng = excluded.listing_type_eng,
                payload_json = excluded.payload_json,
                synced_date = excluded.synced_date
        """
        rows = []
        for item in items:
            listing_id = str(item.get("id") or "")
            if not listing_id:
                continue
            rows.append(
                (
                    listing_id,
                    str(item.get("number") or "") or None,
                    str(item.get("listingTypeEng") or item.get("listingType") or "")
                    or None,
                    scope_key,
                    json.dumps(item, ensure_ascii=False),
                    synced_date,
                )
            )
        self._conn.executemany(sql, rows)
        self._conn.commit()
        return len(rows)

    def delete_listings_for_scope(self, scope_key: str, synced_date: str) -> None:
        self._conn.execute(
            "DELETE FROM listing_cache WHERE scope_key = ? AND synced_date = ?",
            (scope_key, synced_date),
        )
        self._conn.commit()

    def count_listings(self, scope_key: str, synced_date: str | None = None) -> int:
        if synced_date:
            row = self._conn.execute(
                "SELECT COUNT(*) AS c FROM listing_cache WHERE scope_key = ? AND synced_date = ?",
                (scope_key, synced_date),
            ).fetchone()
        else:
            row = self._conn.execute(
                "SELECT COUNT(*) AS c FROM listing_cache WHERE scope_key = ?",
                (scope_key,),
            ).fetchone()
        return int(row["c"]) if row else 0

    def get_listing_by_id(self, *, scope_key: str, listing_id: str) -> ListingRow | None:
        row = self._conn.execute(
            """
            SELECT id, number, listing_type_eng, scope_key, payload_json, synced_date
            FROM listing_cache
            WHERE scope_key = ? AND id = ?
            ORDER BY synced_date DESC
            LIMIT 1
            """,
            (scope_key, listing_id.strip()),
        ).fetchone()
        return _row_to_listing(row) if row else None

    def get_listing_by_number(
        self, *, scope_key: str, number: str, synced_date: str | None = None
    ) -> ListingRow | None:
        conditions = ["scope_key = ?", "UPPER(number) = UPPER(?)"]
        params: list[Any] = [scope_key, number.strip()]
        if synced_date:
            conditions.append("synced_date = ?")
            params.append(synced_date)
        where = " AND ".join(conditions)
        row = self._conn.execute(
            f"""
            SELECT id, number, listing_type_eng, scope_key, payload_json, synced_date
            FROM listing_cache
            WHERE {where}
            ORDER BY synced_date DESC
            LIMIT 1
            """,
            params,
        ).fetchone()
        return _row_to_listing(row) if row else None

    def search_listings(
        self,
        *,
        scope_key: str,
        synced_date: str,
        number: str | None = None,
        key_word: str | None = None,
        current_page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[ListingRow], int]:
        conditions = ["scope_key = ?", "synced_date = ?"]
        params: list[Any] = [scope_key, synced_date]
        if number:
            conditions.append("UPPER(number) = UPPER(?)")
            params.append(number.strip())
        elif key_word:
            kw = f"%{key_word.strip()}%"
            conditions.append(
                "(number LIKE ? OR payload_json LIKE ? OR listing_type_eng LIKE ?)"
            )
            params.extend([kw, kw, kw])

        where = " AND ".join(conditions)
        count_row = self._conn.execute(
            f"SELECT COUNT(*) AS c FROM listing_cache WHERE {where}",
            params,
        ).fetchone()
        total = int(count_row["c"]) if count_row else 0

        offset = max(current_page - 1, 0) * page_size
        rows = self._conn.execute(
            f"""
            SELECT id, number, listing_type_eng, scope_key, payload_json, synced_date
            FROM listing_cache
            WHERE {where}
            ORDER BY number
            LIMIT ? OFFSET ?
            """,
            [*params, page_size, offset],
        ).fetchall()
        return [_row_to_listing(r) for r in rows], total

    def upsert_deals_batch(
        self,
        items: list[dict[str, Any]],
        *,
        scope_key: str,
        synced_date: str,
    ) -> int:
        if not items:
            return 0
        sql = """
            INSERT INTO deal_cache (
                id, number, garden_id, garden_name, deal_time,
                scope_key, payload_json, synced_date
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id, scope_key) DO UPDATE SET
                number = excluded.number,
                garden_id = excluded.garden_id,
                garden_name = excluded.garden_name,
                deal_time = excluded.deal_time,
                payload_json = excluded.payload_json,
                synced_date = excluded.synced_date
        """
        rows = []
        for item in items:
            deal_id = str(item.get("id") or "")
            if not deal_id:
                continue
            rows.append(
                (
                    deal_id,
                    str(item.get("number") or "") or None,
                    str(item.get("gardenId") or "") or None,
                    str(item.get("gardenName") or "") or None,
                    str(item.get("dealTime") or "") or None,
                    scope_key,
                    json.dumps(item, ensure_ascii=False),
                    synced_date,
                )
            )
        if not rows:
            return 0
        self._conn.executemany(sql, rows)
        self._conn.commit()
        return len(rows)

    def delete_deals_for_scope(self, scope_key: str, synced_date: str) -> None:
        self._conn.execute(
            "DELETE FROM deal_cache WHERE scope_key = ? AND synced_date = ?",
            (scope_key, synced_date),
        )
        self._conn.commit()

    def count_deals(self, scope_key: str, synced_date: str | None = None) -> int:
        if synced_date:
            row = self._conn.execute(
                "SELECT COUNT(*) AS c FROM deal_cache WHERE scope_key = ? AND synced_date = ?",
                (scope_key, synced_date),
            ).fetchone()
        else:
            row = self._conn.execute(
                "SELECT COUNT(*) AS c FROM deal_cache WHERE scope_key = ?",
                (scope_key,),
            ).fetchone()
        return int(row["c"]) if row else 0

    def search_deals(
        self,
        *,
        scope_key: str,
        synced_date: str | None = None,
        garden_id: str | None = None,
        garden_name: str | None = None,
        key_word: str | None = None,
        deal_start_date: str | None = None,
        deal_end_date: str | None = None,
        current_page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[DealRow], int]:
        conditions = ["scope_key = ?"]
        params: list[Any] = [scope_key]
        if synced_date:
            conditions.append("synced_date = ?")
            params.append(synced_date)
        if garden_id:
            conditions.append("garden_id = ?")
            params.append(garden_id.strip())
        if garden_name:
            conditions.append("garden_name LIKE ?")
            params.append(f"%{garden_name.strip()}%")
        if key_word:
            kw = f"%{key_word.strip()}%"
            conditions.append(
                "(garden_name LIKE ? OR number LIKE ? OR payload_json LIKE ?)"
            )
            params.extend([kw, kw, kw])
        if deal_start_date:
            conditions.append("deal_time >= ?")
            params.append(deal_start_date.strip())
        if deal_end_date:
            # deal_time 形如 2026-09-03 00:00:00，用次日或日期前缀比较
            conditions.append("deal_time < ?")
            end = deal_end_date.strip()
            if len(end) == 10:
                end = end + " 23:59:59.999"
            params.append(end)

        where = " AND ".join(conditions)
        count_row = self._conn.execute(
            f"SELECT COUNT(*) AS c FROM deal_cache WHERE {where}",
            params,
        ).fetchone()
        total = int(count_row["c"]) if count_row else 0

        offset = max(current_page - 1, 0) * page_size
        rows = self._conn.execute(
            f"""
            SELECT id, number, garden_id, garden_name, deal_time,
                   scope_key, payload_json, synced_date
            FROM deal_cache
            WHERE {where}
            ORDER BY deal_time DESC, number
            LIMIT ? OFFSET ?
            """,
            [*params, page_size, offset],
        ).fetchall()
        return [_row_to_deal(r) for r in rows], total

    def purge_before(self, cutoff_date: str) -> dict[str, int]:
        listing = self._conn.execute(
            "DELETE FROM listing_cache WHERE synced_date < ?",
            (cutoff_date,),
        )
        deal = self._conn.execute(
            "DELETE FROM deal_cache WHERE synced_date < ?",
            (cutoff_date,),
        )
        log = self._conn.execute(
            "DELETE FROM listing_sync_log WHERE biz_date < ?",
            (cutoff_date,),
        )
        self._conn.commit()
        return {
            "deletedListings": int(listing.rowcount or 0),
            "deletedDeals": int(deal.rowcount or 0),
            "deletedSyncLogs": int(log.rowcount or 0),
        }


def _row_to_listing(row: sqlite3.Row) -> ListingRow:
    return ListingRow(
        id=row["id"],
        number=row["number"],
        listing_type_eng=row["listing_type_eng"],
        scope_key=row["scope_key"],
        payload_json=row["payload_json"],
        synced_date=row["synced_date"],
    )


def _row_to_deal(row: sqlite3.Row) -> DealRow:
    return DealRow(
        id=row["id"],
        number=row["number"],
        garden_id=row["garden_id"],
        garden_name=row["garden_name"],
        deal_time=row["deal_time"],
        scope_key=row["scope_key"],
        payload_json=row["payload_json"],
        synced_date=row["synced_date"],
    )


def _row_to_sync_log(row: sqlite3.Row) -> SyncLogRow:
    return SyncLogRow(
        id=row["id"],
        biz_date=row["biz_date"],
        scope_key=row["scope_key"],
        listing_scope=row["listing_scope"],
        record_count=row["record_count"],
        page_count=row["page_count"],
        status=row["status"],
        started_at=row["started_at"],
        finished_at=row["finished_at"],
        error_msg=row["error_msg"],
    )
