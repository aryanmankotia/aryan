"""
Pre-configured Hardware Profiles for AXION Gen-2
Ready-to-use configurations for different clinical scenarios.
"""

from typing import Dict, Optional
from hardware_abstraction.base_interface import (
    BoardConfig,
    ChannelConfig,
    GainSetting,
    ReferenceMode,
    TestSignalMode,
)


class HardwareProfiles:
    """Pre-configured hardware profiles for common use cases"""

    @staticmethod
    def stroke_rehabilitation_8ch() -> BoardConfig:
        """
        8-channel setup for stroke rehabilitation.
        Optimized for motor cortex monitoring (C3, C4, Cz area).
        """
        channels = [
            ChannelConfig(0, True, GainSetting.GAIN_24X, ReferenceMode.AVERAGE_REFERENCE, True, True, "C3"),
            ChannelConfig(1, True, GainSetting.GAIN_24X, ReferenceMode.AVERAGE_REFERENCE, True, True, "C4"),
            ChannelConfig(2, True, GainSetting.GAIN_24X, ReferenceMode.AVERAGE_REFERENCE, True, True, "Cz"),
            ChannelConfig(3, True, GainSetting.GAIN_24X, ReferenceMode.AVERAGE_REFERENCE, True, True, "FC1"),
            ChannelConfig(4, True, GainSetting.GAIN_24X, ReferenceMode.AVERAGE_REFERENCE, True, True, "FC2"),
            ChannelConfig(5, True, GainSetting.GAIN_24X, ReferenceMode.AVERAGE_REFERENCE, True, True, "CP1"),
            ChannelConfig(6, True, GainSetting.GAIN_24X, ReferenceMode.AVERAGE_REFERENCE, True, True, "CP2"),
            ChannelConfig(7, True, GainSetting.GAIN_24X, ReferenceMode.AVERAGE_REFERENCE, True, True, "Pz"),
        ]

        return BoardConfig(
            board_type="ADS1299",
            sampling_rate=250,
            channels=channels,
            test_signal_mode=TestSignalMode.OFF,
            drl_enable=True,
            max_impedance_kohm=30.0,
        )

    @staticmethod
    def tbi_rehabilitation_4ch() -> BoardConfig:
        """
        4-channel compact setup for TBI rehabilitation.
        Focuses on frontal-central regions.
        """
        channels = [
            ChannelConfig(0, True, GainSetting.GAIN_24X, ReferenceMode.AVERAGE_REFERENCE, True, True, "Fz"),
            ChannelConfig(1, True, GainSetting.GAIN_24X, ReferenceMode.AVERAGE_REFERENCE, True, True, "Cz"),
            ChannelConfig(2, True, GainSetting.GAIN_24X, ReferenceMode.AVERAGE_REFERENCE, True, True, "C3"),
            ChannelConfig(3, True, GainSetting.GAIN_24X, ReferenceMode.AVERAGE_REFERENCE, True, True, "C4"),
        ]

        return BoardConfig(
            board_type="ADS1294",
            sampling_rate=250,
            channels=channels,
            test_signal_mode=TestSignalMode.OFF,
            drl_enable=True,
            max_impedance_kohm=40.0,
        )

    @staticmethod
    def speech_rehabilitation() -> BoardConfig:
        """
        8-channel setup for speech rehabilitation.
        Covers Broca's and Wernicke's areas.
        """
        channels = [
            ChannelConfig(0, True, GainSetting.GAIN_24X, ReferenceMode.AVERAGE_REFERENCE, True, True, "F7"),
            ChannelConfig(1, True, GainSetting.GAIN_24X, ReferenceMode.AVERAGE_REFERENCE, True, True, "F8"),
            ChannelConfig(2, True, GainSetting.GAIN_24X, ReferenceMode.AVERAGE_REFERENCE, True, True, "T7"),
            ChannelConfig(3, True, GainSetting.GAIN_24X, ReferenceMode.AVERAGE_REFERENCE, True, True, "T8"),
            ChannelConfig(4, True, GainSetting.GAIN_24X, ReferenceMode.AVERAGE_REFERENCE, True, True, "P7"),
            ChannelConfig(5, True, GainSetting.GAIN_24X, ReferenceMode.AVERAGE_REFERENCE, True, True, "P8"),
            ChannelConfig(6, True, GainSetting.GAIN_24X, ReferenceMode.AVERAGE_REFERENCE, True, True, "Fz"),
            ChannelConfig(7, True, GainSetting.GAIN_24X, ReferenceMode.AVERAGE_REFERENCE, True, True, "Pz"),
        ]

        return BoardConfig(
            board_type="ADS1299",
            sampling_rate=500,  # Higher rate for speech
            channels=channels,
            test_signal_mode=TestSignalMode.OFF,
            drl_enable=True,
        )

    @staticmethod
    def research_high_density() -> BoardConfig:
        """
        High-density research setup with higher sampling rate.
        """
        channels = [
            ChannelConfig(i, True, GainSetting.GAIN_12X, ReferenceMode.AVERAGE_REFERENCE, True, True, f"CH{i+1}")
            for i in range(8)
        ]

        return BoardConfig(
            board_type="ADS1298",
            sampling_rate=1000,  # High sampling rate
            channels=channels,
            test_signal_mode=TestSignalMode.OFF,
            drl_enable=True,
        )

    @staticmethod
    def hardware_testing() -> BoardConfig:
        """
        Configuration for hardware testing with internal test signal.
        """
        channels = [
            ChannelConfig(i, True, GainSetting.GAIN_24X, ReferenceMode.SINGLE_ENDED, False, False, f"TEST{i+1}")
            for i in range(8)
        ]

        return BoardConfig(
            board_type="ADS1299",
            sampling_rate=250,
            channels=channels,
            test_signal_mode=TestSignalMode.SQUARE_WAVE,
            drl_enable=False,
        )

    @staticmethod
    def minimal_power() -> BoardConfig:
        """
        Minimal power consumption (4 channels, lower sampling rate).
        For battery-powered applications.
        """
        channels = [
            ChannelConfig(0, True, GainSetting.GAIN_24X, ReferenceMode.AVERAGE_REFERENCE, True, True, "C3"),
            ChannelConfig(1, True, GainSetting.GAIN_24X, ReferenceMode.AVERAGE_REFERENCE, True, True, "C4"),
            ChannelConfig(2, False, GainSetting.GAIN_1X, ReferenceMode.SINGLE_ENDED, False, False, "OFF"),
            ChannelConfig(3, False, GainSetting.GAIN_1X, ReferenceMode.SINGLE_ENDED, False, False, "OFF"),
        ]

        return BoardConfig(
            board_type="ADS1294",
            sampling_rate=125,  # Very low sampling rate
            channels=channels,
            test_signal_mode=TestSignalMode.OFF,
            drl_enable=True,
        )

    @staticmethod
    def emotional_state_monitoring() -> BoardConfig:
        """
        Setup for emotional state monitoring.
        Frontal and temporal regions.
        """
        channels = [
            ChannelConfig(0, True, GainSetting.GAIN_24X, ReferenceMode.AVERAGE_REFERENCE, True, True, "Fp1"),
            ChannelConfig(1, True, GainSetting.GAIN_24X, ReferenceMode.AVERAGE_REFERENCE, True, True, "Fp2"),
            ChannelConfig(2, True, GainSetting.GAIN_24X, ReferenceMode.AVERAGE_REFERENCE, True, True, "F3"),
            ChannelConfig(3, True, GainSetting.GAIN_24X, ReferenceMode.AVERAGE_REFERENCE, True, True, "F4"),
            ChannelConfig(4, True, GainSetting.GAIN_24X, ReferenceMode.AVERAGE_REFERENCE, True, True, "T7"),
            ChannelConfig(5, True, GainSetting.GAIN_24X, ReferenceMode.AVERAGE_REFERENCE, True, True, "T8"),
            ChannelConfig(6, True, GainSetting.GAIN_24X, ReferenceMode.AVERAGE_REFERENCE, True, True, "P3"),
            ChannelConfig(7, True, GainSetting.GAIN_24X, ReferenceMode.AVERAGE_REFERENCE, True, True, "P4"),
        ]

        return BoardConfig(
            board_type="ADS1299",
            sampling_rate=250,
            channels=channels,
        )


def get_profile(profile_name: str, board_type: Optional[str] = None) -> BoardConfig:
    """
    Get a pre-configured hardware profile by name.

    Args:
        profile_name: Name of the profile
        board_type: Override board type (optional)

    Returns:
        BoardConfig instance

    Available profiles:
    - "stroke_8ch" or "stroke"
    - "tbi_4ch" or "tbi"
    - "speech"
    - "research"
    - "testing"
    - "minimal_power"
    - "emotional"
    """
    profiles_map = {
        "stroke_8ch": HardwareProfiles.stroke_rehabilitation_8ch,
        "stroke": HardwareProfiles.stroke_rehabilitation_8ch,
        "tbi_4ch": HardwareProfiles.tbi_rehabilitation_4ch,
        "tbi": HardwareProfiles.tbi_rehabilitation_4ch,
        "speech": HardwareProfiles.speech_rehabilitation,
        "research": HardwareProfiles.research_high_density,
        "testing": HardwareProfiles.hardware_testing,
        "minimal_power": HardwareProfiles.minimal_power,
        "emotional": HardwareProfiles.emotional_state_monitoring,
    }

    if profile_name not in profiles_map:
        raise ValueError(
            f"Unknown profile: {profile_name}. "
            f"Available: {', '.join(profiles_map.keys())}"
        )

    config = profiles_map[profile_name]()

    # Override board type if specified
    if board_type:
        config.board_type = board_type

    return config


def list_profiles() -> Dict[str, str]:
    """
    List all available hardware profiles with descriptions.

    Returns:
        Dictionary mapping profile names to descriptions
    """
    return {
        "stroke_8ch": "8-channel motor cortex monitoring for stroke rehabilitation",
        "tbi_4ch": "4-channel compact setup for TBI rehabilitation",
        "speech": "8-channel speech rehabilitation (Broca's and Wernicke's areas)",
        "research": "High-density research setup with 1000 Hz sampling",
        "testing": "Hardware testing with internal test signal",
        "minimal_power": "Low-power 4-channel setup for battery operation",
        "emotional": "Emotional state monitoring (frontal-temporal regions)",
    }
