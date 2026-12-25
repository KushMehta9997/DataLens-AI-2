"""A clearly labeled synthetic retail dataset for the local demo."""
import numpy as np
import pandas as pd
def sample():
    rng=np.random.default_rng(23);n=240
    date=pd.date_range("2025-01-01",periods=n,freq="12h")
    units=rng.integers(1,12,n);price=rng.choice([19.5,29,49,79,129],n);discount=rng.choice([0,.05,.1,.2],n,p=[.48,.2,.22,.1])
    returned=rng.choice(["Yes","No"],n,p=[.18,.82])
    df=pd.DataFrame({"order_id":[f"ORD-{1000+i}" for i in range(n)],"order_date":date.strftime("%Y-%m-%d"),"region":rng.choice(["North","South","East","West"],n),"category":rng.choice(["Electronics","Home","Apparel","Office"],n),"channel":rng.choice(["Web","Store","Partner"],n),
       "units":units,"unit_price":price,"discount":discount,"revenue":np.round(units*price*(1-discount),2),"delivery_days":rng.integers(1,12,n),"returned":returned,
       "return_status":np.where(returned=="Yes","Processed","Not requested"),"constant_code":"Retail","notes":rng.choice(["priority","standard","gift",""],n)})
    df.loc[[3,9,21,35,94,150,198],"region"]=""
    df.loc[[4,19,42,84,126],"unit_price"]=np.nan
    df.loc[8,"delivery_days"]=45
    return pd.concat([df,df.iloc[[4,77]]],ignore_index=True).astype("string").fillna("")

