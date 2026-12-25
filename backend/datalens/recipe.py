"""Portable, data-only preprocessing recipe; executable without a DataLens server.

Run: python apply_recipe.py recipe.json input.csv cleaned.csv
Requires pandas and numpy. No API calls, model downloads or pickle execution.
"""
from __future__ import annotations
import argparse, csv, io, json, re
from pathlib import Path
import numpy as np
import pandas as pd

NULL_TOKENS={"","null","none","nan","n/a","<na>"}
DATE_RE=re.compile(r"^\d{4}[-/]\d{2}[-/]\d{2}(?:[T\s].*)?$")

def canonical(s):
    s=s.astype("string").str.strip()
    return s.mask(s.str.casefold().isin(NULL_TOKENS)|s.isna())

def numeric(s):
    return pd.to_numeric(canonical(s),errors="coerce").astype(float).replace([np.inf,-np.inf],np.nan)

def dates(s):
    s=canonical(s)
    return pd.to_datetime(s.where(s.str.match(DATE_RE,na=False)).str.replace("/","-",regex=False),errors="coerce",format="mixed",utc=True).dt.tz_convert(None)

def feature_series(df,r):
    s=df[r["source"]]
    kind=r["kind"]; op=r["operation"]
    if op=="year": return dates(s).dt.year.astype(float)
    if op=="month": return dates(s).dt.month.astype(float)
    if op=="weekday": return dates(s).dt.dayofweek.astype(float)
    if op=="length": return canonical(s).str.len().astype(float)
    if op=="missing": return canonical(s).isna().astype(float)
    if op=="log1p":
        v=numeric(s)
        return np.log1p(v.where(v>=0))
    if kind=="number": return numeric(s)
    if kind=="date": return dates(s).dt.strftime("%Y-%m-%d").astype("string")
    return canonical(s)

def eligible_rows(raw,recipe):
    df=raw.copy()
    if recipe["options"]["drop_duplicates"]:
        norm=pd.DataFrame({c:canonical(df[c]) for c in df.columns},index=df.index)
        df=df.loc[~norm.duplicated()].copy()
    target=recipe.get("target")
    if target and target in df:
        v=numeric(df[target]) if recipe.get("task")=="regression" else canonical(df[target])
        df=df.loc[v.notna()].copy()
    return df

def transform(df,recipe,include_target=True):
    target=recipe.get("target")
    missing=[r["source"] for r in recipe["rules"] if r["source"] not in df]
    if missing: raise ValueError("Missing required columns: "+", ".join(sorted(set(missing))))
    out={}
    logs=[]
    for r in recipe["rules"]:
        v=feature_series(df,r); before=int(v.isna().sum()); clipped=0
        if r["method"]=="numeric":
            if r.get("fill") is not None: v=v.fillna(float(r["fill"]))
            if r.get("lower") is not None:
                clipped=int(((v<r["lower"])|(v>r["upper"])).sum())
                v=v.clip(r["lower"],r["upper"])
            if r.get("scale"):
                v=(v-r["mean"])/r["scale"]
            out[r["outputs"][0]]=v.round(8)
        elif r["method"]=="onehot":
            # Missing and unseen buckets are separate and always emitted.
            known=v.isin(r["categories"]); columns=r["outputs"]
            for i,cat in enumerate(r["categories"]):
                out[columns[i]]=v.eq(cat).fillna(False).astype("int8")
            out[columns[-2]]=v.isna().astype("int8")
            out[columns[-1]]=(v.notna()&~known).astype("int8")
        else:
            if r.get("fill") is not None: v=v.fillna(r["fill"])
            out[r["outputs"][0]]=v
        logs.append({"feature":r["label"],"source":r["source"],"method":r["method"],
                     "missing_before":before,"imputed":before if r.get("fill") is not None else 0,
                     "clipped":clipped,"output_columns":len(r["outputs"])})
    if target and include_target and target in df:
        out[recipe["target_output"]]=numeric(df[target]) if recipe["task"]=="regression" else canonical(df[target])
    return pd.DataFrame(out,index=df.index),logs

def safe_csv(df):
    """Neutralize formula-like text for spreadsheet readers, not numeric values."""
    out=df.copy()
    for c in out.columns:
        if pd.api.types.is_object_dtype(out[c]) or pd.api.types.is_string_dtype(out[c]):
            s=out[c].astype("string")
            numeric_text=s.str.fullmatch(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?",na=False)
            danger=s.str.match(r"^\s*[=+\-@]",na=False)&~numeric_text
            out[c]=s.mask(danger,"'"+s)
    # Header names may also be formulas.
    out.columns=[("'"+str(c) if re.match(r"^\s*[=+\-@]",str(c)) else str(c)) for c in out.columns]
    return out.to_csv(index=False,lineterminator="\n",na_rep="").encode("utf-8")

def read_input(path):
    data=Path(path).read_bytes()
    try: text=data.decode("utf-8-sig")
    except UnicodeDecodeError: text=data.decode("cp1252")
    try: delimiter=csv.Sniffer().sniff(text[:8192],delimiters=",;\t").delimiter
    except csv.Error: delimiter=","
    df=pd.read_csv(io.StringIO(text),sep=delimiter,dtype="string",keep_default_na=False)
    df.columns=[str(c).strip() for c in df.columns]
    return df

def main():
    p=argparse.ArgumentParser();p.add_argument("recipe");p.add_argument("input_csv");p.add_argument("output_csv");p.add_argument("--no-target",action="store_true")
    args=p.parse_args()
    recipe=json.loads(Path(args.recipe).read_text(encoding="utf-8-sig"))
    if recipe.get("version")!=1: raise ValueError("Unsupported recipe version.")
    df=eligible_rows(read_input(args.input_csv),recipe)
    out,_=transform(df,recipe,not args.no_target)
    Path(args.output_csv).write_bytes(safe_csv(out))
    print(f"Exported {len(out):,} rows x {len(out.columns)} columns.")

if __name__=="__main__": main()

