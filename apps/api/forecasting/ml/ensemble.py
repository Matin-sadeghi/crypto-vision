"""Second stage: stacking, probability calibration and the abstention rule.

All three are learned only from *out-of-sample* base-model predictions (made by models
that never saw those rows), never set by hand:

  stacker     multinomial logistic regression on the base models' log-probabilities.
              Its coefficients are the learned model weights.
  calibrator  chosen among {none, temperature, Platt (one-vs-rest), isotonic} by
              forward-split log loss, then refit.
  abstention  a signal (BULLISH/BEARISH call) is issued only when the calibrated
              probability of that class clears a threshold chosen on validation data
              to maximise the *lower confidence bound* of the after-cost return per
              signal. If no threshold yields a positive bound, the horizon never signals.

The out-of-sample data are split chronologically: oldest half fits the stacker, the next
quarter fits candidate calibrators and the newest quarter selects the calibrator and the
threshold, so nothing is selected on the data it was fitted on.
"""

import warnings
from dataclasses import dataclass, field

import numpy as np
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from scipy.optimize import minimize_scalar

from .config import MAX_SHOWN_PROBABILITY, MIN_PROBABILITY, MIN_SIGNAL_COVERAGE, ROUND_TRIP_COST
from .labels import BEAR, BULL

EPS = 1e-6


def log_loss(p: np.ndarray, y: np.ndarray) -> float:
    return float(-np.mean(np.log(np.clip(p[np.arange(len(y)), y], EPS, 1))))


def _norm(p):
    p = np.clip(p, EPS, None)
    return p / p.sum(axis=1, keepdims=True)


def bounded(p):
    """Every class keeps at least MIN_PROBABILITY and none exceeds MAX_SHOWN_PROBABILITY."""
    p = _norm(p)
    for _ in range(3):
        p = _norm(np.clip(p, MIN_PROBABILITY, MAX_SHOWN_PROBABILITY))
    return p


# ---------------------------------------------------------------- stacker
@dataclass
class Stacker:
    models: list
    lr: LogisticRegression | None = None

    def features(self, probs: dict) -> np.ndarray:
        return np.hstack([np.log(np.clip(probs[m], EPS, 1)) for m in self.models])

    def fit(self, probs: dict, y: np.ndarray):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            self.lr = LogisticRegression(C=0.5, max_iter=2000).fit(self.features(probs), y)
        return self

    def predict(self, probs: dict) -> np.ndarray:
        p = self.lr.predict_proba(self.features(probs))
        out = np.full((len(p), 3), EPS)
        for j, c in enumerate(self.lr.classes_):
            out[:, int(c)] = p[:, j]
        return _norm(out)

    def weights(self) -> dict:
        """Share of the stacker's total absolute coefficient per base model."""
        coef = np.abs(self.lr.coef_)
        per = {m: float(coef[:, i * 3:(i + 1) * 3].sum()) for i, m in enumerate(self.models)}
        tot = sum(per.values()) or 1.0
        return {m: v / tot for m, v in per.items()}


# ---------------------------------------------------------------- calibrators
class Identity:
    name = "none"

    def fit(self, p, y):
        return self

    def transform(self, p):
        return p


class Temperature:
    name = "temperature"

    def fit(self, p, y):
        lp = np.log(np.clip(p, EPS, 1))
        res = minimize_scalar(lambda t: log_loss(_norm(np.exp(lp / t)), y), bounds=(0.3, 10), method="bounded")
        self.t = float(res.x)
        return self

    def transform(self, p):
        return _norm(np.exp(np.log(np.clip(p, EPS, 1)) / self.t))


class Platt:
    name = "platt"

    def fit(self, p, y):
        self.m = []
        for c in range(3):
            x = np.log(np.clip(p[:, [c]], EPS, 1)) - np.log(np.clip(1 - p[:, [c]], EPS, 1))
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                self.m.append(LogisticRegression(C=1e3).fit(x, (y == c).astype(int))
                              if len(np.unique(y == c)) > 1 else None)
        return self

    def transform(self, p):
        cols = []
        for c, m in enumerate(self.m):
            if m is None:
                cols.append(p[:, c])
                continue
            x = np.log(np.clip(p[:, [c]], EPS, 1)) - np.log(np.clip(1 - p[:, [c]], EPS, 1))
            cols.append(m.predict_proba(x)[:, 1])
        return _norm(np.column_stack(cols))


class Isotonic:
    name = "isotonic"

    def fit(self, p, y):
        self.m = [IsotonicRegression(out_of_bounds="clip", y_min=EPS, y_max=1).fit(p[:, c], (y == c).astype(float))
                  for c in range(3)]
        return self

    def transform(self, p):
        return _norm(np.column_stack([m.predict(p[:, c]) for c, m in enumerate(self.m)]))


CALIBRATORS = (Identity, Temperature, Platt, Isotonic)


class PriorOnly:
    name = "prior_only"
    lam = 0.0

    def transform(self, p, prior):
        return prior.copy()


class PriorBlend:
    """Calibrator followed by a learned blend with the class prior:
        q = lam * calibrated(p) + (1 - lam) * prior
    lam is fitted by log loss; a model without real skill gets lam ~ 0, i.e. it falls back
    to the historical base rates instead of showing confidence it has not earned."""

    def __init__(self, inner):
        self.inner = inner
        self.name = inner.name

    def fit(self, p, y, prior):
        self.inner.fit(p, y)
        q = self.inner.transform(p)
        grid = np.linspace(0, 1, 41)
        losses = [log_loss(bounded(l_ * q + (1 - l_) * prior), y) for l_ in grid]
        self.lam = float(grid[int(np.argmin(losses))])
        return self

    def transform(self, p, prior):
        return bounded(self.lam * self.inner.transform(p) + (1 - self.lam) * prior)


# ---------------------------------------------------------------- abstention
def signal_returns(p: np.ndarray, r: np.ndarray, theta: float) -> tuple[np.ndarray, np.ndarray]:
    """Direction (+1/-1/0) of each call at threshold theta and its after-cost return."""
    top = p.argmax(axis=1)
    d = np.where((top == BULL) & (p[:, BULL] >= theta), 1, np.where((top == BEAR) & (p[:, BEAR] >= theta), -1, 0))
    ret = d * np.expm1(r) - (d != 0) * ROUND_TRIP_COST
    return d, ret


def choose_threshold(p: np.ndarray, r: np.ndarray, h: int, grid=None) -> dict:
    grid = grid if grid is not None else np.round(np.arange(0.36, 0.86, 0.02), 2)
    best = {"theta": None, "lcb": 0.0, "coverage": 0.0, "mean": None, "n": 0}
    table = []
    for th in grid:
        d, ret = signal_returns(p, r, th)
        on = d != 0
        n = int(on.sum())
        cov = n / max(len(d), 1)
        if n < 30 or cov < MIN_SIGNAL_COVERAGE:
            table.append({"theta": float(th), "n": n, "coverage": cov, "mean": None, "lcb": None})
            continue
        n_eff = max(n / h, 2)  # overlapping h-day windows are not independent
        mean, sd = float(ret[on].mean()), float(ret[on].std(ddof=1))
        lcb = mean - sd / np.sqrt(n_eff)
        table.append({"theta": float(th), "n": n, "coverage": cov, "mean": mean, "lcb": lcb})
        if lcb > best["lcb"]:
            best = {"theta": float(th), "lcb": lcb, "coverage": cov, "mean": mean, "n": n}
    best["table"] = table
    return best


# ---------------------------------------------------------------- the whole second stage
@dataclass
class MetaModel:
    models: list
    h: int
    stacker: Stacker | None = None
    calibrator: object = None
    calibration_choice: dict = field(default_factory=dict)
    threshold: dict = field(default_factory=dict)

    def fit(self, probs: dict, y: np.ndarray, r: np.ndarray, order: np.ndarray, prior: np.ndarray):
        """`order` = dates of the rows (for chronological splitting); `prior` = per-row class
        base rates of the training window that produced each prediction."""
        idx = np.argsort(order, kind="stable")
        n = len(idx)
        a, b = idx[: n // 2], idx[n // 2: 3 * n // 4]
        c = idx[3 * n // 4:]
        sub = lambda ix: {m: probs[m][ix] for m in self.models}  # noqa: E731

        # 1) stacker on the oldest half
        st = Stacker(self.models).fit(sub(a), y[a])
        pb, pc = st.predict(sub(b)), st.predict(sub(c))
        # 2) calibrators (each with its prior blend) fit on b, compared on c
        scores, fitted = {}, {}
        for cls in CALIBRATORS:
            try:
                cal = PriorBlend(cls()).fit(pb, y[b], prior[b])
                scores[cls.name] = log_loss(cal.transform(pc, prior[c]), y[c])
                fitted[cls.name] = cls
            except Exception:
                continue
        # the "model off" option: pure base rates. If nothing beats it on held-out data,
        # the model is not allowed to express any opinion.
        scores["prior_only"] = log_loss(prior[c], y[c])
        choice = min(scores, key=scores.get)
        if choice == "prior_only":
            self.stacker = Stacker(self.models).fit(sub(idx), y[idx])
            self.calibrator = PriorOnly()
            self.threshold = {"theta": None, "reason": "no calibrated model beat the base rates"}
            self.calibration_choice = {"chosen": choice, "validation_log_loss": scores, "prior_blend": 0.0}
            return self
        # 3) threshold on c, with probabilities that neither the stacker nor calibrator saw
        cal_b = PriorBlend(fitted[choice]()).fit(pb, y[b], prior[b])
        self.threshold = choose_threshold(cal_b.transform(pc, prior[c]), r[c], self.h)
        # 4) refit stacker on a+b and the chosen calibrator on c (newest data) for use
        ab = np.concatenate([a, b])
        self.stacker = Stacker(self.models).fit(sub(ab), y[ab])
        self.calibrator = PriorBlend(fitted[choice]()).fit(self.stacker.predict(sub(c)), y[c], prior[c])
        self.calibration_choice = {"chosen": choice, "validation_log_loss": scores,
                                   "prior_blend": self.calibrator.lam}
        return self

    def predict(self, probs: dict, prior: np.ndarray) -> np.ndarray:
        # never show certainty, never rule a class out
        return bounded(self.calibrator.transform(self.stacker.predict(probs), prior))

    def signals(self, p: np.ndarray) -> np.ndarray:
        th = self.threshold.get("theta")
        if th is None:
            return np.zeros(len(p), dtype=int)
        top = p.argmax(axis=1)
        return np.where((top == BULL) & (p[:, BULL] >= th), 1, np.where((top == BEAR) & (p[:, BEAR] >= th), -1, 0))
