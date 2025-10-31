"""
AXION Gen-2 AI Models
Adaptive neural networks for BCI classification.
"""

from models.adaptive_model import AdaptiveEEGModel, ModelConfig
from models.multi_rate_processor import MultiRateProcessor

__all__ = [
    'AdaptiveEEGModel',
    'ModelConfig',
    'MultiRateProcessor',
]
