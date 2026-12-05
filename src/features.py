"""Final iteration (notebooks/06_final_model.ipynb): one learned model on
pair features, instead of one Valentine score plus a direction rule.

The second iteration (``combination.py``) left three weaknesses:

1. the direction came from the benchmark's naming convention (vw_ -> Table_
   -> ##Temp -> Final_), which a real database does not have;
2. every pair was scored on its own, although a derived table usually has one
   or two real sources among ~40 candidates;
3. the stacking model was linear on Valentine scores only.

The features below use only what a database offers without names: the
values (how much of B is found in A *and* of A in B), the size of the tables
(rows, columns), the catalog flag "base table of the original schema", and
how a pair compares with the other candidates of the same target and source.
Valentine's scores can be added as further features. The model is chosen by
cross-validation on ``train`` (folds grouped by target table), and reported
on the held-out splits ``test`` + ``multi``, as before.
"""

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

KEYS = ["split", "source", "target"]
COPIED = 0.8          # containment from which a target column counts as copied (as VALUE_MATCH in eda.py)
AGGREGATIONS = ["mean", "max", "top3", "cov", "wmean"]
# Scores that are also compared with the other candidates of the same target / source.
RELATIVE = ["fwd_mean", "fwd_top3", "fwd_wmean", "fwd_max", "asym_mean", "asym_top3"]


# --- 1. Value features ------------------------------------------------------------

def value_sets(data):
    """{(split, table): {column: set of distinct values as text}}."""
    return {(split, name): {c: set(df[c].dropna().astype(str)) for c in df.columns}
            for split, tables in data.items() for name, df in tables.items()}


def best_containment(source_sets, target_sets):
    """For every column of the target: the best share of its distinct values
    found in one source column, and the number of distinct values."""
    best, size = [], []
    for values in target_sets.values():
        best.append(max((len(values & s) / len(values) for s in source_sets.values()), default=0.0)
                    if values else 0.0)
        size.append(len(values))
    return np.array(best), np.array(size)


def summarise(best, size, prefix):
    """``mean``, ``max``, ``top3`` and ``cov`` (share of copied columns) as in
    the first iteration, and ``wmean``: the mean weighted by log(1 + distinct
    values), so that a column with three values (a small key) counts less than
    a column of names."""
    if len(best) == 0:
        return {f"{prefix}_{a}": 0.0 for a in AGGREGATIONS}
    ordered, weight = np.sort(best)[::-1], np.log1p(size)
    return {f"{prefix}_mean": best.mean(), f"{prefix}_max": ordered[0], f"{prefix}_top3": ordered[:3].mean(),
            f"{prefix}_cov": (best >= COPIED).mean(),
            f"{prefix}_wmean": float((best * weight).sum() / weight.sum()) if weight.sum() else 0.0}


# --- 2. All pair features ---------------------------------------------------------

def pair_features(data, pairs, tables):
    """One row per candidate pair A -> B:

    * ``fwd_*``: how much of B is found in A (the first-iteration signal);
    * ``bwd_*``: how much of A is found in B; ``asym_*`` = fwd - bwd: a
      derived table is found in its source more than the other way round;
    * ``log_rows_ratio``, ``log_cols_ratio``: size of B relative to A;
    * ``source_original``, ``target_original``: base table of the original
      schema (from the catalog, e.g. ``create_date``; never derived);
    * ``<score>~target_gap`` / ``~target_rank``: the pair's score minus the best
      score of all candidate sources of the same target, and its rank among
      them; the same per source (``~source_*``).
    """
    sets = value_sets(data)
    rows = []
    for p in pairs.itertuples():
        a, b = sets[(p.split, p.source)], sets[(p.split, p.target)]
        rows.append({**summarise(*best_containment(a, b), "fwd"), **summarise(*best_containment(b, a), "bwd")})
    feat = pd.concat([pairs.reset_index(drop=True), pd.DataFrame(rows)], axis=1)
    for a in AGGREGATIONS:
        feat[f"asym_{a}"] = feat[f"fwd_{a}"] - feat[f"bwd_{a}"]
    info = tables.set_index(["split", "table"])
    for side in ("source", "target"):
        idx = list(zip(feat.split, feat[side]))
        feat[f"{side}_rows"] = info.loc[idx, "rows"].to_numpy()
        feat[f"{side}_cols"] = info.loc[idx, "columns"].to_numpy()
        feat[f"{side}_original"] = (info.loc[idx, "kind"].to_numpy() == "original").astype(float)
    feat["log_rows_ratio"] = np.log1p(feat.target_rows) - np.log1p(feat.source_rows)
    feat["log_cols_ratio"] = np.log1p(feat.target_cols) - np.log1p(feat.source_cols)
    return add_relative(feat, RELATIVE)


def add_relative(feat, columns):
    """Compare each pair with the other candidates of the same target and of
    the same source (no labels are used)."""
    new = {}
    for by in ("target", "source"):
        group = feat.groupby(["split", by])
        for c in columns:
            new[f"{c}~{by}_gap"] = feat[c] - group[c].transform("max")
            new[f"{c}~{by}_rank"] = group[c].rank(ascending=False, pct=True)
    return pd.concat([feat.drop(columns=[c for c in new if c in feat.columns]), pd.DataFrame(new, index=feat.index)],
                     axis=1)


def add_valentine(feat, wide, relative=True):
    """Add the 24 ``matcher | aggregation`` scores of ``combination.wide_scores``
    (and, for the ``mean`` and ``top3`` scores, their relative versions)."""
    columns = [c for c in wide.columns if " | " in c]
    out = feat.merge(wide[KEYS + columns], on=KEYS, how="left")
    if relative:
        out = add_relative(out, [c for c in columns if c.endswith("| mean") or c.endswith("| top3")])
    return out


def feature_sets(feat):
    """Named feature groups (for the ablation)."""
    value = [f"{d}_{a}" for d in ("fwd", "bwd", "asym") for a in AGGREGATIONS]
    groups = {
        "value": value,
        "size": ["log_rows_ratio", "log_cols_ratio"],
        "catalog": ["source_original", "target_original"],
        "relative": [c for c in feat.columns if "~" in c and " | " not in c],
        "valentine": [c for c in feat.columns if " | " in c and "~" not in c],
        "valentine relative": [c for c in feat.columns if " | " in c and "~" in c],
    }
    return {k: v for k, v in groups.items() if v}


# --- 3. Models --------------------------------------------------------------------

MODELS = {
    "logistic regression (C=0.1)": lambda: make_pipeline(
        StandardScaler(), LogisticRegression(C=0.1, class_weight="balanced", max_iter=5000)),
    "logistic regression (C=1)": lambda: make_pipeline(
        StandardScaler(), LogisticRegression(C=1.0, class_weight="balanced", max_iter=5000)),
    "gradient boosting (depth 2)": lambda: HistGradientBoostingClassifier(
        max_depth=2, learning_rate=0.05, max_iter=200, l2_regularization=1.0, class_weight="balanced",
        random_state=0),
    "gradient boosting (depth 3)": lambda: HistGradientBoostingClassifier(
        max_depth=3, learning_rate=0.05, max_iter=200, l2_regularization=1.0, class_weight="balanced",
        random_state=0),
}


def cross_validate(feat, columns, models=MODELS, splits=("train",), folds=4):
    """Mean PR-AUC over grouped folds of the given splits (all candidate
    sources of one target stay in one fold)."""
    part = feat[feat.split.isin(splits)].reset_index(drop=True)
    rows = []
    for name, make in models.items():
        scores = []
        for fit, check in GroupKFold(n_splits=folds).split(part, groups=part.split + part.target):
            held = part.iloc[check]
            model = make().fit(part.iloc[fit][columns], part.iloc[fit].is_lineage.astype(int))
            scores.append(average_precision_score(held.is_lineage.astype(int),
                                                  model.predict_proba(held[columns])[:, 1]))
        rows.append({"model": name, "CV PR-AUC (train)": float(np.mean(scores))})
    return pd.DataFrame(rows).sort_values("CV PR-AUC (train)", ascending=False).reset_index(drop=True)


def out_of_fold(feat, columns, model, splits=("train",), folds=4):
    """Scores of the ``splits`` pairs, each predicted by a model that did not
    see its target (grouped folds). Use these, not the in-sample scores, to
    choose a threshold: the fitted model is almost perfect on its own training
    pairs."""
    part = feat[feat.split.isin(splits)].reset_index(drop=True)
    score = np.zeros(len(part))
    for fit, check in GroupKFold(n_splits=folds).split(part, groups=part.split + part.target):
        fitted = MODELS[model]().fit(part.iloc[fit][columns], part.iloc[fit].is_lineage.astype(int))
        score[check] = fitted.predict_proba(part.iloc[check][columns])[:, 1]
    return part.assign(score=score)


def fit_and_score(feat, columns, model, train_splits=("train",)):
    """Fit ``model`` on ``train_splits``; score every pair. Returns the scored
    pairs (column ``score``) and the fitted model."""
    train = feat[feat.split.isin(train_splits)]
    fitted = MODELS[model]().fit(train[columns], train.is_lineage.astype(int))
    keep = [c for c in feat.columns if c in ("split", "source", "target", "source_name", "target_name",
                                              "direction", "label", "is_lineage", "link")]
    return feat[keep].assign(score=fitted.predict_proba(feat[columns])[:, 1]), fitted
