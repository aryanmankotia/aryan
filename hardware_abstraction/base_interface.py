"""
Base Hardware Interface for AXION Gen-2
Abstract base class defining universal hardware interface for all BCI boards.

This module provides the foundation for hardware abstraction, ensuring consistent
API across different EEG acquisition boards (ADS series, OpenBCI, custom prototypes).
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Tuple, Callable
from enum import Enum
import numpy as np
import logging
import asyncio
from datetime import datetime

logger = logging.getLogger(__name__)


class ReferenceMode(Enum):
    """EEG reference configuration modes"""
    SINGLE_ENDED = "single_ended"
    DIFFERENTIAL = "differential"
    AVERAGE_REFERENCE = "average_reference"
    LAPLACIAN = "laplacian"
    SRB1 = "srb1"  # Stimulus Response Buffer 1
    SRB2 = "srb2"  # Stimulus Response Buffer 2


class GainSetting(Enum):
    """Programmable gain amplifier settings"""
    GAIN_1X = 1
    GAIN_2X = 2
    GAIN_4X = 4
    GAIN_6X = 6
    GAIN_8X = 8
    GAIN_12X = 12
    GAIN_24X = 24


class TestSignalMode(Enum):
    """Internal test signal generation modes"""
    OFF = "off"
    SQUARE_WAVE = "square_wave"
    DC = "dc"
    SINE_WAVE = "sine_wave"


class ConnectionStatus(Enum):
    """Hardware connection states"""
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    ERROR = "error"
    STREAMING = "streaming"


@dataclass
class HardwareCapabilities:
    """Hardware-specific capabilities and specifications"""
    board_type: str
    num_channels: int
    max_sampling_rate: int
    bit_resolution: int
    supports_impedance: bool
    supports_test_signal: bool
    supports_srb: bool
    supports_drl: bool
    min_gain: int
    max_gain: int
    available_gains: List[int]
    communication_protocol: str  # "serial", "usb", "wifi", "bluetooth"
    voltage_range: Tuple[float, float]  # (min_mv, max_mv)
    input_impedance: float  # MΩ
    cmrr: float  # Common Mode Rejection Ratio (dB)
    cost_estimate: float  # USD


@dataclass
class ChannelConfig:
    """Configuration for a single EEG channel"""
    channel_id: int
    enabled: bool = True
    gain: GainSetting = GainSetting.GAIN_24X
    reference_mode: ReferenceMode = ReferenceMode.AVERAGE_REFERENCE
    bias_enable: bool = True
    srb_enable: bool = True
    label: str = ""

    def __post_init__(self):
        if not self.label:
            self.label = f"CH{self.channel_id + 1}"


@dataclass
class BoardConfig:
    """Complete board configuration"""
    board_type: str
    sampling_rate: int
    channels: List[ChannelConfig]
    test_signal_mode: TestSignalMode = TestSignalMode.OFF
    drl_enable: bool = True
    srb_power_down: bool = False
    bias_voltage: float = 0.0  # VAVG for biasing

    # Performance monitoring
    target_latency_ms: float = 10.0
    impedance_check_interval: int = 300  # seconds

    # Safety thresholds
    max_impedance_kohm: float = 50.0
    saturation_threshold: float = 0.95  # 95% of ADC range


@dataclass
class EEGSample:
    """Single EEG data sample with metadata"""
    timestamp: float
    channel_data: np.ndarray  # Raw ADC values or microvolts
    sample_number: int
    board_type: str
    sampling_rate: int
    quality_score: Optional[float] = None
    impedances: Optional[np.ndarray] = None
    is_saturated: bool = False

    def to_dict(self) -> Dict:
        """Convert to dictionary for serialization"""
        return {
            'timestamp': self.timestamp,
            'channel_data': self.channel_data.tolist(),
            'sample_number': self.sample_number,
            'board_type': self.board_type,
            'sampling_rate': self.sampling_rate,
            'quality_score': self.quality_score,
            'impedances': self.impedances.tolist() if self.impedances is not None else None,
            'is_saturated': self.is_saturated,
        }


class BaseHardwareInterface(ABC):
    """
    Abstract base class for all EEG hardware interfaces.

    All hardware implementations (ADS series, OpenBCI, custom boards) must
    inherit from this class and implement all abstract methods.

    Design Principles:
    - Hardware-agnostic API
    - Async/await for non-blocking I/O
    - Thread-safe operations
    - Comprehensive error handling
    - Real-time performance monitoring
    - Safety-first design
    """

    def __init__(
        self,
        port: str,
        config: Optional[BoardConfig] = None,
        callback: Optional[Callable[[EEGSample], None]] = None
    ):
        """
        Initialize hardware interface.

        Args:
            port: Communication port (e.g., "/dev/ttyUSB0", "COM3", "192.168.1.100")
            config: Board configuration (optional, uses defaults if None)
            callback: Function called when new data arrives
        """
        self.port = port
        self.config = config or self._get_default_config()
        self.callback = callback

        # Connection state
        self.status = ConnectionStatus.DISCONNECTED
        self.connection_time: Optional[datetime] = None
        self.last_error: Optional[str] = None

        # Data streaming
        self.is_streaming = False
        self.sample_count = 0
        self.dropped_samples = 0

        # Performance metrics
        self.latency_history: List[float] = []
        self.max_latency_samples = 1000

        # Impedance tracking
        self.last_impedance_check: Optional[datetime] = None
        self.current_impedances: Optional[np.ndarray] = None

        # Safety monitoring
        self.saturation_events = 0
        self.high_impedance_warnings = 0

        # Async lock for thread safety
        self._lock = asyncio.Lock()

        logger.info(f"Initialized {self.__class__.__name__} on port {port}")

    # ============================================================================
    # ABSTRACT METHODS - Must be implemented by all hardware classes
    # ============================================================================

    @abstractmethod
    async def connect(self) -> bool:
        """
        Establish connection to hardware.

        Returns:
            True if connection successful, False otherwise

        Raises:
            ConnectionError: If hardware not found or communication fails
        """
        pass

    @abstractmethod
    async def disconnect(self) -> None:
        """
        Safely disconnect from hardware.
        Ensures all resources are released properly.
        """
        pass

    @abstractmethod
    async def start_streaming(self) -> bool:
        """
        Begin continuous EEG data acquisition.

        Returns:
            True if streaming started successfully

        Raises:
            RuntimeError: If not connected or already streaming
        """
        pass

    @abstractmethod
    async def stop_streaming(self) -> None:
        """
        Stop EEG data acquisition.
        """
        pass

    @abstractmethod
    async def configure_channel(self, channel_id: int, config: ChannelConfig) -> bool:
        """
        Configure a specific EEG channel.

        Args:
            channel_id: Channel number (0-indexed)
            config: Channel configuration

        Returns:
            True if configuration successful
        """
        pass

    @abstractmethod
    async def check_impedance(self, channel_id: Optional[int] = None) -> np.ndarray:
        """
        Measure electrode impedances.

        Args:
            channel_id: Specific channel to check, or None for all channels

        Returns:
            Array of impedance values in kΩ

        Implementation should complete in <1 second per channel.
        """
        pass

    @abstractmethod
    async def set_test_signal(self, mode: TestSignalMode) -> bool:
        """
        Enable/disable internal test signal generation.

        Args:
            mode: Test signal mode

        Returns:
            True if successful
        """
        pass

    @abstractmethod
    async def set_gain(self, channel_id: int, gain: GainSetting) -> bool:
        """
        Set programmable gain for a channel.

        Args:
            channel_id: Channel number (0-indexed)
            gain: Gain setting

        Returns:
            True if successful
        """
        pass

    @abstractmethod
    async def set_reference_mode(self, mode: ReferenceMode) -> bool:
        """
        Configure reference electrode mode.

        Args:
            mode: Reference mode

        Returns:
            True if successful
        """
        pass

    @abstractmethod
    def get_capabilities(self) -> HardwareCapabilities:
        """
        Get hardware-specific capabilities and specifications.

        Returns:
            Hardware capabilities dataclass
        """
        pass

    @abstractmethod
    async def reset_board(self) -> bool:
        """
        Perform hardware reset.

        Returns:
            True if reset successful
        """
        pass

    # ============================================================================
    # COMMON METHODS - Shared functionality across all hardware
    # ============================================================================

    async def configure_board(self, config: BoardConfig) -> bool:
        """
        Apply complete board configuration.

        Args:
            config: Board configuration

        Returns:
            True if all configuration successful
        """
        async with self._lock:
            self.config = config

            # Configure each channel
            for channel_config in config.channels:
                success = await self.configure_channel(
                    channel_config.channel_id,
                    channel_config
                )
                if not success:
                    logger.error(f"Failed to configure channel {channel_config.channel_id}")
                    return False

            # Set test signal mode
            await self.set_test_signal(config.test_signal_mode)

            logger.info(f"Board configured successfully: {config.board_type}")
            return True

    async def perform_impedance_check(self) -> Dict[int, float]:
        """
        Perform impedance check on all enabled channels.

        Returns:
            Dictionary mapping channel_id to impedance in kΩ
        """
        impedances = await self.check_impedance()
        self.current_impedances = impedances
        self.last_impedance_check = datetime.now()

        # Check for high impedance warnings
        high_impedance_channels = []
        for ch_idx, imp in enumerate(impedances):
            if imp > self.config.max_impedance_kohm:
                high_impedance_channels.append(ch_idx)
                self.high_impedance_warnings += 1

        if high_impedance_channels:
            logger.warning(
                f"High impedance detected on channels: {high_impedance_channels}. "
                f"Values: {impedances[high_impedance_channels]} kΩ"
            )

        return {i: imp for i, imp in enumerate(impedances)}

    def calculate_signal_quality(self, recent_samples: np.ndarray) -> float:
        """
        Calculate real-time signal quality score.

        Args:
            recent_samples: Recent EEG data (shape: [n_samples, n_channels])

        Returns:
            Quality score 0.0 (poor) to 1.0 (excellent)
        """
        if recent_samples.size == 0:
            return 0.0

        # Multiple quality metrics
        scores = []

        # 1. Check for saturation
        caps = self.get_capabilities()
        voltage_range = caps.voltage_range
        saturation_count = np.sum(
            (recent_samples <= voltage_range[0] * 1.05) |
            (recent_samples >= voltage_range[1] * 0.95)
        )
        saturation_score = 1.0 - (saturation_count / recent_samples.size)
        scores.append(saturation_score)

        # 2. Signal-to-noise ratio estimate
        signal_power = np.var(recent_samples, axis=0)
        noise_floor = np.percentile(signal_power, 10)
        snr_score = np.clip(np.mean(signal_power) / (noise_floor + 1e-9), 0, 1)
        scores.append(snr_score)

        # 3. Impedance-based score (if available)
        if self.current_impedances is not None:
            impedance_score = np.mean(
                np.clip(1.0 - self.current_impedances / self.config.max_impedance_kohm, 0, 1)
            )
            scores.append(impedance_score)

        # Combined score
        quality = np.mean(scores)
        return float(quality)

    def get_status_report(self) -> Dict:
        """
        Get comprehensive hardware status report.

        Returns:
            Dictionary with current status, metrics, and diagnostics
        """
        return {
            'board_type': self.config.board_type,
            'status': self.status.value,
            'is_streaming': self.is_streaming,
            'connection_time': self.connection_time.isoformat() if self.connection_time else None,
            'sample_count': self.sample_count,
            'dropped_samples': self.dropped_samples,
            'drop_rate': self.dropped_samples / max(self.sample_count, 1),
            'avg_latency_ms': np.mean(self.latency_history) if self.latency_history else None,
            'p99_latency_ms': np.percentile(self.latency_history, 99) if len(self.latency_history) > 10 else None,
            'current_impedances': self.current_impedances.tolist() if self.current_impedances is not None else None,
            'last_impedance_check': self.last_impedance_check.isoformat() if self.last_impedance_check else None,
            'saturation_events': self.saturation_events,
            'high_impedance_warnings': self.high_impedance_warnings,
            'last_error': self.last_error,
        }

    def _update_latency(self, latency_ms: float) -> None:
        """Track latency metric"""
        self.latency_history.append(latency_ms)
        if len(self.latency_history) > self.max_latency_samples:
            self.latency_history.pop(0)

        # Alert if latency exceeds target
        if latency_ms > self.config.target_latency_ms:
            logger.warning(f"High latency detected: {latency_ms:.2f}ms (target: {self.config.target_latency_ms}ms)")

    @abstractmethod
    def _get_default_config(self) -> BoardConfig:
        """
        Get default configuration for this hardware type.
        Must be implemented by each hardware class.
        """
        pass

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(port='{self.port}', status={self.status.value})"
