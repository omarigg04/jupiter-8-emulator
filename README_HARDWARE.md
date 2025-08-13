# Jupiter-8 Emulator - Especificaciones de Hardware

## Requisitos del Sistema Operativo

### Estado Inicial de la Raspberry Pi

Tu Raspberry Pi 3B debe tener:

**Sistema Operativo Requerido:**
- **Raspberry Pi OS Lite** (64-bit) - Recomendado
- **Raspberry Pi OS Desktop** (64-bit) - También compatible
- **Versión mínima**: Bullseye (Debian 11) o superior
- **Kernel**: Linux 5.15+ con soporte RT opcional

**Configuración de la SD:**
- **Capacidad**: Mínimo 32GB, recomendado 64GB
- **Clase**: Clase 10 o superior (U3 para mejor rendimiento)
- **Formato**: FAT32 para la partición boot, ext4 para root

**Estado de Conectividad:**
- WiFi configurado y funcionando
- SSH habilitado (para configuración remota)
- Internet accesible (para descargar dependencias)
- Usuario 'pi' con privilegios sudo

**Configuraciones Previas Necesarias:**
```bash
# La Raspberry Pi debe tener estos servicios activos:
sudo systemctl status ssh          # SSH habilitado
sudo systemctl status networking   # Red configurada
free -h                           # Al menos 1GB RAM libre
df -h                             # Al menos 8GB espacio libre
```

### ¿Por Qué Estos Requisitos?

1. **OS Lite vs Desktop**: Lite usa menos recursos, ideal para audio en tiempo real
2. **64-bit**: Mejor rendimiento para procesamiento de audio
3. **Kernel RT**: Reduce latencia para aplicaciones de audio críticas
4. **SD rápida**: Evita drops de audio durante carga de presets

## Arquitectura del Sistema

### Visión General

El Jupiter-8 emulator está diseñado como un sistema distribuido:

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Teclado MIDI  │    │  Raspberry Pi   │    │  Interface Audio│
│                 │───▶│                 │───▶│                 │
│ • Note On/Off   │USB │ • Síntesis      │USB │ • DAC/ADC       │
│ • Controllers   │    │ • MIDI Process  │    │ • Amplificación │
│ • Pitch Bend    │    │ • Audio Engine  │    │ • Conectores    │
└─────────────────┘    └─────────────────┘    └─────────────────┘
                              │                        │
                              │GPIO                    │
                              ▼                        ▼
                       ┌─────────────────┐    ┌─────────────────┐
                       │    Arduino      │    │   Altavoces/    │
                       │                 │    │  Amplificador   │
                       │ • Potenciómetros│    │                 │
                       │ • Botones       │    │ • Monitoreo     │
                       │ • Display OLED  │    │ • Mezcla        │
                       │ • Encoder       │    │ • Grabación     │
                       └─────────────────┘    └─────────────────┘
```

### Flujo de Datos

1. **Entrada MIDI**: Teclado → USB → Raspberry Pi
2. **Síntesis**: CPU procesa → Genera audio digital
3. **Salida Audio**: Audio digital → USB → Interface → Analógico
4. **Control Físico**: Arduino → GPIO → Raspberry Pi (parámetros)
5. **Feedback Visual**: Raspberry Pi → GPIO → Arduino → Display

## Componentes Necesarios

### Hardware Principal
- **Raspberry Pi 3B** (ya disponible)
- **Tarjeta MicroSD** - Clase 10, mínimo 32GB
- **Fuente de alimentación** - 5V 2.5A oficial de Raspberry Pi

### Audio
- **Tarjeta de sonido USB** - Behringer U-Phoria UM2 o similar
- **Interface de audio** - Focusrite Scarlett Solo (recomendado)
- **Salidas de audio** - Jack 1/4" o XLR según interface

### MIDI
- **Interface MIDI USB** - Roland UM-ONE mk2 o M-Audio MIDISPORT 1x1
- **Teclado MIDI** - 49/61 teclas con controles (Arturia KeyLab, Novation Launchkey)

### Controles Analógicos (Opcional pero Recomendado)

**¿Por qué usar Arduino?**
El Arduino actúa como un "panel de control" físico, proporcionando:
- Control táctil inmediato de parámetros
- Feedback visual del estado actual
- Experiencia similar al Jupiter-8 original
- Reducción de latencia en ajustes en tiempo real

**Componentes del Control:**
- **Arduino Uno/Nano** - Microcontrolador para interfaz física
- **Multiplexer 74HC4051** - Para leer 16 potenciómetros con pocos pines
- **Potenciómetros** - 16x 10kΩ lineales para controles del sintetizador
- **Encoder rotatorio** - Para navegación de presets y menús
- **Botones** - 8x pulsadores para selección rápida de funciones
- **Pantalla OLED** - 3.12" 256x64 SSD1322 para mejor visualización y parámetros
- **Resistencias pull-up** - 10kΩ para botones (8 unidades)
- **Cables Dupont** - Para conexiones entre Arduino y componentes
- **Protoboard** - Para ensamblar circuito de control

## Diagramas de Conexiones Detallados

### Diagrama Principal del Sistema
```
                         ┌─────────────────────────────────┐
                         │         RASPBERRY PI 3B         │
                         │                                 │
         ┌───────────────┤ USB 1 ◄─── Interface Audio      │
         │               │ USB 2 ◄─── Interface MIDI       │
         │               │ USB 3 ◄─── WiFi/Bluetooth       │
         │               │ USB 4 ◄─── (Libre)              │
         │               │                                 │
         │               │ ┌─── GPIO PINS ───┐             │
         │               │ │Pin 4: 5V    ●───┼─────────────┼────┐
         │               │ │Pin 6: GND   ●───┼─────────────┼─┐  │
         │               │ │Pin 8: TX    ●───┼─────────────┼─┼──┼──┐
         │               │ │Pin 10: RX   ●───┼─────────────┼─┼──┼──┼──┐
         │               │ └─────────────────┘             │ │  │  │  │
         │               └─────────────────────────────────┘ │  │  │  │
         │                                                   │  │  │  │
         ▼                                                   │  │  │  │
┌─────────────────┐                                          │  │  │  │
│ Interface Audio │               ┌─────────────────┐        │  │  │  │
│                 │               │   ARDUINO UNO   │        │  │  │  │
│ Left Output ────┤               │                 │        │  │  │  │
│ Right Output────┤               │ VIN/5V  ●◄──────┼────────┘  │  │  │
│ Headphones ─────┤               │ GND     ●◄──────┼───────────┘  │  │
│ MIDI Out ───────┤               │ Pin 0   ●◄──────┼──────────────┘  │
│ (opcional)      │               │ Pin 1   ●──────►┼─────────────────┘
│                 │               │                 │
└─────────────────┘               │ ┌─MULTIPLEXER─┐ │
         │                        │ │  74HC4051   │ │
         │                        │ │ A0..A7 ●────┼─┼─── 16 Potenciómetros
         │                        │ │ D5,D6,D7 ●──┼─┼─── Control Mux
         │                        │ └─────────────┘ │
         │                        │                 │
         ▼                        │ D2..D9 ●────────┼─── 8 Botones
┌─────────────────┐               │ D10,D11 ●───────┼─── Encoder
│  Amplificador/  │               │ D12 ●───────────┼─── Encoder Btn
│   Altavoces     │               │                 │
│                 │               │ A4,A5 ●─────────┼─── Display OLED
│ • Monitoreo     │               │ (I2C)           │
│ • Grabación     │               └─────────────────┘
│ • Mezcla        │                         │
└─────────────────┘                         ▼
                                   ┌─────────────────┐
                                   │  Panel Control  │
                                   │                 │
                                   │ 🎛️ 16 Potenc.    │
                                   │ 🔘 8 Botones     │
                                   │ 🔄 1 Encoder     │
                                   │ 📺 Display OLED  │
                                   └─────────────────┘
```

### Conexiones Arduino ↔ Raspberry Pi (Vista Detallada)
```
RASPBERRY PI GPIO                    ARDUINO UNO
┌─────────────────┐                 ┌─────────────────┐
│                 │                 │                 │
│ Pin 4  [5V ] ●──┼─────────────────┼──● [VIN/5V]     │
│ Pin 6  [GND] ●──┼─────────────────┼──● [GND  ]      │
│ Pin 8  [TX ] ●──┼─────────────────┼──● [Pin 0] RX   │
│ Pin 10 [RX ] ●──┼─────────────────┼──● [Pin 1] TX   │
│                 │                 │                 │
│                 │  ⚡ Alimentación │                 │
│                 │  🔄 Comunicación │                 │
│                 │     Serie UART  │                 │
└─────────────────┘                 └─────────────────┘

Códigos de Colores:
🔴 Alimentación (5V, GND)
🔵 Comunicación (TX/RX cruzados)
🟡 Control (potenciómetros, botones)
🟢 Display (I2C)
```

### Comunicación Raspberry Pi ↔ Arduino

**Protocolo de Comunicación Serie:**
- **Baudrate**: 115200 bps
- **Pines**: GPIO 14 (TX), GPIO 15 (RX)
- **Protocolo**: Texto plano con comandos estructurados
- **Alimentación**: 5V desde GPIO Pin 4

**¿Cómo Funciona la Comunicación?**

1. **Raspberry Pi → Arduino** (Comandos de Estado):
   ```
   PRESET_NAME:Classic Brass\n
   DISPLAY:Filter Changed\n
   PING\n
   ```

2. **Arduino → Raspberry Pi** (Eventos de Control):
   ```
   POT:0:512:Filter Cutoff\n
   PRESET:3\n
   CMD:SAVE_PRESET\n
   PONG\n
   ```

3. **Latencia de Comunicación**: <1ms (115200 baud)
4. **Protocolo de Error**: Timeout y reintento automático

## Conexiones Detalladas

### Conexión Raspberry Pi ↔ Arduino

**Pinout Físico de la Raspberry Pi:**
```
     1  [3V3]    [5V]  2  ← Alimentación Arduino
     3  [SDA]    [5V]  4
     5  [SCL]    [GND] 6  ← GND Arduino
     7  [GPIO4]  [TX]  8  ← TX Arduino (RX)
     9  [GND]    [RX]  10 ← RX Arduino (TX)
    11  [GPIO17] [GPIO18] 12
    ...
```

**Conexiones Específicas:**
```
Raspberry Pi GPIO    →    Arduino
─────────────────────────────────────
Pin 2  (5V)         →    VIN/5V
Pin 6  (GND)        →    GND
Pin 8  (GPIO14/TX)  →    Pin 0 (RX)
Pin 10 (GPIO15/RX)  →    Pin 1 (TX)
```

**¿Por Qué Esta Configuración?**
- **5V desde GPIO**: Arduino Uno requiere 5V (no usar 3.3V)
- **Serie Hardware**: GPIO 14/15 son UART hardware (menor latencia)
- **GND común**: Referencia eléctrica compartida
- **TX→RX cruzado**: Estándar para comunicación serie

**Verificación de Conexión:**
```bash
# En Raspberry Pi, verificar comunicación:
sudo minicom -b 115200 -o -D /dev/ttyAMA0

# Deberías ver mensajes del Arduino como:
# POT:0:512:Filter Cutoff
# PRESET:1
```

### Arduino - Controles Analógicos Detallado

**Esquema de Conexión del Multiplexer (74HC4051):**
```
                    ┌────────────────┐
    A0 ─────────────┤ Signal     VCC ├──── 5V
    5V ─────────────┤ VCC        GND ├──── GND
    GND ────────────┤ GND         S0 ├──── Pin 5
    Pin 5 ──────────┤ S0          S1 ├──── Pin 6  
    Pin 6 ──────────┤ S1          S2 ├──── Pin 7
    Pin 7 ──────────┤ S2         INH ├──── GND
    GND ────────────┤ INH            │
                    │                │
    Pot 8 ──────────┤ Y0         Y7  ├──── Pot 15
    Pot 9 ──────────┤ Y1         Y6  ├──── Pot 14
    Pot 10 ─────────┤ Y2         Y5  ├──── Pot 13
    Pot 11 ─────────┤ Y3         Y4  ├──── Pot 12
                    └────────────────┘
```

**Mapeo de Controles (Inspirado en Jupiter-8 Original):**

**Sección de Filtro:**
```
A0  - Filter Cutoff      (Control principal del filtro)
A1  - Filter Resonance   (Realimentación del filtro)
A2  - Filter Env Amount  (Cantidad de envolvente aplicada)
```

**Sección VCA (Amplificador):**
```
A3  - VCA Attack         (Tiempo de ataque de amplitud)
A4  - VCA Decay          (Tiempo de caída)
A5  - VCA Sustain        (Nivel de sostenimiento)
A6  - VCA Release        (Tiempo de liberación)
```

**Sección VCF (Envolvente de Filtro):**
```
A7  - VCF Attack         (Ataque del filtro)
A8  - VCF Decay          (Caída del filtro) [via MUX]
A9  - VCF Sustain        (Sostenimiento del filtro) [via MUX]
A10 - VCF Release        (Liberación del filtro) [via MUX]
```

**Sección LFO y Osciladores:**
```
A11 - LFO Rate           (Velocidad del LFO) [via MUX]
A12 - LFO Amount         (Intensidad del LFO) [via MUX]
A13 - Oscillator Mix     (Mezcla OSC1/OSC2) [via MUX]
A14 - Sub Oscillator     (Nivel del sub-oscilador) [via MUX]
A15 - Master Volume      (Volumen general) [via MUX]
```

**Controles Digitales:**
```
Botones (con resistencias pull-up de 10kΩ):
D2  - Preset 1           (Carga preset 0)
D3  - Preset 2           (Carga preset 1)
D4  - Preset 3           (Carga preset 2)
D5  - Preset 4           (Carga preset 3)
D6  - Preset Bank Up     (Siguiente banco de 4)
D7  - Preset Bank Down   (Banco anterior de 4)
D8  - Save Preset        (Guardar configuración actual)
D9  - Load Preset        (Recargar desde archivo)

Encoder Rotatorio:
D10 - Encoder A          (Señal de cuadratura A)
D11 - Encoder B          (Señal de cuadratura B)
D12 - Encoder Button     (Push del encoder)

Display OLED I2C (SSD1306 128x64):
A4  - SDA               (Datos I2C)
A5  - SCL               (Reloj I2C)
3.3V - VCC              (Alimentación del display)
GND  - GND              (Tierra)
```

**¿Por Qué Este Diseño?**
- **Multiplexer**: Arduino Uno solo tiene 6 entradas analógicas, necesitamos 16
- **Pull-up interno**: Simplifica el circuito de botones
- **I2C para display**: Solo requiere 2 pines, protocolo estándar
- **Encoder de cuadratura**: Navegación suave y precisa de menús

### Audio Setup
```
Interface Audio → Salidas:
Left Output  → Amplificador/Altavoces Izquierdo
Right Output → Amplificador/Altavoces Derecho

Recomendado:
- Salida de línea a mesa de mezclas
- Salida de auriculares para monitoreo
- Nivel de salida: -10dBV (línea de consumo)
```

## Especificaciones Técnicas

### Audio
- **Sample Rate**: 48kHz
- **Bit Depth**: 24-bit
- **Latencia**: <10ms (buffer 128-256 samples)
- **Polifonía**: 8 voces (como el Jupiter-8 original)
- **Respuesta de frecuencia**: 20Hz - 20kHz

### MIDI
- **Canales**: 1-16 configurables
- **Mensajes soportados**: Note On/Off, CC, Program Change, Pitch Bend
- **Controles MIDI CC**:
  - CC74: Filter Cutoff
  - CC71: Filter Resonance
  - CC72: Filter Envelope Amount
  - CC73: VCA Attack
  - CC75: VCA Decay
  - CC79: VCA Sustain
  - CC72: VCA Release

### Performance
- **CPU Usage**: ~40% en Raspberry Pi 3B
- **RAM Usage**: ~200MB
- **Storage**: ~1GB para el sistema completo

## Lista de Compras Estimada

| Componente | Precio Aprox. (USD) | Tienda Recomendada |
|------------|--------------------|--------------------|
| Tarjeta SD 32GB | $15 | Amazon |
| Interface Audio USB | $50-100 | Thomann, Guitar Center |
| Interface MIDI USB | $30-50 | Amazon, Thomann |
| Arduino Uno | $25 | Amazon, DigiKey |
| Potenciómetros (16x) | $40 | DigiKey, Mouser |
| OLED Display | $15 | Amazon, AliExpress |
| Botones y Encoder | $20 | DigiKey |
| Cables y conectores | $30 | Amazon |
| **Total** | **$225-310** | |

## Notas de Instalación

1. **Refrigeración**: Usar disipador de calor en el procesador de la Pi
2. **Alimentación**: Usar fuente oficial para evitar problemas de voltaje
3. **Audio**: Configurar Jack Audio para baja latencia
4. **Tiempo Real**: Instalar kernel RT para mejor performance

## Próximos Pasos

Ver `README_INSTALACION.md` para el proceso completo de instalación y configuración del software.