"""Separate Prophet process. Only monthly observations cross this boundary."""

import json, sys, subprocess
from pathlib import Path


def predict_series(observations, python, horizon=36):
    if len(observations) < 12:
        raise ValueError("At least 12 closed months required")
    result = subprocess.run(
        [python, "-I", str(Path(__file__).resolve())],
        input=json.dumps([observations, horizon], default=str),
        text=True,
        capture_output=True,
        timeout=240,
        check=True,
    )
    return json.loads(result.stdout)


def train(values, horizon):
    import pandas as pd
    from prophet import Prophet
    import numpy as np

    df = pd.DataFrame(sorted(values.items()), columns=["ds", "y"])
    df.ds = pd.to_datetime(df.ds + "-01")
    df.y = df.y.astype(float)
    if not np.isfinite(df.y).all() or not df.ds.equals(
        pd.Series(pd.date_range(df.ds.iloc[0], periods=len(df), freq="MS"))
    ):
        raise ValueError("Contiguous complete observations required")

    def fit(data, n):
        model = Prophet(
            yearly_seasonality=4 if len(data) >= 24 else False,
            weekly_seasonality=False,
            daily_seasonality=False,
            interval_width=0.8,
        )
        model.fit(data)
        return model.predict(
            model.make_future_dataframe(periods=n, freq="MS", include_history=False)
        )

    n = min(6, max(1, len(df) // 5))
    train = df.iloc[:-n]
    hold = df.y.iloc[-n:].values
    naive = (
        train.y.iloc[-12 : -12 + n].values
        if len(train) >= 24
        else np.repeat(train.y.iloc[-1], n)
    )
    test = fit(train, n).yhat.values
    forecast = fit(df, horizon)
    return dict(
        observations=len(df),
        training_end=str(train.ds.iloc[-1].date()),
        holdout=n,
        seasonal=len(df) >= 24,
        mae=float(abs(test - hold).mean()),
        baseline_mae=float(abs(naive - hold).mean()),
        bias=float((test - hold).mean()),
        suggestions=[
            dict(
                period=r.ds.strftime("%Y-%m"),
                low=round(r.yhat_lower, 2),
                amount=round(r.yhat, 2),
                high=round(r.yhat_upper, 2),
            )
            for r in forecast.itertuples()
        ],
    )


if __name__ == "__main__":
    print(json.dumps(train(*json.load(sys.stdin)), allow_nan=False))
