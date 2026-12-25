import os
import pickle
import sqlite3
from datetime import datetime

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split


class CrowdPredictor:
    """Data-driven crowd monitoring and ML workload predictor."""

    MIN_TRAINING_SAMPLES = 10
    KITCHEN_CONCURRENT_CAPACITY = 3

    def __init__(self, db_path):
        self.db_path = db_path
        self.model_path = os.path.join(os.path.dirname(__file__), "crowd_model.pkl")
        self.model = None
        self.metrics = {"mae": None, "rmse": None, "r2": None, "samples": 0}
        self._load_model()

    def _connect(self):
        conn = sqlite3.connect(self.db_path, timeout=60, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _load_model(self):
        if os.path.exists(self.model_path):
            try:
                with open(self.model_path, "rb") as f:
                    saved = pickle.load(f)
                if isinstance(saved, dict) and "model" in saved:
                    self.model = saved["model"]
                    self.metrics = saved.get("metrics", self.metrics)
                else:
                    self.model = saved
                return True
            except Exception:
                self.model = None
        return False

    def get_live_workload(self):
        """Collect real-time active orders, quantities, prep times, and recent frequency."""
        conn = self._connect()
        cur = conn.cursor()

        cur.execute(
            """
            SELECT COUNT(*) AS active_orders
            FROM orders
            WHERE status IN ('pending', 'preparing')
            """
        )
        active_orders = int(cur.fetchone()["active_orders"] or 0)

        cur.execute(
            """
            SELECT
                COALESCE(SUM(oi.quantity), 0) AS active_items,
                COALESCE(SUM(oi.quantity * COALESCE(m.preparation_time, 10)), 0) AS total_prep_minutes
            FROM orders o
            JOIN order_items oi ON o.id = oi.order_id
            LEFT JOIN menu_items m ON oi.menu_item_id = m.id
            WHERE o.status IN ('pending', 'preparing')
            """
        )
        row = cur.fetchone()
        active_items = int(row["active_items"] or 0)
        total_prep_minutes = int(row["total_prep_minutes"] or 0)

        cur.execute(
            """
            SELECT
                SUM(CASE WHEN order_time >= datetime('now', '-15 minutes') THEN 1 ELSE 0 END) AS orders_15m,
                SUM(CASE WHEN order_time >= datetime('now', '-30 minutes') THEN 1 ELSE 0 END) AS orders_30m,
                SUM(CASE WHEN order_time >= datetime('now', '-60 minutes') THEN 1 ELSE 0 END) AS orders_60m
            FROM orders
            """
        )
        freq = cur.fetchone()
        conn.close()

        return {
            "active_orders": active_orders,
            "active_items": active_items,
            "total_prep_minutes": total_prep_minutes,
            "orders_last_15m": int(freq["orders_15m"] or 0),
            "orders_last_30m": int(freq["orders_30m"] or 0),
            "orders_last_60m": int(freq["orders_60m"] or 0),
        }

    def record_observation(self):
        """Log a real-time crowd observation snapshot (throttled to once every 5 mins)."""
        now = datetime.now()
        workload = self.get_live_workload()
        conn = self._connect()
        cur = conn.cursor()

        cur.execute(
            """
            SELECT observed_at FROM crowd_observations
            ORDER BY id DESC LIMIT 1
            """
        )
        last = cur.fetchone()
        if last and last["observed_at"]:
            try:
                last_dt = datetime.fromisoformat(last["observed_at"])
                if (now - last_dt).total_seconds() < 300:
                    conn.close()
                    return False
            except Exception:
                pass

        cur.execute(
            """
            INSERT INTO crowd_observations (
                observed_at, active_orders, active_items, total_prep_minutes,
                orders_last_15m, orders_last_30m, orders_last_60m,
                hour, day_of_week, is_weekend
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                now.isoformat(timespec="seconds"),
                workload["active_orders"],
                workload["active_items"],
                workload["total_prep_minutes"],
                workload["orders_last_15m"],
                workload["orders_last_30m"],
                workload["orders_last_60m"],
                now.hour,
                now.weekday(),
                1 if now.weekday() >= 5 else 0,
            ),
        )
        conn.commit()
        conn.close()
        return True

    def get_training_dataframe(self):
        """Build training dataset from actual orders and order_history (never fabricated)."""
        conn = self._connect()
        query = """
        SELECT
            CAST(strftime('%H', order_time) AS INTEGER) AS hour,
            (CAST(strftime('%w', order_time) AS INTEGER) + 6) % 7 AS day_of_week,
            COUNT(*) AS hourly_orders
        FROM orders
        WHERE order_time IS NOT NULL
        GROUP BY DATE(order_time), hour
        """
        df_orders = pd.read_sql_query(query, conn)

        df_hist = pd.read_sql_query(
            "SELECT hour, day_of_week, order_count AS hourly_orders FROM order_history",
            conn,
        )
        conn.close()

        df = pd.concat([df_orders, df_hist], ignore_index=True)
        if df.empty:
            return df

        df["hour"] = df["hour"].astype(int)
        df["day_of_week"] = df["day_of_week"].astype(int)
        df["is_weekend"] = (df["day_of_week"] >= 5).astype(int)
        return df

    def train_model(self):
        """Train RandomForestRegressor on real historical data and evaluate with MAE, RMSE, R2."""
        df = self.get_training_dataframe()
        sample_count = len(df)
        if sample_count < self.MIN_TRAINING_SAMPLES:
            self.model = None
            self.metrics = {"mae": None, "rmse": None, "r2": None, "samples": sample_count}
            return {
                "trained": False,
                "reason": f"Insufficient real historical data ({sample_count}/{self.MIN_TRAINING_SAMPLES} hourly samples).",
                "metrics": self.metrics,
            }

        X = df[["hour", "day_of_week", "is_weekend"]].values
        y = df["hourly_orders"].values

        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42
        )

        model = RandomForestRegressor(n_estimators=100, max_depth=10, random_state=42)
        model.fit(X_train, y_train)

        preds = model.predict(X_test)
        mae = float(mean_absolute_error(y_test, preds))
        rmse = float(np.sqrt(mean_squared_error(y_test, preds)))
        r2 = float(r2_score(y_test, preds)) if len(y_test) > 1 else 0.0

        self.model = model
        self.metrics = {
            "mae": round(mae, 3),
            "rmse": round(rmse, 3),
            "r2": round(r2, 3),
            "samples": sample_count,
        }

        with open(self.model_path, "wb") as f:
            pickle.dump({"model": self.model, "metrics": self.metrics}, f)

        return {"trained": True, "metrics": self.metrics}

    def _rule_based_hourly_rate(self, hour, day_of_week, workload):
        """Transparent rule-based fallback when historical data is insufficient."""
        base = 6.0
        if 12 <= hour <= 14:
            base = 24.0
        elif 16 <= hour <= 19:
            base = 16.0
        elif 8 <= hour <= 10:
            base = 12.0

        if day_of_week >= 5:
            base *= 0.7

        recent_rate = max(workload["orders_last_60m"], workload["orders_last_15m"] * 2)
        return round(max(base, float(recent_rate)), 1)

    def predict(self):
        """Return live workload, 15/30/60m predictions, wait time, and crowd level."""
        now = datetime.now()
        hour = now.hour
        day_of_week = now.weekday()
        is_weekend = 1 if day_of_week >= 5 else 0

        workload = self.get_live_workload()
        self.record_observation()

        using_fallback = self.model is None
        if not using_fallback:
            try:
                features = np.array([[hour, day_of_week, is_weekend]])
                hourly_pred = max(0.0, float(self.model.predict(features)[0]))
                model_type = "RandomForestRegressor"
            except Exception:
                using_fallback = True

        if using_fallback:
            hourly_pred = self._rule_based_hourly_rate(hour, day_of_week, workload)
            model_type = "rule_based_fallback"

        pred_60m = round(hourly_pred, 1)
        pred_30m = round(hourly_pred * 0.5, 1)
        pred_15m = round(hourly_pred * 0.25, 1)

        # Wait time based on active workload & kitchen capacity
        base_prep = workload["total_prep_minutes"] / max(1, self.KITCHEN_CONCURRENT_CAPACITY)
        queue_wait = workload["active_orders"] * 2.0
        estimated_wait_mins = max(2, int(round(base_prep + queue_wait)))

        # Crowd level based on active orders + predicted 15m workload
        pressure = workload["active_orders"] + pred_15m
        if pressure >= 15:
            crowd_level = "Very High"
            recommendation = "Very high order workload! Expect longer wait times."
        elif pressure >= 9:
            crowd_level = "High"
            recommendation = "High order workload. Order early to avoid delays."
        elif pressure >= 4:
            crowd_level = "Moderate"
            recommendation = "Moderate order workload. Reasonable wait time."
        else:
            crowd_level = "Low"
            recommendation = "Low order workload — great time to order!"

        wait_range = f"{estimated_wait_mins}-{estimated_wait_mins + 3} mins"
        next_rush = "12:30 PM - 1:30 PM" if hour < 12 else ("5:00 PM - 7:00 PM" if hour < 17 else "12:30 PM - 1:30 PM (Tomorrow)")

        # Log prediction history
        try:
            conn = self._connect()
            conn.execute(
                """
                INSERT INTO prediction_history (
                    predicted_at, model_type, crowd_level,
                    predicted_15m, predicted_30m, predicted_60m,
                    estimated_wait_mins, active_orders, mae, rmse, r2_score
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    now.isoformat(timespec="seconds"),
                    model_type,
                    crowd_level,
                    pred_15m,
                    pred_30m,
                    pred_60m,
                    estimated_wait_mins,
                    workload["active_orders"],
                    self.metrics.get("mae"),
                    self.metrics.get("rmse"),
                    self.metrics.get("r2"),
                ),
            )
            conn.commit()
            conn.close()
        except Exception:
            pass

        data_note = (
            "Using transparent rule-based fallback (insufficient historical data for ML)."
            if using_fallback
            else "Powered by RandomForestRegressor trained on actual order history."
        )

        return {
            # Backward-compatible keys
            "currentCrowd": crowd_level,
            "waitTime": wait_range,
            "recommendedTime": recommendation,
            "nextRushHour": next_rush,
            "crowd_level": crowd_level,
            "estimated_wait": wait_range,
            "best_time": next_rush,
            # Phase 1 detailed fields
            "active_orders": workload["active_orders"],
            "active_items": workload["active_items"],
            "total_prep_minutes": workload["total_prep_minutes"],
            "orders_last_15m": workload["orders_last_15m"],
            "orders_last_30m": workload["orders_last_30m"],
            "orders_last_60m": workload["orders_last_60m"],
            "predicted_15m": pred_15m,
            "predicted_30m": pred_30m,
            "predicted_60m": pred_60m,
            "estimated_wait_mins": estimated_wait_mins,
            "model_type": model_type,
            "using_fallback": using_fallback,
            "metrics": self.metrics,
            "data_note": data_note,
            "workload_disclaimer": "Represents predicted order workload, not physical seating occupancy.",
        }
