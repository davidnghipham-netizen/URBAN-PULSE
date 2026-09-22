# Urban Pulse MVP

A student research prototype for:

**Low-cost urban heat monitoring and prediction using IoT + data processing + machine learning.**

## 1. Requirements

- Windows 10/11
- Python 3.11+ recommended
- VS Code recommended

## 2. Create virtual environment

Open PowerShell inside this folder:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, use:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.venv\Scripts\Activate.ps1
```

## 3. Install packages

```powershell
pip install -r requirements.txt
```

## 4. Start backend

From the project root:

```powershell
uvicorn backend.main:app --reload
```

Keep this terminal open.

API:
http://127.0.0.1:8000

Interactive API documentation:
http://127.0.0.1:8000/docs

## 5. Start simulator

Open a SECOND terminal in the project root, activate the environment again, then:

```powershell
python sensor/simulator.py
```

You should see measurements being sent every 10 seconds.

## 6. Start dashboard

Open a THIRD terminal:

```powershell
streamlit run dashboard/app.py
```

Streamlit will open the dashboard in your browser.

## 7. Train the model

Let the simulator collect at least 20 observations.

Then open the dashboard and click:

**Train / retrain model**

The backend will train a Random Forest regression model and report:

- MAE
- RMSE
- R²

## 8. How the system works

```text
Synthetic sensor
      ↓
HTTP POST
      ↓
FastAPI
      ↓
SQLite
      ↓
Pandas
      ↓
Random Forest
      ↓
Streamlit
      ↓
Map + charts
```

Later, `sensor/simulator.py` can be replaced by the ESP32 node in `sensor/esp32_sensor.ino`.

## 9. Important research limitation

The simulator deliberately creates synthetic measurements. Therefore, model performance at this stage is NOT evidence that the system can accurately predict real urban temperature.

For a serious research project, collect real measurements from multiple locations and compare the model against a baseline.

## 10. Suggested next research milestones

1. Replace synthetic data with DHT22/ESP32 measurements.
2. Calibrate sensors against a reference thermometer.
3. Collect data for several weeks.
4. Add weather variables.
5. Compare linear regression, random forest and neural networks.
6. Evaluate spatial prediction at locations without sensors.
7. Investigate power consumption and sampling frequency.
8. Add anomaly detection for faulty sensors.
