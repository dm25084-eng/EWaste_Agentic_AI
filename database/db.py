from __future__ import annotations
import sqlite3
from pathlib import Path
from contextlib import contextmanager
from datetime import datetime, date

ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = ROOT.parent
DEFAULT_DB = PROJECT_ROOT / "database" / "ewaste_management.db"
DB_PATH = Path(__import__('os').getenv("EWASTE_DB_PATH", str(ROOT / "database" / "ewaste_management.db")))

CENTRES = [
    ("CC_CHN_01", "Chennai", 1500.0, 1592.0),
    ("CC_CGL_01", "Chengalpattu", 1000.0, 934.0),
    ("CC_CBE_01", "Coimbatore", 1200.0, 1212.0),
    ("CC_MDU_01", "Madurai", 900.0, 1058.0),
    ("CC_TRY_01", "Tiruchirappalli", 1000.0, 956.0),
]

# Illustrative candidates retained from the existing academic allocation example.
# All are deliberately unverified; these records can never clear dispatch compliance.
DEMO_RECYCLERS = [
    ("SIM_REC_01", "Earth Sense Recycle Private Limited", "Chengalpattu", 12000.0),
    ("SIM_REC_02", "Sez Recycling", "Chengalpattu", 15000.0),
    ("SIM_REC_03", "Aer Worldwide India Pvt Ltd", "Chennai", 10000.0),
    ("SIM_REC_04", "E Cycle Solutions Private Limited", "Chennai", 8000.0),
    ("SIM_REC_05", "Green Era Recyclers", "Coimbatore", 9000.0),
    ("SIM_REC_06", "Green India Recyclers", "Coimbatore", 7000.0),
    ("SIM_REC_07", "Tes-Amm (India) Private Limited", "Kancheepuram", 18000.0),
    ("SIM_REC_08", "MTC E-Waste Recycling Private Limited", "Kancheepuram", 11000.0),
    ("SIM_REC_09", "Jeeva Waste Recycling Private Limited - E-Waste", "Tirunelveli", 6000.0),
    ("SIM_REC_10", "Jacsgreen Recycling Private Limited", "Tiruvannamalai", 7500.0),
]

SCHEMA = """
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS app_centres (
 centre_id TEXT PRIMARY KEY, centre_name TEXT NOT NULL, capacity_kg REAL NOT NULL CHECK(capacity_kg>0),
 baseline_stock_kg REAL NOT NULL DEFAULT 0, data_status TEXT NOT NULL DEFAULT 'SIMULATED', created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS stock_ledger (
 entry_id INTEGER PRIMARY KEY AUTOINCREMENT, centre_id TEXT NOT NULL REFERENCES app_centres(centre_id),
 entry_type TEXT NOT NULL CHECK(entry_type IN ('OPENING','COLLECTION_IN','MANUAL_IN','MANUAL_OUT','SIMULATED_DELIVERY_OUT')),
 quantity_kg REAL NOT NULL CHECK(quantity_kg>0), entry_date TEXT NOT NULL, reference TEXT, notes TEXT,
 data_status TEXT NOT NULL DEFAULT 'SIMULATED', created_by TEXT NOT NULL DEFAULT 'dashboard', created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS collection_plans (
 plan_id TEXT PRIMARY KEY, created_at TEXT NOT NULL, horizon_days INTEGER NOT NULL, target_utilisation REAL NOT NULL,
 total_recommended_kg REAL NOT NULL, data_status TEXT NOT NULL, plan_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS recycler_allocations (
 allocation_id TEXT PRIMARY KEY, plan_id TEXT NOT NULL, centre_id TEXT NOT NULL, recycler_id TEXT NOT NULL,
 recycler_name TEXT NOT NULL, recycler_district TEXT NOT NULL, quantity_kg REAL NOT NULL, distance_km REAL,
 estimated_cost_inr REAL NOT NULL, authorisation_verified INTEGER NOT NULL DEFAULT 0,
 data_status TEXT NOT NULL DEFAULT 'SIMULATED', created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS recycler_candidates (
 recycler_id TEXT PRIMARY KEY, recycler_name TEXT NOT NULL, district TEXT NOT NULL,
 available_capacity_kg REAL NOT NULL CHECK(available_capacity_kg>=0),
 data_status TEXT NOT NULL, authorisation_verified INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS transport_trips (
 trip_id TEXT PRIMARY KEY, allocation_id TEXT NOT NULL, centre_id TEXT NOT NULL, recycler_id TEXT NOT NULL,
 recycler_name TEXT NOT NULL, quantity_kg REAL NOT NULL, vehicle_id TEXT NOT NULL, vehicle_capacity_kg REAL NOT NULL,
 distance_km REAL, estimated_cost_inr REAL NOT NULL, compliance_status TEXT NOT NULL,
 dispatch_status TEXT NOT NULL DEFAULT 'BLOCKED', approval_status TEXT NOT NULL DEFAULT 'PENDING HUMAN REVIEW',
 delivery_status TEXT NOT NULL DEFAULT 'NOT DISPATCHED', data_status TEXT NOT NULL DEFAULT 'SIMULATED', created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS approval_requests (
 request_id INTEGER PRIMARY KEY AUTOINCREMENT, trip_id TEXT NOT NULL, requested_by TEXT NOT NULL,
 recipient TEXT, request_status TEXT NOT NULL DEFAULT 'PENDING', compliance_result TEXT NOT NULL,
 comments TEXT, created_at TEXT NOT NULL, decided_by TEXT, decision TEXT, decision_at TEXT
);
CREATE TABLE IF NOT EXISTS delivery_events (
 event_id INTEGER PRIMARY KEY AUTOINCREMENT, trip_id TEXT NOT NULL, status TEXT NOT NULL,
 event_time TEXT NOT NULL, notes TEXT, recorded_by TEXT NOT NULL, data_status TEXT NOT NULL DEFAULT 'SIMULATED'
);
CREATE TABLE IF NOT EXISTS email_log (
 email_id INTEGER PRIMARY KEY AUTOINCREMENT, recipient TEXT, subject TEXT NOT NULL, status TEXT NOT NULL,
 error TEXT, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS llm_runs (
 run_id INTEGER PRIMARY KEY AUTOINCREMENT, provider TEXT NOT NULL, model TEXT, success INTEGER NOT NULL,
 execution_seconds REAL, response TEXT, error TEXT, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit_log (
 audit_id INTEGER PRIMARY KEY AUTOINCREMENT, action TEXT NOT NULL, entity_type TEXT NOT NULL,
 entity_id TEXT, details TEXT, actor TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_stock_centre_date ON stock_ledger(centre_id, entry_date);
CREATE INDEX IF NOT EXISTS idx_trip_status ON transport_trips(dispatch_status, approval_status);
"""

@contextmanager
def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH, timeout=30)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()

def init_db():
    with connect() as con:
        con.executescript(SCHEMA)
        count = con.execute("SELECT COUNT(*) FROM app_centres").fetchone()[0]
        if count == 0:
            now = datetime.now().isoformat(timespec="seconds")
            for cid, name, cap, stock in CENTRES:
                con.execute("INSERT INTO app_centres VALUES(?,?,?,?,?,?)", (cid,name,cap,stock,"SIMULATED",now))
                con.execute("INSERT INTO stock_ledger(centre_id,entry_type,quantity_kg,entry_date,reference,notes,data_status,created_at) VALUES(?,?,?,?,?,?,?,?)",
                    (cid,"OPENING",stock,"2026-11-27","BASELINE-2026-11-27","Baseline imported from the project's previously modelled snapshot; simulated.","SIMULATED",now))
            for rid, rname, district, capacity in DEMO_RECYCLERS:
                con.execute("INSERT OR IGNORE INTO recycler_candidates VALUES(?,?,?,?,?,?)",
                    (rid,rname,district,capacity,"SIMULATED_CAPACITY_FOR_DEMO_ONLY",0))
            con.execute("INSERT INTO audit_log(action,entity_type,entity_id,details,actor,created_at) VALUES(?,?,?,?,?,?)",
                ("INITIALISE_DEMO_BASELINE","SYSTEM",None,"Seeded five simulated centre opening balances and ten simulated recycler capacity records. Existing source tables were not modified.","system",now))

def get_centres():
    with connect() as con:
        rows = con.execute("""SELECT c.centre_id,c.centre_name,c.capacity_kg,c.data_status,
          COALESCE(SUM(CASE WHEN s.entry_type IN ('OPENING','COLLECTION_IN','MANUAL_IN') THEN s.quantity_kg
                            WHEN s.entry_type IN ('MANUAL_OUT','SIMULATED_DELIVERY_OUT') THEN -s.quantity_kg ELSE 0 END),0) stock_kg
          FROM app_centres c LEFT JOIN stock_ledger s ON c.centre_id=s.centre_id
          GROUP BY c.centre_id ORDER BY c.centre_name""").fetchall()
        return [dict(r) for r in rows]

def add_audit(con, action, entity_type, entity_id, details, actor="dashboard"):
    con.execute("INSERT INTO audit_log(action,entity_type,entity_id,details,actor,created_at) VALUES(?,?,?,?,?,?)",
                (action,entity_type,str(entity_id) if entity_id is not None else None,details,actor,datetime.now().isoformat(timespec="seconds")))

def add_stock_entry(centre_id, entry_type, qty, entry_date, reference="", notes="", actor="dashboard"):
    if qty <= 0: raise ValueError("Quantity must be greater than zero.")
    if entry_type not in {"COLLECTION_IN","MANUAL_IN","MANUAL_OUT"}: raise ValueError("Unsupported stock entry type.")
    with connect() as con:
        c = con.execute("SELECT capacity_kg FROM app_centres WHERE centre_id=?",(centre_id,)).fetchone()
        if not c: raise ValueError("Unknown collection centre.")
        current = con.execute("""SELECT COALESCE(SUM(CASE WHEN entry_type IN ('OPENING','COLLECTION_IN','MANUAL_IN') THEN quantity_kg ELSE -quantity_kg END),0)
                                 FROM stock_ledger WHERE centre_id=?""",(centre_id,)).fetchone()[0]
        if entry_type == "MANUAL_OUT" and qty > current: raise ValueError(f"Cannot remove {qty:g} kg; available stock is {current:g} kg.")
        if entry_type in {"COLLECTION_IN","MANUAL_IN"} and current + qty > c[0] * 1.5:
            raise ValueError("Entry rejected: it would exceed 150% of centre capacity. Record must be checked by an operator first.")
        now=datetime.now().isoformat(timespec="seconds")
        con.execute("INSERT INTO stock_ledger(centre_id,entry_type,quantity_kg,entry_date,reference,notes,data_status,created_by,created_at) VALUES(?,?,?,?,?,?,?,?,?)",
                    (centre_id,entry_type,qty,entry_date,reference,notes,"SIMULATED",actor,now))
        add_audit(con,"STOCK_ENTRY_ADDED", "STOCK", centre_id, f"{entry_type}: {qty} kg; date={entry_date}; reference={reference}",actor)

def table_df(query, params=()):
    import pandas as pd
    with connect() as con: return pd.read_sql_query(query,con,params=params)
