/*
  Jupiter-8 Synthesizer Controller - Versión para OLED 256x64 SSD1322
  Control de hardware optimizado para pantalla OLED 3.12" 256x64
  
  Hardware actualizado:
  - OLED 3.12" 256x64 SSD1322 (en lugar de 128x64)
  - Mejor resolución y legibilidad
  - Soporte para 16 niveles de gris
*/

#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>  // También compatible con SSD1322
#include <U8g2lib.h>           // Mejor soporte para SSD1322

// Configuración del display OLED 256x64
#define SCREEN_WIDTH 256
#define SCREEN_HEIGHT 64
#define OLED_RESET     4

// Para SSD1322 usar U8g2 que tiene mejor soporte
U8G2_SSD1322_NHD_256X64_F_4W_SW_SPI u8g2(U8G2_R0, /* clock=*/ 13, /* data=*/ 11, /* cs=*/ 10, /* dc=*/ 9, /* reset=*/ 8);
// Alternativamente para I2C:
// U8G2_SSD1322_NHD_256X64_F_HW_I2C u8g2(U8G2_R0, /* reset=*/ U8X8_PIN_NONE);

// Pines de control (igual que antes)
#define NUM_POTS 16
#define NUM_BUTTONS 8
#define ENCODER_PIN_A 10
#define ENCODER_PIN_B 11
#define ENCODER_BUTTON 12

// Multiplexer pins (74HC4051)
#define MUX_S0 5
#define MUX_S1 6
#define MUX_S2 7
#define MUX_SIGNAL A0

// Arrays para almacenar valores
int potValues[NUM_POTS];
int lastPotValues[NUM_POTS];
bool buttonStates[NUM_BUTTONS];
bool lastButtonStates[NUM_BUTTONS];

// Variables del encoder
int encoderPos = 0;
int lastEncoderA = 0;
bool encoderButtonState = false;
bool lastEncoderButtonState = false;

// Variables del display
int currentPreset = 0;
String presetName = "Classic Brass";
unsigned long lastDisplayUpdate = 0;
const unsigned long DISPLAY_UPDATE_INTERVAL = 50; // 50ms para mejor fluidez

// Control de potenciómetros
const int POT_THRESHOLD = 8;

// Variables para interfaz mejorada
int displayMode = 0; // 0=main, 1=parameters, 2=system
int selectedParam = 0;
unsigned long lastParamChange = 0;
bool showParamValue = false;

// Nombres de controles para display expandido
const char* controlNames[NUM_POTS] = {
  "Filter Cutoff",    // A0
  "Filter Res",       // A1
  "Filter Env",       // A2
  "VCA Attack",       // A3
  "VCA Decay",        // A4
  "VCA Sustain",      // A5
  "VCA Release",      // A6
  "VCF Attack",       // A7
  "VCF Decay",        // A8 (via MUX)
  "VCF Sustain",      // A9 (via MUX)
  "VCF Release",      // A10 (via MUX)
  "LFO Rate",         // A11 (via MUX)
  "LFO Amount",       // A12 (via MUX)
  "Osc Mix",          // A13 (via MUX)
  "Sub Level",        // A14 (via MUX)
  "Master Vol"        // A15 (via MUX)
};

// Preset names (expandidos para mejor visualización)
const char* presetNames[16] = {
  "Classic Brass",
  "Poly Strings", 
  "Lead Synth",
  "Bass Foundation",
  "Sync Lead",
  "Warm Pad",
  "Percussive Bell",
  "Hollow Reed",
  "Bright Pluck",
  "Space Voice",
  "Funky Bass",
  "Crystal Sweep",
  "Vintage Organ",
  "Analog Bass",
  "Dreamy Lead",
  "Power Chord"
};

void setup() {
  Serial.begin(115200);
  
  // Inicializar display U8g2 para mejor soporte SSD1322
  u8g2.begin();
  u8g2.clearBuffer();
  
  // Configurar fuente para mejor legibilidad en pantalla grande
  u8g2.setFont(u8g2_font_ncenB08_tr);
  
  showSplashScreen();
  
  // Configurar pines de botones
  for(int i = 0; i < NUM_BUTTONS; i++) {
    pinMode(i + 2, INPUT_PULLUP);
    buttonStates[i] = false;
    lastButtonStates[i] = false;
  }
  
  // Configurar encoder
  pinMode(ENCODER_PIN_A, INPUT_PULLUP);
  pinMode(ENCODER_PIN_B, INPUT_PULLUP);
  pinMode(ENCODER_BUTTON, INPUT_PULLUP);
  
  // Configurar multiplexer
  pinMode(MUX_S0, OUTPUT);
  pinMode(MUX_S1, OUTPUT);
  pinMode(MUX_S2, OUTPUT);
  
  // Inicializar valores de potenciómetros
  for(int i = 0; i < NUM_POTS; i++) {
    potValues[i] = 0;
    lastPotValues[i] = 0;
  }
  
  Serial.println("Jupiter-8 Controller Ready (256x64 OLED)");
  delay(2000);
}

void loop() {
  readPotentiometers();
  readButtons();
  readEncoder();
  updateDisplay();
  processSerialInput();
  
  delay(5); // Menor delay para mejor respuesta
}

void showSplashScreen() {
  u8g2.clearBuffer();
  
  // Título grande centrado
  u8g2.setFont(u8g2_font_ncenB18_tr);
  u8g2.drawStr(40, 25, "JUPITER-8");
  
  // Subtítulo
  u8g2.setFont(u8g2_font_ncenB10_tr);
  u8g2.drawStr(60, 45, "Synthesizer Controller");
  
  // Versión y info
  u8g2.setFont(u8g2_font_6x10_tr);
  u8g2.drawStr(190, 58, "v2.0 - 256x64");
  
  // Marco decorativo
  u8g2.drawFrame(0, 0, 256, 64);
  u8g2.drawFrame(2, 2, 252, 60);
  
  u8g2.sendBuffer();
}

void readPotentiometers() {
  // Leer potenciómetros directos (A0-A7)
  for(int i = 0; i < 8; i++) {
    int newValue = analogRead(i);
    
    if(abs(newValue - lastPotValues[i]) > POT_THRESHOLD) {
      potValues[i] = newValue;
      lastPotValues[i] = newValue;
      sendPotChange(i, newValue);
      
      // Mostrar cambio en display
      selectedParam = i;
      showParamValue = true;
      lastParamChange = millis();
    }
  }
  
  // Leer potenciómetros via multiplexer (A8-A15)
  for(int i = 0; i < 8; i++) {
    selectMuxChannel(i);
    delayMicroseconds(50);
    
    int newValue = analogRead(MUX_SIGNAL);
    int potIndex = i + 8;
    
    if(abs(newValue - lastPotValues[potIndex]) > POT_THRESHOLD) {
      potValues[potIndex] = newValue;
      lastPotValues[potIndex] = newValue;
      sendPotChange(potIndex, newValue);
      
      // Mostrar cambio en display
      selectedParam = potIndex;
      showParamValue = true;
      lastParamChange = millis();
    }
  }
  
  // Ocultar valor del parámetro después de 2 segundos
  if(showParamValue && (millis() - lastParamChange > 2000)) {
    showParamValue = false;
  }
}

void selectMuxChannel(int channel) {
  digitalWrite(MUX_S0, channel & 0x01);
  digitalWrite(MUX_S1, (channel >> 1) & 0x01);
  digitalWrite(MUX_S2, (channel >> 2) & 0x01);
}

void readButtons() {
  for(int i = 0; i < NUM_BUTTONS; i++) {
    bool currentState = !digitalRead(i + 2);
    
    if(currentState != lastButtonStates[i]) {
      lastButtonStates[i] = currentState;
      
      if(currentState) {
        handleButtonPress(i);
      }
      
      delay(50); // Debounce
    }
  }
}

void handleButtonPress(int buttonIndex) {
  switch(buttonIndex) {
    case 0: // Preset 1
    case 1: // Preset 2
    case 2: // Preset 3
    case 3: // Preset 4
      currentPreset = buttonIndex;
      sendPresetChange(buttonIndex);
      break;
      
    case 4: // Preset Bank Up
      currentPreset = (currentPreset + 4) % 16;
      sendPresetChange(currentPreset);
      break;
      
    case 5: // Preset Bank Down
      currentPreset = (currentPreset - 4 + 16) % 16;
      sendPresetChange(currentPreset);
      break;
      
    case 6: // Toggle Display Mode
      displayMode = (displayMode + 1) % 3;
      break;
      
    case 7: // System Info
      displayMode = 2;
      break;
  }
}

void readEncoder() {
  int encoderA = digitalRead(ENCODER_PIN_A);
  int encoderB = digitalRead(ENCODER_PIN_B);
  
  if(encoderA != lastEncoderA) {
    if(encoderA == encoderB) {
      encoderPos++;
      currentPreset = (currentPreset + 1) % 16;
    } else {
      encoderPos--;
      currentPreset = (currentPreset - 1 + 16) % 16;
    }
    
    sendPresetChange(currentPreset);
    lastEncoderA = encoderA;
  }
  
  // Leer botón del encoder
  bool currentButtonState = !digitalRead(ENCODER_BUTTON);
  if(currentButtonState && !lastEncoderButtonState) {
    displayMode = (displayMode + 1) % 3;
  }
  lastEncoderButtonState = currentButtonState;
}

void updateDisplay() {
  if(millis() - lastDisplayUpdate > DISPLAY_UPDATE_INTERVAL) {
    lastDisplayUpdate = millis();
    
    u8g2.clearBuffer();
    
    switch(displayMode) {
      case 0:
        drawMainScreen();
        break;
      case 1:
        drawParametersScreen();
        break;
      case 2:
        drawSystemScreen();
        break;
    }
    
    u8g2.sendBuffer();
  }
}

void drawMainScreen() {
  // Encabezado con marco
  u8g2.drawFrame(0, 0, 256, 64);
  u8g2.setFont(u8g2_font_ncenB12_tr);
  u8g2.drawStr(8, 15, "JUPITER-8");
  
  // Línea separadora
  u8g2.drawHLine(0, 18, 256);
  
  // Preset actual (área principal)
  u8g2.setFont(u8g2_font_ncenB10_tr);
  u8g2.drawStr(8, 35, "Preset:");
  
  // Número del preset grande
  u8g2.setFont(u8g2_font_ncenB18_tr);
  char presetNum[4];
  sprintf(presetNum, "%02d", currentPreset);
  u8g2.drawStr(70, 40, presetNum);
  
  // Nombre del preset
  u8g2.setFont(u8g2_font_ncenB08_tr);
  u8g2.drawStr(110, 35, presetNames[currentPreset]);
  
  // Mostrar parámetro activo si está cambiando
  if(showParamValue) {
    u8g2.drawFrame(4, 45, 248, 15);
    u8g2.setFont(u8g2_font_6x10_tr);
    u8g2.drawStr(8, 55, controlNames[selectedParam]);
    
    // Barra de valor
    int barWidth = map(potValues[selectedParam], 0, 1023, 0, 150);
    u8g2.drawFrame(90, 49, 152, 7);
    u8g2.drawBox(92, 51, barWidth, 3);
    
    // Valor numérico
    char valueStr[8];
    sprintf(valueStr, "%d", map(potValues[selectedParam], 0, 1023, 0, 100));
    u8g2.drawStr(245, 55, valueStr);
  } else {
    // Estado de conexión
    u8g2.setFont(u8g2_font_6x10_tr);
    u8g2.drawStr(8, 55, "Status: Connected");
    u8g2.drawStr(140, 55, "Mode: Performance");
    u8g2.drawStr(220, 55, "♪♫♪");
  }
}

void drawParametersScreen() {
  // Encabezado
  u8g2.setFont(u8g2_font_ncenB10_tr);
  u8g2.drawStr(8, 12, "PARAMETERS");
  u8g2.drawHLine(0, 15, 256);
  
  // Mostrar 6 parámetros en 2 columnas
  u8g2.setFont(u8g2_font_6x10_tr);
  
  for(int i = 0; i < 6 && i < NUM_POTS; i++) {
    int x = (i % 2) * 128 + 8;
    int y = 28 + (i / 2) * 12;
    
    // Nombre del parámetro
    u8g2.drawStr(x, y, controlNames[i]);
    
    // Barra de valor
    int barWidth = map(potValues[i], 0, 1023, 0, 60);
    u8g2.drawFrame(x + 70, y - 7, 62, 8);
    u8g2.drawBox(x + 71, y - 6, barWidth, 6);
    
    // Valor
    char valueStr[8];
    sprintf(valueStr, "%d%%", map(potValues[i], 0, 1023, 0, 100));
    u8g2.drawStr(x + 135, y, valueStr);
  }
  
  // Indicador de página
  u8g2.drawStr(220, 60, "1/3");
}

void drawSystemScreen() {
  // Encabezado
  u8g2.setFont(u8g2_font_ncenB10_tr);
  u8g2.drawStr(8, 12, "SYSTEM INFO");
  u8g2.drawHLine(0, 15, 256);
  
  u8g2.setFont(u8g2_font_6x10_tr);
  
  // Información del sistema
  u8g2.drawStr(8, 28, "Controller: Arduino Uno");
  u8g2.drawStr(8, 40, "Display: 256x64 OLED");
  u8g2.drawStr(8, 52, "Firmware: v2.0");
  
  u8g2.drawStr(140, 28, "Baudrate: 115200");
  u8g2.drawStr(140, 40, "Pots: 16 Active");
  u8g2.drawStr(140, 52, "Buttons: 8 Active");
  
  // Uptime simple
  char uptimeStr[20];
  sprintf(uptimeStr, "Uptime: %lu s", millis() / 1000);
  u8g2.drawStr(8, 62, uptimeStr);
}

void sendPotChange(int potIndex, int value) {
  Serial.print("POT:");
  Serial.print(potIndex);
  Serial.print(":");
  Serial.print(value);
  Serial.print(":");
  Serial.println(controlNames[potIndex]);
}

void sendPresetChange(int presetNumber) {
  Serial.print("PRESET:");
  Serial.println(presetNumber);
  
  if(presetNumber >= 0 && presetNumber < 16) {
    presetName = String(presetNames[presetNumber]);
  }
}

void sendCommand(String command) {
  Serial.print("CMD:");
  Serial.println(command);
}

void processSerialInput() {
  if(Serial.available()) {
    String input = Serial.readStringUntil('\n');
    input.trim();
    
    if(input.startsWith("PRESET_NAME:")) {
      String name = input.substring(12);
      presetName = name;
    }
    else if(input.startsWith("DISPLAY:")) {
      String message = input.substring(8);
      showMessage(message, 1500);
    }
    else if(input.equals("PING")) {
      Serial.println("PONG");
    }
  }
}

void showMessage(String message, int duration) {
  u8g2.clearBuffer();
  
  // Marco para el mensaje
  u8g2.drawFrame(20, 15, 216, 34);
  u8g2.drawFrame(22, 17, 212, 30);
  
  // Mensaje centrado
  u8g2.setFont(u8g2_font_ncenB10_tr);
  int textWidth = u8g2.getStrWidth(message.c_str());
  int x = (256 - textWidth) / 2;
  u8g2.drawStr(x, 35, message.c_str());
  
  u8g2.sendBuffer();
  delay(duration);
}