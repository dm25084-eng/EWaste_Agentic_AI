from __future__ import annotations
import json, math
from datetime import datetime, timedelta
from database.db import connect, get_centres, add_audit, DEMO_RECYCLERS

VEHICLE_CAPACITY_KG = 1000.0

# Assumed transport cost in INR/kg from the project's existing optimisation model.
# These are illustrative costs, not supplier quotations or verified freight rates.
COST_PER_KG = {
    "CC_CBE_01": {"SIM_REC_01":8.5,"SIM_REC_02":9.0,"SIM_REC_03":12.5,"SIM_REC_04":13.0,"SIM_REC_05":4.5,"SIM_REC_06":5.0,"SIM_REC_07":10.0,"SIM_REC_08":11.0,"SIM_REC_09":17.0,"SIM_REC_10":14.0},
    "CC_CGL_01": {"SIM_REC_01":4.0,"SIM_REC_02":5.0,"SIM_REC_03":8.0,"SIM_REC_04":9.0,"SIM_REC_05":11.0,"SIM_REC_06":12.0,"SIM_REC_07":6.0,"SIM_REC_08":7.0,"SIM_REC_09":16.0,"SIM_REC_10":13.0},
    "CC_CHN_01": {"SIM_REC_01":8.0,"SIM_REC_02":9.0,"SIM_REC_03":4.5,"SIM_REC_04":5.0,"SIM_REC_05":12.0,"SIM_REC_06":13.0,"SIM_REC_07":8.0,"SIM_REC_08":9.0,"SIM_REC_09":18.0,"SIM_REC_10":15.0},
    "CC_MDU_01": {"SIM_REC_01":11.0,"SIM_REC_02":12.0,"SIM_REC_03":14.0,"SIM_REC_04":15.0,"SIM_REC_05":9.0,"SIM_REC_06":10.0,"SIM_REC_07":13.0,"SIM_REC_08":14.0,"SIM_REC_09":6.0,"SIM_REC_10":8.0},
    "CC_TRY_01": {"SIM_REC_01":10.0,"SIM_REC_02":11.0,"SIM_REC_03":12.0,"SIM_REC_04":13.0,"SIM_REC_05":8.0,"SIM_REC_06":9.0,"SIM_REC_07":10.0,"SIM_REC_08":11.0,"SIM_REC_09":12.0,"SIM_REC_10":13.0},
}

def generate_collection_plan(horizon_days=3, target_utilisation=0.70):
    if horizon_days < 1 or horizon_days > 30: raise ValueError("Planning horizon must be 1–30 days.")
    if not 0.30 <= target_utilisation <= 0.90: raise ValueError("Target utilisation must be between 30% and 90%.")
    centres=get_centres(); plan=[]; total=0.0
    with connect() as con:
        for c in centres:
            # A simple operational clearance proposal: bring stock toward target capacity.
            # It is a proposal, not a physical collection instruction.
            current=float(c['stock_kg']); capacity=float(c['capacity_kg'])
            target=capacity*target_utilisation
            recommended=max(0.0,current-target)
            util=current/capacity*100 if capacity else 0
            priority="URGENT" if util>=100 else ("HIGH" if util>=80 else ("MEDIUM" if util>=70 else "LOW"))
            plan.append({"centre_id":c['centre_id'],"centre":c['centre_name'],"current_stock_kg":round(current,2),"capacity_kg":capacity,
                         "utilisation_pct":round(util,2),"target_stock_kg":round(target,2),"recommended_collection_kg":round(recommended,2),"priority":priority})
            total+=recommended
        pid="PLAN-"+datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        now=datetime.now().isoformat(timespec="seconds")
        con.execute("INSERT INTO collection_plans VALUES(?,?,?,?,?,?,?)",(pid,now,horizon_days,target_utilisation,total,"SIMULATED",json.dumps(plan)))
        add_audit(con,"COLLECTION_PLAN_CREATED","PLAN",pid,f"{len(plan)} centres; {total:.2f} kg proposed")
    return pid,plan

def allocate_recyclers(plan_id, plan_rows):
    """Integer LP allocation across all ten simulated recyclers; never clears compliance."""
    centres=[r for r in plan_rows if float(r["recommended_collection_kg"])>0]
    if not centres: return []
    with connect() as con:
        recyclers=[dict(r) for r in con.execute("SELECT * FROM recycler_candidates ORDER BY recycler_id").fetchall()]
    if len(recyclers)!=10:
        raise ValueError("Expected the ten simulated recycler capacity records. Check recycler_candidates.")
    recycler_ids=[r["recycler_id"] for r in recyclers]
    centre_ids=[r["centre_id"] for r in centres]
    for cid in centre_ids:
        if cid not in COST_PER_KG: raise ValueError(f"Missing assumed cost matrix for {cid}.")
        if set(COST_PER_KG[cid])!=set(recycler_ids): raise ValueError("Recycler IDs and cost matrix do not match.")

    # Round each proposed collection quantity upward to whole kilograms.
    demand={r["centre_id"]:int(math.ceil(float(r["recommended_collection_kg"]))) for r in centres}
    allocation_values={}; objective_value=None
    try:
        from ortools.linear_solver import pywraplp
        solver=pywraplp.Solver.CreateSolver("CBC") or pywraplp.Solver.CreateSolver("SCIP")
        if solver is None: raise RuntimeError("No OR-Tools CBC/SCIP solver is available.")
        x={(c,r):solver.IntVar(0,solver.infinity(),f"x_{c}_{r}") for c in centre_ids for r in recycler_ids}
        objective=solver.Objective()
        for c in centre_ids:
            for r in recycler_ids: objective.SetCoefficient(x[(c,r)],float(COST_PER_KG[c][r]))
        objective.SetMinimization()
        for c in centre_ids: solver.Add(solver.Sum(x[(c,r)] for r in recycler_ids)==demand[c])
        for rec in recyclers:
            rid=rec["recycler_id"]
            solver.Add(solver.Sum(x[(c,rid)] for c in centre_ids)<=int(rec["available_capacity_kg"]))
        status=solver.Solve()
        if status!=pywraplp.Solver.OPTIMAL: raise RuntimeError(f"Recycler optimisation failed; solver status={status}.")
        allocation_values={(c,r):int(round(x[(c,r)].solution_value())) for c in centre_ids for r in recycler_ids}
        objective_value=float(objective.Value())
    except ImportError:
        # SciPy MILP fallback keeps the same integer decision variables and constraints.
        import numpy as np
        from scipy.optimize import milp, LinearConstraint, Bounds
        pairs=[(c,r) for c in centre_ids for r in recycler_ids]
        cvec=np.array([COST_PER_KG[c][r] for c,r in pairs],dtype=float)
        matrix=[]; lower=[]; upper=[]
        for cid in centre_ids:
            matrix.append([1.0 if c==cid else 0.0 for c,r in pairs]); lower.append(demand[cid]); upper.append(demand[cid])
        for rec in recyclers:
            rid=rec["recycler_id"]
            matrix.append([1.0 if r==rid else 0.0 for c,r in pairs]); lower.append(-np.inf); upper.append(float(rec["available_capacity_kg"]))
        result=milp(c=cvec,integrality=np.ones(len(pairs)),bounds=Bounds(np.zeros(len(pairs)),np.full(len(pairs),np.inf)),
                    constraints=LinearConstraint(np.asarray(matrix),np.asarray(lower),np.asarray(upper)),options={"time_limit":30})
        if not result.success: raise RuntimeError(f"Recycler optimisation failed: {result.message}")
        allocation_values={pair:int(round(value)) for pair,value in zip(pairs,result.x)}
        objective_value=float(result.fun)

    allocations=[]; now=datetime.now().isoformat(timespec="seconds")
    rec_by_id={r["recycler_id"]:r for r in recyclers}
    with connect() as con:
        for row in centres:
            c=row["centre_id"]
            for rid in recycler_ids:
                qty=allocation_values[(c,rid)]
                if qty<=0: continue
                rec=rec_by_id[rid]; unit=float(COST_PER_KG[c][rid]); cost=qty*unit
                aid=f"AL-{datetime.now().strftime('%y%m%d%H%M%S%f')}-{len(allocations)+1:02d}"
                con.execute("INSERT INTO recycler_allocations VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                    (aid,plan_id,c,rid,rec["recycler_name"],rec["district"],qty,None,cost,0,"SIMULATED",now))
                allocations.append({"allocation_id":aid,"centre":row["centre"],"centre_id":c,"recycler_id":rid,
                    "recycler":rec["recycler_name"],"recycler_district":rec["district"],"quantity_kg":qty,
                    "assumed_cost_per_kg_inr":unit,"estimated_cost_inr":round(cost,2),
                    "simulated_capacity_kg":rec["available_capacity_kg"],"authorisation":"UNVERIFIED - DISPATCH BLOCKED",
                    "data_status":"SIMULATED"})
        add_audit(con,"RECYCLER_ALLOCATION_OPTIMISED","PLAN",plan_id,
                  f"Integer LP optimal; {len(allocations)} allocation rows; objective INR {objective_value:.2f}; all data simulated")
    return allocations

def generate_transport_plan(allocations):
    trips=[]; now=datetime.now().isoformat(timespec="seconds")
    with connect() as con:
        for i,a in enumerate(allocations,1):
            if a['quantity_kg']>VEHICLE_CAPACITY_KG: raise ValueError("Allocation exceeds the configured vehicle capacity.")
            tid=f"TRIP-{datetime.now().strftime('%y%m%d%H%M%S')}-{i:02d}"
            con.execute("INSERT INTO transport_trips VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (tid,a['allocation_id'],a['centre_id'],a['recycler_id'],a['recycler'],
                 a['quantity_kg'],f"SIM_VEH_{i:03d}",VEHICLE_CAPACITY_KG,None,a['estimated_cost_inr'],
                 "BLOCKED: RECYCLER AUTHORISATION UNVERIFIED","BLOCKED","PENDING HUMAN REVIEW","NOT DISPATCHED","SIMULATED",now))
            trips.append({"trip_id":tid,"centre":a['centre'],"recycler":a['recycler'],"quantity_kg":a['quantity_kg'],"vehicle_id":f"SIM_VEH_{i:03d}",
                          "vehicle_capacity_kg":VEHICLE_CAPACITY_KG,"vehicle_utilisation_pct":round(a['quantity_kg']/VEHICLE_CAPACITY_KG*100,2),
                          "distance_km":None,"estimated_cost_inr":a['estimated_cost_inr'],"dispatch_status":"BLOCKED","approval_status":"PENDING HUMAN REVIEW"})
        add_audit(con,"TRANSPORT_PLAN_CREATED","TRANSPORT",None,f"{len(trips)} proposed simulated trips; all dispatch blocked")
    return trips

def compliance_for_trip(trip_id):
    with connect() as con:
        r=con.execute("""SELECT t.*,a.authorisation_verified FROM transport_trips t
                         JOIN recycler_allocations a ON t.allocation_id=a.allocation_id WHERE t.trip_id=?""",(trip_id,)).fetchone()
        if not r: raise ValueError("Trip not found.")
        reasons=[]
        if r['data_status']!='VERIFIED': reasons.append("Trip data is simulated, not field-verified")
        if not r['authorisation_verified']: reasons.append("Recycler statutory authorisation is unverified")
        if r['quantity_kg']>r['vehicle_capacity_kg']: reasons.append("Vehicle capacity exceeded")
        if r['compliance_status'].startswith("BLOCKED"): reasons.append(r['compliance_status'])
        return {"passed":False if reasons else True,"reasons":reasons,"dispatch_allowed":False}

def request_approval(trip_id, requested_by, recipient, comments=""):
    check=compliance_for_trip(trip_id)
    now=datetime.now().isoformat(timespec="seconds")
    with connect() as con:
        con.execute("INSERT INTO approval_requests(trip_id,requested_by,recipient,request_status,compliance_result,comments,created_at) VALUES(?,?,?,?,?,?,?)",
                    (trip_id,requested_by,recipient,"PENDING",json.dumps(check),comments,now))
        add_audit(con,"DISPATCH_APPROVAL_REQUESTED","TRIP",trip_id,"Request recorded. This does not authorise dispatch.",requested_by)
    return check

def record_delivery_update(trip_id,status,notes,recorded_by):
    allowed={"NOT DISPATCHED","ON HOLD","PICKUP RECORDED (SIMULATION)","IN TRANSIT (SIMULATION)","DELIVERED (SIMULATION)","CANCELLED"}
    if status not in allowed: raise ValueError("Unsupported delivery status.")
    with connect() as con:
        trip=con.execute("SELECT dispatch_status,data_status FROM transport_trips WHERE trip_id=?",(trip_id,)).fetchone()
        if not trip: raise ValueError("Trip not found.")
        if status in {"PICKUP RECORDED (SIMULATION)","IN TRANSIT (SIMULATION)","DELIVERED (SIMULATION)"} and trip['data_status']!="SIMULATED":
            raise ValueError("This demonstration workflow only accepts explicitly simulated status events.")
        if status in {"PICKUP RECORDED (SIMULATION)","IN TRANSIT (SIMULATION)","DELIVERED (SIMULATION)"} and trip['dispatch_status']!="AUTHORISED":
            # Permit a simulation-only event but never change dispatch or stock ledger.
            notes=(notes+" | SIMULATION ONLY: dispatch remains blocked; inventory was not reduced.").strip(" |")
        now=datetime.now().isoformat(timespec="seconds")
        con.execute("UPDATE transport_trips SET delivery_status=? WHERE trip_id=?",(status,trip_id))
        con.execute("INSERT INTO delivery_events(trip_id,status,event_time,notes,recorded_by,data_status) VALUES(?,?,?,?,?,?)",
                    (trip_id,status,now,notes,recorded_by,"SIMULATED"))
        add_audit(con,"DELIVERY_STATUS_UPDATED","TRIP",trip_id,f"{status}; no stock movement or dispatch authorisation implied",recorded_by)
