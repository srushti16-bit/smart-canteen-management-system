import sqlite3
import pandas as pd
import numpy as np
from datetime import datetime
import pickle
import os


class CrowdPredictor:
    """AI-based crowd prediction using machine learning"""

    def __init__(self, db_path):
        self.db_path = db_path
        self.model = None
        self.model_path = os.path.join(os.path.dirname(__file__), 'crowd_model.pkl')

    # --------------------------------------------------
    # DATABASE
    # --------------------------------------------------
    def get_historical_data(self):
        """Fetch historical order data from database"""
        conn = sqlite3.connect(self.db_path)

        query = """
        SELECT 
            date,
            hour,
            day_of_week,
            order_count
        FROM order_history
        ORDER BY date, hour
        """

        df = pd.read_sql_query(query, conn)
        conn.close()
        return df

    # --------------------------------------------------
    # FEATURE PREPARATION
    # --------------------------------------------------
    def prepare_features(self, df):
        if df.empty:
            return None, None

        df['is_weekend'] = df['day_of_week'] >= 5

        X = df[['hour', 'day_of_week', 'is_weekend']].values
        y = df['order_count'].values
        return X, y

    # --------------------------------------------------
    # MODEL TRAINING
    # --------------------------------------------------
    def train_model(self):
        try:
            from sklearn.ensemble import RandomForestRegressor
            from sklearn.model_selection import train_test_split

            df = self.get_historical_data()

            if len(df) < 10:
                print("⚠️ Not enough historical data for ML training")
                return False

            X, y = self.prepare_features(df)
            if X is None:
                return False

            X_train, X_test, y_train, y_test = train_test_split(
                X, y, test_size=0.2, random_state=42
            )

            self.model = RandomForestRegressor(
                n_estimators=100,
                max_depth=10,
                random_state=42
            )
            self.model.fit(X_train, y_train)

            score = self.model.score(X_test, y_test)
            print(f"✅ Model trained (R² score: {score:.2f})")

            with open(self.model_path, 'wb') as f:
                pickle.dump(self.model, f)

            return True

        except Exception as e:
            print(f"❌ Training error: {e}")
            return False

    # --------------------------------------------------
    # LOAD MODEL
    # --------------------------------------------------
    def load_model(self):
        try:
            if os.path.exists(self.model_path):
                with open(self.model_path, 'rb') as f:
                    self.model = pickle.load(f)
                return True
            return False
        except Exception as e:
            print(f"❌ Load model error: {e}")
            return False

    # --------------------------------------------------
    # PREDICTION
    # --------------------------------------------------
    def predict_crowd(self, hour=None, day_of_week=None):

        if hour is None or day_of_week is None:
            now = datetime.now()
            hour = now.hour
            day_of_week = now.weekday()  # 0=Monday, 6=Sunday

        if self.model is None:
            if not self.load_model():
                self.train_model()

        predicted_orders = None

        if self.model is not None:
            try:
                is_weekend = day_of_week >= 5
                features = np.array([[hour, day_of_week, is_weekend]])
                predicted_orders = int(self.model.predict(features)[0])
            except:
                predicted_orders = None

        if predicted_orders is None:
            predicted_orders = self._rule_based_prediction(hour, day_of_week)

        if predicted_orders > 35:
            crowd_level = "High"
            wait_time = "10-15 mins"
            recommendation = "High crowd expected! Order early."
        elif predicted_orders > 20:
            crowd_level = "Medium"
            wait_time = "5-8 mins"
            recommendation = "Moderate crowd. Good time to order."
        else:
            crowd_level = "Low"
            wait_time = "2-4 mins"
            recommendation = "Perfect time - minimal wait!"

        if hour < 12:
            next_rush = "12:30 PM - 1:30 PM (Lunch)"
        elif hour < 17:
            next_rush = "5:00 PM - 7:00 PM (Evening Snacks)"
        else:
            next_rush = "12:30 PM - 1:30 PM (Tomorrow)"

        return {
            "currentCrowd": crowd_level,
            "waitTime": wait_time,
            "recommendedTime": recommendation,
            "nextRushHour": next_rush,
            "predictedOrders": predicted_orders,
            "hour": hour,
            "dayOfWeek": day_of_week
        }

    # --------------------------------------------------
    # RULE BASED FALLBACK
    # --------------------------------------------------
    def _rule_based_prediction(self, hour, day_of_week):

        weekend_factor = 0.7 if day_of_week >= 5 else 1.0

        if 12 <= hour <= 14:
            base = 50 if hour == 13 else 45
        elif 16 <= hour <= 19:
            base = 35 if 17 <= hour <= 18 else 30
        elif 8 <= hour <= 10:
            base = 20
        else:
            base = 10

        return int(base * weekend_factor)

    # --------------------------------------------------
    # UPDATE ORDER HISTORY
    # --------------------------------------------------
    def update_order_history(self):
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cursor.execute("""
            CREATE TABLE IF NOT EXISTS order_history (
                date TEXT,
                hour INTEGER,
                day_of_week INTEGER,
                order_count INTEGER,
                total_revenue REAL,
                PRIMARY KEY (date, hour)
            )
            """)

            cursor.execute("""
            INSERT OR REPLACE INTO order_history
            SELECT 
                DATE(order_time),
                CAST(strftime('%H', order_time) AS INTEGER),
                (CAST(strftime('%w', order_time) AS INTEGER) + 6) % 7,
                COUNT(*),
                SUM(total_amount)
            FROM orders
            WHERE status='completed'
              AND DATE(order_time)=DATE('now')
            GROUP BY DATE(order_time), hour
            """)

            conn.commit()
            conn.close()
            print("✅ Order history updated")
            return True

        except Exception as e:
            print(f"❌ Update error: {e}")
            return False


# --------------------------------------------------
# UTILITY FUNCTIONS
# --------------------------------------------------
def get_prediction(db_path):
    return CrowdPredictor(db_path).predict_crowd()


def get_recommendations(db_path):
    return CrowdPredictor(db_path).get_recommendations()


def train_model(db_path):
    return CrowdPredictor(db_path).train_model()


def update_history(db_path):
    return CrowdPredictor(db_path).update_order_history()


# --------------------------------------------------
# TEST
# --------------------------------------------------
if __name__ == "__main__":
    db_path = "../../database/canteen.db"

    predictor = CrowdPredictor(db_path)

    print("\n📊 Prediction:")
    print(predictor.predict_crowd())

    print("\n🎓 Training model:")
    predictor.train_model()
