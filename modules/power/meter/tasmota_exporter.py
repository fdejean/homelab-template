"""Expose power and energy readings as Prometheus gauges."""
import json
import os
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TARGET = os.environ["METER_BASE_URL"].rstrip("/") + "/cm?cmnd=Status%208"
TIMEOUT = float(os.environ.get("SCRAPE_TIMEOUT", "5"))
PORT = int(os.environ.get("PORT", "8000"))

# Tasmota ENERGY JSON key -> (metric name, help). All gauges.
FIELDS = {
    "Power": ("tasmota_power_active_watts", "Active power (W)"),
    "ApparentPower": ("tasmota_power_apparent_voltamperes", "Apparent power (VA)"),
    "ReactivePower": ("tasmota_power_reactive_voltamperes", "Reactive power (VAR)"),
    "Factor": ("tasmota_power_factor", "Power factor (0-1)"),
    "Voltage": ("tasmota_voltage_volts", "Mains voltage (V)"),
    "Current": ("tasmota_current_amperes", "Current (A)"),
    "Today": ("tasmota_energy_today_kwh", "Energy used today (kWh)"),
    "Yesterday": ("tasmota_energy_yesterday_kwh", "Energy used yesterday (kWh)"),
    "Total": ("tasmota_energy_total_kwh", "Cumulative energy since reset (kWh)"),
}


def collect():
    lines, ok = [], 0
    try:
        with urllib.request.urlopen(TARGET, timeout=TIMEOUT) as resp:
            energy = json.load(resp)["StatusSNS"]["ENERGY"]
        for key, (name, help_) in FIELDS.items():
            if key in energy:
                lines += [f"# HELP {name} {help_}",
                          f"# TYPE {name} gauge",
                          f"{name} {float(energy[key])}"]
        ok = 1
    except (KeyError, ValueError, OSError):
        pass
    lines += ["# HELP tasmota_up Tasmota scrape succeeded (1) or failed (0)",
              "# TYPE tasmota_up gauge",
              f"tasmota_up {ok}"]
    return ("\n".join(lines) + "\n").encode()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/metrics"):
            body = collect()
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; version=0.0.4")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"tasmota-exporter - GET /metrics\n")

    def log_message(self, *_):  # keep the pod logs quiet
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
