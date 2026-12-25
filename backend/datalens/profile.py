"""CSV parsing, schema inference, deterministic profiling and chart specifications."""
from __future__ import annotations
import csv, io, re, math
import numpy as np
import pandas as pd

MAX_BYTES=25*1024*1024
MAX_ROWS=100_000
MAX_COLS=120
NULL_TOKENS={"","null","none","nan","n/a","<na>"}
ID_RE=re.compile(r"(^id$|(?:^|[_\W])id(?:$|[_\W])|uuid|serial|account.*number|phone|postal|zip.?code)",re.I)
DATE_RE=re.compile(r"^\d{4}[-/]\d{2}[-/]\d{2}(?:[T\s].*)?$")

def read_csv(data: bytes):
    if not data or len(data)>MAX_BYTES: raise ValueError("Choose a nonempty CSV up to 25 MB.")
    if b"\x00" in data: raise ValueError("Binary or UTF-16 files are not supported. Export as UTF-8 CSV.")
    encoding="utf-8-sig"
    try: text=data.decode(encoding)
    except UnicodeDecodeError:
        encoding="cp1252"
        try: text=data.decode(encoding)
        except UnicodeDecodeError as e: raise ValueError("Could not decode CSV; export as UTF-8.") from e
    try: delimiter=csv.Sniffer().sniff(text[:8192],delimiters=",;\t").delimiter
    except csv.Error: delimiter=","
    try: header=next(csv.reader(io.StringIO(text),delimiter=delimiter))
    except (StopIteration,csv.Error): raise ValueError("CSV has no readable header.")
    names=[v.strip() for v in header]
    if not 1<=len(names)<=MAX_COLS: raise ValueError("Use 1–120 columns.")
    if any(not n or len(n)>200 for n in names) or len(set(names))!=len(names):
        raise ValueError("Column headers must be unique and nonempty (max 200 characters).")
    try:
        reader=csv.reader(io.StringIO(text),delimiter=delimiter,strict=True)
        next(reader)
        count=0
        for row in reader:
            if not row: continue
            count+=1
            if len(row)!=len(names):
                raise ValueError(f"Malformed CSV near record {count+1}: expected {len(names)} fields, got {len(row)}.")
            if count>MAX_ROWS: raise ValueError("Use at most 100,000 rows per local session.")
    except csv.Error as e:
        raise ValueError("Malformed CSV quoting or excessively long field.") from e
    try:
        df=pd.read_csv(io.StringIO(text),sep=delimiter,dtype="string",keep_default_na=False,
                       nrows=MAX_ROWS+1,on_bad_lines="error",index_col=False)
    except (pd.errors.ParserError,UnicodeError) as e: raise ValueError("Malformed CSV. Check delimiters and quoted values.") from e
    if len(df)>MAX_ROWS: raise ValueError("Use at most 100,000 rows per local session.")
    if not len(df): raise ValueError("CSV contains headers but no data rows.")
    df.columns=names
    return df,{"encoding":encoding,"delimiter":delimiter}

def canonical(s):
    text=s.astype("string").str.strip()
    return text.mask(text.str.casefold().isin(NULL_TOKENS) | text.isna())

def numeric(s):
    return pd.to_numeric(canonical(s),errors="coerce").astype(float).replace([np.inf,-np.inf],np.nan)

def dates(s):
    # ISO-like dates only; ambiguous locale dates remain categorical until normalized by the user.
    s=canonical(s)
    iso=s.str.match(DATE_RE,na=False)
    return pd.to_datetime(s.where(iso).str.replace("/","-",regex=False),errors="coerce",format="mixed",utc=True).dt.tz_convert(None)

def infer(s,name):
    t=canonical(s); non=t.dropna(); n=len(non); unique=int(non.nunique())
    if not n: return "empty"
    # Explicit identifiers and leading-zero codes must not be interpreted as quantities.
    if ID_RE.search(name) or (non.str.match(r"^0\d+$").mean()>.05): return "identifier"
    if unique<=4 and set(non.str.casefold().unique()).issubset({"true","false","yes","no","y","n","0","1"}): return "boolean"
    if non.str.match(DATE_RE).mean()>=.95 and dates(non).notna().mean()>=.95: return "date"
    if numeric(non).notna().mean()>=.95: return "number"
    if unique<=min(60,max(15,int(n*.3))): return "category"
    return "text"

def typed(s,kind):
    if kind=="number": return numeric(s)
    if kind=="date": return dates(s)
    return canonical(s)

def scalar(v):
    if pd.isna(v): return None
    if isinstance(v,(np.integer,int)): return int(v)
    if isinstance(v,(np.floating,float)): return round(float(v),6) if math.isfinite(float(v)) else None
    if isinstance(v,pd.Timestamp): return v.isoformat()
    if isinstance(v,(bool,np.bool_)): return bool(v)
    return str(v)

def preview(df,limit=12):
    return {"columns":[str(c) for c in df.columns],"rows":[[scalar(v) for v in row] for row in df.head(limit).itertuples(index=False,name=None)]}

def quality(df):
    norm=pd.DataFrame({str(c):canonical(df[c]) for c in df.columns},index=df.index)
    missing=int(norm.isna().sum().sum()); duplicates=int(norm.duplicated().sum()); total=int(df.size)
    return {"rows":len(df),"columns":len(df.columns),"missing":missing,
            "missing_pct":round(missing/max(total,1)*100,2),"duplicates":duplicates,
            "completeness":round(100*(1-missing/max(total,1)),2)}

def profile(df,include_preview=True):
    columns=[]; nums={}; types={}
    for c in df.columns:
        kind=infer(df[c],str(c)); v=typed(df[c],kind); types[str(c)]=kind
        missing=int(v.isna().sum()); unique=int(v.nunique(dropna=True))
        item={"name":str(c),"type":kind,"missing":missing,"missing_pct":round(missing/max(len(df),1)*100,2),"unique":unique,"outliers":0}
        if kind=="number":
            valid=v.dropna()
            if len(valid):
                q1,q3=valid.quantile([.25,.75]);iqr=q3-q1
                outlier=int(((valid<q1-1.5*iqr)|(valid>q3+1.5*iqr)).sum()) if iqr>0 else 0
                item.update(mean=scalar(valid.mean()),median=scalar(valid.median()),min=scalar(valid.min()),max=scalar(valid.max()),
                            std=scalar(valid.std(ddof=0)),outliers=outlier)
                if len(nums)<12: nums[str(c)]=v
        elif kind=="date":
            item.update(min=scalar(v.min()),max=scalar(v.max()))
        elif kind in ("category","boolean","text"):
            counts=v.value_counts(dropna=True).head(8)
            item["top_values"]=[{"value":str(k)[:120],"count":int(n)} for k,n in counts.items()]
        columns.append(item)
    q=quality(df)
    q.update(numeric=sum(c["type"]=="number" for c in columns),categorical=sum(c["type"] in ("category","boolean") for c in columns))
    corr=[]
    if len(nums)>=2:
        cs=pd.DataFrame(nums).corr(min_periods=3)
        for i,a in enumerate(cs.columns):
            for b in cs.columns[i+1:]:
                r=cs.loc[a,b]
                if np.isfinite(r): corr.append({"x":a,"y":b,"r":round(float(r),4)})
        corr.sort(key=lambda x:abs(x["r"]),reverse=True)
        corr_matrix={"labels":list(cs.columns),"values":[[scalar(v) for v in row] for row in cs.to_numpy()]}
    else: corr_matrix={"labels":[],"values":[]}
    insights=[]
    if q["missing"]:
        worst=max(columns,key=lambda x:x["missing"])
        insights.append({"title":"Missing data needs attention","detail":f'{q["missing"]:,} missing or blank cells; {worst["name"]} has {worst["missing_pct"]:.1f}% missing or unusable values.',"action":"Find out why these values are missing before filling them in or removing them.","evidence":"E1"})
    else: insights.append({"title":"No missing values found","detail":"We did not find any recognized blank or missing values.","action":"Check that values are sensible and that the column meanings are correct.","evidence":"E1"})
    if q["duplicates"]:
        insights.append({"title":"Repeated records","detail":f'{q["duplicates"]:,} records contain the same information as another record.',"action":"Check whether these are genuine repeat events or accidental duplicates.","evidence":"E2"})
    if corr:
        top=corr[0]; insights.append({"title":"Two columns move together","detail":f'{top["x"]} and {top["y"]}: relationship score: {top["r"]:.2f} (from -1 to +1).',"action":"Look at the scatter chart. A relationship does not prove one column causes the other.","evidence":"E3"})
    out=[c for c in columns if c["outliers"]]
    if out:
        c=max(out,key=lambda v:v["outliers"]);insights.append({"title":"Unusual numbers to review","detail":f'{c["name"]} has {c["outliers"]:,} values far from the usual range.',"action":"Check whether these are valid events before changing or removing them.","evidence":"E4"})
    if len(insights)<3:
        insights.append({"title":"What your dataset contains","detail":f'{q["rows"]:,} rows, {q["columns"]} columns, {q["numeric"]} number-based columns.',"action":"Decide what question you want to answer before choosing key measures.","evidence":"E5"})
    result={"summary":q,"columns":columns,"correlations":corr[:12],"correlation_matrix":corr_matrix,"insights":insights[:5]}
    if include_preview: result["preview"]=preview(df)
    return result

def chart(df,kind,x=None,y=None,agg="count"):
    schema={str(c):infer(df[c],str(c)) for c in df.columns}
    if kind=="heatmap":
        p=profile(df,False)["correlation_matrix"]
        if len(p["labels"])<2: raise ValueError("A correlation matrix needs at least two numeric columns.")
        return {"title":"Numeric correlations","traces":[{"type":"heatmap","x":p["labels"],"y":p["labels"],"z":p["values"],"zmin":-1,"zmax":1,"colorscale":[[0,"#242424"],[.5,"#ffffff"],[1,"#69a6ff"]],"hovertemplate":"%{x} / %{y}: %{z:.3f}<extra></extra>"}],"x_label":"","y_label":"","note":"Values near +1 or -1 show stronger relationships. Blank cells mean there is not enough variation."}
    if x not in schema: raise ValueError("Select a valid column.")
    vx=typed(df[x],schema[x])
    if kind in ("histogram","box"):
        if schema[x]!="number": raise ValueError("Choose a numeric field for this chart.")
        v=vx.dropna(); values=[scalar(a) for a in v.sample(min(len(v),10000),random_state=42)] if len(v) else []
        if kind=="box": traces=[{"type":"box","y":values,"name":x,"marker":{"color":"#387bf4"},"boxpoints":"outliers"}]
        else: traces=[{"type":"histogram","x":values,"nbinsx":30,"marker":{"color":"#4d91ff","line":{"color":"#111","width":.6}}}]
        return {"title":f"{x} distribution","traces":traces,"x_label":x if kind=="histogram" else "","y_label":"Count" if kind=="histogram" else x,"note":f"Chart shows up to 10,000 valid records; {len(v):,} valid in total."}
    if kind=="scatter":
        if schema[x]!="number" or y not in schema or schema[y]!="number": raise ValueError("Select two number-based columns.")
        valid=pd.DataFrame({"x":vx,"y":numeric(df[y])}).dropna()
        valid=valid.sample(min(len(valid),2000),random_state=42)
        return {"title":f"{x} vs. {y}","traces":[{"type":"scatter","mode":"markers","x":[scalar(a) for a in valid.x],"y":[scalar(a) for a in valid.y],"marker":{"color":"#4b89e8","size":7,"opacity":.65}}],"x_label":x,"y_label":y,"note":"Shows up to 2,000 paired records. A pattern does not establish cause."}
    if kind not in ("bar","line"): raise ValueError("Unsupported chart type.")
    if agg not in ("count","sum","mean"): raise ValueError("Unsupported aggregation.")
    if agg!="count" and (y not in schema or schema[y]!="number"): raise ValueError("Choose a numeric measure for sum or mean.")
    if kind=="line" and schema[x] not in ("date","number"): raise ValueError("Line charts need a date or numeric x-axis.")
    keys=vx
    if schema[x]=="date": keys=vx.dt.to_period("M").astype("string").mask(vx.isna())
    if kind=="bar" and schema[x] not in ("date","number"): keys=vx.astype("string")
    if agg=="count": grouped=keys.value_counts(dropna=True)
    else:
        tmp=pd.DataFrame({"key":keys,"measure":numeric(df[y])}).dropna()
        grouped=tmp.groupby("key",observed=True).measure.agg(agg)
    if kind=="bar": grouped=grouped.nlargest(15)
    else: grouped=grouped.sort_index().iloc[:250]
    labels=[scalar(v) if schema[x]=="number" else str(v)[:100] for v in grouped.index]
    vals=[scalar(v) for v in grouped]
    title=f"{'Count' if agg=='count' else agg.title()+' of '+y} by {x}"
    trace={"type":"bar","x":labels,"y":vals,"marker":{"color":"#6ca6ff","line":{"color":"#151515","width":.7}}} if kind=="bar" else {"type":"scatter","mode":"lines+markers","x":labels,"y":vals,"line":{"color":"#171717","width":3},"marker":{"color":"#508dff","size":7}}
    return {"title":title,"traces":[trace],"x_label":x,"y_label":"Count" if agg=="count" else f"{agg.title()} {y}","note":"Top 15 groups." if kind=="bar" else "Dates are grouped by month, with up to 250 groups."}

def suggested_charts(df,p):
    nums=[c["name"] for c in p["columns"] if c["type"]=="number"]
    nums.sort(key=lambda n:0 if re.search(r"revenue|sales|amount|profit|turnover",n,re.I) else 1)
    cats=[c["name"] for c in p["columns"] if c["type"] in ("category","boolean")]
    dt=[c["name"] for c in p["columns"] if c["type"]=="date"]
    requests=[]
    if nums: requests.append(("histogram",nums[0],None,"count"))
    if cats: requests.append(("bar",cats[0],nums[0] if nums else None,"sum" if nums else "count"))
    if dt: requests.append(("line",dt[0],nums[0] if nums else None,"sum" if nums else "count"))
    if len(nums)>1:
        top=p["correlations"][0] if p["correlations"] else {"x":nums[0],"y":nums[1]}
        requests.append(("scatter",top["x"],top["y"],"count"))
    if len(nums)>1: requests.append(("heatmap",None,None,"count"))
    result=[]
    for a,b,c,d in requests[:4]:
        try: result.append(chart(df,a,b,c,d))
        except ValueError: pass
    return result

