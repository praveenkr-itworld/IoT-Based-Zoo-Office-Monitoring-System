# ZooCare — IoT-Based Zoo Management Staff Dashboard

A Flask + SQLite staff dashboard based on the supplied Phase-2 presentation.

## Features
- Staff login and session logout
- Overview with environmental readings, device status, alerts and people count
- Enclosure sensor history (temperature, humidity, LDR)
- Office lighting manual override event logging
- ESP32-CAM people-count history (count only; no identification)
- Alert review and acknowledgement
- Date-filtered sensor reports and CSV export
- HTTP JSON endpoints for ESP32 sensor readings and people-count data

## Run in VS Code (Ubuntu / Linux)

1. Extract the ZIP and open the `zoo_staff_dashboard` folder in VS Code.
2. Open **Terminal → New Terminal**.
3. Create and activate a virtual environment:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

4. Install Flask:

   ```bash
   pip install -r requirements.txt
   ```

5. Start the application:

   ```bash
   python app.py
   ```

6. Open this address in your browser:

   `http://127.0.0.1:5000`

## Demo login
- Username: `staff`
- Password: `staff123`

Change the demo password and `app.secret_key` before deployment. This is a development prototype, not a production-ready authentication system.

## ESP32 API examples

Sensor payload (device ID must exist in the `device` table):

```bash
curl -X POST http://127.0.0.1:5000/api/device-reading \
  -H "Content-Type: application/json" \
  -d '{"device_id":1,"temperature":27.5,"humidity":64,"ldr_value":520}'
```

People count payload:

```bash
curl -X POST http://127.0.0.1:5000/api/people-count \
  -H "Content-Type: application/json" \
  -d '{"camera_id":"CAM-01","count_value":6}'
```

## Important hardware note
The dashboard starts with sample records so the screens are visible immediately. The lighting ON/OFF buttons currently record a manual-override event in SQLite; they do **not** switch a physical relay. Actual PIR/LDR automation, relay control, DHT22 readings and ESP32-CAM counting require your hardware firmware and network integration.

## Database
SQLite database `zoo_management.db` is created automatically on first run. Tables follow the presentation's data model: `staff_user`, `device`, `sensor_reading`, `light_event`, `people_count`, `alert`, and `enclosure`.
