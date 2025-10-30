"""
Multi-Rate Signal Processor for AXION Gen-2
Handles variable sampling rates across different hardware.

Automatically resamples and adapts features for different sampling rates.
"""

import numpy as np
from scipy import signal
from typing import Optional
import logging

logger = logging.getLogger(__name__)


class MultiRateProcessor:
    """
    Process EEG signals with varying sampling rates.

    Ensures consistent model input regardless of hardware sampling rate.
    """

    def __init__(self, target_rate: int = 250):
        """
        Initialize multi-rate processor.

        Args:
            target_rate: Target sampling rate for model input
        """
        self.target_rate = target_rate

    def process(
        self,
        data: np.ndarray,
        source_rate: int
    ) -> np.ndarray:
        """
        Process data from source rate to target rate.

        Args:
            data: Input data [channels, samples] or [samples, channels]
            source_rate: Original sampling rate

        Returns:
            Resampled data at target rate
        """
        if source_rate == self.target_rate:
            return data

        # Ensure [samples, channels] format
        if data.shape[0] < data.shape[1]:
            data = data.T
            transposed = True
        else:
            transposed = False

        # Calculate new sample count
        num_samples = int(len(data) * self.target_rate / source_rate)

        # Resample
        resampled = signal.resample(data, num_samples, axis=0)

        # Restore original format
        if transposed:
            resampled = resampled.T

        return resampled

    def calculate_window_size(
        self,
        window_seconds: float,
        sampling_rate: int
    ) -> int:
        """Calculate window size in samples for given rate."""
        return int(window_seconds * sampling_rate)
