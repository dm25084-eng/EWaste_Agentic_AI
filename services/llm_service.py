from __future__ import annotations
import os, time, requests
from pathlib import Path
from dotenv import load_dotenv
from database.db import get_centres, table_df, connect

ROOT=Path(__file__).resolve().parents[1]
load_dotenv(ROOT/".env")

ANALYSIS_PROMPTS = {
    "Overall operational review": "Review the operational position. Summarise inventory risks, collection priorities, recycler allocation concerns, transport limitations and compliance blockers. Give practical next steps.",
    "Inventory and collection planning": "Focus on centre-wise stock, capacity utilisation and collection priorities. Identify the centres needing attention and explain the basis using only supplied data.",
    "Recycler allocation and capacity": "Review the proposed recycler allocations and stated capacities. Highlight concentration, capacity and authorisation risks. Do not assume any recycler is currently authorised.",
    "Transport and dispatch readiness": "Review proposed trips, vehicle capacity, distance and dispatch status. Identify missing information and explain why a trip is or is not ready for dispatch.",
    "Compliance and risk review": "Conduct a compliance-focused review. List each known blocker, missing verification and evidence needed before any real dispatch. Manager approval must never override statutory requirements."
}

def operational_context():
    centres=get_centres()
    try:
        trips=table_df("SELECT trip_id,quantity_kg,recycler_name,compliance_status,dispatch_status,approval_status,data_status FROM transport_trips ORDER BY created_at DESC LIMIT 20")
    except Exception:
        trips=None
    try:
        allocations=table_df("SELECT recycler_name,recycler_district,quantity_kg,authorisation_verified,data_status FROM recycler_allocations ORDER BY created_at DESC LIMIT 30")
    except Exception:
        allocations=None
    return ("OPERATIONAL DATA (treat as simulated unless explicitly marked otherwise)\n"
            "CENTRE INVENTORY:\n"+str(centres)+"\n\nLATEST PROPOSED TRIPS:\n"+
            (trips.to_string(index=False) if trips is not None and not trips.empty else "No trip records yet.")+
            "\n\nLATEST RECYCLER ALLOCATIONS:\n"+
            (allocations.to_string(index=False) if allocations is not None and not allocations.empty else "No allocation records yet."))

def operational_prompt(prompt_key="Overall operational review", custom_prompt=""):
    task=custom_prompt.strip() if custom_prompt.strip() else ANALYSIS_PROMPTS.get(prompt_key, ANALYSIS_PROMPTS["Overall operational review"])
    return ("You are an e-waste reverse logistics analyst. Analyse only the supplied records. "
            "Do not invent facts, treat simulated data as verified, authorise dispatch, or override compliance blocks. "
            "Clearly separate observations, risks, recommendations and missing evidence.\n\n"
            "REQUESTED ANALYSIS:\n"+task+"\n\n"+operational_context())

def run_all(prompt_key="Overall operational review", custom_prompt=""):
    prompt=operational_prompt(prompt_key, custom_prompt); results=[]
    for provider in ["gemini","groq","ollama"]:
        start=time.time(); model=""; response=""; error=""
        try:
            if provider=="gemini":
                key=os.getenv("GEMINI_API_KEY",""); model=os.getenv("GEMINI_MODEL","gemini-3.5-flash-lite")
                if not key: raise RuntimeError("GEMINI_API_KEY not configured")
                from google import genai
                client=genai.Client(api_key=key)
                out=client.models.generate_content(model=model,contents=prompt)
                response=out.text or ""
            elif provider=="groq":
                key=os.getenv("GROQ_API_KEY",""); model=os.getenv("GROQ_MODEL","openai/gpt-oss-20b")
                if not key: raise RuntimeError("GROQ_API_KEY not configured")
                from groq import Groq
                client=Groq(api_key=key)
                out=client.chat.completions.create(model=model,messages=[{"role":"user","content":prompt}],max_tokens=1800,temperature=0.2)
                response=out.choices[0].message.content or ""
            else:
                model=os.getenv("OLLAMA_MODEL","llama3.2"); base=os.getenv("OLLAMA_BASE_URL","http://localhost:11434").rstrip("/")
                out=requests.post(base+"/api/generate",json={"model":model,"prompt":prompt,"stream":False,"options":{"temperature":0.2}},timeout=180)
                out.raise_for_status(); response=out.json().get("response","")
            if not response.strip(): raise RuntimeError("Provider returned an empty response")
            success=True
        except Exception as exc:
            success=False; error=str(exc)
        elapsed=round(time.time()-start,2)
        with connect() as con:
            con.execute("INSERT INTO llm_runs(provider,model,success,execution_seconds,response,error,created_at) VALUES(?,?,?,?,?,?,datetime('now','localtime'))",
                        (provider,model,int(success),elapsed,response,error))
        results.append({"provider":provider,"model":model,"success":success,"seconds":elapsed,"response":response,"error":error})
    return results
