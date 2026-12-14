"""Backend simulation for a four-part marker production line."""

from __future__ import annotations

import random
import os
import threading
import time
from collections import deque
from dataclasses import dataclass
from enum import Enum, auto
from typing import Callable, Optional
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen


class Quality(Enum):
    OK = auto()
    DEFECTIVE = auto()


class InfluxWriter:
    """Optional InfluxDB v2 line-protocol writer (standard library only)."""

    def __init__(self) -> None:
        self.url = os.getenv("INFLUX_URL", "").rstrip("/")
        self.org = os.getenv("INFLUX_ORG", "")
        self.bucket = os.getenv("INFLUX_BUCKET", "")
        self.token = os.getenv("INFLUX_TOKEN", "")
        self.enabled = all((self.url, self.org, self.bucket, self.token))
        self.error_reported = False

    def write(self, state: str, counts: dict) -> None:
        if not self.enabled:
            return
        fields = [
            f'state="{state}"',
            f'temperature_c={counts["temperature_c"]:.2f}',
            f'good_markers={counts["shipped"]}i',
            f'rejected={counts["rejected"]}i',
            f'total_started={counts["assembled"]}i',
        ]
        for name, value in counts["made"].items():
            fields.append(f'parts_{name}={value}i')
        point = (
            "marker_line,line=marker " + ",".join(fields) + " "
            + str(time.time_ns())
        ).encode("utf-8")
        endpoint = (
            f"{self.url}/api/v2/write?org={quote(self.org)}"
            f"&bucket={quote(self.bucket)}&precision=ns"
        )
        request = Request(endpoint, data=point, method="POST", headers={
            "Authorization": f"Token {self.token}", "Content-Type": "text/plain",
        })
        try:
            with urlopen(request, timeout=0.5):
                pass
        except (HTTPError, URLError, TimeoutError, OSError) as exc:
            self.enabled = False
            if not self.error_reported:
                print(f"InfluxDB telemetry disabled: {exc}")
                self.error_reported = True


@dataclass
class Component:
    name: str
    serial: int
    quality: Quality = Quality.OK
    defect_reason: Optional[str] = None


@dataclass
class Marker:
    serial: int
    tip: Optional[Component] = None
    ink_tube: Optional[Component] = None
    body: Optional[Component] = None
    cap: Optional[Component] = None
    quality: Quality = Quality.OK
    defect_reason: Optional[str] = None
    packaged: bool = False

    def is_complete(self) -> bool:
        return all((self.tip, self.ink_tube, self.body, self.cap))


class ComponentMaker:
    DEFECTS = {
        "tip": "tip is bent or its writing point is missing",
        "ink_tube": "ink tube is empty or leaking",
        "body": "marker body is cracked or misshapen",
        "cap": "cap is cracked or does not fit the body",
    }

    def __init__(self, component_name: str, defect_rate: float = 0.05):
        self.component_name = component_name
        self.defect_rate = defect_rate
        self.processed = 0
        self.rejected = 0

    def process(self) -> Component:
        self.processed += 1
        defective = random.random() < self.defect_rate
        reason = self.DEFECTS[self.component_name] if defective else None
        if defective:
            self.rejected += 1
        return Component(
            self.component_name, self.processed,
            Quality.DEFECTIVE if defective else Quality.OK, reason,
        )


class QualityControl:
    def __init__(self, component_name: str):
        self.component_name = component_name
        self.processed = 0
        self.rejected = 0

    def process(self, component: Component) -> Optional[Component]:
        self.processed += 1
        if component.quality is Quality.DEFECTIVE:
            self.rejected += 1
            return None
        return component


class ProductionLine:
    COMPONENT_NAMES = ("tip", "ink_tube", "body", "cap")
    LABELS = {"tip": "Tip", "ink_tube": "Ink tube", "body": "Body", "cap": "Cap"}

    def __init__(self, event_callback: Optional[Callable[[dict], None]] = None,
                 stop_event: Optional[threading.Event] = None,
                 step_delay: float = 0.0):
        self.emit = event_callback or (lambda _event: None)
        self.stop_event = stop_event or threading.Event()
        self.step_delay = step_delay
        self.makers = {name: ComponentMaker(name) for name in self.COMPONENT_NAMES}
        self.qcs = {name: QualityControl(name) for name in self.COMPONENT_NAMES}
        self.bins = {name: deque() for name in self.COMPONENT_NAMES}
        self.assembly_defect_rate = 0.02
        self.assembled = 0
        self.rejected = 0
        self.started = 0
        self.shipped: list[Marker] = []
        self._marker_serial = 0
        self.state = "Standby"
        self.temperature_c = 23.0
        self.fault_message: Optional[str] = None
        self.influx = InfluxWriter()

    def _event(self, kind: str, **data) -> None:
        target_temperature = 34.0 if self.state == "Productive" else 24.0
        self.temperature_c += (target_temperature - self.temperature_c) * 0.08
        self.temperature_c += random.uniform(-0.12, 0.12)
        self.temperature_c = max(20.0, min(60.0, self.temperature_c))
        counts = {
            "made": {name: maker.processed for name, maker in self.makers.items()},
            "assembled": self.assembled,
            "rejected": self.rejected,
            "shipped": len(self.shipped),
            "temperature_c": round(self.temperature_c, 2),
        }
        event = {"type": kind, **data, "state": self.state, "counts": counts}
        self.emit(event)
        self.influx.write(self.state, counts)

    def _stage(self, stage: str, component: str) -> bool:
        if self.stop_event.is_set():
            return False
        self._event("stage", stage=stage, component=component)
        return not self.stop_event.wait(self.step_delay) if self.step_delay else not self.stop_event.is_set()

    def _refill_bins(self) -> None:
        for name in self.COMPONENT_NAMES:
            while not self.bins[name] and not self.stop_event.is_set():
                label = self.LABELS[name]
                if not self._stage(f"make_{name}", name):
                    return
                component = self.makers[name].process()
                self._event("component_made", component=name, serial=component.serial)
                if not self._stage(f"qc_{name}", name):
                    return
                accepted = self.qcs[name].process(component)
                if accepted is None:
                    self.rejected += 1
                    self._event("rejected", item=f"{label} #{component.serial}",
                                station=f"QC {label}", reason=component.defect_reason)
                else:
                    if not self._stage(f"bin_{name}", name):
                        return
                    self.bins[name].append(accepted)

    def _assemble_one(self) -> Optional[Marker]:
        if self.stop_event.is_set() or not self._stage("assembly", "marker"):
            return None
        parts = {name: self.bins[name].popleft() for name in self.COMPONENT_NAMES}
        self._marker_serial += 1
        self.started += 1
        defective = random.random() < self.assembly_defect_rate
        marker = Marker(
            serial=self._marker_serial,
            tip=parts["tip"], ink_tube=parts["ink_tube"],
            body=parts["body"], cap=parts["cap"],
            quality=Quality.DEFECTIVE if defective else Quality.OK,
            defect_reason="parts are misaligned during assembly" if defective else None,
        )
        self.assembled += 1
        if not self._stage("final_qc", "marker"):
            return None
        if not marker.is_complete() or marker.quality is Quality.DEFECTIVE:
            self.rejected += 1
            self._event("rejected", item=f"Marker #{marker.serial}",
                        station="Final QC", reason=marker.defect_reason or "missing component")
            return None
        if not self._stage("packaging", "marker"):
            return None
        marker.packaged = True
        if not self._stage("shipped", "marker"):
            return None
        self.shipped.append(marker)
        self._event("shipped", serial=marker.serial)
        return marker

    def run_until_stopped(self, target: Optional[int] = None) -> None:
        self.state = "Productive"
        self._event("status", message="Productive - line is running")
        try:
            while not self.stop_event.is_set() and (target is None or len(self.shipped) < target):
                self._refill_bins()
                if self.stop_event.is_set():
                    break
                self._assemble_one()
        except Exception as exc:
            self.state = "Faulted"
            self.fault_message = f"Production stopped after an error: {exc}"
            self._event("fault", message=self.fault_message)
        else:
            self.state = "Stopped" if self.stop_event.is_set() else "Standby"
            self._event("status", message=f"{self.state} - {len(self.shipped)} marker(s) shipped")
        self._event("stopped")

    def run(self, target: int = 5) -> None:
        """Run a command-line batch and print a short production report."""
        if target < 1:
            raise ValueError("target must be at least one")
        self.run_until_stopped(target)
        print("\nMarker production report")
        for name, maker in self.makers.items():
            print(f"{self.LABELS[name]:<12} made={maker.processed:<4} defective={maker.rejected}")
        print(f"Rejected markers/parts: {self.rejected}")
        print(f"Shipped markers: {len(self.shipped)}")


if __name__ == "__main__":
    random.seed(42)
    ProductionLine().run(target=5)
