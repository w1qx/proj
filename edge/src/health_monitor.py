"""Health monitor — CPU, memory, temperature, battery, and thermal throttling."""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field
from pathlib import Path

import psutil

from src.config import HealthConfig

logger = logging.getLogger(__name__)


@dataclass
class SystemMetrics:
    """Snapshot of system resource usage."""
    cpu_percent: float = 0.0
    memory_percent: float = 0.0
    memory_used_mb: float = 0.0
    temperature: float = 0.0
    disk_percent: float = 0.0
    battery_level: float = 100.0
    battery_charging: bool = True
    timestamp: float = field(default_factory=time.time)


class HealthMonitor:
    """
    Periodic system resource monitor with thermal throttling.

    - Monitors CPU, memory, temperature, disk, battery.
    - Triggers FPS throttling when temperature exceeds warning threshold.
    - Triggers operational alert + return-to-home on critical battery.
    """

    def __init__(self, config: HealthConfig):
        self.cfg = config
        self._latest = SystemMetrics()
        self._running = False
        self._on_throttle = None       # Callback: (target_fps: int) -> None
        self._on_battery_alert = None  # Callback: (level: float, critical: bool) -> None
        self._throttled = False

    def set_callbacks(
        self,
        on_throttle=None,
        on_battery_alert=None,
    ) -> None:
        """Register event callbacks."""
        self._on_throttle = on_throttle
        self._on_battery_alert = on_battery_alert

    async def start(self) -> None:
        """Start the monitoring loop."""
        self._running = True
        logger.info("Health monitor started (interval: %ds)", self.cfg.check_interval)

        while self._running:
            try:
                self._latest = self._collect_metrics()
                self._evaluate_thresholds(self._latest)
            except Exception as e:
                logger.error("Health check failed: %s", e)

            await asyncio.sleep(self.cfg.check_interval)

    def _collect_metrics(self) -> SystemMetrics:
        """Collect system metrics."""
        metrics = SystemMetrics()

        # CPU
        metrics.cpu_percent = psutil.cpu_percent(interval=0.1)

        # Memory
        mem = psutil.virtual_memory()
        metrics.memory_percent = mem.percent
        metrics.memory_used_mb = mem.used / (1024 * 1024)

        # Temperature
        metrics.temperature = self._get_temperature()

        # Disk
        try:
            disk = psutil.disk_usage("/")
            metrics.disk_percent = disk.percent
        except Exception:
            pass

        # Battery
        battery = psutil.sensors_battery()
        if battery:
            metrics.battery_level = battery.percent
            metrics.battery_charging = battery.power_plugged or False
        else:
            metrics.battery_level = 100.0
            metrics.battery_charging = True

        return metrics

    def _get_temperature(self) -> float:
        """Read CPU temperature from system sensors."""
        # Try psutil sensors
        try:
            temps = psutil.sensors_temperatures()
            if temps:
                for name, entries in temps.items():
                    if entries:
                        return entries[0].current
        except (AttributeError, Exception):
            pass

        # Raspberry Pi thermal zone
        thermal_path = Path("/sys/class/thermal/thermal_zone0/temp")
        if thermal_path.exists():
            try:
                return int(thermal_path.read_text().strip()) / 1000.0
            except Exception:
                pass

        return 0.0

    def _evaluate_thresholds(self, m: SystemMetrics) -> None:
        """Check thresholds and trigger callbacks."""
        # ── Temperature throttling ──
        if m.temperature >= self.cfg.temp_critical:
            target_fps = self.cfg.min_fps
            if self._on_throttle:
                self._on_throttle(target_fps)
            if not self._throttled:
                logger.warning(
                    "CRITICAL temperature %.1f°C — throttling to %d FPS",
                    m.temperature, target_fps,
                )
                self._throttled = True

        elif m.temperature >= self.cfg.temp_warning:
            # Linear interpolation between warning and critical
            ratio = (m.temperature - self.cfg.temp_warning) / (
                self.cfg.temp_critical - self.cfg.temp_warning
            )
            target_fps = max(
                self.cfg.min_fps,
                int(30 * (1 - ratio)),
            )
            if self._on_throttle:
                self._on_throttle(target_fps)
            if not self._throttled:
                logger.warning(
                    "Temperature %.1f°C — throttling to %d FPS",
                    m.temperature, target_fps,
                )
                self._throttled = True

        elif self._throttled:
            # Temperature recovered
            if self._on_throttle:
                self._on_throttle(30)
            self._throttled = False
            logger.info("Temperature recovered to %.1f°C", m.temperature)

        # ── Battery alerts ──
        if not m.battery_charging:
            if m.battery_level <= self.cfg.battery_critical:
                if self._on_battery_alert:
                    self._on_battery_alert(m.battery_level, critical=True)
                logger.critical("CRITICAL battery: %.1f%%", m.battery_level)

            elif m.battery_level <= self.cfg.battery_warning:
                if self._on_battery_alert:
                    self._on_battery_alert(m.battery_level, critical=False)
                logger.warning("Low battery: %.1f%%", m.battery_level)

        # ── Memory warning ──
        if m.memory_percent >= self.cfg.memory_warning_percent:
            logger.warning("High memory usage: %.1f%%", m.memory_percent)

    @property
    def metrics(self) -> SystemMetrics:
        return self._latest

    def stop(self) -> None:
        self._running = False

    def to_dict(self) -> dict:
        """Export metrics as dict (for health API / telemetry)."""
        m = self._latest
        return {
            "cpu_percent": m.cpu_percent,
            "memory_percent": m.memory_percent,
            "temperature": m.temperature,
            "battery_level": m.battery_level,
            "battery_charging": m.battery_charging,
            "disk_percent": m.disk_percent,
        }
