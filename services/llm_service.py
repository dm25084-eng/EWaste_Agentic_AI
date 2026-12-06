from __future__ import annotations
import os, time, requests
from pathlib import Path
from dotenv import load_dotenv
from database.db import get_centres, table_df, connect

ROOT=Path(__file__).resolve().parents[1]
load_dotenv(ROOT/".env")

def operational_prompt():
    centres=get_centres()
    try: trips=table_df("SELECT trip_id,quantity_kg,recycler_name,compliance_status,dispatch_status FROM transport_trips ORDER BY created_at DESC LIMIT 10")
    except Exception: trips=None
    return ("You are an e-waste reverse logistics analyst. Analyse only the supplied records. Distinguish simulated data from verified data. "
            "Do not invent facts, authorise dispatch, or override compliance blocks. State uncertainties.\n\nCENTRE INVENTORY:\n"+
            str(centres)+"\n\nLATEST PROPOSED TRIPS:\n"+(trips.to_string(index=False) if trips is not None and not trips.empty else "No trip records yet."))

def run_all():
    prompt=operational_prompt(); results=[]
    providers=["gemini","groq","ollama"]
    for provider in providers:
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
