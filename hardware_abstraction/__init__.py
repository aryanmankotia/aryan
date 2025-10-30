"""
AXION Gen-2 Hardware Abstraction Layer
NeuroPixelPeak - Brain-Computer Interface Platform

Universal hardware interface supporting:
- ADS1299 (8-channel, 24-bit, medical-grade)
- ADS1298 (8-channel, EEG-optimized)
- ADS1294 (4-channel, compact)
- OpenBCI Cyton/Daisy (backward compatibility)
- Custom prototype boards

Author: NeuroPixelPeak Team
Version: 2.0.0
"""

from hardware_abstraction.base_interface import BaseHardwareInterface
from hardware_abstraction.ads1299_interface import ADS1299Interface
from hardware_abstraction.ads1298_interface import ADS1298Interface
from hardware_abstraction.ads1294_interface import ADS1294Interface
from hardware_abstraction.openbci_interface import OpenBCIInterface
from hardware_abstraction.universal_processor import UniversalProcessor
from hardware_abstraction.signal_quality import SignalQualityMonitor
from hardware_abstraction.impedance_monitor import ImpedanceMonitor

__all__ = [
    'BaseHardwareInterface',
    'ADS1299Interface',
    'ADS1298Interface',
    'ADS1294Interface',
    'OpenBCIInterface',
    'UniversalProcessor',
    'SignalQualityMonitor',
    'ImpedanceMonitor',
]

__version__ = '2.0.0'
