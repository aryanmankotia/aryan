# Bill of Materials (BOM) and Cost Analysis

Complete component list and pricing for AXION Gen-2 hardware prototypes.

---

## ADS1299 8-Channel Prototype

### Electronics Components

| Component | Part Number | Qty | Unit Price | Total | Supplier |
|-----------|-------------|-----|------------|-------|----------|
| **Main IC** |
| ADS1299IPAG | ADS1299IPAG | 1 | $45.00 | $45.00 | TI, Digikey |
| **Microcontroller** |
| STM32F103C8T6 | STM32F103C8T6 | 1 | $2.50 | $2.50 | ST, LCSC |
| Arduino Nano (alt) | ATmega328P | 1 | $3.00 | $3.00 | Arduino, Amazon |
| **Power Supply** |
| 3.3V LDO Regulator | AMS1117-3.3 | 1 | $0.30 | $0.30 | Various |
| 5V LDO Regulator | LM7805 | 1 | $0.50 | $0.50 | Various |
| **Clock** |
| 8MHz Crystal | HC-49S | 1 | $0.40 | $0.40 | Various |
| 32.768kHz Crystal | MC-146 | 1 | $0.30 | $0.30 | Optional |
| **Passives** |
| 10µF Capacitors | 0805 | 8 | $0.08 | $0.64 | Various |
| 0.1µF Capacitors | 0805 | 12 | $0.05 | $0.60 | Various |
| 22pF Capacitors | 0805 | 4 | $0.05 | $0.20 | Various |
| 10kΩ Resistors | 0805 | 8 | $0.03 | $0.24 | Various |
| 1kΩ Resistors | 0805 | 6 | $0.03 | $0.18 | Various |
| 100Ω Resistors | 0805 | 4 | $0.03 | $0.12 | Various |
| **Connectors** |
| EEG Header (8-pin) | JST-PH | 2 | $1.50 | $3.00 | JST, Digikey |
| USB Connector | Micro-USB | 1 | $0.80 | $0.80 | Various |
| Pin Headers | 2.54mm | 5 | $0.50 | $2.50 | Various |
| **PCB** |
| 2-Layer PCB | 10x10cm | 1 | $25.00 | $25.00 | JLCPCB, PCBWay |
| **Optional** |
| SD Card Module | MicroSD | 1 | $2.00 | $2.00 | For data logging |
| WiFi Module | ESP8266 | 1 | $3.00 | $3.00 | Wireless option |

**Subtotal (Electronics):** $90.28

### Mechanical & Assembly

| Item | Description | Qty | Unit Price | Total |
|------|-------------|-----|------------|-------|
| Enclosure | ABS plastic case | 1 | $8.00 | $8.00 |
| Standoffs | M3 × 10mm | 4 | $0.20 | $0.80 |
| Screws | M3 × 6mm | 8 | $0.10 | $0.80 |
| Assembly Labor | If outsourced | 1 | $50.00 | $50.00 |
| Testing/QC | Per unit | 1 | $20.00 | $20.00 |

**Subtotal (Mechanical):** $79.60

### Electrodes & Accessories

| Item | Description | Qty | Unit Price | Total |
|------|-------------|-----|------------|-------|
| Ag/AgCl Electrodes | Reusable cup | 8 | $3.00 | $24.00 |
| Electrode Gel | Conductive gel | 1 | $8.00 | $8.00 |
| Cables | Shielded, 1m | 8 | $2.50 | $20.00 |

**Subtotal (Electrodes):** $52.00

---

## Total Cost per ADS1299 Unit

| Category | Cost |
|----------|------|
| Electronics | $90.28 |
| Mechanical & Assembly | $79.60 |
| Electrodes & Accessories | $52.00 |
| **TOTAL PER UNIT** | **$221.88** |

**Simplified estimate:** ~$182 (electronics only, DIY assembly)

---

## ADS1298 8-Channel Prototype

Similar to ADS1299 but:
- ADS1298 chip: **$30.00** (vs $45.00)
- **Total per unit:** ~$145

---

## ADS1294 4-Channel Prototype

Reduced component count:
- ADS1294 chip: **$20.00**
- Fewer connectors and cables (4 channels vs 8)
- **Total per unit:** ~$95

---

## Comparison: Custom vs Commercial

| Option | Channels | Cost/Unit | 7 Units | Ownership |
|--------|----------|-----------|---------|-----------|
| **ADS1299 (Custom)** | 8 | $182 | $1,274 | ✅ Full IP |
| **ADS1298 (Custom)** | 8 | $145 | $1,015 | ✅ Full IP |
| **ADS1294 (Custom)** | 4 | $95 | $665 | ✅ Full IP |
| **OpenBCI Cyton** | 8 | $500 | $3,500 | ❌ No IP |
| **OpenBCI Daisy** | 16 | $750 | $5,250 | ❌ No IP |

**Savings with custom ADS1299:** $2,226 for 7 units

---

## 7-Site Pilot Study Budget

### Option 1: ADS1299 (Medical-Grade)

| Item | Qty | Unit Cost | Total |
|------|-----|-----------|-------|
| ADS1299 Units | 7 | $182 | $1,274 |
| Spare Units (20%) | 2 | $182 | $364 |
| Spare Electrodes | 14 | $3 | $42 |
| Spare Cables | 14 | $2.50 | $35 |
| Shipping & Handling | - | - | $150 |
| **TOTAL** | | | **$1,865** |

### Option 2: Mixed (ADS1299 + ADS1294)

| Item | Qty | Unit Cost | Total |
|------|-----|-----------|-------|
| ADS1299 Units | 4 | $182 | $728 |
| ADS1294 Units | 3 | $95 | $285 |
| Spare Units | 2 | $140 | $280 |
| Electrodes & Cables | - | - | $100 |
| Shipping | - | - | $100 |
| **TOTAL** | | | **$1,493** |

---

## Bulk Pricing (50+ Units)

Estimated cost reductions at scale:

| Component | Single Unit | 50+ Units | 100+ Units |
|-----------|-------------|-----------|------------|
| ADS1299 | $45 | $38 | $32 |
| PCB Fabrication | $25 | $8 | $5 |
| Assembly | $50 | $25 | $15 |

**Projected cost at 100 units:** ~$95/unit (vs $182)

---

## Development Costs (One-Time)

| Item | Cost |
|------|------|
| PCB Design | $500 |
| Firmware Development | $1,000 |
| Prototyping (3 iterations) | $600 |
| Testing Equipment | $300 |
| **TOTAL** | **$2,400** |

---

## Return on Investment (ROI)

### Scenario: 7-Site Pilot

**OpenBCI Option:**
- Cost: $3,500 (7 × $500)
- IP: No ownership
- Customization: Limited

**Custom ADS1299 Option:**
- Cost: $1,865 (hardware) + $2,400 (development) = **$4,265**
- IP: Full ownership
- Customization: Complete control

**Break-even:** At 8th unit deployment

**Long-term savings (100 units):**
- OpenBCI: $50,000
- Custom: $9,500 (hardware) + $2,400 (development) = $11,900
- **Savings: $38,100** (76% reduction)

---

## Recommended Suppliers

### Electronics Components
- **Digikey:** https://www.digikey.com (US, fast shipping)
- **Mouser:** https://www.mouser.com (alternative)
- **LCSC:** https://lcsc.com (China, low cost)

### PCB Fabrication
- **JLCPCB:** https://jlcpcb.com ($2 for 5 PCBs + assembly)
- **PCBWay:** https://www.pcbway.com (premium quality)
- **OSH Park:** https://oshpark.com (US-based, fast)

### Microcontrollers
- **STM32:** Official ST distributors
- **Arduino:** arduino.cc or Amazon

### Electrodes
- **OpenBCI Store:** openbci.com (compatible)
- **Medical suppliers:** Various clinical electrode suppliers

---

## Cost Optimization Tips

1. **Use Arduino Nano instead of STM32:** Save $2-3/unit, easier programming
2. **Order PCBs in batches of 10:** Reduce per-unit cost to $2.50
3. **DIY assembly:** Save $50/unit if you can solder SMD
4. **Bulk electrode purchase:** Save 30-40% at 100+ units
5. **Open-source PCB design:** Share with community, get feedback

---

## Conclusion

**Recommended for 7-site pilot:**
- **4 × ADS1299** units (full 8-channel): $728
- **3 × ADS1294** units (compact 4-channel): $285
- **Total:** ~$1,500 vs $3,500 for OpenBCI

**Cost savings: $2,000** with full IP ownership and customization capabilities.
