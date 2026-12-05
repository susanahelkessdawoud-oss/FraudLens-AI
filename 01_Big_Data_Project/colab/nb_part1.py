"""Cells for sections 0-3 of the Colab notebook (imported by build_colab_notebook.py)."""

CELLS = []
M = lambda s: CELLS.append(("markdown", s))  # noqa: E731
P = lambda s: CELLS.append(("code", s))      # noqa: E731

M(r"""# 🔎 FraudLens AI: Big Data Analytics notebook (Google Colab)
*Turning Financial Data into Fraud Intelligence* · Part 1 of the Explainable Mobile-Money Fraud Investigation Assistant
### Apache Spark (PySpark · Spark SQL · MLlib) → Machine Learning → Microsoft Power BI

This notebook runs the **complete project on all 6,362,620 PaySim transactions**. Spark does all of the data processing; pandas is only used to **plot small Spark aggregates** and to **check exported files**.

| # | Section | First full run | Demo mode |
|---|---|---|---|
| 1 | Environment Setup | 1–3 min | 1–2 min |
| 2 | Dataset Loading | 1–2 min | < 1 min |
| 3 | Dataset Profiling | 2–4 min | 2–4 min |
| 4 | PySpark Data Processing | 1–2 min | 1–2 min |
| 5 | Data Cleaning (+ Parquet) | 4–8 min | skipped (loads saved Parquet) |
| 6 | Spark SQL Analysis | 2–4 min | 2–4 min |
| 7 | Exploratory Data Analysis | 2–3 min | 2–3 min |
| 8 | Feature Engineering | 1–2 min | 1–2 min |
| 9 | Machine Learning (8 models) | **30–60 min** | skipped (loads saved models) |
| 10 | Model Evaluation | 2–4 min | 1–2 min |
| 11 | Power BI Data Export | 3–5 min | skipped if files exist |
| 12 | Final Results and Conclusions | < 1 min | < 1 min |

### Before you start (one time)
1. Upload these two files to the **top level of "My Drive"** in Google Drive:
   * `FraudLens_AI_FINAL_VERIFIED.zip`: the integrated project (this notebook's code, docs, tests, Power BI assets, ML project).
   * The Kaggle dataset ZIP (for example `archive (3).zip`), **or** the CSV `PS_20174392719_1491204439457_log.csv`.
2. In Colab, choose **Runtime › Change runtime type › CPU**. Spark does not use a GPU; High-RAM helps if you have it.
3. Choose **Runtime › Run all**, and allow Google Drive access when asked.

**Nothing to edit:** the notebook finds the files itself. Every result is saved to `My Drive/FraudLens_AI/` (Big Data outputs in `01_Big_Data_Project/`, Power BI tables in `04_Datasets_and_Artifacts/Dashboard_Data/`).

**If Colab disconnects:** run Section 1 again, then continue from the section where it stopped. Finished steps (Parquet, each trained model, exports) are saved to Drive and are **not** recomputed.""")

# ------------------------------------------------------------------ SECTION 1
M(r"""---
# 1. Environment Setup
**What this section does:** installs Java and PySpark, connects Google Drive, creates the project folders, and starts a SparkSession tuned for Colab.

**Why it is necessary:** Spark runs on the Java Virtual Machine. PySpark is the Python interface. Colab's local disk is erased when the session ends, so everything important is saved to Google Drive.

**Expected output:** Java and PySpark versions, ✅ lines for Drive and the folders, and a SparkSession summary showing `local[*]` and about 8 GB of driver memory.""")

M(r"""### 1.1 Settings: the only cell you may want to change
* `DEMO_MODE = True` for the **live presentation**. Heavy steps (Parquet writing, model training, exports) are loaded from Drive, never recomputed. Set it to True only after one complete run with `DEMO_MODE = False`.
* `FORCE_RERUN = True` recomputes everything even when saved outputs exist.""")
P(r"""DEMO_MODE   = False   # True during the live demonstration (after one complete run)
FORCE_RERUN = False   # True = ignore saved outputs and recompute everything
SEED        = 42
PROJECT_NAME = "FraudLens_AI"   # integrated project folder on Drive
CSV_NAME     = "PS_20174392719_1491204439457_log.csv"
EXPECTED_ROWS, EXPECTED_BYTES = 6_362_620, 493_534_783
print(f"DEMO_MODE={DEMO_MODE}  FORCE_RERUN={FORCE_RERUN}")""")

M(r"""### 1.2 Install Java and PySpark
Colab usually has Java already. If it doesn't, OpenJDK 17 is installed (about 1 minute). PySpark 3.5 is installed only when it is missing.""")
P(r"""import os, sys, subprocess, time, json, shutil, glob, zipfile, platform
def sh(cmd):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    return (r.stdout + r.stderr).strip()

java_v = sh("java -version 2>&1")
if not any(f'version "{v}' in java_v for v in ("11", "17", "21")):
    print("Installing OpenJDK 17 ...")
    sh("apt-get -qq update > /dev/null && apt-get -qq install -y openjdk-17-jdk-headless > /dev/null")
    java_v = sh("java -version 2>&1")
os.environ["JAVA_HOME"] = os.path.dirname(os.path.dirname(os.path.realpath(shutil.which("java"))))

try:
    import pyspark                      # Colab normally ships PySpark 3.5.x
except ImportError:
    print("Installing PySpark 3.5.3 ...")
    sh(f"{sys.executable} -m pip install -q pyspark==3.5.3")
    import pyspark

print("Java     :", java_v.splitlines()[0])
print("JAVA_HOME:", os.environ["JAVA_HOME"])
print("PySpark  :", pyspark.__version__)
print("Python   :", platform.python_version())""")

M(r"""### 1.3 Connect Google Drive and prepare the project folder
The notebook searches My Drive for the project bundle and the dataset, so **no paths need editing**. All outputs go to `My Drive/FraudLens_AI/`. Heavy processing uses Colab's fast local disk (`/content/work`), and results are then copied to Drive.""")
P(r"""IN_COLAB = "google.colab" in sys.modules
if IN_COLAB:
    from google.colab import drive
    drive.mount("/content/drive")
    DRIVE = "/content/drive/MyDrive"
else:                                   # allows running outside Colab too
    DRIVE = os.path.abspath("drive_MyDrive"); os.makedirs(DRIVE, exist_ok=True)

INTEGRATION_ROOT = os.path.join(DRIVE, PROJECT_NAME)                 # the whole integrated project
PROJECT = os.path.join(INTEGRATION_ROOT, "01_Big_Data_Project")      # this (Big Data) part of it
LOCAL   = "/content/work" if IN_COLAB else os.path.abspath("work")

# Extract the project ZIP once (code, docs, tests, Power BI assets, ML project)
if not os.path.isdir(os.path.join(PROJECT, "src")):
    bundles = sorted(glob.glob(os.path.join(DRIVE, f"{PROJECT_NAME}*.zip")) +
                     glob.glob(os.path.join(DRIVE, "*", f"{PROJECT_NAME}*.zip")))
    if bundles:
        print("Extracting project bundle:", bundles[0])
        with zipfile.ZipFile(bundles[0]) as z:
            z.extractall(DRIVE)
    else:
        print("⚠️ Project bundle zip not found in My Drive. The notebook still runs; "
              "Power BI docs and tests will be missing.")

P_ = lambda *p: os.path.join(PROJECT, *p)        # path on Google Drive
L_ = lambda *p: os.path.join(LOCAL, *p)          # path on Colab local disk
for d in ["data/raw", "data/processed/eda", "models/spark", "reports/figures", "reports/spark_sql_results"]:
    os.makedirs(P_(d), exist_ok=True)
DASHBOARD_DATA = os.path.join(INTEGRATION_ROOT, "04_Datasets_and_Artifacts", "Dashboard_Data")   # Power BI tables (shared)
POWERBI_DOCS   = os.path.join(INTEGRATION_ROOT, "03_Integrated_System", "Power_BI")               # Power BI guide/DAX/M
for d in [DASHBOARD_DATA, os.path.join(DASHBOARD_DATA, "parquet"), POWERBI_DOCS,
          os.path.join(INTEGRATION_ROOT, "04_Datasets_and_Artifacts", "Processed_Datasets")]:
    os.makedirs(d, exist_ok=True)
for d in ["raw", "tmp", "models"]:
    os.makedirs(L_(d), exist_ok=True)
print("✅ Project folder on Drive :", PROJECT)
print("✅ Fast local work folder  :", LOCAL)""")

M(r"""### 1.4 Helper functions
Small utilities used everywhere: section timing (stored in `reports/colab_run_log.json` as **execution evidence**), checks that print ✅/❌, and safe copying between Colab disk and Drive.""")
P(r"""from contextlib import contextmanager
RUNLOG_PATH = P_("reports", "colab_run_log.json")
RUNLOG = json.load(open(RUNLOG_PATH)) if os.path.exists(RUNLOG_PATH) else {"sections": {}, "facts": {}}

def save_runlog():
    with open(RUNLOG_PATH, "w") as fh:
        json.dump(RUNLOG, fh, indent=2, default=str)

@contextmanager
def timed(section):
    t0 = time.time(); print(f"▶ {section} started {time.strftime('%H:%M:%S')}")
    yield
    dt = round(time.time() - t0, 1)
    RUNLOG["sections"][section] = {"seconds": dt, "finished": time.strftime("%Y-%m-%d %H:%M:%S"),
                                   "demo_mode": DEMO_MODE}
    save_runlog(); print(f"⏱ {section} finished in {dt:.1f}s")

def check(condition, message):
    print(("✅ " if condition else "❌ ") + message)
    if not condition:
        raise AssertionError(message)

def fact(key, value):                      # key numbers kept for the final summary
    RUNLOG["facts"][key] = value; save_runlog(); return value

def done(path):                            # True if a saved output exists and may be reused
    return os.path.exists(path) and not FORCE_RERUN

def copy_to_drive(local_path, drive_path):
    if os.path.isdir(local_path):
        shutil.rmtree(drive_path, ignore_errors=True); shutil.copytree(local_path, drive_path)
    else:
        os.makedirs(os.path.dirname(drive_path), exist_ok=True); shutil.copy(local_path, drive_path)

def copy_from_drive(drive_path, local_path):
    if not os.path.exists(local_path):
        print(f"Restoring {os.path.basename(drive_path)} from Drive to local disk ...")
        if os.path.isdir(drive_path):
            shutil.copytree(drive_path, local_path)
        else:
            shutil.copy(drive_path, local_path)
print("Helpers ready. Previously completed sections:", list(RUNLOG["sections"]) or "none")""")

M(r"""### 1.5 Start Spark
* `local[*]` runs one Spark executor thread per CPU core (Colab: 2 cores). The **same code** runs on a cluster by changing only the master URL.
* Driver memory is set to about 60% of the machine's RAM (about 7–8 GB on standard Colab), leaving room for Python.
* `shuffle.partitions = 16` instead of the default 200, which suits a small machine. Adaptive Query Execution tunes it further at runtime.
* Kryo serialization is faster and more compact than Java serialization for shuffled data.""")
P(r"""from pyspark.sql import SparkSession, functions as F, Window
from pyspark.sql.types import (StructType, StructField, IntegerType, StringType, DoubleType, DecimalType)

total_gb = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1e9
driver_gb = max(4, min(12, int(total_gb * 0.6)))
spark = (SparkSession.builder
         .appName("BigData-FraudDetection")
         .master("local[*]")
         .config("spark.driver.memory", f"{driver_gb}g")
         .config("spark.sql.shuffle.partitions", "16")
         .config("spark.sql.adaptive.enabled", "true")
         .config("spark.serializer", "org.apache.spark.serializer.KryoSerializer")
         .config("spark.sql.execution.arrow.pyspark.enabled", "true")
         .config("spark.local.dir", L_("tmp"))
         .getOrCreate())
spark.sparkContext.setLogLevel("ERROR")
spark.sparkContext.setCheckpointDir(L_("tmp", "checkpoints"))
fact("machine_ram_gb", round(total_gb, 1)); fact("driver_memory_gb", driver_gb)
fact("cpu_cores", os.cpu_count()); fact("spark_version", spark.version)
print(f"Spark {spark.version} | master={spark.sparkContext.master} | cores={os.cpu_count()} | "
      f"RAM={total_gb:.1f} GB | driver memory={driver_gb} GB")
spark""")

M(r"""### 1.6 (Optional, good for the demo) Open the Spark UI
The Spark UI shows the jobs, stages and tasks Spark runs. Run the cell, then click the link to open it in a new tab.""")
P(r"""try:
    from google.colab import output
    output.serve_kernel_port_as_window(4040, path="/jobs/")
except Exception as e:
    print("Spark UI link only available in Colab:", e)""")

# ------------------------------------------------------------------ SECTION 2
M(r"""---
# 2. Dataset Loading
**What this section does:** finds the PaySim dataset (ZIP or CSV) in your Google Drive, extracts the CSV to Colab's fast local disk, and checks it byte for byte.

**Why it is necessary:** Spark reads a local file much faster than Drive's network file system. The size check guarantees we use the **original, unmodified** 493.5 MB file, never a sample.

**Dataset source:** *Synthetic Financial Datasets For Fraud Detection* (PaySim), Kaggle `ealaxi/paysim1`; E. A. Lopez-Rojas, A. Elmir, S. Axelsson, "PaySim: A financial mobile money simulator for fraud detection", EMSS 2016.

**Expected output:** `✅ CSV ready ... 493,534,783 bytes`.""")
P(r"""with timed("2 Dataset Loading"):
    LOCAL_CSV = L_("raw", CSV_NAME)
    if not (os.path.exists(LOCAL_CSV) and os.path.getsize(LOCAL_CSV) == EXPECTED_BYTES):
        search_dirs = [P_("data", "raw"), DRIVE, os.path.join(DRIVE, "*")]
        csvs = [p for d in search_dirs for p in glob.glob(os.path.join(d, CSV_NAME))]
        zips = [p for d in search_dirs for p in glob.glob(os.path.join(d, "*.zip"))
                if PROJECT_NAME not in os.path.basename(p)]
        if csvs:
            print("Copying CSV from Drive:", csvs[0]); shutil.copy(csvs[0], LOCAL_CSV)
        else:
            found = False
            for zp in zips:
                try:
                    with zipfile.ZipFile(zp) as z:
                        member = next((n for n in z.namelist() if n.endswith(CSV_NAME)), None)
                        if member:
                            print("Extracting", member, "from", zp)
                            with z.open(member) as src, open(LOCAL_CSV, "wb") as dst:
                                shutil.copyfileobj(src, dst, 16 * 1024 * 1024)
                            found = True; break
                except zipfile.BadZipFile:
                    continue
            if not found and os.path.exists(P_("kaggle.json")):
                print("Downloading from Kaggle with the kaggle.json in the project folder ...")
                os.makedirs(os.path.expanduser("~/.kaggle"), exist_ok=True)
                shutil.copy(P_("kaggle.json"), os.path.expanduser("~/.kaggle/kaggle.json"))
                os.chmod(os.path.expanduser("~/.kaggle/kaggle.json"), 0o600)
                print(sh(f"pip install -q kaggle && kaggle datasets download -d ealaxi/paysim1 -p {L_('raw')} --unzip"))
                found = os.path.exists(LOCAL_CSV)
            if not found:
                raise FileNotFoundError(
                    "Dataset not found. Upload the Kaggle ZIP (e.g. 'archive (3).zip') or the CSV "
                    f"'{CSV_NAME}' to the top level of My Drive, or to {P_('data','raw')}, then re-run this cell.")
    size = os.path.getsize(LOCAL_CSV)
    fact("csv_bytes", size)
    check(size == EXPECTED_BYTES, f"CSV ready at {LOCAL_CSV}: {size:,} bytes ({size/1e6:.1f} MB), original file size")""")

# ------------------------------------------------------------------ SECTION 3
M(r"""---
# 3. Dataset Profiling
**What this section does:** loads the full CSV into a Spark DataFrame with an **explicit schema**, then measures rows, columns, data types, missing values, duplicates, class balance, transaction types and descriptive statistics, all computed by Spark on all rows.

**Why it is necessary:** we must *measure* data quality, not assume it. The explicit schema avoids an extra full pass over 493 MB that `inferSchema=True` would need, and guarantees correct types.

**Expected output (verified on this file):** 6,362,620 rows · 11 columns · **0** missing values · **0** duplicates · 8,213 fraud (0.1291 %) · 5 types (CASH_OUT 2,237,500 · PAYMENT 2,151,495 · CASH_IN 1,399,284 · TRANSFER 532,909 · DEBIT 41,432).""")
P(r"""RAW_SCHEMA = StructType([
    StructField("step", IntegerType()), StructField("type", StringType()), StructField("amount", DoubleType()),
    StructField("nameOrig", StringType()), StructField("oldbalanceOrg", DoubleType()),
    StructField("newbalanceOrig", DoubleType()), StructField("nameDest", StringType()),
    StructField("oldbalanceDest", DoubleType()), StructField("newbalanceDest", DoubleType()),
    StructField("isFraud", IntegerType()), StructField("isFlaggedFraud", IntegerType())])

raw = spark.read.csv(LOCAL_CSV, header=True, schema=RAW_SCHEMA, mode="PERMISSIVE")
raw.printSchema()
print("Input partitions (parallel tasks per pass):", raw.rdd.getNumPartitions())""")

P(r"""with timed("3 Dataset Profiling"):
    raw.persist()                       # reused by every check below and by Section 5
    n_rows = raw.count()                # ACTION: Spark actually reads the file now
    fact("rows", n_rows); fact("columns", len(raw.columns))
    check(n_rows == EXPECTED_ROWS, f"Rows = {n_rows:,} (expected {EXPECTED_ROWS:,}): complete dataset, not a sample")
    check(len(raw.columns) == 11, f"Columns = {len(raw.columns)}")

    nulls = raw.select([F.sum(F.col(c).isNull().cast("int")).alias(c) for c in raw.columns]).first().asDict()
    print("\nMissing values per column:", nulls)
    fact("missing_values_total", sum(nulls.values()))
    dups = n_rows - raw.distinct().count()
    fact("duplicate_rows", dups)
    print(f"Exact duplicate rows: {dups:,}")

    print("\nClass balance (isFraud):")
    raw.groupBy("isFraud").count().withColumn("percent", F.round(100 * F.col("count") / n_rows, 4)).orderBy("isFraud").show()
    print("Transaction types:")
    raw.groupBy("type").agg(F.count("*").alias("transactions"), F.sum("isFraud").alias("fraud")) \
       .withColumn("share_%", F.round(100 * F.col("transactions") / n_rows, 2)).orderBy(F.desc("transactions")).show()
    print("Descriptive statistics (Spark describe):")
    raw.select("step", "amount", "oldbalanceOrg", "newbalanceOrig", "oldbalanceDest", "newbalanceDest").describe().show(truncate=12)
    n_fraud = raw.filter("isFraud = 1").count()
    fact("fraud_rows", n_fraud); fact("fraud_rate_pct", round(100 * n_fraud / n_rows, 4))
    check(sum(nulls.values()) == 0, "No missing values in any column (measured, not assumed)")
    print(f"ℹ️ Fraud = {n_fraud:,} ({100*n_fraud/n_rows:.4f} %), i.e. one fraud per {n_rows//n_fraud} transactions")""")

M(r"""**Explaining the actual output:**
* **Row count 6,362,620** proves the complete dataset was loaded, and it is far above the 500,000-record course requirement.
* **0 missing values and 0 duplicates**: the data is complete. Section 5 still applies cleaning rules and logs them, so the pipeline is safe for new data.
* **Class balance**: only 8,213 of 6.36M rows are fraud, about 1 in 775. A model that always says "legitimate" would be 99.87 % accurate, so accuracy alone is meaningless here, and we use precision, recall and PR-AUC.
* **Types**: CASH_OUT and PAYMENT dominate. Only TRANSFER and CASH_OUT contain fraud, which Section 6 confirms.
* **describe()**: amounts are extremely skewed (mean about 180K, max about 92M). That is why we later use log scales and amount buckets.""")
