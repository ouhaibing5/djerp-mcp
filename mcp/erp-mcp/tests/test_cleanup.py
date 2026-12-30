from erp_mcp.property.db.repository import Repository, SyncLogRow
from erp_mcp.property.db.schema import open_database
from erp_mcp.property.services.cleanup import cache_cutoff_date, purge_stale_cache


def test_cache_cutoff_keeps_recent_days() -> None:
    assert cache_cutoff_date(keep_days=2, biz_date="2026-12-30") == "2026-12-29"
    assert cache_cutoff_date(keep_days=1, biz_date="2026-12-30") == "2026-12-30"


def test_purge_stale_cache_deletes_old_snapshots(tmp_path) -> None:
    repo = Repository(open_database(tmp_path / "clean.db"))
    repo.upsert_listings_batch(
        [{"id": "old", "number": "POLD"}],
        scope_key="cu1",
        synced_date="2026-12-20",
    )
    repo.upsert_listings_batch(
        [{"id": "new", "number": "PNEW"}],
        scope_key="cu1",
        synced_date="2026-12-30",
    )
    repo.upsert_deals_batch(
        [{"id": "d1", "gardenName": "测试花园"}],
        scope_key="cu1",
        synced_date="2026-12-20",
    )
    repo.upsert_sync_log(
        SyncLogRow(
            id=None,
            biz_date="2026-12-20",
            scope_key="cu1",
            listing_scope="sale",
            record_count=1,
            page_count=1,
            status="success",
            started_at="2026-12-20T00:00:00+00:00",
            finished_at="2026-12-20T00:01:00+00:00",
            error_msg=None,
        )
    )

    result = purge_stale_cache(repo, keep_days=2, biz_date="2026-12-30")
    assert result["cutoffDate"] == "2026-12-29"
    assert result["deletedListings"] == 1
    assert result["deletedDeals"] == 1
    assert result["deletedSyncLogs"] == 1
    assert repo.count_listings("cu1") == 1
    assert repo.get_listing_by_id(scope_key="cu1", listing_id="new") is not None
