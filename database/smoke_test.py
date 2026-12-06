"""Run a non-destructive workflow smoke test against a temporary SQLite database."""
import os, tempfile
from pathlib import Path

def main():
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["EWASTE_DB_PATH"] = str(Path(tmp)/"smoke.db")
        from database.db import init_db, get_centres, add_stock_entry, table_df
        from services.workflows import generate_collection_plan, allocate_recyclers, generate_transport_plan, compliance_for_trip, request_approval, record_delivery_update
        init_db()
        assert len(get_centres()) == 5
        assert round(sum(c["stock_kg"] for c in get_centres())) == 5752
        add_stock_entry("CC_CHN_01","COLLECTION_IN",5,"2026-12-04","SMOKE","test")
        assert next(c for c in get_centres() if c["centre_id"]=="CC_CHN_01")["stock_kg"] == 1597
        pid, rows = generate_collection_plan(3,0.70)
        alloc = allocate_recyclers(pid,rows)
        trips = generate_transport_plan(alloc)
        assert len(trips) == 5
        result = compliance_for_trip(trips[0]["trip_id"])
        assert result["passed"] is False and result["dispatch_allowed"] is False
        request_approval(trips[0]["trip_id"],"smoke","","test")
        record_delivery_update(trips[0]["trip_id"],"IN TRANSIT (SIMULATION)","test","smoke")
        assert table_df("SELECT * FROM audit_log").shape[0] >= 5
        print("PASS: database migration, stock ledger, collection plan, allocation, transport, compliance block, approval request and delivery event")

if __name__ == "__main__": main()
