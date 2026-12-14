# Marker Production Line

A Python simulation of an ink-marker factory. Four component stations make and inspect tips, ink tubes, bodies, and caps. Accepted parts wait in bins for assembly; completed markers pass final quality control, packaging, and shipping. Defects are rejected with a recorded reason.

[View the project portfolio](https://hamza25aamir-sudo.github.io/markerproductionline/)

![Animated marker production line](marker_production_line.gif)

## Features

- **Production simulation:** component making and quality checks, assembly, final inspection, packaging, and shipping.
- **Operator HMI:** start a target batch, stop or reset the line, follow live counters and station activity, and review rejects and faults.
- **Monitoring:** optional InfluxDB telemetry and a preconfigured Grafana dashboard for production counts, machine state, and simulated temperature.
- **Animation:** a generated GIF that illustrates the flow of parts through the line.

## Requirements

- Windows, macOS, or Linux with **Python 3.10 or newer**. The HMI requires Tkinter; it is included with most standard Python installers. On Linux, install your distribution's Tkinter package if needed (often named `python3-tk`).
- **Docker Desktop** (or Docker Engine with the Compose plugin) for the optional InfluxDB and Grafana monitoring stack.

The production simulation and HMI use only the Python standard library. Pillow is only needed if you want to regenerate the GIF.

## Run the production line

Open a terminal in the repository folder. On Windows PowerShell:

```powershell
python --version
python hmi.py
```

Set a production target in the HMI and press **Start**. **Stop** ends the current run; **Reset** clears the counters and rejection log. The simulation also runs a command-line batch of five markers without the HMI:

```powershell
python prod.py
```

## Run InfluxDB and Grafana (optional)

Start the local monitoring services from the repository folder:

```powershell
docker compose up -d
```

Give InfluxDB and Grafana a short time to initialize. Then open:

- **Grafana:** [http://localhost:3001](http://localhost:3001) — sign in with `admin` / `admin` and open the **Marker Production Line** dashboard.
- **InfluxDB:** [http://localhost:8087](http://localhost:8087).

To send telemetry, run the HMI in a terminal configured with the local InfluxDB connection. In PowerShell:

```powershell
$env:INFLUX_URL = "http://localhost:8087"
$env:INFLUX_ORG = "lecture"
$env:INFLUX_BUCKET = "factory"
$env:INFLUX_TOKEN = "my-super-secret-token"
python hmi.py
```

Start a batch in the HMI to generate telemetry. The Python program writes directly to InfluxDB v2 using the standard library, so no InfluxDB Python package is needed. If InfluxDB is not configured or cannot be reached, the simulation continues locally and telemetry is disabled.

The Compose file uses preset demo credentials (`admin` / `admin` for Grafana and a local InfluxDB token) to make classroom setup straightforward. They are for local development only; change them before exposing these services to a network. The Compose file stores database data in named Docker volumes. Stop the services and keep the data with:

```powershell
docker compose down
```

To also delete the stored InfluxDB and Grafana data, use `docker compose down -v`.

## Regenerate the animation

The generated `marker_production_line.gif` is included. To recreate it, install Pillow and run:

```powershell
python -m pip install pillow
python anim.py
```

## Project files

| File or folder | Purpose |
| --- | --- |
| `prod.py` | Production model, defect and quality checks, counters, simulated temperature, and optional InfluxDB writer. |
| `hmi.py` | Tkinter operator interface for controlling and observing a batch. |
| `anim.py` | Generates the animated production-line diagram. |
| `marker_production_line.gif` | Animation displayed above. |
| `docker-compose.yml` | Local InfluxDB and Grafana services. |
| `grafana/dashboards/` | Provisioned production monitoring dashboard. |
| `grafana/provisioning/` | Grafana data source and dashboard setup. |
| `docs/` | Source and animation for the project portfolio website. |

## Project scope

This is an educational software simulation. It does not control physical factory equipment.

## AI assistance

OpenAI Codex assisted with creating the project portfolio website and writing this README, as well as repository setup and publishing. This statement describes that assistance; it does not claim authorship of the existing Python simulation files. If AI tools also contributed to code in `prod.py`, `hmi.py`, or `anim.py`, describe that contribution accurately in your coursework submission. Follow the assignment's disclosure rules and include the relevant prompts and AI-generated output in the report appendix if required. Review the submitted work and explain any changes you made.
