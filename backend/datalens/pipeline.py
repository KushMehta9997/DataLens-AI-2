"""Reversible, goal-aware preprocessing: plan, review, fit, transform, export."""
from __future__ import annotations
import math, json, re, hashlib, warnings
import numpy as np
import pandas as pd
from sklearn.feature_selection import mutual_info_classif, mutual_info_regression
from sklearn.model_selection import train_test_split, GroupShuffleSplit
from sklearn.preprocessing import StandardScaler
from .profile import canonical, numeric, dates, infer, quality, preview, profile
from .recipe import feature_series,eligible_rows,transform,safe_csv

MAX_OUTPUT_COLS=500
MAX_OUTPUT_CELLS=4_000_000
DEFAULTS={"drop_duplicates":False,"fill_missing":True,"clip_outliers":False,"scale":True,"encode":True}

def target_task(raw,target,task):
    if task in ("classification","regression"): return task
    s=canonical(raw[target]).dropna()
    v=numeric(s)
    return "regression" if len(s) and v.notna().all() and s.nunique()>15 else "classification"

def make_split(df,target,task,split,time_col,test_size):
    if len(df)<12: raise ValueError("ML preparation needs at least 12 valid target rows.")
    if split=="chronological":
        if time_col not in df: raise ValueError("Choose an ISO date column for chronological splitting.")
        d=dates(df[time_col])
        if d.isna().any(): raise ValueError("Chronological splitting requires valid ISO dates in every eligible row.")
        order=d.sort_values(kind="stable").index.to_numpy()
        cut=max(1,min(len(order)-1,int(len(order)*(1-test_size))))
        # Keep equal timestamps on the same side, avoid leaking same-day observations.
        boundary=d.loc[order[cut]]
        train=d.index[d<boundary].to_numpy();test=d.index[d>=boundary].to_numpy()
        if len(train)<6 or len(test)<2: raise ValueError("Not enough distinct timestamps for the requested split.")
        return train,test,{"type":"chronological","time_column":time_col,"boundary":str(boundary.date())}
    y=canonical(df[target]) if task=="classification" else numeric(df[target])
    norm=pd.DataFrame({c:canonical(df[c]) for c in df.columns},index=df.index)
    groups=pd.util.hash_pandas_object(norm,index=False)
    if groups.duplicated().any():
        if groups.nunique()<2: raise ValueError("Not enough distinct records for a train/test split.")
        splitter=GroupShuffleSplit(n_splits=1,test_size=test_size,random_state=42)
        ti,vi=next(splitter.split(df,groups=groups))
        train,test=df.index.to_numpy()[ti],df.index.to_numpy()[vi]
        if len(train)<6 or len(test)<2: raise ValueError("Too few rows after grouping exact duplicates; try another split.")
        return train,test,{"type":"grouped random (exact duplicates grouped)","seed":42}
    stratify=None
    if task=="classification":
        counts=y.value_counts()
        if len(counts)<2: raise ValueError("Classification needs at least two target classes.")
        if int(counts.min())>=2 and math.ceil(len(df)*test_size)>=len(counts) and int(len(df)*(1-test_size))>=len(counts): stratify=y
    train,test=train_test_split(df.index.to_numpy(),test_size=test_size,random_state=42,stratify=stratify)
    return train,test,{"type":"stratified random" if stratify is not None else "random","seed":42}

def association(v,kind,y,task):
    """Mutual information is fitted on training rows only; nonnegative raw score (nats)."""
    if len(v)<20 or v.nunique(dropna=True)<2: return None,False
    n=min(len(v),12000)
    idx=v.sample(n=n,random_state=42).index
    t=y.loc[idx]
    if task=="classification": yy=pd.factorize(t)[0]
    else: yy=pd.to_numeric(t,errors="coerce").astype(float).to_numpy()
    if len(np.unique(yy))<2: return None,False
    if kind=="number":
        vi=pd.to_numeric(v.loc[idx],errors="coerce")
        if not vi.notna().any(): return None,False
        xx=vi.fillna(vi.median()).to_numpy(dtype=float); discrete=False
    else:
        xx=pd.factorize(v.loc[idx].astype("string").fillna("[missing]"))[0].astype(float); discrete=True
    if len(np.unique(xx))<2: return None,False
    try:
        fn=mutual_info_classif if task=="classification" else mutual_info_regression
        score=float(fn(xx.reshape(-1,1),yy,discrete_features=[discrete],random_state=42)[0])
    except (ValueError,TypeError): score=None
    leak=False
    if not discrete:
        r=np.corrcoef(xx,yy.astype(float))[0,1]
        leak=bool(np.isfinite(r) and abs(r)>=.995)
    elif task=="classification":
        tv=pd.DataFrame({"x":xx,"y":yy})
        tab=pd.crosstab(tv.x,tv.y)
        # A small category almost perfectly determining a label is a potential proxy, not proof.
        if 1<len(tab)<=max(20,2*len(tab.columns)):
            purity=tab.max(axis=1).sum()/max(len(tv),1)
            majority=tab.sum(axis=0).max()/max(len(tv),1)
            leak=bool(purity>.995 and majority<.98 and purity-majority>.05)
    return round(score,4) if score is not None else None,leak

def plan(raw,mode="business",target=None,task="auto",split="random",time_column=None,test_size=.2,options=None):
    if mode not in ("business","ml"): raise ValueError("Choose business or machine learning.")
    opts={**DEFAULTS,**(options or {})}
    if mode=="business":
        target=None;task=None;opts["scale"]=False;opts["encode"]=False
    else:
        if target not in raw: raise ValueError("Choose a target column for ML preparation.")
        task=target_task(raw,target,task)
        if not .1<=test_size<=.4: raise ValueError("Test size must be 10%–40%.")
    recipe_seed={"options":opts,"target":target,"task":task}
    base=eligible_rows(raw,recipe_seed)
    if not len(base): raise ValueError("No eligible rows remain.")
    if mode=="ml":
        train_idx,test_idx,split_info=make_split(base,target,task,split,time_column,test_size)
        fit=base.loc[train_idx]
        y=canonical(fit[target]) if task=="classification" else numeric(fit[target])
        if y.nunique(dropna=True)<2: raise ValueError("Training target has no variation; choose a different target or split.")
    else:
        train_idx=base.index.to_numpy();test_idx=np.array([],dtype=int);fit=base;y=None;split_info={"type":"none"}
    candidates=[]
    numeric_seen={}
    def add(source,op,kind,label):
        key=f"{op}:{source}"
        v=feature_series(fit,{"source":source,"operation":op,"kind":kind})
        missing=int(v.isna().sum()); unique=int(v.nunique(dropna=True)); pct=missing/max(len(fit),1)
        score=None;leak=False; notes=[]; status="recommended"
        if target is not None and kind not in ("identifier","empty","date","text") and unique>1:
            score,leak=association(v,kind,y,task)
        if unique<=1:
            status="excluded"; notes.append("Constant or entirely missing in the fit data.")
        elif pct>=.5:
            status="optional";notes.append(f"{pct:.0%} missing in the fit data; imputation could distort meaning.")
        elif kind=="identifier":
            status="optional";notes.append("Identifier/code; useful as a key, usually not a predictive feature.")
        elif mode=="ml" and kind=="date" and op=="original":
            status="optional";notes.append("Use interpretable calendar features instead of raw date strings.")
        elif mode=="ml" and kind=="text" and op=="original":
            status="optional";notes.append("High-cardinality text; can increase width or memorization risk.")
        elif mode=="ml" and score is not None and score<.01:
            status="optional";notes.append("Low training-only mutual information; review domain relevance.")
        if kind=="number" and status=="recommended":
            for old,prev in numeric_seen.items():
                try: corr=v.corr(prev)
                except (ValueError,TypeError): corr=np.nan
                if np.isfinite(corr) and abs(corr)>.995:
                    status="optional";notes.append(f"Nearly redundant with {old} (|r| > 0.995 on fit data).");break
            if status=="recommended": numeric_seen[label]=v
        if leak:
            status="excluded";notes.append("Potential target proxy: near-perfect training association. Verify it exists at prediction time.")
        if op!="original": notes.append(f"Derived {op} from {source}; original data remains unchanged.")
        if not notes: notes.append("Usable variation and sufficient observed values in the fit data.")
        candidates.append({"id":key,"source":source,"operation":op,"kind":kind,"label":label,
            "status":status,"reason":" ".join(notes),"score":score,"missing_pct":round(pct*100,1),"unique":unique,"leakage_warning":leak})
    for c in fit.columns:
        if c==target: continue
        kind=infer(fit[c],c)
        if kind=="empty": kind="text"
        add(c,"original",kind,c)
        if kind=="date":
            for op in ("year","month","weekday"): add(c,op,"number",f"{c}__{op}")
        elif kind=="text":
            add(c,"length","number",f"{c}__length")
        if mode=="ml" and kind not in ("identifier",) and canonical(fit[c]).isna().any():
            add(c,"missing","number",f"{c}__missing")
        if mode=="ml" and kind=="number":
            v=numeric(fit[c]).dropna()
            if len(v)>20 and v.min()>=0 and v.skew()>1.5:
                add(c,"log1p","number",f"{c}__log1p")
                if candidates[-1]["status"]=="recommended":
                    candidates[-1]["status"]="optional"
                    candidates[-1]["reason"]+=" Right-skewed numeric log transform; review whether raw and log features are both needed."
    if not candidates: raise ValueError("No candidate input columns remain.")
    selected=[c["id"] for c in candidates if c["status"]=="recommended"]
    warnings_list=[
      "Recommendations are evidence-based heuristics, not proof of causal relevance. Review with domain knowledge.",
      "Identical rows are retained unless removal is explicitly enabled; repeated events can be valid.",
    ]
    if mode=="ml":
        warnings_list.append("Feature scores, type inference, imputation, scaling and encoding are fitted on training rows only.")
        warnings_list.append("Potential target leakage is flagged using associations, but prediction-time availability needs domain review.")
        if task=="classification":
            unseen=set(canonical(base.loc[test_idx,target]).dropna())-set(canonical(base.loc[train_idx,target]).dropna())
            if unseen: warnings_list.append(f"{len(unseen)} test target classes are absent from training. Reconsider the split before training.")
        if "grouped random" in split_info["type"]:
            warnings_list.append("Exact normalized duplicate rows were kept in the same split to reduce duplicate leakage.")
    if not selected: warnings_list.append("No features met the automatic criteria. Select at least one optional feature to proceed.")
    return {"mode":mode,"target":target,"task":task,"options":opts,"split":split_info,
            "fit_rows":len(train_idx),"test_rows":len(test_idx),"eligible_rows":len(base),"removed_rows":len(raw)-len(base),
            "candidates":candidates,"recommended":selected,"warnings":warnings_list,
            "_base":base,"_train":train_idx,"_test":test_idx}

def fit_recipe(plan,selected):
    if not selected: raise ValueError("Select at least one feature.")
    by_id={c["id"]:c for c in plan["candidates"]}
    if len(set(selected))!=len(selected) or any(c not in by_id for c in selected): raise ValueError("Invalid or duplicate feature selection.")
    opts=plan["options"]; mode=plan["mode"]; fit=plan["_base"].loc[plan["_train"]]
    names=set()
    def allocate(s):
        # Preserve business-readable names; suffix collisions deterministically.
        base=s[:180] or "feature";v=base;i=1
        while v in names: i+=1;v=f"{base}__{i}"
        names.add(v);return v
    target_output=allocate(plan["target"]) if plan["target"] else None
    rules=[]
    if mode=="ml" and not opts["encode"]:
        raise ValueError("ML preparation requires categorical encoding; use business mode for original categories.")
    for cid in selected:
        c=by_id[cid];r={k:c[k] for k in ("id","source","operation","kind","label")}
        v=feature_series(fit,r)
        if c["kind"]=="number":
            r.update(method="numeric",outputs=[allocate(c["label"])],fill=None,lower=None,upper=None,mean=0,scale=None)
            if opts["fill_missing"] and v.notna().any():r["fill"]=float(v.median())
            a=v.fillna(r["fill"]) if r["fill"] is not None else v
            if opts["clip_outliers"] and a.notna().any():
                q1,q3=a.quantile([.25,.75]);iqr=q3-q1
                if iqr>0:
                    r["lower"]=float(q1-1.5*iqr);r["upper"]=float(q3+1.5*iqr);a=a.clip(r["lower"],r["upper"])
            if opts["scale"] and mode=="ml" and a.notna().any():
                scaler=StandardScaler().fit(a.dropna().to_numpy().reshape(-1,1))
                r["mean"]=float(scaler.mean_[0]);r["scale"]=float(scaler.scale_[0])
        elif mode=="ml":
            cats=[str(x) for x in v.value_counts().head(20).index]
            def token(s): return re.sub(r"[^A-Za-z0-9]+","_",s).strip("_")[:36] or "value"
            outputs=[allocate(f"{c['label']}__{token(cat)}") for cat in cats]
            outputs.extend([allocate(c["label"]+"__missing"),allocate(c["label"]+"__other")])
            r.update(method="onehot",categories=cats,outputs=outputs,fill=None)
        else:
            r.update(method="preserve",outputs=[allocate(c["label"])],fill="[missing]" if opts["fill_missing"] and c["kind"] not in ("date","identifier") else None)
        rules.append(r)
    width=sum(len(r["outputs"]) for r in rules)+(1 if target_output else 0)
    if width>MAX_OUTPUT_COLS or width*len(plan["_base"])>MAX_OUTPUT_CELLS:
        raise ValueError("This selection would expand beyond 500 columns or 4 million cells. Choose fewer categories/features.")
    return {"version":1,"mode":mode,"target":plan["target"],"target_output":target_output,"task":plan["task"],
            "options":opts,"split":plan["split"],"fit_rows":plan["fit_rows"],"rules":rules,
            "notes":["Fitted recipe contains data-dependent values; keep private if sensitive.",
                     "CSV export neutralizes formula-like text for spreadsheet readers.",
                     "Unseen categories map to an explicit other column; missing values have a separate bucket.",
                     "The original CSV is never overwritten."]}

def execute(raw,p,selected):
    recipe=fit_recipe(p,selected);base=p["_base"]
    out,logs=transform(base,recipe)
    if out.shape[0]!=len(base) or out.columns.duplicated().any(): raise RuntimeError("Output validation failed.")
    train=out.loc[p["_train"]].sort_index() if p["mode"]=="ml" else None
    test=out.loc[p["_test"]].sort_index() if p["mode"]=="ml" else None
    if train is not None: assert train.index.intersection(test.index).empty
    result={"mode":p["mode"],"task":p["task"],"target":p["target"],"before":quality(raw),"after":quality(out),
            "selected":len(selected),"output_columns":len(out.columns),"removed_rows":p["removed_rows"],
            "fit_rows":p["fit_rows"],"test_rows":p["test_rows"],"split":p["split"],
            "transforms":logs,"preview":preview(out,10),"warnings":list(p["warnings"]),
            "overridden_exclusions":[c["label"] for c in p["candidates"] if c["id"] in selected and c["status"]=="excluded"]}
    if result["after"]["missing"]: result["warnings"].append("Some missing values remain by design or because no valid training values exist. Inspect before training.")
    if p["mode"]=="ml" and p["task"]=="classification":
        counts=canonical(base.loc[p["_train"],p["target"]]).value_counts()
        result["target_distribution"]=[{"label":str(k),"count":int(v)} for k,v in counts.head(20).items()]
    result["_recipe"]=recipe;result["_frame"]=out;result["_train_frame"]=train;result["_test_frame"]=test
    return result

