"""Run the complete PySpark pipeline end to end.

    python src/run_pipeline.py            # all stages
    python src/run_pipeline.py --stage sql

Stages: process -> sql -> ml -> plots
"""
import argparse
import subprocess
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent
STAGES = {"process": ["spark_processing.py"], "sql": ["spark_sql_analysis.py"],
          "ml": ["model_training.py"], "plots": ["eda_plots.py", "--ml"]}

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=list(STAGES) + ["all"], default="all")
    a = ap.parse_args()
    for name in (STAGES if a.stage == "all" else [a.stage]):
        print(f"\n========== stage: {name} ==========", flush=True)
        script, *args = STAGES[name]
        subprocess.run([sys.executable, str(SRC / script), *args], check=True)
