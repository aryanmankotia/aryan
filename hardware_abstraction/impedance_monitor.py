"""
Impedance Monitoring for AXION Gen-2
Real-time electrode impedance tracking and alerts.
"""

import numpy as np
import asyncio
from typing import Dict, List, Optional
from dataclasses import dataclass
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)


@dataclass
class ImpedanceAlert:
    """Impedance alert notification"""
    channel_id: int
    impedance_kohm: float
    threshold_kohm: float
    timestamp: datetime
    severity: str  # "warning", "critical"


class ImpedanceMonitor:
    """
    Automated impedance monitoring with alerts.

    Features:
    - Periodic impedance checks
    - Real-time alerts for high impedance
    - Historical tracking
    - Session quality reports
    """

    def __init__(
        self,
        warning_threshold: float = 30.0,
        critical_threshold: float = 50.0,
        check_interval: int = 300,  # seconds
    ):
        """
        Initialize impedance monitor.

        Args:
            warning_threshold: Warning level (kΩ)
            critical_threshold: Critical level (kΩ)
            check_interval: Time between checks (seconds)
        """
        self.warning_threshold = warning_threshold
        self.critical_threshold = critical_threshold
        self.check_interval = check_interval

        # History tracking
        self.impedance_history: List[Dict] = []
        self.alerts: List[ImpedanceAlert] = []

        # Monitoring task
        self.monitor_task: Optional[asyncio.Task] = None
        self.is_monitoring = False

    async def start_monitoring(self, hardware_interface) -> None:
        """Start automated impedance monitoring"""
        self.is_monitoring = True
        self.monitor_task = asyncio.create_task(self._monitor_loop(hardware_interface))
        logger.info(f"Impedance monitoring started (interval: {self.check_interval}s)")

    async def stop_monitoring(self) -> None:
        """Stop monitoring"""
        self.is_monitoring = False
        if self.monitor_task:
            self.monitor_task.cancel()
        logger.info("Impedance monitoring stopped")

    async def _monitor_loop(self, hardware_interface) -> None:
        """Background monitoring loop"""
        while self.is_monitoring:
            try:
                # Check impedances
                impedances = await hardware_interface.perform_impedance_check()

                # Record
                self._record_impedances(impedances)

                # Check for alerts
                self._check_alerts(impedances)

                # Wait for next check
                await asyncio.sleep(self.check_interval)

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Impedance monitor error: {e}")
                await asyncio.sleep(self.check_interval)

    def _record_impedances(self, impedances: Dict[int, float]) -> None:
        """Record impedance measurement"""
        record = {
            'timestamp': datetime.now(),
            'impedances': impedances.copy(),
        }
        self.impedance_history.append(record)

        # Keep last 24 hours
        if len(self.impedance_history) > 288:  # ~24h at 5min intervals
            self.impedance_history.pop(0)

    def _check_alerts(self, impedances: Dict[int, float]) -> None:
        """Check for impedance alerts"""
        for ch_id, impedance in impedances.items():
            if impedance > self.critical_threshold:
                alert = ImpedanceAlert(
                    channel_id=ch_id,
                    impedance_kohm=impedance,
                    threshold_kohm=self.critical_threshold,
                    timestamp=datetime.now(),
                    severity="critical"
                )
                self.alerts.append(alert)
                logger.warning(f"CRITICAL: Channel {ch_id} impedance {impedance:.1f}kΩ")

            elif impedance > self.warning_threshold:
                alert = ImpedanceAlert(
                    channel_id=ch_id,
                    impedance_kohm=impedance,
                    threshold_kohm=self.warning_threshold,
                    timestamp=datetime.now(),
                    severity="warning"
                )
                self.alerts.append(alert)
                logger.info(f"Warning: Channel {ch_id} impedance {impedance:.1f}kΩ")

    def get_session_report(self) -> Dict:
        """Generate session impedance report"""
        if not self.impedance_history:
            return {'status': 'no_data'}

        all_impedances = [list(record['impedances'].values()) for record in self.impedance_history]
        all_impedances_array = np.array(all_impedances)

        return {
            'num_checks': len(self.impedance_history),
            'duration': (self.impedance_history[-1]['timestamp'] - self.impedance_history[0]['timestamp']).total_seconds(),
            'mean_impedance': float(np.mean(all_impedances_array)),
            'max_impedance': float(np.max(all_impedances_array)),
            'min_impedance': float(np.min(all_impedances_array)),
            'num_warnings': len([a for a in self.alerts if a.severity == "warning"]),
            'num_critical': len([a for a in self.alerts if a.severity == "critical"]),
            'final_impedances': self.impedance_history[-1]['impedances'],
        }
