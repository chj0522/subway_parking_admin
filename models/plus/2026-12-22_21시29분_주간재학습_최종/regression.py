"""Train and compare regressors on a fixed train/validation split."""

import numpy as np
import pandas as pd
from IPython.display import HTML, display
from lightgbm import LGBMRegressor
from sklearn.ensemble import (
    AdaBoostRegressor, ExtraTreesRegressor, GradientBoostingRegressor,
    HistGradientBoostingRegressor, RandomForestRegressor,
)
from sklearn.linear_model import (
    ElasticNet, LinearRegression, PoissonRegressor, QuantileRegressor, Ridge,
)
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.neighbors import KNeighborsRegressor
from sklearn.neural_network import MLPRegressor
from sklearn.svm import SVR
from sklearn.tree import DecisionTreeRegressor
from xgboost import XGBRegressor


class WeeklyNaive:
    """Forecast the last observed value for the same weekday and hour."""

    @staticmethod
    def slots(X):
        return X.index.dayofweek * 24 + X.index.hour

    def fit(self, X, y):
        values = pd.Series(y, index=X.index)
        self.last = values.groupby(self.slots(X)).last()
        self.by_hour = values.groupby(X.index.hour).mean()
        self.mean = values.mean()
        # In-sample baseline uses the preceding matching slot where available.
        self.fitted = values.groupby(self.slots(X)).shift().fillna(
            values.expanding().mean().shift()).fillna(self.mean)
        return self

    def predict(self, X):
        if X.index.equals(self.fitted.index):
            return self.fitted.to_numpy()
        return np.array([self.last.get(slot, self.by_hour.get(slot % 24, self.mean))
                         for slot in self.slots(X)])


class FourierRidge:
    """Daily harmonics with weekday-specific effects and a linear trend."""

    def design(self, index):
        phase = 2 * np.pi * index.hour.to_numpy()[:, None] * np.arange(1, 10) / 24
        daily = np.column_stack([np.ones(len(index)), np.sin(phase), np.cos(phase)])
        weekday = np.eye(7)[index.dayofweek]
        interactions = (weekday[:, :, None] * daily[:, None, :]).reshape(len(index), -1)
        return np.column_stack([(index - self.start).days / 365, daily, interactions])

    def fit(self, X, y):
        self.start = X.index[0]
        self.regressor = Ridge(alpha=1, solver="svd").fit(self.design(X.index), y)
        return self

    def predict(self, X):
        return self.regressor.predict(self.design(X.index)).clip(min=0)


class WeeklyAutoReg(FourierRidge):
    """Fourier regression with an AR(1) residual at a seven-day lag."""

    lag = pd.Timedelta(days=7)

    def fit(self, X, y):
        super().fit(X, y)
        errors = pd.Series(y - super().predict(X), index=X.index)
        previous = errors.reindex(X.index - self.lag).fillna(0).to_numpy()
        self.phi = np.clip(previous @ errors.to_numpy() / (previous @ previous + 1), -1, 1)
        self.errors = errors.to_dict()
        self.end = X.index[-1]
        return self

    def predict(self, X):
        # Use actual residuals only in training. Forecast later weeks recursively.
        history = self.errors.copy()
        forecasts = super().predict(X)
        for i, stamp in enumerate(X.index):
            correction = self.phi * history.get(stamp - self.lag, 0)
            if stamp > self.end:
                history[stamp] = correction
            forecasts[i] = max(0, forecasts[i] + correction)
        return forecasts


class SARIMA:
    """Hourly SARIMA(1,0,0)x(1,0,0,24) with missing observations."""

    def _exog(self, index):
        return None

    def fit(self, X, y):
        from statsmodels.tsa.statespace.sarimax import SARIMAX as StateSpaceModel

        series = pd.Series(np.asarray(y, dtype=float), index=X.index).asfreq("h")
        if not X.index.isin(series.index).all():
            raise ValueError("SARIMA requires timestamps aligned to an hourly grid")
        self.end = series.index[-1]
        self.scale = max(float(series.std(ddof=0)), 1.0)
        model = StateSpaceModel(
            series / self.scale, exog=self._exog(series.index),
            order=(1, 0, 0), seasonal_order=(1, 0, 0, 24),
            trend="c", concentrate_scale=True,
        )
        self.result = model.fit(disp=False, maxiter=80, low_memory=True)
        return self

    def predict(self, X):
        # Forecast every intervening hour without feeding validation targets back.
        values = self.result.fittedvalues
        if X.index[-1] > self.end:
            future = pd.date_range(self.end, X.index[-1], freq="h")[1:]
            forecast = self.result.forecast(steps=len(future), exog=self._exog(future))
            values = pd.concat([values, forecast])
        return (values.loc[X.index].to_numpy() * self.scale).clip(min=0)


class SARIMAX(SARIMA):
    """SARIMA with calendar regressors known throughout the forecast horizon."""

    def _exog(self, index):
        # Weekly harmonics distinguish weekdays even across unobserved weekends.
        phase = 2 * np.pi * (index.dayofweek * 24 + index.hour).to_numpy() / 168
        # Separate commute hours to capture sharp peaks in the daily profile.
        peaks = (index.hour.to_numpy()[:, None] == [7, 8, 9, 17, 18, 19])
        return np.column_stack([np.sin(phase), np.cos(phase),
                                np.sin(7 * phase), np.cos(7 * phase),
                                np.sin(14 * phase), np.cos(14 * phase), peaks])


class Regression:
    """승하차 인원 예측 모델을 학습하고 데이터별 성능을 비교한다."""

    def __init__(self, train_input, train_target, valid_input, valid_target):
        self.datasets = {
            "train": (train_input, np.asarray(train_target).ravel()),
            "valid": (valid_input, np.asarray(valid_target).ravel()),
        }
        self.models = self.create_models()
        # Keep the original tabular API when no timestamps are supplied.
        indexes = [getattr(X, "index", None) for X in (train_input, valid_input)]
        if any(isinstance(idx, pd.DatetimeIndex) for idx in indexes):
            for idx in indexes:
                if not (isinstance(idx, pd.DatetimeIndex) and len(idx) and idx.is_unique
                        and idx.is_monotonic_increasing and not idx.hasnans):
                    raise ValueError("Expected unique, increasing timestamps in both splits")
            if indexes[0][-1] >= indexes[1][0]:
                raise ValueError("Validation must start after training ends")
            for model in (WeeklyNaive(), FourierRidge(), WeeklyAutoReg(), SARIMA(), SARIMAX()):
                self.models[type(model).__name__] = model
        self.scores = None
        self.valid_predictions = None

    @staticmethod
    def create_models():
        models = [
            RandomForestRegressor(oob_score=True, n_jobs=-1, random_state=42),
            ExtraTreesRegressor(n_jobs=-1, random_state=42),
            GradientBoostingRegressor(random_state=42),
            HistGradientBoostingRegressor(random_state=42),
            XGBRegressor(tree_method="hist", random_state=42, objective="reg:squarederror"),
            LGBMRegressor(random_state=42, force_col_wise=True, verbosity=-1),
            KNeighborsRegressor(),
            SVR(),
            DecisionTreeRegressor(),
            AdaBoostRegressor(),
            MLPRegressor(),
            LinearRegression(),
            PoissonRegressor(),
            ElasticNet(),
            QuantileRegressor(),
        ]
        return {type(model).__name__: model for model in models}

    def fit(self):
        self.scores = None
        self.valid_predictions = None
        X, y = self.datasets["train"]
        for model in self.models.values():
            model.fit(X, y)
        return self

    def evaluate(self):
        results = []
        predictions = {}
        for name, model in self.models.items():
            for split, (X, actual) in self.datasets.items():
                predicted = np.asarray(model.predict(X)).ravel()
                if split == "valid":
                    predictions[name] = predicted
                results.append({
                    "모델": name,
                    "데이터": split,
                    "정확도(%)": 100 * np.mean(np.rint(predicted) == actual),
                    "MAE": mean_absolute_error(actual, predicted),
                    "RMSE": np.sqrt(mean_squared_error(actual, predicted)),
                    "R²": r2_score(actual, predicted),
                })
        scores = pd.DataFrame(results).set_index(["모델", "데이터"])
        order = scores.xs("valid", level="데이터")["MAE"].sort_values(kind="stable").index
        self.scores = scores.reindex(order, level="모델")
        X_valid, y_valid = self.datasets["valid"]
        index = X_valid.index if isinstance(X_valid, pd.DataFrame) else None
        self.valid_predictions = pd.DataFrame(
            {"정답": y_valid, **{name: predictions[name] for name in order}}, index=index
        )
        return self.scores

    def run(self):
        self.fit()
        scores = self.evaluate()
        expected = {(name, split) for name in self.models for split in self.datasets}
        if not scores.index.is_unique or set(scores.index) != expected:
            raise RuntimeError("Missing or duplicate model results")
        table = scores.round(3).to_html(max_rows=None, max_cols=None, notebook=True)
        display(HTML(f"<b>전체 모델 {len(self.models)}개 · 검증 MAE 오름차순</b>" + table))
