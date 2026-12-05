"""Model zoo. Every model sees the same features and the same splits.

Hyper-parameters are fixed in advance (strongly regularised; daily crypto returns are
mostly noise) and are *not* tuned on test folds. Scalers / imputers live inside each
pipeline, so they are fit on training rows only.

LSTM/TCN are not included: with ~20k overlapping daily panel rows there is no evidence
they would beat boosted trees here, and the evaluation harness can add them later
through `MODEL_FACTORIES` without other changes.
"""

import os
import warnings

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

N_JOBS = max(1, min(8, (os.cpu_count() or 2) - 2))
SEED = 7


class Winsorizer(BaseEstimator, TransformerMixin):
    """Clips each column to its training 1st-99th percentile (linear models hate outliers)."""

    def fit(self, X, y=None):
        X = np.asarray(X, dtype=float)
        self.lo_ = np.nanpercentile(X, 1, axis=0)
        self.hi_ = np.nanpercentile(X, 99, axis=0)
        return self

    def transform(self, X):
        return np.clip(np.asarray(X, dtype=float), self.lo_, self.hi_)


def logreg():
    return make_pipeline(Winsorizer(), SimpleImputer(strategy="median", keep_empty_features=True),
                         StandardScaler(), LogisticRegression(C=0.02, max_iter=2000))


def random_forest():
    return make_pipeline(SimpleImputer(strategy="median", keep_empty_features=True), RandomForestClassifier(
        n_estimators=300, max_depth=6, min_samples_leaf=80, max_features=0.3,
        n_jobs=N_JOBS, random_state=SEED))


def lightgbm():
    from lightgbm import LGBMClassifier
    return LGBMClassifier(n_estimators=250, learning_rate=0.02, num_leaves=15, max_depth=4,
                          min_child_samples=150, subsample=0.7, subsample_freq=1, colsample_bytree=0.5,
                          reg_lambda=10.0, n_jobs=N_JOBS, random_state=SEED, verbose=-1)


def xgboost():
    from xgboost import XGBClassifier
    return XGBClassifier(n_estimators=250, learning_rate=0.02, max_depth=3, min_child_weight=30,
                         subsample=0.7, colsample_bytree=0.5, reg_lambda=10.0, tree_method="hist",
                         n_jobs=N_JOBS, random_state=SEED, objective="multi:softprob", verbosity=0)


def catboost():
    from catboost import CatBoostClassifier
    return CatBoostClassifier(iterations=300, learning_rate=0.03, depth=4, l2_leaf_reg=10.0,
                              loss_function="MultiClass", verbose=0, random_seed=SEED,
                              thread_count=N_JOBS, allow_writing_files=False)


MODEL_FACTORIES = {
    "logreg": logreg,
    "random_forest": random_forest,
    "lightgbm": lightgbm,
    "xgboost": xgboost,
    "catboost": catboost,
}

MODEL_LABELS = {"logreg": "Logistic Regression", "random_forest": "Random Forest",
                "lightgbm": "LightGBM", "xgboost": "XGBoost", "catboost": "CatBoost",
                "ensemble": "Stacked ensemble"}


def fit_model(name: str, X: pd.DataFrame, y: np.ndarray):
    model = MODEL_FACTORIES[name]()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        model.fit(X.to_numpy(dtype=float), y)
    return model


def predict_proba(model, X: pd.DataFrame) -> np.ndarray:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        p = model.predict_proba(X.to_numpy(dtype=float))
    classes = list(getattr(model, "classes_", range(3)))
    out = np.full((len(X), 3), 1e-6)
    for j, c in enumerate(classes):  # a class missing from training gets ~0
        out[:, int(c)] = p[:, j]
    return out / out.sum(axis=1, keepdims=True)


# ---------------------------------------------------------------- market regime (HMM)
class RegimeHMM:
    """3-state Gaussian HMM on BTC daily return and short volatility.

    Fit on training dates only. `filtered` runs the *forward* algorithm, so the regime
    probability at D uses data up to D only (hmmlearn's predict_proba smooths with
    future data and must not be used for features).
    States are ordered by mean return: 0 = bear, 1 = sideways, 2 = bull.
    """

    def __init__(self, n_states: int = 3):
        self.n_states = n_states
        self.model = None
        self.order = None

    @staticmethod
    def observations(btc_close: pd.Series) -> pd.DataFrame:
        r = np.log(btc_close).diff()
        return pd.DataFrame({"r": r, "lv": np.log(r.rolling(5).std() + 1e-4)}).dropna()

    def fit(self, obs: pd.DataFrame):
        from hmmlearn.hmm import GaussianHMM
        best, best_ll = None, -np.inf
        for seed in range(3):
            m = GaussianHMM(self.n_states, covariance_type="full", n_iter=200, random_state=seed)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                m.fit(obs.to_numpy())
                ll = m.score(obs.to_numpy())
            if ll > best_ll:
                best, best_ll = m, ll
        self.model = best
        self.order = np.argsort(best.means_[:, 0])
        return self

    def filtered(self, obs: pd.DataFrame) -> pd.DataFrame:
        m = self.model
        logb = m._compute_log_likelihood(obs.to_numpy())
        logA = np.log(m.transmat_ + 1e-300)
        alpha = np.log(m.startprob_ + 1e-300) + logb[0]
        out = np.empty_like(logb)
        alpha -= np.logaddexp.reduce(alpha)
        out[0] = alpha
        for t in range(1, len(logb)):
            alpha = np.logaddexp.reduce(alpha[:, None] + logA, axis=0) + logb[t]
            alpha -= np.logaddexp.reduce(alpha)
            out[t] = alpha
        p = np.exp(out)[:, self.order]
        return pd.DataFrame(p, index=obs.index, columns=["hmm_bear", "hmm_side", "hmm_bull"])
