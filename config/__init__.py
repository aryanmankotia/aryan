"""
AXION Gen-2 Configuration Module
Hardware profiles, register definitions, and system configuration.
"""

from config.ads_registers import ADS1299Registers, ADS1298Registers, ADS1294Registers
from config.hardware_profiles import HardwareProfiles, get_profile
from config.gain_settings import GainSettings

__all__ = [
    'ADS1299Registers',
    'ADS1298Registers',
    'ADS1294Registers',
    'HardwareProfiles',
    'get_profile',
    'GainSettings',
]
