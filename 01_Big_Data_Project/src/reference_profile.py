"""Reference profiling of the raw PaySim CSV (pandas). Writes reports/profile.json.
Used to verify dataset facts independently of Spark."""
import json, os, sys, time
import pandas as pd
RAW = sys.argv[1] if len(sys.argv) > 1 else "data/raw/PS_20174392719_1491204439457_log.csv"
t=time.time()
df = pd.read_csv(RAW, dtype={"step":"int32","type":"category","amount":"float64","nameOrig":"string",
    "oldbalanceOrg":"float64","newbalanceOrig":"float64","nameDest":"string","oldbalanceDest":"float64",
    "newbalanceDest":"float64","isFraud":"int8","isFlaggedFraud":"int8"})
p = {"file_bytes": os.path.getsize(RAW), "rows": int(len(df)), "columns": list(df.columns), "n_columns": df.shape[1],
     "dtypes": {c:str(t) for c,t in df.dtypes.items()},
     "missing": {c:int(v) for c,v in df.isna().sum().items()},
     "duplicate_rows": int(df.duplicated().sum()),
     "fraud_counts": {str(k):int(v) for k,v in df.isFraud.value_counts().items()},
     "flagged_counts": {str(k):int(v) for k,v in df.isFlaggedFraud.value_counts().items()},
     "flagged_vs_fraud": {f"{a}_{b}":int(v) for (a,b),v in df.groupby(["isFlaggedFraud","isFraud"]).size().items()},
     "types": {str(k):int(v) for k,v in df.type.value_counts().items()},
     "fraud_by_type": {str(k):int(v) for k,v in df[df.isFraud==1].type.value_counts().items()},
     "step_min": int(df.step.min()), "step_max": int(df.step.max()), "n_steps": int(df.step.nunique()),
     "unique_nameOrig": int(df.nameOrig.nunique()), "unique_nameDest": int(df.nameDest.nunique()),
     "dest_prefix": {k:int(v) for k,v in df.nameDest.str[0].value_counts().items()},
     "orig_prefix": {k:int(v) for k,v in df.nameOrig.str[0].value_counts().items()},
     "zero_amount": int((df.amount==0).sum()),
     "describe": json.loads(df.describe().to_json()),
     "load_seconds": round(time.time()-t,1)}
os.makedirs("reports", exist_ok=True)
json.dump(p, open("reports/profile.json","w"), indent=2)
print(json.dumps({k:v for k,v in p.items() if k!="describe"}, indent=1))
