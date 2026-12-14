# Marker Production Line

## Task 1 - Product and production line

This project simulates the production of an ink marker. The marker is assembled from four components: a writing tip, an ink tube, a body, and a cap. Each component is made and checked at its own station. Good parts wait in bins until one of each is available, then the line assembles a marker, performs final quality control, packages it, and records it as shipped. The simulation marks defective parts and markers as rejected and records the reason, such as a bent tip, leaking ink tube, cracked body, ill-fitting cap, or misalignment during assembly.

## Files

- `prod.py` - Python backend, production logic, defect checks, counters, simulated machine temperature, and optional InfluxDB telemetry.
- `hmi.py` - graphical Tkinter HMI with Start, Stop, Reset, production state, live counters, stage highlighting, and a rejection/fault log.
- `anim.py` - source code for the animated production-line diagram.
- `marker_production_line.gif` - generated animation showing the marker components moving through the stations.
- `docker-compose.yml` - starts InfluxDB and Grafana for local development.
- `grafana/` - provisions the InfluxDB data source and the marker production dashboard.

## Start InfluxDB and Grafana

Install and open Docker Desktop, then open PowerShell in this folder and run:

```powershell
docker compose up -d
```

Wait for the containers to finish starting. Grafana is at `http://localhost:3001` (login `admin` / `admin`). The provisioned **Marker Production Line** dashboard shows machine temperature, shipped markers, rejected items, component counts, and machine state. InfluxDB is available at `http://localhost:8087`.

These are local classroom demo credentials. Do not reuse them for a public or production server.

## Send telemetry from the Python line

The Python program uses the standard library to write InfluxDB v2 line protocol; no InfluxDB Python package is required. It sends `temperature_c` in degrees Celsius along with the machine state, good markers shipped, rejects, and part counts. Temperature rises toward a simulated operating level while the line is Productive and cools toward ambient while idle or stopped. In the same PowerShell window, configure the local connection and run the HMI:

```powershell
$env:INFLUX_URL = "http://localhost:8087"
$env:INFLUX_ORG = "lecture"
$env:INFLUX_BUCKET = "factory"
$env:INFLUX_TOKEN = "my-super-secret-token"
python hmi.py
```

Press **Start** to produce the selected number of markers. **Stop** halts the line; **Reset** clears counters and the rejection log. The HMI shows a fault message in its status area and log if the backend encounters an error. If InfluxDB is not configured or is unavailable, the production simulation continues locally.

You can run the backend without opening the HMI:

```powershell
python prod.py
```

## Regenerate the animated GIF

Pillow is needed only to rebuild the GIF; the supplied GIF is ready to view.

```powershell
python -m pip install pillow
python anim.py
```

## AI use and project limits

The assignment brief says AI-generated code must be disclosed. If you use this project in your submission, include the relevant AI prompt and output in your report appendix, explain any corrections you make, and describe the benefits and limits of AI assistance. Review and personalize the code before submitting. This is a software simulation; it does not control physical factory equipment.
