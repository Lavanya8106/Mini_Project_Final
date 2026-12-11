"""Step 2: clean the Kaggle data and train a simple Random Forest.
Predicts the next hour's household power (kW) from time features + recent usage."""
import joblib
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error

FEATURES = ["hour", "dayofweek", "month", "lag1", "lag24"]

df = pd.read_csv("data/household_power_consumption.txt", sep=";", na_values="?",
                 usecols=["Date", "Time", "Global_active_power"], low_memory=False)
df["timestamp"] = pd.to_datetime(df["Date"] + " " + df["Time"], format="%d/%m/%Y %H:%M:%S")

# hourly average power in kW
hourly = df.set_index("timestamp")["Global_active_power"].dropna().resample("h").mean().dropna()
hourly.to_csv("data/hourly.csv", header=["power_kw"])      # the simulator replays this file

d = pd.DataFrame({"power": hourly})
d["hour"] = d.index.hour
d["dayofweek"] = d.index.dayofweek
d["month"] = d.index.month
d["lag1"] = d["power"].shift(1)      # 1 hour ago
d["lag24"] = d["power"].shift(24)    # same hour yesterday
d = d.dropna()

X, y = d[FEATURES], d["power"]
split = int(len(d) * 0.8)            # train on the past, test on the future
model = RandomForestRegressor(n_estimators=100, max_depth=12, n_jobs=-1, random_state=42)
model.fit(X[:split], y[:split])

mae = mean_absolute_error(y[split:], model.predict(X[split:]))
print(f"Test MAE: {mae:.3f} kW   (average usage: {y.mean():.3f} kW)")

# train the final model on all data and save it
model.fit(X, y)
joblib.dump(model, "model.pkl")
print("Saved model.pkl")
