/*
  Jupiter-8 Synthesizer Controller
  Control de hardware para el emulador Jupiter-8 en Raspberry Pi
  
  Conexiones:
  - 16 Potenciómetros en pines A0-A15 (usando multiplexer para A8-A15)
  - 8 Botones en pines D2-D9
  - Encoder rotatorio en D10-D11
  - Display OLED I2C en A4/A5
  - Comunicación serie con Raspberry Pi
*/

#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>

// Configuración del display OLED
#define SCREEN_WIDTH 128
#define SCREEN_HEIGHT 64
#define OLED_RESET     4
Adafruit_SSD1306 display(SCREEN_WIDTH, SCREEN_HEIGHT, &Wire, OLED_RESET);

// Pines de control
#define NUM_POTS 16
#define NUM_BUTTONS 8
#define ENCODER_PIN_A 10
#define ENCODER_PIN_B 11
#define ENCODER_BUTTON 12

// Multiplexer pins (74HC4051)
#define MUX_S0 5
#define MUX_S1 6
#define MUX_S2 7
#define MUX_SIGNAL A0  // Señal del multiplexer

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
const unsigned long DISPLAY_UPDATE_INTERVAL = 100; // 100ms

// Control de potenciómetros
const int POT_THRESHOLD = 8; // Threshold para detectar cambios significativos

// Nombres de controles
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

// Preset names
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
  
  // Inicializar display OLED
  if(!display.begin(SSD1306_SWITCHCAPVCC, 0x3C)) {
    Serial.println("SSD1306 allocation failed");
    for(;;);
  }
  
  display.clearDisplay();
  display.setTextSize(1);
  display.setTextColor(SSD1306_WHITE);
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
  
  Serial.println("Jupiter-8 Controller Ready");
  delay(2000); // Mostrar splash screen
}

void loop() {
  readPotentiometers();
  readButtons();
  readEncoder();
  updateDisplay();
  
  delay(10); // Pequeña pausa para estabilidad
}

void showSplashScreen() {
  display.clearDisplay();
  display.setTextSize(2);
  display.setCursor(0, 0);
  display.println("JUPITER-8");
  display.setTextSize(1);
  display.setCursor(0, 25);
  display.println("Synthesizer");
  display.setCursor(0, 35);
  display.println("Controller");
  display.setCursor(0, 55);
  display.println("v1.0 - Ready");
  display.display();
}

void readPotentiometers() {
  // Leer potenciómetros directos (A0-A7)
  for(int i = 0; i < 8; i++) {
    int newValue = analogRead(i);
    
    if(abs(newValue - lastPotValues[i]) > POT_THRESHOLD) {
      potValues[i] = newValue;
      lastPotValues[i] = newValue;
      sendPotChange(i, newValue);
    }
  }
  
  // Leer potenciómetros via multiplexer (A8-A15)
  for(int i = 0; i < 8; i++) {
    selectMuxChannel(i);
    delayMicroseconds(50); // Tiempo de estabilización
    
    int newValue = analogRead(MUX_SIGNAL);
    int potIndex = i + 8;
    
    if(abs(newValue - lastPotValues[potIndex]) > POT_THRESHOLD) {
      potValues[potIndex] = newValue;
      lastPotValues[potIndex] = newValue;
      sendPotChange(potIndex, newValue);
    }
  }
}

void selectMuxChannel(int channel) {
  digitalWrite(MUX_S0, channel & 0x01);
  digitalWrite(MUX_S1, (channel >> 1) & 0x01);
  digitalWrite(MUX_S2, (channel >> 2) & 0x01);
}

void readButtons() {
  for(int i = 0; i < NUM_BUTTONS; i++) {
    bool currentState = !digitalRead(i + 2); // Invertido por pull-up
    
    if(currentState != lastButtonStates[i]) {
      lastButtonStates[i] = currentState;
      
      if(currentState) { // Botón presionado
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
      
    case 6: // Save Preset
      sendCommand("SAVE_PRESET");
      showMessage("Preset Saved", 1000);
      break;
      
    case 7: // Load Preset
      sendCommand("LOAD_PRESET");
      showMessage("Preset Loaded", 1000);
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
    sendCommand("TOGGLE_MENU");
  }
  lastEncoderButtonState = currentButtonState;
}

void updateDisplay() {
  if(millis() - lastDisplayUpdate > DISPLAY_UPDATE_INTERVAL) {
    lastDisplayUpdate = millis();
    
    display.clearDisplay();
    
    // Título
    display.setTextSize(1);
    display.setCursor(0, 0);
    display.println("JUPITER-8 SYNTH");
    
    // Línea separadora
    display.drawLine(0, 12, 128, 12, SSD1306_WHITE);
    
    // Preset actual
    display.setTextSize(1);
    display.setCursor(0, 16);
    display.print("Preset: ");
    display.print(currentPreset);
    
    display.setTextSize(1);
    display.setCursor(0, 28);
    display.println(presetNames[currentPreset]);
    
    // Información de controles
    display.setCursor(0, 40);
    display.setTextSize(1);
    display.println("Controls Active");
    
    // Indicadores de actividad
    display.setCursor(0, 52);
    display.print("MIDI: ");
    display.print("OK");
    display.setCursor(64, 52);
    display.print("Audio: ");
    display.print("OK");
    
    display.display();
  }
}

void showMessage(String message, int duration) {
  display.clearDisplay();
  display.setTextSize(2);
  display.setCursor(0, 20);
  display.println(message);
  display.display();
  delay(duration);
}

void sendPotChange(int potIndex, int value) {
  // Enviar cambio de potenciómetro al Raspberry Pi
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
  
  // Actualizar nombre del preset
  if(presetNumber >= 0 && presetNumber < 16) {
    presetName = String(presetNames[presetNumber]);
  }
}

void sendCommand(String command) {
  Serial.print("CMD:");
  Serial.println(command);
}

// Función para procesar comandos desde Raspberry Pi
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
      showMessage(message, 1000);
    }
    else if(input.equals("PING")) {
      Serial.println("PONG");
    }
  }
}