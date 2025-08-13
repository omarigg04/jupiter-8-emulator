# Guía Detallada: Comunicación Arduino ↔ Raspberry Pi

## ¿Cómo Funciona la Comunicación?

### Protocolo Serie: El Puente Entre Mundos

La comunicación entre Arduino y Raspberry Pi utiliza **UART (Universal Asynchronous Receiver-Transmitter)**, un protocolo serie que permite intercambio bidireccional de datos.

```
Arduino Uno                    Raspberry Pi 3B
┌─────────────┐               ┌─────────────────┐
│   Pin 0 RX  ├──────────────►│ GPIO 14 TX      │
│   Pin 1 TX  ├◄──────────────┤ GPIO 15 RX      │
│   GND       ├──────────────►│ Pin 6 GND       │
│   5V/VIN    ├◄──────────────┤ Pin 4 5V        │
└─────────────┘               └─────────────────┘
```

## ¿Por Qué Usar Arduino Si Ya Tengo Raspberry Pi?

### Ventajas del Arduino como Controlador

1. **Tiempo Real Garantizado**
   - Arduino ejecuta código sin sistema operativo
   - No hay interrupciones por procesos del sistema
   - Latencia constante de <1ms para lecturas

2. **Robustez Eléctrica**
   - Tolerante a ruido eléctrico
   - Protección contra cortocircuitos
   - Manejo directo de señales analógicas

3. **Interfaz Táctil**
   - Control inmediato sin ratón/teclado
   - Feedback visual en tiempo real
   - Experiencia similar al Jupiter-8 original

### Lo Que Aporta la Raspberry Pi

1. **Potencia de Procesamiento**
   - CPU de 1.4GHz vs 16MHz del Arduino
   - Síntesis de audio compleja
   - Gestión de múltiples voces simultáneas

2. **Conectividad**
   - WiFi, Ethernet, USB
   - Almacenamiento masivo (SD)
   - Interfaz MIDI USB

## Arquitectura del Sistema de Control

### Flujo de Datos Completo

```
[Potenciómetro] → [Arduino ADC] → [Procesamiento] → [Serie TX]
                                                          ↓
[Display OLED] ← [Arduino] ← [Procesamiento] ← [Serie RX] ← [Raspberry Pi]
                     ↑                                           ↓
[Botones/Encoder] ─────┘                              [Síntesis de Audio]
                                                              ↓
                                                    [Interface Audio USB]
                                                              ↓
                                                        [Altavoces]
```

### Roles Específicos

**Arduino (Controlador de Hardware):**
- Lee 16 potenciómetros vía multiplexer
- Escanea 8 botones con debounce
- Procesa encoder rotatorio
- Actualiza display OLED
- Envía eventos de control vía serie
- Responde a comandos de estado

**Raspberry Pi (Motor de Síntesis):**
- Recibe datos de control del Arduino
- Procesa señales MIDI del teclado
- Ejecuta síntesis de audio en tiempo real
- Gestiona presets y configuraciones
- Envía feedback al Arduino
- Maneja almacenamiento y conectividad

## Protocolo de Comunicación Detallado

### Configuración del Puerto Serie

```cpp
// Arduino
Serial.begin(115200);  // 115200 baudios
```

```python
# Raspberry Pi
import serial
port = serial.Serial('/dev/ttyAMA0', 115200, timeout=1)
```

### Mensajes Arduino → Raspberry Pi

**1. Cambio de Potenciómetro:**
```
POT:INDEX:VALUE:NAME\n

Ejemplos:
POT:0:512:Filter Cutoff\n    # Potenciómetro 0, valor 512 (0-1023)
POT:1:256:Filter Res\n       # Potenciómetro 1, valor 256
POT:15:890:Master Vol\n      # Potenciómetro 15, valor 890
```

**2. Cambio de Preset:**
```
PRESET:NUMBER\n

Ejemplos:
PRESET:0\n    # Cargar preset 0 (Classic Brass)
PRESET:3\n    # Cargar preset 3 (Bass Foundation)
PRESET:15\n   # Cargar preset 15 (Power Chord)
```

**3. Comandos de Función:**
```
CMD:COMMAND_NAME\n

Ejemplos:
CMD:SAVE_PRESET\n      # Guardar configuración actual
CMD:LOAD_PRESET\n      # Recargar preset desde archivo
CMD:TOGGLE_MENU\n      # Cambiar vista del display
```

**4. Ping/Heartbeat:**
```
PING\n    # Verificar comunicación
```

### Mensajes Raspberry Pi → Arduino

**1. Nombre del Preset Actual:**
```
PRESET_NAME:NAME\n

Ejemplos:
PRESET_NAME:Classic Brass\n
PRESET_NAME:Poly Strings\n
PRESET_NAME:Lead Synth\n
```

**2. Mensajes para Display:**
```
DISPLAY:MESSAGE\n

Ejemplos:
DISPLAY:Filter Changed\n
DISPLAY:Preset Saved\n
DISPLAY:MIDI Connected\n
```

**3. Respuesta Ping:**
```
PONG\n    # Confirmación de comunicación
```

## Implementación en Arduino

### Lectura de Potenciómetros con Multiplexer

```cpp
void selectMuxChannel(int channel) {
    // Configurar pines de selección del 74HC4051
    digitalWrite(MUX_S0, channel & 0x01);        // Bit 0
    digitalWrite(MUX_S1, (channel >> 1) & 0x01); // Bit 1
    digitalWrite(MUX_S2, (channel >> 2) & 0x01); // Bit 2
}

void readPotentiometers() {
    // Leer potenciómetros directos (A0-A7)
    for(int i = 0; i < 8; i++) {
        int newValue = analogRead(i);
        if(abs(newValue - lastPotValues[i]) > THRESHOLD) {
            sendPotChange(i, newValue);
            lastPotValues[i] = newValue;
        }
    }
    
    // Leer potenciómetros via multiplexer (A8-A15)
    for(int i = 0; i < 8; i++) {
        selectMuxChannel(i);
        delayMicroseconds(50); // Tiempo de estabilización
        
        int newValue = analogRead(MUX_SIGNAL);
        int potIndex = i + 8;
        
        if(abs(newValue - lastPotValues[potIndex]) > THRESHOLD) {
            sendPotChange(potIndex, newValue);
            lastPotValues[potIndex] = newValue;
        }
    }
}
```

### Debounce de Botones

```cpp
void readButtons() {
    for(int i = 0; i < NUM_BUTTONS; i++) {
        bool currentState = !digitalRead(i + 2); // Invertido por pull-up
        
        if(currentState != lastButtonStates[i]) {
            unsigned long currentTime = millis();
            
            // Debounce: ignorar cambios muy rápidos
            if(currentTime - lastButtonTime[i] > DEBOUNCE_DELAY) {
                lastButtonStates[i] = currentState;
                lastButtonTime[i] = currentTime;
                
                if(currentState) { // Botón presionado
                    handleButtonPress(i);
                }
            }
        }
    }
}
```

### Encoder Rotatorio

```cpp
void readEncoder() {
    int encoderA = digitalRead(ENCODER_PIN_A);
    int encoderB = digitalRead(ENCODER_PIN_B);
    
    // Detectar cambio en señal A
    if(encoderA != lastEncoderA) {
        // Determinar dirección basándose en estado de B
        if(encoderA == encoderB) {
            encoderPos++;           // Giro horario
            currentPreset = (currentPreset + 1) % 16;
        } else {
            encoderPos--;           // Giro antihorario
            currentPreset = (currentPreset - 1 + 16) % 16;
        }
        
        sendPresetChange(currentPreset);
        lastEncoderA = encoderA;
    }
}
```

## Implementación en Raspberry Pi

### Lectura de Puerto Serie

```python
import serial
import threading
import time

class ArduinoInterface:
    def __init__(self, port='/dev/ttyAMA0', baudrate=115200):
        self.serial_port = serial.Serial(port, baudrate, timeout=1)
        self.running = True
        self.receive_thread = threading.Thread(target=self._receive_loop)
        self.receive_thread.daemon = True
        self.receive_thread.start()
    
    def _receive_loop(self):
        while self.running:
            try:
                if self.serial_port.in_waiting:
                    line = self.serial_port.readline().decode('utf-8').strip()
                    self._process_message(line)
            except Exception as e:
                print(f"Error en comunicación serie: {e}")
                time.sleep(0.1)
    
    def _process_message(self, message):
        if message.startswith('POT:'):
            parts = message.split(':')
            if len(parts) >= 4:
                pot_index = int(parts[1])
                value = int(parts[2])
                name = parts[3]
                self._handle_pot_change(pot_index, value, name)
        
        elif message.startswith('PRESET:'):
            preset_num = int(message.split(':')[1])
            self._handle_preset_change(preset_num)
        
        elif message.startswith('CMD:'):
            command = message.split(':')[1]
            self._handle_command(command)
        
        elif message == 'PING':
            self.send_message('PONG')
```

### Mapeo de Controles a Parámetros

```python
def _handle_pot_change(self, pot_index, value, name):
    # Normalizar valor (0-1023 → 0.0-1.0)
    normalized_value = value / 1023.0
    
    # Mapear a parámetros del sintetizador
    if pot_index == 0:  # Filter Cutoff
        cutoff = 100 + normalized_value * 4000  # 100Hz - 4100Hz
        self.synth.set_filter_cutoff(cutoff)
        
    elif pot_index == 1:  # Filter Resonance
        resonance = 0.1 + normalized_value * 0.8  # 0.1 - 0.9
        self.synth.set_filter_resonance(resonance)
        
    elif pot_index == 2:  # Filter Envelope Amount
        env_amount = normalized_value * 2.0  # 0.0 - 2.0
        self.synth.set_filter_env_amount(env_amount)
        
    # ... más mapeos para otros potenciómetros
    
    # Enviar feedback al Arduino
    self.send_message(f'DISPLAY:{name} {int(normalized_value * 100)}%')
```

## Manejo de Errores y Reconexión

### Arduino: Timeout y Reintento

```cpp
unsigned long lastPingTime = 0;
const unsigned long PING_INTERVAL = 5000; // 5 segundos

void loop() {
    // ... código normal ...
    
    // Ping periódico para verificar conexión
    if(millis() - lastPingTime > PING_INTERVAL) {
        Serial.println("PING");
        lastPingTime = millis();
    }
    
    // Procesar respuestas del Raspberry Pi
    if(Serial.available()) {
        String response = Serial.readStringUntil('\n');
        if(response == "PONG") {
            // Conexión OK
            connectionOK = true;
        }
    }
}
```

### Raspberry Pi: Reconexión Automática

```python
def _reconnect_serial(self):
    """Reconectar puerto serie si se pierde la conexión"""
    max_retries = 5
    retry_count = 0
    
    while retry_count < max_retries:
        try:
            if self.serial_port and self.serial_port.is_open:
                self.serial_port.close()
            
            time.sleep(1)
            self.serial_port = serial.Serial(self.port, self.baudrate, timeout=1)
            print("Conexión serie restablecida")
            return True
            
        except Exception as e:
            retry_count += 1
            print(f"Intento de reconexión {retry_count}/{max_retries} falló: {e}")
            time.sleep(2)
    
    print("No se pudo restablecer la conexión serie")
    return False
```

## Configuración del Display OLED

### Información Mostrada

```cpp
void updateDisplay() {
    display.clearDisplay();
    
    // Título
    display.setTextSize(1);
    display.setCursor(0, 0);
    display.println("JUPITER-8 SYNTH");
    
    // Línea separadora
    display.drawLine(0, 12, 128, 12, SSD1306_WHITE);
    
    // Preset actual
    display.setCursor(0, 16);
    display.print("Preset: ");
    display.print(currentPreset);
    
    display.setCursor(0, 28);
    display.println(presetNames[currentPreset]);
    
    // Estado de conexión
    display.setCursor(0, 40);
    if(connectionOK) {
        display.println("Status: Connected");
    } else {
        display.println("Status: Disconnected");
    }
    
    // Última acción
    display.setCursor(0, 52);
    display.print("Last: ");
    display.println(lastAction);
    
    display.display();
}
```

## Optimizaciones de Rendimiento

### Reducir Tráfico Serie

```cpp
// Solo enviar cambios significativos
const int POT_THRESHOLD = 8; // ~0.8% de cambio mínimo

if(abs(newValue - lastValue) > POT_THRESHOLD) {
    sendPotChange(index, newValue);
    lastValue = newValue;
}
```

### Buffer de Mensajes

```python
from collections import deque
import threading

class MessageBuffer:
    def __init__(self, max_size=100):
        self.buffer = deque(maxlen=max_size)
        self.lock = threading.Lock()
    
    def add_message(self, message):
        with self.lock:
            self.buffer.append(message)
    
    def process_messages(self):
        with self.lock:
            while self.buffer:
                message = self.buffer.popleft()
                self._process_single_message(message)
```

## Troubleshooting de Comunicación

### Problemas Comunes y Soluciones

**1. Arduino no responde:**
```bash
# Verificar puerto serie en Raspberry Pi
ls -la /dev/ttyAMA0
# Debe existir y tener permisos

# Verificar baudrate
stty -F /dev/ttyAMA0 115200

# Test manual
echo "PING" > /dev/ttyAMA0
cat /dev/ttyAMA0
```

**2. Caracteres corruptos:**
```bash
# Verificar configuración de puerto
sudo raspi-config
# Interface Options → Serial Port
# Shell: No, Hardware: Yes
```

**3. Conexión intermitente:**
```bash
# Verificar alimentación
vcgencmd measure_volts
# Debe ser >4.8V

# Verificar cables
# Usar cables cortos y de buena calidad
```

Este sistema de comunicación permite control táctil inmediato mientras mantiene la potencia de procesamiento de la Raspberry Pi, creando una experiencia auténtica de sintetizador hardware.