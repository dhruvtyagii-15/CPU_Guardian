# reuse same model as before
import numpy as np
from sklearn.ensemble import IsolationForest

class AnomalyDetector:
    def __init__(self):
        self.model = IsolationForest(contamination=0.01, random_state=42)
        self.trained = False
        self.buffer = []
    def add_sample(self, cpu, mem_kb):
        self.buffer.append([cpu, mem_kb])
        if len(self.buffer) > 500:
            self.buffer.pop(0)
    def maybe_train(self):
        if len(self.buffer) >= 50 and not self.trained:
            X = np.array(self.buffer)
            self.model.fit(X)
            self.trained = True
    def is_anomaly(self, cpu, mem_kb):
        if not self.trained:
            return False
        X = np.array([[cpu, mem_kb]])
        pred = self.model.predict(X)
        return pred[0] == -1
