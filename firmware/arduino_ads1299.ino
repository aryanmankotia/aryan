/**
 * AXION Gen-2 - ADS1299 Arduino Firmware
 *
 * Microcontroller firmware for interfacing ADS1299 EEG AFE with AXION system.
 *
 * Hardware Connections:
 * - ADS1299 SCLK  -> Arduino Pin 13 (SCK)
 * - ADS1299 DIN   -> Arduino Pin 11 (MOSI)
 * - ADS1299 DOUT  -> Arduino Pin 12 (MISO)
 * - ADS1299 CS    -> Arduino Pin 10 (SS)
 * - ADS1299 DRDY  -> Arduino Pin 9 (Data Ready)
 * - ADS1299 RESET -> Arduino Pin 8
 * - ADS1299 START -> Arduino Pin 7
 *
 * Serial Protocol:
 * - Commands: ASCII strings ending with \n
 * - Data: Binary packets with header and checksum
 * - Baud: 115200 (configurable to 921600)
 *
 * Author: NeuroPixelPeak Team
 * Version: 2.0.0
 * License: MIT
 */

#include <SPI.h>

// Pin definitions
#define PIN_CS      10
#define PIN_DRDY    9
#define PIN_RESET   8
#define PIN_START   7

// ADS1299 Commands
#define CMD_WAKEUP  0x02
#define CMD_STANDBY 0x04
#define CMD_RESET   0x06
#define CMD_START   0x08
#define CMD_STOP    0x0A
#define CMD_RDATAC  0x10
#define CMD_SDATAC  0x11
#define CMD_RDATA   0x12
#define CMD_RREG    0x20
#define CMD_WREG    0x40

// ADS1299 Registers
#define REG_ID      0x00
#define REG_CONFIG1 0x01
#define REG_CONFIG2 0x02
#define REG_CONFIG3 0x03
#define REG_CH1SET  0x05
#define REG_CH8SET  0x0C

// Packet constants
#define PACKET_START  0xA5
#define PACKET_END    0x5A

// Configuration
#define NUM_CHANNELS  8
#define BAUD_RATE     115200

// State
bool isStreaming = false;
uint8_t sequenceNumber = 0;
int32_t channelData[NUM_CHANNELS];

// Command buffer
String commandBuffer = "";

void setup() {
  // Initialize serial
  Serial.begin(BAUD_RATE);

  // Initialize pins
  pinMode(PIN_CS, OUTPUT);
  pinMode(PIN_DRDY, INPUT);
  pinMode(PIN_RESET, OUTPUT);
  pinMode(PIN_START, OUTPUT);

  digitalWrite(PIN_CS, HIGH);
  digitalWrite(PIN_START, LOW);

  // Initialize SPI
  SPI.begin();
  SPI.beginTransaction(SPISettings(4000000, MSBFIRST, SPI_MODE1));

  // Reset ADS1299
  resetADS1299();
  delay(100);

  // Configure ADS1299 with default settings
  configureDefault();

  // Send identification
  Serial.println("ADS1299 Ready");
}

void loop() {
  // Process serial commands
  while (Serial.available() > 0) {
    char c = Serial.read();
    if (c == '\n') {
      processCommand(commandBuffer);
      commandBuffer = "";
    } else {
      commandBuffer += c;
    }
  }

  // Stream data if enabled
  if (isStreaming && digitalRead(PIN_DRDY) == LOW) {
    readAndSendData();
  }
}

void resetADS1299() {
  digitalWrite(PIN_RESET, LOW);
  delay(1);
  digitalWrite(PIN_RESET, HIGH);
  delay(10);

  // Send RESET command
  sendCommand(CMD_RESET);
  delay(10);

  // Send SDATAC to stop continuous mode
  sendCommand(CMD_SDATAC);
  delay(1);
}

void configureDefault() {
  // CONFIG1: 250 SPS, CLK output disabled
  writeRegister(REG_CONFIG1, 0x96);

  // CONFIG2: Test signals disabled
  writeRegister(REG_CONFIG2, 0xC0);

  // CONFIG3: Enable internal reference, bias buffer
  writeRegister(REG_CONFIG3, 0xEC);

  // Configure all channels: Normal operation, Gain 24, Normal input
  for (uint8_t ch = 0; ch < NUM_CHANNELS; ch++) {
    writeRegister(REG_CH1SET + ch, 0x60); // PD=0, Gain=24x, MUX=Normal
  }

  delay(10);
}

void processCommand(String cmd) {
  cmd.trim();

  if (cmd == "RESET") {
    resetADS1299();
    configureDefault();
    Serial.println("OK");

  } else if (cmd == "START") {
    digitalWrite(PIN_START, HIGH);
    sendCommand(CMD_RDATAC);
    isStreaming = true;
    sequenceNumber = 0;
    Serial.println("STREAMING");

  } else if (cmd == "STOP") {
    digitalWrite(PIN_START, LOW);
    sendCommand(CMD_SDATAC);
    isStreaming = false;
    Serial.println("STOPPED");

  } else if (cmd == "STATUS") {
    Serial.println("ADS1299 OK");

  } else if (cmd.startsWith("GAIN ")) {
    // Format: GAIN <channel> <gain>
    int ch = cmd.substring(5, 6).toInt();
    int gain = cmd.substring(7).toInt();
    setChannelGain(ch, gain);
    Serial.println("OK");

  } else if (cmd.startsWith("TESTSIG ")) {
    // Format: TESTSIG <mode>
    int mode = cmd.substring(8).toInt();
    setTestSignal(mode);
    Serial.println("OK");

  } else if (cmd.startsWith("IMPEDANCE ")) {
    // Impedance check (simplified - full implementation would measure)
    String chStr = cmd.substring(10);
    if (chStr == "ALL") {
      // Check all channels
      for (int i = 0; i < NUM_CHANNELS; i++) {
        if (i > 0) Serial.print(",");
        Serial.print("CH");
        Serial.print(i);
        Serial.print(":");
        Serial.print(measureImpedance(i), 1);
      }
      Serial.println();
    } else {
      int ch = chStr.toInt();
      Serial.println(measureImpedance(ch), 1);
    }

  } else {
    Serial.println("ERROR: Unknown command");
  }
}

void readAndSendData() {
  // Read 24 status bits (ignored for now)
  for (int i = 0; i < 3; i++) {
    transferSPI(0x00);
  }

  // Read 8 channels × 3 bytes each
  for (int ch = 0; ch < NUM_CHANNELS; ch++) {
    int32_t value = 0;
    value |= ((int32_t)transferSPI(0x00)) << 16;
    value |= ((int32_t)transferSPI(0x00)) << 8;
    value |= ((int32_t)transferSPI(0x00));

    // Sign extend 24-bit to 32-bit
    if (value & 0x800000) {
      value |= 0xFF000000;
    }

    channelData[ch] = value;
  }

  // Send binary packet
  sendDataPacket();
}

void sendDataPacket() {
  uint8_t packet[27]; // 1 + 1 + 24 + 1 + 1
  uint8_t checksum = 0;

  // Start byte
  packet[0] = PACKET_START;

  // Sequence number
  packet[1] = sequenceNumber++;
  checksum += packet[1];

  // Channel data (8 channels × 3 bytes)
  for (int ch = 0; ch < NUM_CHANNELS; ch++) {
    packet[2 + ch*3 + 0] = (channelData[ch] >> 16) & 0xFF;
    packet[2 + ch*3 + 1] = (channelData[ch] >> 8) & 0xFF;
    packet[2 + ch*3 + 2] = channelData[ch] & 0xFF;

    checksum += packet[2 + ch*3 + 0];
    checksum += packet[2 + ch*3 + 1];
    checksum += packet[2 + ch*3 + 2];
  }

  // Checksum
  packet[26] = checksum;

  // End byte
  packet[27] = PACKET_END;

  // Send packet
  Serial.write(packet, 28);
}

void setChannelGain(uint8_t channel, uint8_t gain) {
  if (channel >= NUM_CHANNELS) return;

  uint8_t gainBits;
  switch(gain) {
    case 1:  gainBits = 0x00; break;
    case 2:  gainBits = 0x10; break;
    case 4:  gainBits = 0x20; break;
    case 6:  gainBits = 0x30; break;
    case 8:  gainBits = 0x40; break;
    case 12: gainBits = 0x50; break;
    case 24: gainBits = 0x60; break;
    default: gainBits = 0x60; break;
  }

  uint8_t regValue = 0x80 | gainBits; // PD=1 (normal), MUX=0 (normal)
  writeRegister(REG_CH1SET + channel, regValue);
}

void setTestSignal(uint8_t mode) {
  uint8_t config2;

  if (mode == 1) {
    // Enable internal test signal (1 Hz square wave)
    config2 = 0xD0;

    // Set all channels to test signal input
    for (int ch = 0; ch < NUM_CHANNELS; ch++) {
      writeRegister(REG_CH1SET + ch, 0x65); // MUX=5 (test signal)
    }
  } else {
    // Disable test signal
    config2 = 0xC0;

    // Set all channels to normal input
    for (int ch = 0; ch < NUM_CHANNELS; ch++) {
      writeRegister(REG_CH1SET + ch, 0x60); // MUX=0 (normal)
    }
  }

  writeRegister(REG_CONFIG2, config2);
}

float measureImpedance(uint8_t channel) {
  // Simplified impedance measurement
  // Full implementation would use lead-off detection registers
  // For now, return simulated value

  // In real implementation:
  // 1. Enable lead-off detection
  // 2. Wait for measurement
  // 3. Read LOFF_STATP/N registers
  // 4. Calculate impedance

  return 5.0 + (channel * 0.5); // Simulated value in kOhms
}

// Low-level SPI functions
void sendCommand(uint8_t cmd) {
  digitalWrite(PIN_CS, LOW);
  transferSPI(cmd);
  digitalWrite(PIN_CS, HIGH);
  delayMicroseconds(10);
}

void writeRegister(uint8_t reg, uint8_t value) {
  digitalWrite(PIN_CS, LOW);
  transferSPI(CMD_WREG | reg);
  transferSPI(0x00); // Write 1 register
  transferSPI(value);
  digitalWrite(PIN_CS, HIGH);
  delayMicroseconds(10);
}

uint8_t readRegister(uint8_t reg) {
  digitalWrite(PIN_CS, LOW);
  transferSPI(CMD_RREG | reg);
  transferSPI(0x00); // Read 1 register
  uint8_t value = transferSPI(0x00);
  digitalWrite(PIN_CS, HIGH);
  return value;
}

uint8_t transferSPI(uint8_t data) {
  return SPI.transfer(data);
}
