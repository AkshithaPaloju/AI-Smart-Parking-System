# SmartPark AI QR and sensor integration

## QR entrance access
- Install requirements: `pip install -r requirements.txt`
- The entrance QR opens `/entry`, then the user logs in/registers and opens Find Parking.
- For a QR scanned by a phone, the web server must be reachable from that phone on the same network or via a deployed HTTPS domain.
- Set `PUBLIC_BASE_URL` before starting Flask, for example in PowerShell:
  `$env:PUBLIC_BASE_URL = "http://192.168.1.10:5000"`
  Replace the example IP with the computer's actual LAN IP. Do not use `127.0.0.1` in a QR scanned by another device.
- Display/print `http://YOUR_SERVER:5000/entry-qr.png` at the parking entrance.

## Booking and timer
- Selecting a duration reserves a slot but does not start the countdown.
- The demo page has a **Vehicle Arrived — Start Timer** button. Press it when the car actually reaches its slot.
- In production, connect an authenticated arrival sensor/attendant workflow to check-in rather than relying on the demo button.

## Sensor gateway API
POST JSON to `/api/sensor/update` with header `X-Sensor-Key`:
```json
{"slot_number": "A01", "status": "occupied"}
```
or
```json
{"slot_number": "A01", "status": "vacant"}
```
Use the configured `SENSOR_API_KEY`. A `vacant` update marks the latest active booking for that slot completed. The dashboard and Find Parking page read the database, so updated slot status is reflected on refresh.

Example PowerShell test:
```powershell
$headers = @{"X-Sensor-Key"="demo-sensor-key"}
$body = '{"slot_number":"A01","status":"occupied"}'
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:5000/api/sensor/update -Headers $headers -ContentType "application/json" -Body $body
```

## Important hardware limitation
This ZIP includes the software API and a demo check-in action. It does not include physical ultrasonic/IR sensors, a microcontroller, gate barrier, or a deployed push-notification service. Those must be installed and connected separately. Browser notifications work while the user's page is open and notification permission is granted; reliable background phone notifications need a service worker and push-notification provider.
