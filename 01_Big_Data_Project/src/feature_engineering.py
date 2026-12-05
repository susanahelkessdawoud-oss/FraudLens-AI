"""Phase 4A/4B - feature engineering and data preparation with Spark MLlib."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from pyspark.ml import Pipeline
from pyspark.ml.feature import StandardScaler, VectorAssembler
from pyspark.sql import functions as F

import config as C


def add_ml_features(df):
    """Model-specific columns on top of the derived columns from preprocessing.

    * Only TRANSFER and CASH_OUT are modelled: the data contain zero fraud in
      CASH_IN, DEBIT and PAYMENT (verified), so those rows carry no positive
      signal; they are scored as legitimate by rule.
    * Identifiers (nameOrig, nameDest) are NOT features. nameOrig is only used to
      derive a deterministic split key.
    * isFlaggedFraud is excluded: it is the output of the simulator's own rule
      and would leak information about the label.
    """
    return (df.filter(F.col("type").isin(C.FRAUD_PRONE_TYPES))
              .withColumn("label", F.col("isFraud").cast("double"))
              .withColumn("is_transfer", (F.col("type") == "TRANSFER").cast("int"))
              .withColumn("amount_to_orig_balance", F.col("amount") / (F.col("oldbalanceOrg") + 1.0))
              .withColumn("split_digit", F.pmod(F.substring("nameOrig", 2, 20).cast("long"), F.lit(10)))
              .withColumn("split",
                          F.when(F.col("split_digit").isin(C.TRAIN_DIGITS), "train")
                           .when(F.col("split_digit").isin(C.VALID_DIGITS), "validation")
                           .otherwise("test")))


def add_class_weights(train_df, other_dfs):
    """Balanced class weights computed on the TRAINING split only (no leakage).

    weight(class) = n_train / (2 * n_class). Fraud rows therefore get a weight
    of several hundred, so both classes contribute equally to the loss.
    """
    counts = {int(r["label"]): r["count"] for r in train_df.groupBy("label").count().collect()}
    n = counts[0] + counts[1]
    w_pos, w_neg = n / (2.0 * counts[1]), n / (2.0 * counts[0])
    expr = F.when(F.col("label") == 1.0, F.lit(w_pos)).otherwise(F.lit(w_neg))
    weighted = [d.withColumn("class_weight", expr) for d in [train_df] + list(other_dfs)]
    return weighted, {"train_counts": counts, "w_pos": w_pos, "w_neg": w_neg}


def build_pipeline(features, classifier, scale=False):
    """VectorAssembler (+ StandardScaler for linear models) + classifier.

    Scaling only matters for the linear model; trees split on thresholds and
    are scale-invariant. The scaler's mean/std are learnt from the training
    data only when Pipeline.fit() runs on the training split.
    """
    stages = [VectorAssembler(inputCols=features, outputCol="features_raw", handleInvalid="keep")]
    if scale:
        stages.append(StandardScaler(inputCol="features_raw", outputCol="features", withMean=True, withStd=True))
    else:
        stages[0].setOutputCol("features")
    classifier.setFeaturesCol("features").setLabelCol("label")
    return Pipeline(stages=stages + [classifier])
