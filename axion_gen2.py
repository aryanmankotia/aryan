"""
AXION Gen-2 - Main System Integration
NeuroPixelPeak Brain-Computer Interface Platform

Complete BCI system for neurorehabilitation with custom ADS hardware support.

Usage:
    from axion_gen2 import AXIONGen2, create_system

    # Create system with ADS1299
    system = create_system(
        board_type="ADS1299",
        port="/dev/ttyUSB0",
        profile="stroke_8ch"
    )

    # Start session
    await system.start_session()

    # System will stream data, process with AI, and send to VR

Author: NeuroPixelPeak Team
Version: 2.0.0
License: MIT
"""

import asyncio
import numpy as np
from typing import Optional, Dict, Callable
from datetime import datetime
import logging

from hardware_abstraction import (
    ADS1299Interface,
    ADS1298Interface,
    ADS1294Interface,
    OpenBCIInterface,
    UniversalProcessor,
    SignalQualityMonitor,
    ImpedanceMonitor,
)
from config import get_profile
from models import AdaptiveEEGModel, create_stroke_model

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class AXIONGen2:
    """
    Complete AXION Gen-2 BCI System.

    Integrates:
    - Hardware abstraction (ADS/OpenBCI)
    - Signal processing
    - AI classification
    - Quality monitoring
    - VR feedback (optional)
    """

    def __init__(
        self,
        hardware_interface,
        profile_name: str = "stroke_8ch",
        enable_vr: bool = False,
    ):
        """
        Initialize AXION Gen-2 system.

        Args:
            hardware_interface: Hardware interface instance
            profile_name: Clinical profile name
            enable_vr: Enable VR feedback system
        """
        self.hardware = hardware_interface
        self.profile_name = profile_name

        # Get configuration
        config = get_profile(profile_name)
        self.config = config

        # Initialize processors
        self.signal_processor = UniversalProcessor()
        self.quality_monitor = SignalQualityMonitor(
            sampling_rate=config.sampling_rate,
            num_channels=config.board_type == "ADS1294" and 4 or 8,
        )
        self.impedance_monitor = ImpedanceMonitor()

        # Initialize AI model
        num_channels = 4 if config.board_type == "ADS1294" else 8
        self.ai_model = create_stroke_model(
            num_channels=num_channels,
            sampling_rate=config.sampling_rate
        )

        # Session state
        self.is_running = False
        self.session_start_time: Optional[datetime] = None
        self.sample_buffer = []
        self.predictions = []

        # VR feedback (optional)
        self.vr_enabled = enable_vr
        self.vr_server = None

        logger.info(f"AXION Gen-2 initialized: {profile_name}")

    async def start_session(self) -> bool:
        """
        Start a clinical BCI session.

        Returns:
            True if session started successfully
        """
        try:
            # 1. Connect to hardware
            logger.info("Connecting to hardware...")
            await self.hardware.connect()

            # 2. Check impedances
            logger.info("Checking electrode impedances...")
            impedances = await self.hardware.perform_impedance_check()
            logger.info(f"Impedances: {impedances}")

            # Verify impedances are acceptable
            if any(imp > self.config.max_impedance_kohm for imp in impedances.values()):
                logger.warning("High impedance detected! Consider re-applying electrodes.")

            # 3. Start impedance monitoring
            await self.impedance_monitor.start_monitoring(self.hardware)

            # 4. Start data streaming
            logger.info("Starting data acquisition...")
            self.hardware.callback = self._on_new_data
            await self.hardware.start_streaming()

            # 5. Start VR feedback if enabled
            if self.vr_enabled:
                await self._start_vr_feedback()

            self.is_running = True
            self.session_start_time = datetime.now()
            logger.info("Session started successfully!")

            return True

        except Exception as e:
            logger.error(f"Failed to start session: {e}")
            return False

    async def stop_session(self) -> Dict:
        """
        Stop the current session and generate report.

        Returns:
            Session summary report
        """
        try:
            # Stop streaming
            await self.hardware.stop_streaming()

            # Stop monitoring
            await self.impedance_monitor.stop_monitoring()

            # Stop VR if enabled
            if self.vr_enabled and self.vr_server:
                await self._stop_vr_feedback()

            self.is_running = False

            # Generate session report
            report = self._generate_session_report()

            logger.info("Session stopped successfully")
            return report

        except Exception as e:
            logger.error(f"Error stopping session: {e}")
            return {"error": str(e)}

    def _on_new_data(self, sample) -> None:
        """
        Callback for new EEG data.

        Processes data through the pipeline:
        1. Signal processing
        2. Quality assessment
        3. AI classification
        4. VR feedback
        """
        try:
            # 1. Signal processing
            processed = self.signal_processor.process_sample(
                sample.channel_data.reshape(1, -1),
                sample.sampling_rate
            )

            # 2. Quality monitoring
            quality = self.quality_monitor.update(
                sample.channel_data,
                self.hardware.current_impedances
            )

            # Store sample
            self.sample_buffer.append(processed[0])

            # Need enough samples for AI model (2 seconds @ 250Hz = 500 samples)
            window_size = int(self.config.sampling_rate * 2.0)

            if len(self.sample_buffer) >= window_size:
                # Get window
                window = np.array(self.sample_buffer[-window_size:])  # [samples, channels]

                # 3. AI classification
                window_input = window.T  # [channels, samples]
                predictions = self.ai_model.predict(window_input, task="all")

                # Get class predictions
                motor_class, motor_conf = self.ai_model.predict_class(window_input, task="motor")
                speech_class, speech_conf = self.ai_model.predict_class(window_input, task="speech")
                emotion_class, emotion_conf = self.ai_model.predict_class(window_input, task="emotion")

                # Store predictions
                prediction_result = {
                    'timestamp': sample.timestamp,
                    'motor': {'class': motor_class, 'confidence': motor_conf},
                    'speech': {'class': speech_class, 'confidence': speech_conf},
                    'emotion': {'class': emotion_class, 'confidence': emotion_conf},
                    'quality': quality.overall_score,
                }
                self.predictions.append(prediction_result)

                # 4. Send to VR if enabled
                if self.vr_enabled and self.vr_server:
                    asyncio.create_task(self._send_to_vr(prediction_result))

                # Log every 10th prediction
                if len(self.predictions) % 10 == 0:
                    logger.info(
                        f"Prediction: Motor={motor_class}({motor_conf:.2f}), "
                        f"Quality={quality.overall_score:.1f}%"
                    )

        except Exception as e:
            logger.error(f"Error processing data: {e}")

    def _generate_session_report(self) -> Dict:
        """Generate comprehensive session report."""
        duration = (datetime.now() - self.session_start_time).total_seconds()

        # Hardware stats
        hw_status = self.hardware.get_status_report()

        # Impedance report
        impedance_report = self.impedance_monitor.get_session_report()

        # Quality trend
        quality_trend = self.quality_monitor.get_quality_trend()

        # Prediction summary
        if self.predictions:
            motor_classes = [p['motor']['class'] for p in self.predictions]
            motor_confidences = [p['motor']['confidence'] for p in self.predictions]

            prediction_summary = {
                'total_predictions': len(self.predictions),
                'motor_distribution': np.bincount(motor_classes).tolist(),
                'avg_confidence': float(np.mean(motor_confidences)),
                'avg_quality': float(np.mean([p['quality'] for p in self.predictions])),
            }
        else:
            prediction_summary = {'total_predictions': 0}

        return {
            'session_duration_seconds': duration,
            'profile': self.profile_name,
            'hardware_status': hw_status,
            'impedance_report': impedance_report,
            'quality_trend': quality_trend,
            'predictions': prediction_summary,
            'timestamp': datetime.now().isoformat(),
        }

    async def _start_vr_feedback(self):
        """Start VR feedback server (placeholder)."""
        logger.info("VR feedback would start here (WebSocket server)")
        # Implementation would start WebSocket server on port 8765

    async def _stop_vr_feedback(self):
        """Stop VR feedback server."""
        logger.info("VR feedback stopped")

    async def _send_to_vr(self, prediction: Dict):
        """Send prediction to VR system (placeholder)."""
        # Implementation would send via WebSocket
        pass


def create_system(
    board_type: str,
    port: str,
    profile: str = "stroke_8ch",
    enable_vr: bool = False,
    **kwargs
) -> AXIONGen2:
    """
    Factory function to create AXION Gen-2 system.

    Args:
        board_type: "ADS1299", "ADS1298", "ADS1294", or "OpenBCI"
        port: Serial port (e.g., "/dev/ttyUSB0", "COM3")
        profile: Clinical profile name
        enable_vr: Enable VR feedback
        **kwargs: Additional hardware-specific parameters

    Returns:
        Configured AXION Gen-2 system

    Example:
        system = create_system("ADS1299", "/dev/ttyUSB0", "stroke_8ch")
        await system.start_session()
    """
    # Create hardware interface
    if board_type == "ADS1299":
        hardware = ADS1299Interface(port, **kwargs)
    elif board_type == "ADS1298":
        hardware = ADS1298Interface(port, **kwargs)
    elif board_type == "ADS1294":
        hardware = ADS1294Interface(port, **kwargs)
    elif board_type.startswith("OpenBCI"):
        daisy = board_type == "OpenBCI_Daisy"
        hardware = OpenBCIInterface(port, daisy=daisy, **kwargs)
    else:
        raise ValueError(f"Unknown board type: {board_type}")

    # Create system
    system = AXIONGen2(
        hardware_interface=hardware,
        profile_name=profile,
        enable_vr=enable_vr,
    )

    return system


# CLI interface
async def main():
    """Command-line interface for AXION Gen-2."""
    import argparse

    parser = argparse.ArgumentParser(description="AXION Gen-2 BCI System")
    parser.add_argument("--board", required=True, help="Board type (ADS1299, ADS1298, ADS1294, OpenBCI)")
    parser.add_argument("--port", required=True, help="Serial port")
    parser.add_argument("--profile", default="stroke_8ch", help="Clinical profile")
    parser.add_argument("--vr", action="store_true", help="Enable VR feedback")
    parser.add_argument("--duration", type=int, default=60, help="Session duration (seconds)")

    args = parser.parse_args()

    # Create system
    system = create_system(
        board_type=args.board,
        port=args.port,
        profile=args.profile,
        enable_vr=args.vr,
    )

    # Start session
    success = await system.start_session()

    if success:
        # Run for specified duration
        logger.info(f"Running session for {args.duration} seconds...")
        await asyncio.sleep(args.duration)

        # Stop and get report
        report = await system.stop_session()

        # Print report
        print("\n" + "="*70)
        print("SESSION REPORT")
        print("="*70)
        import json
        print(json.dumps(report, indent=2))

    else:
        logger.error("Failed to start session")
        return 1

    return 0


if __name__ == "__main__":
    asyncio.run(main())
