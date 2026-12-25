"""DataLens API. Single-user local workspace; sessions expire after 45 minutes."""
from __future__ import annotations
import io,json,os,time,uuid,zipfile,threading,asyncio
from contextlib import asynccontextmanager,suppress
from collections import OrderedDict
from pathlib import Path
from typing import Literal
from dotenv import load_dotenv
from fastapi import FastAPI,HTTPException,UploadFile,File,Request
from fastapi.responses import Response,FileResponse,JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel,Field,ConfigDict
from .profile import read_csv,profile,suggested_charts,chart,MAX_BYTES
from .sample import sample
from .pipeline import plan,execute
from .insights import local_insights,gemini_insights,gemini_ready
from .recipe import safe_csv

ROOT=Path(__file__).resolve().parents[2]
load_dotenv(ROOT/".env",override=False)
@asynccontextmanager
async def lifespan(_app):
    async def cleanup():
        while True:
            await asyncio.sleep(60)
            with guard: prune()
    task=asyncio.create_task(cleanup())
    try:yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):await task
        with guard:sessions.clear()

app=FastAPI(title="DataLens AI 2.0",version="2.0.0",lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware,allowed_hosts=["127.0.0.1","localhost","testserver"])
ORIGINS={"http://127.0.0.1:8765","http://localhost:8765","http://127.0.0.1:5173","http://localhost:5173"}
TTL=45*60
MAX_SESSIONS=4
sessions=OrderedDict()
guard=threading.RLock()

@app.middleware("http")
async def local_guard(request:Request,call_next):
    origin=request.headers.get("origin")
    if origin and origin not in ORIGINS:
        return JSONResponse({"detail":"This local workspace does not accept cross-origin requests."},status_code=403)
    length=request.headers.get("content-length")
    if length and length.isdigit() and int(length)>MAX_BYTES+1024*1024:
        return JSONResponse({"detail":"Upload exceeds the 25 MB limit."},status_code=413)
    response=await call_next(request)
    if request.url.path.startswith("/api"):
        response.headers["Cache-Control"]="no-store"
    response.headers["X-Content-Type-Options"]="nosniff"
    return response

def prune():
    now=time.monotonic()
    for key in list(sessions):
        if now-sessions[key]["touched"]>TTL: sessions.pop(key,None)
def lookup(sid):
    with guard:
        prune()
        if sid not in sessions:raise HTTPException(404,"Dataset session expired or was cleared. Upload again.")
        s=sessions[sid];s["touched"]=time.monotonic();sessions.move_to_end(sid);return s
def public(d):return {k:v for k,v in d.items() if not k.startswith("_")}
def add_session(df,name,source,meta):
    p=profile(df);p["charts"]=suggested_charts(df,p)
    sid=uuid.uuid4().hex
    s={"id":sid,"name":name,"source":source,"meta":meta,"raw":df,"profile":p,"touched":time.monotonic(),"lock":threading.RLock(),"plan":None,"result":None}
    with guard:
        prune()
        while len(sessions)>=MAX_SESSIONS:sessions.popitem(last=False)
        sessions[sid]=s
    return {"session_id":sid,"filename":name,"source":source,"meta":meta,"profile":p,"gemini_configured":gemini_ready(),"expires_minutes":45}
def bad(exc):raise HTTPException(400,str(exc))

class ChartRequest(BaseModel):
    model_config=ConfigDict(extra="forbid")
    kind: Literal["histogram","box","bar","scatter","line","heatmap"]
    x: str|None=None
    y: str|None=None
    agg: Literal["count","sum","mean"]="count"
class Options(BaseModel):
    model_config=ConfigDict(extra="forbid")
    drop_duplicates:bool=False
    fill_missing:bool=True
    clip_outliers:bool=False
    scale:bool=True
    encode:bool=True
class PlanRequest(BaseModel):
    model_config=ConfigDict(extra="forbid")
    mode:Literal["business","ml"]="business"
    target:str|None=None
    task:Literal["auto","classification","regression"]="auto"
    split:Literal["random","chronological"]="random"
    time_column:str|None=None
    test_size:float=Field(.2,ge=.1,le=.4)
    options:Options=Field(default_factory=Options)
class ApplyRequest(BaseModel):
    model_config=ConfigDict(extra="forbid")
    plan_id:str
    selected:list[str]=Field(min_length=1,max_length=500)
class InsightRequest(BaseModel):
    model_config=ConfigDict(extra="forbid")
    workflow:Literal["a","b"]="a"
    use_ai:bool=False
    consent:bool=False

@app.get("/api/health")
def health():return {"status":"ok","version":"2.0.0","gemini_configured":gemini_ready(),"limits":{"max_mb":25,"max_rows":100000,"max_columns":120}}
@app.post("/api/upload")
def upload(file:UploadFile=File(...)):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(400,"Please select a .csv file.")
    try:
        data=file.file.read(MAX_BYTES+1)
        df,meta=read_csv(data)
        name=Path(file.filename.replace("\\","/")).name[:160]
        return add_session(df,name,"upload",meta)
    except ValueError as e:bad(e)
    finally:file.file.close()

@app.post("/api/demo")
def demo():return add_session(sample(),"retail_demo.csv","synthetic_demo",{"encoding":"UTF-8","delimiter":","})
@app.delete("/api/session/{sid}")
def clear(sid:str):
    with guard:sessions.pop(sid,None)
    return {"cleared":True}
@app.post("/api/session/{sid}/chart")
def get_chart(sid:str,req:ChartRequest):
    s=lookup(sid)
    try:return chart(s["raw"],**req.model_dump())
    except ValueError as e:bad(e)
@app.post("/api/session/{sid}/plan")
def prepare(sid:str,req:PlanRequest):
    s=lookup(sid)
    with s["lock"]:
        try:
            args=req.model_dump();p=plan(s["raw"],**args)
            p["plan_id"]=uuid.uuid4().hex;s["plan"]=p;s["result"]=None
            return public(p)
        except ValueError as e:bad(e)
@app.post("/api/session/{sid}/apply")
def apply(sid:str,req:ApplyRequest):
    s=lookup(sid)
    with s["lock"]:
        p=s["plan"]
        if p is None or p["plan_id"]!=req.plan_id:raise HTTPException(409,"Pipeline plan changed. Generate a fresh plan.")
        try:
            result=execute(s["raw"],p,req.selected)
            result["result_id"]=uuid.uuid4().hex;s["result"]=result
            return public(result)
        except ValueError as e:bad(e)
@app.post("/api/session/{sid}/insights")
def insights(sid:str,req:InsightRequest):
    s=lookup(sid)
    with s["lock"]:
        r=s["result"] if req.workflow=="b" else None
        if req.workflow=="b" and r is None:raise HTTPException(409,"Complete the reviewed pipeline before generating insights.")
        local=local_insights(s["raw"],s["profile"],r)
        if req.use_ai and not req.consent:raise HTTPException(400,"Explicit consent is required before sending redacted aggregate metrics to Gemini.")
        ai,status=gemini_insights(s["profile"],r) if req.use_ai else ([],"Local findings only. No external data was sent.")
        return {"local":local,"ai":ai,"status":status,"provider":"Gemini" if ai else "Local analytics"}

def download_response(data,name,media):
    return Response(data,media_type=media,headers={"Content-Disposition":f'attachment; filename="{name}"',"Cache-Control":"no-store"})
@app.get("/api/session/{sid}/download/{kind}")
def download(sid:str,kind:Literal["csv","train","test","recipe","report","zip"]):
    s=lookup(sid)
    with s["lock"]:
        r=s["result"]
        if r is None:raise HTTPException(409,"Run the pipeline first.")
        def js(v):return json.dumps(v,ensure_ascii=False,indent=2,allow_nan=False).encode("utf-8")
        if kind=="csv":return download_response(safe_csv(r["_frame"]),"datalens-cleaned.csv","text/csv; charset=utf-8")
        if kind in ("train","test"):
            frame=r["_"+kind+"_frame"]
            if frame is None:raise HTTPException(400,"Train/test exports are available only in ML mode.")
            return download_response(safe_csv(frame),f"datalens-{kind}.csv","text/csv; charset=utf-8")
        if kind=="recipe":return download_response(js(r["_recipe"]),"recipe.json","application/json")
        if kind=="report":return download_response(js(public(r)),"quality-report.json","application/json")
        mem=io.BytesIO()
        with zipfile.ZipFile(mem,"w",zipfile.ZIP_DEFLATED,compresslevel=5) as z:
            z.writestr("cleaned.csv",safe_csv(r["_frame"]))
            for key in ("train","test"):
                f=r["_"+key+"_frame"]
                if f is not None:z.writestr(key+".csv",safe_csv(f))
            z.writestr("recipe.json",js(r["_recipe"]))
            z.writestr("quality-report.json",js(public(r)))
            z.writestr("apply_recipe.py",(Path(__file__).parent/"recipe.py").read_text(encoding="utf-8-sig"))
            z.writestr("README.txt","DataLens export. Keep private if source data is confidential. ML: use train.csv and test.csv as provided; do not resplit cleaned.csv after preprocessing. Run python apply_recipe.py recipe.json new_input.csv transformed.csv --no-target to apply fitted transformations to future CSVs. Requires pandas and numpy. CSV formula-like text is escaped. Original input remains unchanged.")
        return download_response(mem.getvalue(),"datalens-preparation.zip","application/zip")

# Single-origin production interface. Build frontend first.
DIST=ROOT/"frontend/dist"
if (DIST/"assets").is_dir():app.mount("/assets",StaticFiles(directory=DIST/"assets"),name="assets")
@app.get("/",include_in_schema=False)
def home():
    index=DIST/"index.html"
    if index.exists():return FileResponse(index)
    return JSONResponse({"status":"DataLens backend ready","frontend":"Run npm install and npm run build in frontend; or use npm run dev."})

