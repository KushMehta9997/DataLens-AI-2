import io,json,zipfile,re
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
import httpx
from fastapi.testclient import TestClient
from datalens.main import app
from datalens.profile import read_csv,profile,chart
from datalens.pipeline import plan,fit_recipe,execute
from datalens.sample import sample
from datalens.recipe import eligible_rows,transform,safe_csv
from datalens.insights import gemini_insights,redacted_payload

def test_csv_validation_and_ids():
    raw,meta=read_csv(b"account_id,value\n0001,10\n0002,20\n")
    assert raw.iloc[0,0]=="0001"
    assert profile(raw)["columns"][0]["type"]=="identifier"
    assert meta["delimiter"]==","
    with pytest.raises(ValueError):read_csv(b"a,a\n1,2\n")
    with pytest.raises(ValueError):read_csv(b"a,b\n1,2,3\n")
    with pytest.raises(ValueError):read_csv(b"a,b\n")
    raw,_=read_csv(b"name;value\nalpha;12\nbeta;13\n")
    assert list(raw.columns)==["name","value"]

def test_all_chart_types():
    raw=sample()
    for kind,x,y,agg in [("histogram","units",None,"count"),("box","units",None,"count"),("bar","region","revenue","sum"),
                         ("line","order_date","revenue","sum"),("scatter","units","revenue","count"),("heatmap",None,None,"count")]:
        result=chart(raw,kind,x,y,agg)
        assert result["traces"] and result["title"]

def test_ml_fit_never_uses_heldout_values():
    # Known chronological boundary; alter only held-out features.
    n=120
    df=pd.DataFrame({"measured":np.arange(n).astype(str),"segment":["A"]*n,
                     "date":pd.date_range("2025-01-01",periods=n).strftime("%Y-%m-%d"),
                     "target":np.random.default_rng(42).normal(0,1,n).astype(str)})
    df["measured"]=df["measured"].astype("string");df.loc[5,"measured"]=""
    a=plan(df,mode="ml",target="target",task="regression",split="chronological",time_column="date")
    changed=df.copy();changed.loc[a["_test"],"measured"]="999999"
    b=plan(changed,mode="ml",target="target",task="regression",split="chronological",time_column="date")
    feature=["original:measured"]
    ar=fit_recipe(a,feature);br=fit_recipe(b,feature)
    assert ar["rules"]==br["rules"]
    assert set(a["_train"]).isdisjoint(set(a["_test"]))
    assert a["fit_rows"]==96 and a["test_rows"]==24

def test_duplicate_group_split_and_leakage():
    raw=sample()
    p=plan(raw,"ml","returned")
    assert "grouped" in p["split"]["type"]
    assert set(p["_train"]).isdisjoint(set(p["_test"]))
    assert next(c for c in p["candidates"] if c["source"]=="return_status")["leakage_warning"]
    norm=raw.astype("string").fillna("")
    tr=set(pd.util.hash_pandas_object(norm.loc[p["_train"]],index=False))
    te=set(pd.util.hash_pandas_object(norm.loc[p["_test"]],index=False))
    assert not tr&te

def test_portable_recipe_and_unknown_categories():
    n=100
    raw=pd.DataFrame({"date":pd.date_range("2025-01-01",periods=n).strftime("%Y-%m-%d"),
         "region":["A","B"]*40+["UNSEEN"]*20,
         "target":np.random.default_rng(1).normal(size=n).astype(str),"amount":np.arange(n).astype(str)})
    p=plan(raw,"ml","target","regression","chronological","date",.2)
    r=execute(raw,p,["original:region","original:amount"])
    rec=json.loads(json.dumps(r["_recipe"]))
    recreated,_=transform(eligible_rows(raw,rec),rec)
    assert safe_csv(recreated)==safe_csv(r["_frame"])
    assert r["_test_frame"]["region__other"].sum()==20
    assert r["_train_frame"]["region__other"].sum()==0

def test_business_preserves_source_and_explicit_overrides():
    raw=sample();copy=raw.copy(deep=True)
    p=plan(raw,mode="business",options={"drop_duplicates":True})
    r=execute(raw,p,p["recommended"]+["original:order_id"])
    assert raw.equals(copy)
    assert "order_id" in r["_frame"] and r["after"]["rows"]==240
    assert all(rule["method"]!="onehot" for rule in r["_recipe"]["rules"])

def test_excel_formula_neutralization():
    a=pd.DataFrame({"=HEADER":["=SUM(1,2)","-12","@HARMLESS"],"value":[1,-2,3]})
    text=safe_csv(a).decode()
    assert "'=HEADER" in text and "'=SUM(1,2)" in text and "'@HARMLESS" in text
    assert "'-12" not in text

def test_api_real_upload_business_and_ml(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY",raising=False)
    with TestClient(app) as c:
        csv_bytes=sample().to_csv(index=False).encode()
        u=c.post("/api/upload",files={"file":("retail.csv",csv_bytes,"text/csv")})
        assert u.status_code==200,u.text
        sid=u.json()["session_id"]; base=f"/api/session/{sid}"
        assert c.post(base+"/chart",json={"kind":"scatter","x":"units","y":"revenue"}).status_code==200
        assert c.post(base+"/insights",json={"workflow":"a","use_ai":True,"consent":False}).status_code==400
        for mode in ("business","ml"):
            p=c.post(base+"/plan",json={"mode":mode,"target":"returned" if mode=="ml" else None})
            assert p.status_code==200,p.text; payload=p.json()
            assert c.post(base+"/apply",json={"plan_id":"stale","selected":payload["recommended"]}).status_code==409
            r=c.post(base+"/apply",json={"plan_id":payload["plan_id"],"selected":payload["recommended"]})
            assert r.status_code==200,r.text
            assert c.post(base+"/insights",json={"workflow":"b"}).json()["local"]
            z=c.get(base+"/download/zip")
            assert z.status_code==200
            with zipfile.ZipFile(io.BytesIO(z.content)) as bundle:
                assert bundle.testzip() is None
                assert {"cleaned.csv","recipe.json","quality-report.json","apply_recipe.py"}.issubset(bundle.namelist())
                if mode=="ml":assert {"train.csv","test.csv"}.issubset(bundle.namelist())
                recipe=json.loads(bundle.read("recipe.json"))
                same,_=transform(eligible_rows(sample(),recipe),recipe)
                assert safe_csv(same)==bundle.read("cleaned.csv")
        assert c.delete(base).status_code==200
        assert c.post(base+"/chart",json={"kind":"histogram","x":"units"}).status_code==404

def test_optional_gemini_redaction_and_fallback(monkeypatch):
    df=pd.DataFrame({"private_header":["SECRET"]*30,"amount":np.arange(30).astype(str)})
    p=profile(df)
    redacted=json.dumps(redacted_payload(p))
    assert "private_header" not in redacted and "SECRET" not in redacted
    monkeypatch.delenv("GEMINI_API_KEY",raising=False)
    ai,msg=gemini_insights(p)
    assert not ai and "not configured" in msg
    monkeypatch.setenv("GEMINI_API_KEY","test-placeholder")
    monkeypatch.setenv("GEMINI_MODEL","gemini-flash-latest")
    def handler(req):
        assert req.headers.get("x-goog-api-key")=="test-placeholder"
        body=req.content.decode()
        assert "private_header" not in body and "SECRET" not in body
        assert "test-placeholder" not in body
        response=[{"title":"Review data","detail":"Check completeness metrics.","action":"Validate the source.","evidence":"SUMMARY"}]
        return httpx.Response(200,json={"candidates":[{"content":{"parts":[{"text":json.dumps(response)}]}}]})
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        ai,_=gemini_insights(p,client=client)
        assert len(ai)==1

def test_cross_origin_upload_rejected():
    with TestClient(app) as c:
        response=c.post("/api/demo",headers={"Origin":"https://untrusted.invalid"})
        assert response.status_code==403

