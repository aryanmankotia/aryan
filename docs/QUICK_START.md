# AXION Gen-2 Quick Start Guide

Get started with AXION Gen-2 in 15 minutes.

---

## Step 1: Hardware Setup (5 min)

### Option A: ADS1299 + Arduino

1. **Connect ADS1299 to Arduino:**
   ```
   ADS1299 → Arduino
   SCLK    → Pin 13
   DIN     → Pin 11
   DOUT    → Pin 12
   CS      → Pin 10
   DRDY    → Pin 9
   RESET   → Pin 8
   START   → Pin 7
   ```

2. **Upload firmware:**
   ```bash
   arduino-cli upload -p /dev/ttyUSB0 firmware/arduino_ads1299.ino
   ```

3. **Connect to computer via USB**

### Option B: OpenBCI (Existing System)

1. Connect OpenBCI board via USB or Bluetooth
2. No firmware upload needed

---

## Step 2: Software Installation (5 min)

```bash
# Install dependencies
pip install numpy scipy torch pyserial

# Clone repository
git clone <repo-url>
cd axion-gen2
```

---

## Step 3: Run Your First Session (5 min)

### Python Script

```python
from axion_gen2 import create_system
import asyncio

async def main():
    # Create system
    system = create_system(
        board_type="ADS1299",  # or "OpenBCI"
        port="/dev/ttyUSB0",   # or "COM3" on Windows
        profile="stroke_8ch"
    )

    # Start session
    print("Starting session...")
    await system.start_session()

    # Run for 60 seconds
    print("Recording... (60 seconds)")
    await asyncio.sleep(60)

    # Stop and get report
    print("Stopping session...")
    report = await system.stop_session()

    # Print results
    print("\n=== SESSION REPORT ===")
    print(f"Duration: {report['session_duration_seconds']:.1f}s")
    print(f"Samples: {report['hardware_status']['sample_count']}")
    print(f"Quality: {report['quality_trend']['mean']:.1f}%")
    print(f"Predictions: {report['predictions']['total_predictions']}")

asyncio.run(main())
```

### Command Line

```bash
python axion_gen2.py \
    --board ADS1299 \
    --port /dev/ttyUSB0 \
    --profile stroke_8ch \
    --duration 60
```

---

## Step 4: Check Signal Quality

```python
# During session, check quality
quality = system.quality_monitor.get_quality_trend()
print(f"Current quality: {quality['current']:.1f}%")

# Check impedances
impedances = await system.hardware.perform_impedance_check()
print(f"Impedances: {impedances}")
```

**Target values:**
- Quality: >85%
- Impedance: <10 kΩ per channel

---

## Troubleshooting

### Problem: "Port not found"
- **Linux:** Check `ls /dev/ttyUSB*` or `/dev/ttyACM*`
- **Windows:** Check Device Manager for COM port
- **Mac:** Check `ls /dev/cu.usb*`

### Problem: "High impedance"
- Clean electrodes with alcohol
- Apply more conductive gel
- Check cable connections
- Ensure good skin contact

### Problem: "Poor signal quality"
- Check for electrical interference (unplug nearby devices)
- Ensure proper grounding
- Check electrode placement
- Re-seat connectors

### Problem: "No data streaming"
- Verify firmware uploaded correctly
- Check serial connection (try different USB port)
- Restart Arduino/board
- Check baud rate (should be 115200)

---

## Next Steps

1. **Read full documentation:** `docs/HARDWARE_SETUP.md`
2. **Try different profiles:** `stroke_8ch`, `tbi_4ch`, `speech`
3. **Customize settings:** Modify `config/hardware_profiles.py`
4. **Train AI models:** Use your own EEG data
5. **Integrate VR:** Enable `--vr` flag for feedback

---

## Support

- **Hardware issues:** Check `docs/TROUBLESHOOTING.md`
- **Software bugs:** Create GitHub issue
- **Clinical questions:** Contact NeuroPixelPeak team

---

**You're ready to start using AXION Gen-2! 🧠**
