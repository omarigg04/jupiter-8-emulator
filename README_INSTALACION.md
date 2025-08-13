# Jupiter-8 Emulator - Guía de Instalación en Raspberry Pi

## Estado Inicial Requerido

### ¿Qué necesitas antes de empezar?

**Hardware mínimo:**
- Raspberry Pi 3B (ya disponible)
- Tarjeta MicroSD de 32GB+ (Clase 10)
- Cable de red ethernet O WiFi configurado
- Fuente de alimentación oficial 5V 2.5A
- Computadora para preparar la SD

**Software requerido en tu PC:**
- [Raspberry Pi Imager](https://www.raspberrypi.org/software/) (recomendado)
- O software para flashear imágenes (balenaEtcher, dd, etc.)
- Cliente SSH (PuTTY en Windows, Terminal en Mac/Linux)

## Preparación del Sistema Operativo

### 1. Elección del Sistema Operativo

**Opción A: Raspberry Pi OS Lite (Recomendado para audio)**
- Sin entorno gráfico → Más recursos para audio
- Menor consumo de CPU y RAM
- Ideal para aplicaciones de tiempo real
- Configuración solo por línea de comandos

**Opción B: Raspberry Pi OS Desktop (Más fácil para principiantes)**
- Entorno gráfico completo
- Más fácil de configurar
- Mayor consumo de recursos
- Permite usar VNC para acceso remoto

### 2. Preparar la Tarjeta SD con Raspberry Pi Imager

**Método Recomendado (Raspberry Pi Imager):**

1. **Descargar e instalar Raspberry Pi Imager**
   - Ir a https://www.raspberrypi.org/software/
   - Descargar para tu sistema operativo
   - Instalar y ejecutar

2. **Configurar la imagen:**
   ```
   Paso 1: Elegir OS → Raspberry Pi OS Lite (64-bit)
   Paso 2: Elegir Storage → Tu tarjeta SD
   Paso 3: Configuración avanzada (⚙️)
   ```

3. **Configuración avanzada crítica:**
   ```
   ✅ Habilitar SSH
   ✅ Configurar username/password:
      Usuario: pi
      Contraseña: (tu contraseña segura)
   
   ✅ Configurar WiFi:
      SSID: TU_WIFI_NOMBRE
      Password: TU_WIFI_PASSWORD
      Country: ES (o tu país)
   
   ✅ Configurar locale:
      Time zone: Europe/Madrid (o tu zona)
      Keyboard layout: es (o tu layout)
   ```

4. **Flashear la imagen:**
   - Hacer clic en "Write"
   - Esperar a que termine (~10-15 minutos)
   - Expulsar tarjeta SD de forma segura

**Método Manual (Avanzado):**
```bash
# Descargar imagen oficial
wget https://downloads.raspberrypi.org/raspios_lite_arm64/images/raspios_lite_arm64-2023-12-11/2023-12-11-raspios-bullseye-arm64-lite.img.xz

# Flashear a SD card (reemplazar /dev/sdX con tu dispositivo)
sudo dd if=2023-12-11-raspios-bullseye-arm64-lite.img of=/dev/sdX bs=4M status=progress
sync
```

### 3. Configuración Post-Flash (Si usas método manual)

**Habilitar SSH y WiFi manualmente:**
```bash
# Montar la partición boot de la SD
sudo mkdir /mnt/rpi-boot
sudo mount /dev/sdX1 /mnt/rpi-boot

# Habilitar SSH
sudo touch /mnt/rpi-boot/ssh

# Configurar WiFi
sudo tee /mnt/rpi-boot/wpa_supplicant.conf << EOF
country=ES
ctrl_interface=DIR=/var/run/wpa_supplicant GROUP=netdev
update_config=1

network={
    ssid="TU_WIFI_NOMBRE"
    psk="TU_WIFI_PASSWORD"
    key_mgmt=WPA-PSK
}
EOF

# Desmontar
sudo umount /mnt/rpi-boot
```

**Configurar SSH y WiFi antes del primer arranque:**
```bash
# Montar la partición boot
# Crear archivo SSH
touch /boot/ssh

# Configurar WiFi (crear wpa_supplicant.conf)
cat > /boot/wpa_supplicant.conf << EOF
country=US
ctrl_interface=DIR=/var/run/wpa_supplicant GROUP=netdev
update_config=1

network={
    ssid="TU_WIFI_NOMBRE"
    psk="TU_WIFI_PASSWORD"
}
EOF
```

## Primer Arranque y Configuración Crítica

### 4. Conectar a la Raspberry Pi

**Primer arranque:**
1. Insertar la SD en la Raspberry Pi
2. Conectar alimentación
3. Esperar ~2 minutos para boot inicial
4. La Pi debería conectarse automáticamente a WiFi

**Encontrar la IP de tu Raspberry Pi:**
```bash
# Método 1: Por hostname (más fácil)
ssh pi@raspberrypi.local

# Método 2: Escanear red local
nmap -sn 192.168.1.0/24 | grep "Raspberry Pi"

# Método 3: Desde tu router
# Buscar en la interfaz web del router
```

**Primera conexión SSH:**
```bash
# Conectar (reemplazar con tu IP si .local no funciona)
ssh pi@raspberrypi.local
# O
ssh pi@192.168.1.XXX

# Si es la primera vez, confirmar fingerprint: yes
# Usar la contraseña que configuraste
```

### 5. Configuración Crítica del Sistema

**Expandir filesystem y configuraciones básicas:**
```bash
# Ejecutar herramienta de configuración
sudo raspi-config

# Navegación con ↑↓ y Enter
# Configuraciones OBLIGATORIAS:

1. Advanced Options → Expand Filesystem → Enable
   (Usar toda la SD card)

2. Interface Options → SSH → Enable
   (Confirmar que SSH está habilitado)

3. Interface Options → Serial Port:
   - "Login shell over serial?" → No
   - "Serial port hardware?" → Yes
   (Para comunicación con Arduino)

4. Interface Options → I2C → Enable
   (Para display OLED del Arduino)

5. Advanced Options → Memory Split → 16
   (Dedicar más RAM al sistema, menos a GPU)

6. Advanced Options → Audio → Force 3.5mm jack
   (Si no usas USB audio)

7. Localisation Options → Timezone → Tu zona horaria

8. Finish → Reboot → Yes
```

**Verificar configuraciones post-reboot:**
```bash
# Reconectar por SSH después del reboot
ssh pi@raspberrypi.local

# Verificar espacio en disco
df -h
# / debería mostrar ~29GB disponibles (en SD de 32GB)

# Verificar memoria
free -h
# Deberías tener ~900MB+ disponibles

# Verificar servicios habilitados
sudo systemctl is-enabled ssh
# Debería devolver "enabled"

ls /dev/ttyAMA0
# Debería existir el puerto serie
```

### 6. Actualización Completa del Sistema

**Actualización crítica:**
```bash
# Actualizar lista de paquetes
sudo apt update

# Ver qué se va a actualizar
sudo apt list --upgradable

# Actualizar sistema completo (puede tardar 20-30 min)
sudo apt full-upgrade -y

# Limpiar paquetes innecesarios
sudo apt autoremove -y
sudo apt autoclean

# Verificar versión del kernel
uname -a
# Debería mostrar versión 5.15+ para mejor soporte audio

# Reboot obligatorio después de actualización de kernel
sudo reboot
```

### 7. Configuración Específica para Audio

**Configurar límites del sistema para audio en tiempo real:**
```bash
# Reconectar después del reboot
ssh pi@raspberrypi.local

# Verificar usuario actual
whoami
# Debe devolver "pi"

# Agregar usuario al grupo audio
sudo usermod -a -G audio $USER

# Verificar membresía en grupos
groups
# Debe incluir "audio"

# Configurar límites de tiempo real
sudo tee /etc/security/limits.d/audio.conf << EOF
# Límites para audio en tiempo real
@audio   -  rtprio     95
@audio   -  memlock    unlimited
@audio   -  nice       -10
EOF

# Logout y login para aplicar cambios de grupo
exit
ssh pi@raspberrypi.local

# Verificar límites aplicados
ulimit -r
# Debería devolver 95
```

## Instalación de Dependencias de Audio

### 8. Preparación del Sistema de Audio

**¿Por qué necesitamos configuración especial?**
- **Latencia baja**: Para tocar en tiempo real sin delay
- **Audio estable**: Sin crackles o dropouts
- **Tiempo real**: Prioridad alta para procesos de audio
- **Múltiples interfaces**: JACK permite routing complejo

### 9. Configurar Sistema de Audio en Tiempo Real

**Instalar sistema de audio completo:**
```bash
# Sistema base de audio
sudo apt install -y \
    jackd2 \
    qjackctl \
    alsa-utils \
    alsa-tools \
    libasound2-dev \
    libportaudio2 \
    libportaudiocpp0 \
    portaudio19-dev

# Desarrollo y compilación
sudo apt install -y \
    python3-dev \
    python3-pip \
    python3-venv \
    git \
    cmake \
    pkg-config \
    build-essential

# Herramientas MIDI
sudo apt install -y \
    alsa-utils \
    amidi \
    aconnect \
    pmidi

# Monitoreo del sistema
sudo apt install -y \
    htop \
    iotop \
    lsof \
    tree

# Durante la instalación de JACK, seleccionar:
# "Enable realtime process priority?" → YES
# "Username for realtime processing" → pi
```

**Verificar instalación de JACK:**
```bash
# Verificar que JACK se instaló correctamente
which jackd
# Debería devolver: /usr/bin/jackd

jackd --version
# Debería mostrar versión 1.9.x

# Verificar permisos de tiempo real
cat /etc/security/limits.d/audio.conf
# Debe contener las líneas que agregamos antes

# Logout y login para aplicar todos los cambios
exit
ssh pi@raspberrypi.local

# Verificar que los límites se aplicaron
ulimit -r
# Debe devolver 95

ulimit -l
# Debe devolver "unlimited"
```

### 10. Detectar y Configurar Hardware de Audio

**Identificar dispositivos de audio disponibles:**
```bash
# Listar todas las tarjetas de audio
aplay -l
# Salida típica:
# card 0: Headphones [bcm2835 Headphones], device 0
# card 1: CODEC [USB Audio CODEC], device 0  ← Tu interface USB

# Listar dispositivos ALSA
cat /proc/asound/cards

# Si NO tienes interface USB conectada, verás solo:
# 0 [Headphones     ]: bcm2835_headpho - bcm2835 Headphones

# Con interface USB conectada, verás también:
# 1 [CODEC          ]: USB-Audio - USB Audio CODEC
```

**Configurar JACK dinámicamente:**
```bash
# Crear script de configuración de JACK
cat > ~/configure_jack.sh << 'EOF'
#!/bin/bash

# Detectar dispositivos de audio
echo "Detectando dispositivos de audio..."
aplay -l

# Verificar si hay interface USB
if aplay -l | grep -q "card 1"; then
    AUDIO_DEVICE="hw:1"
    echo "Interface USB detectada, usando: $AUDIO_DEVICE"
else
    AUDIO_DEVICE="hw:0"
    echo "Solo audio integrado, usando: $AUDIO_DEVICE"
fi

# Crear directorio de configuración
mkdir -p ~/.config/jack

# Crear configuración de JACK
cat > ~/.config/jack/conf.xml << EOL
<?xml version="1.0"?>
<jack>
  <engine>
    <option name="driver">alsa</option>
    <option name="device">$AUDIO_DEVICE</option>
    <option name="rate">48000</option>
    <option name="period">256</option>
    <option name="nperiods">2</option>
    <option name="duplex">false</option>
    <option name="capture">none</option>
    <option name="playback">$AUDIO_DEVICE</option>
    <option name="monitor">false</option>
    <option name="dither">none</option>
    <option name="inchannels">0</option>
    <option name="outchannels">2</option>
    <option name="shorts">false</option>
    <option name="input-latency">0</option>
    <option name="output-latency">0</option>
    <option name="realtime">true</option>
    <option name="realtime-priority">70</option>
    <option name="unlock-gui">true</option>
    <option name="verbose">false</option>
    <option name="temporary">false</option>
    <option name="ports-max">128</option>
    <option name="realtime-mem">true</option>
  </engine>
</jack>
EOL

echo "Configuración de JACK creada para dispositivo: $AUDIO_DEVICE"
EOF

chmod +x ~/configure_jack.sh

# Ejecutar configuración
~/configure_jack.sh
```

### 11. Configurar ALSA como Respaldo

**Configurar ALSA para usar USB por defecto:**
```bash
# Solo si tienes interface USB, crear configuración ALSA
if aplay -l | grep -q "card 1"; then
    cat > ~/.asoundrc << EOF
# Configuración ALSA para USB Audio
pcm.!default {
    type hw
    card 1
}
ctl.!default {
    type hw
    card 1
}
EOF
    echo "ALSA configurado para USB Audio"
else
    echo "No hay interface USB, usando audio integrado"
fi

# Verificar configuración
alsamixer
# Usar F6 para seleccionar tarjeta de sonido
# Ajustar volumen con ↑↓
# Salir con ESC
```

**Probar audio básico:**
```bash
# Test básico de audio (debería sonar un tono)
speaker-test -t wav -c 2 -l 1

# Si no suena:
# 1. Verificar volumen con alsamixer
# 2. Verificar conexión de altavoces/auriculares
# 3. Verificar que la interface USB está conectada
```

## Instalación del Sintetizador

### 12. Preparar Entorno Python

**¿Por qué crear un entorno virtual?**
- Aislamiento de dependencias
- Evitar conflictos con paquetes del sistema
- Fácil actualización y rollback
- Mejor práctica de desarrollo

### 13. Instalar Dependencias de Python

```bash
# Crear entorno virtual para el proyecto
python3 -m venv ~/jupiter8_env

# Activar entorno virtual
source ~/jupiter8_env/bin/activate

# Actualizar pip en el entorno virtual
pip install --upgrade pip

# Instalar dependencias principales
pip install \
    numpy>=1.21.0 \
    scipy>=1.7.0 \
    sounddevice>=0.4.4 \
    mido>=1.2.10 \
    python-rtmidi>=1.4.9 \
    psutil>=5.8.0 \
    pyserial>=3.5

# Verificar instalación
python -c "import numpy, sounddevice, mido; print('Dependencias instaladas correctamente')"

# Si falla sounddevice, instalar alternativa:
# sudo apt install python3-pyaudio
# pip install pyaudio

# Crear script de activación rápida
cat > ~/activate_jupiter8.sh << 'EOF'
#!/bin/bash
echo "Activando entorno Jupiter-8..."
source ~/jupiter8_env/bin/activate
echo "Entorno activado. Para desactivar: deactivate"
EOF

chmod +x ~/activate_jupiter8.sh
```

### 14. Transferir y Configurar Archivos del Sintetizador

**En tu computadora (donde están los archivos):**
```bash
# Verificar que tienes todos los archivos
ls -la
# Deberías ver:
# jupiter8_synth.py
# jupiter8_presets.json
# arduino_controller.ino
# install_script.sh
# requirements.txt
# README_*.md

# Transferir todos los archivos
scp jupiter8_synth.py pi@raspberrypi.local:~/
scp jupiter8_presets.json pi@raspberrypi.local:~/
scp arduino_controller.ino pi@raspberrypi.local:~/
scp install_script.sh pi@raspberrypi.local:~/
scp requirements.txt pi@raspberrypi.local:~/
scp README_*.md pi@raspberrypi.local:~/

# O transferir todo el directorio:
scp -r synth1/ pi@raspberrypi.local:~/jupiter8_files/
```

**En la Raspberry Pi:**
```bash
# Crear estructura de directorios
mkdir -p ~/jupiter8
cd ~/jupiter8

# Mover archivos al directorio correcto
mv ~/*.py ~/jupiter8/
mv ~/*.json ~/jupiter8/
mv ~/*.sh ~/jupiter8/
mv ~/*.ino ~/jupiter8/
mv ~/*.txt ~/jupiter8/
mv ~/*.md ~/jupiter8/

# O si usaste el método del directorio:
# mv ~/jupiter8_files/synth1/* ~/jupiter8/

# Verificar que todos los archivos están
ls -la ~/jupiter8/
# Deberías ver todos los archivos transferidos

# Hacer ejecutables los scripts
chmod +x ~/jupiter8/*.sh
chmod +x ~/jupiter8/*.py
```

### 15. Instalar Dependencias desde requirements.txt

**Usar el archivo de requisitos:**
```bash
# Activar entorno virtual
source ~/jupiter8_env/bin/activate

# Instalar desde requirements.txt
cd ~/jupiter8
pip install -r requirements.txt

# Verificar que todo se instaló correctamente
python -c "
print('Verificando dependencias...')
try:
    import numpy
    print('✓ NumPy:', numpy.__version__)
except ImportError:
    print('✗ NumPy no instalado')

try:
    import sounddevice
    print('✓ SoundDevice:', sounddevice.__version__)
except ImportError:
    print('✗ SoundDevice no instalado')

try:
    import mido
    print('✓ Mido:', mido.__version__)
except ImportError:
    print('✗ Mido no instalado')

try:
    import serial
    print('✓ PySerial:', serial.__version__)
except ImportError:
    print('✗ PySerial no instalado')

print('Verificación completa')
"
```

### 16. Crear Scripts de Inicio Inteligentes

**Script de inicio con detección automática:**
```bash
cat > ~/jupiter8/start_synth.sh << 'EOF'
#!/bin/bash

# Jupiter-8 Synthesizer Startup Script
set -e

# Colores para output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

print_status() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

print_status "Iniciando Jupiter-8 Synthesizer..."

# Verificar entorno virtual
if [ ! -d "$HOME/jupiter8_env" ]; then
    print_error "Entorno virtual no encontrado. Ejecuta primero: python3 -m venv ~/jupiter8_env"
    exit 1
fi

# Activar entorno virtual
source ~/jupiter8_env/bin/activate
print_status "Entorno virtual activado"

# Configurar variables de entorno
export JACK_NO_AUDIO_RESERVATION=1
export PYTHONPATH=$PYTHONPATH:$HOME/jupiter8

# Función de limpieza
cleanup() {
    print_status "Deteniendo Jupiter-8..."
    pkill -f jupiter8_synth.py 2>/dev/null || true
    pkill jackd 2>/dev/null || true
    exit 0
}

# Configurar trap para limpieza
trap cleanup SIGINT SIGTERM

# Detectar dispositivo de audio
print_status "Detectando dispositivos de audio..."
if aplay -l | grep -q "card 1"; then
    AUDIO_DEVICE="hw:1"
    print_status "Interface USB detectada: $AUDIO_DEVICE"
else
    AUDIO_DEVICE="hw:0"
    print_warning "Solo audio integrado disponible: $AUDIO_DEVICE"
fi

# Verificar JACK
if ! pgrep -x "jackd" > /dev/null; then
    print_status "Iniciando JACK Audio con dispositivo $AUDIO_DEVICE..."
    jackd -d alsa -d $AUDIO_DEVICE -r 48000 -p 256 -n 2 &
    sleep 3
    
    if ! pgrep -x "jackd" > /dev/null; then
        print_error "No se pudo iniciar JACK. Verificar configuración de audio."
        print_warning "Intentando con SoundDevice directamente..."
    else
        print_status "JACK iniciado correctamente"
    fi
else
    print_status "JACK ya está ejecutándose"
fi

# Cambiar al directorio del sintetizador
cd $HOME/jupiter8

# Verificar archivos necesarios
if [ ! -f "jupiter8_synth.py" ]; then
    print_error "jupiter8_synth.py no encontrado en $(pwd)"
    exit 1
fi

# Mostrar información del sistema
print_status "=== Información del Sistema ==="
echo "CPU Temperature: $(vcgencmd measure_temp 2>/dev/null || echo 'N/A')"
echo "Memory Usage: $(free -h | awk '/^Mem:/ {print $3 "/" $2}')"
echo "Audio Devices: $(aplay -l 2>/dev/null | grep -c '^card' || echo '0')"
echo "MIDI Devices: $(amidi -l 2>/dev/null | grep -c 'dir' || echo '0')"
echo ""

# Iniciar sintetizador
print_status "Iniciando Jupiter-8 Synthesizer..."
print_status "Presiona Ctrl+C para salir"
echo ""
python jupiter8_synth.py

EOF

chmod +x ~/jupiter8/start_synth.sh
print_status "Script de inicio creado: ~/jupiter8/start_synth.sh"
```

## Configuración de Hardware

### 7. Configurar Interface de Audio USB

**Identificar tu interface de audio:**
```bash
# Listar dispositivos de audio
aplay -l
cat /proc/asound/cards

# Ejemplo de salida:
# card 0: Headphones [bcm2835 Headphones], device 0: bcm2835 Headphones [bcm2835 Headphones]
# card 1: CODEC [USB Audio CODEC], device 0: USB Audio [USB Audio]
```

**Configurar ALSA para usar USB como default:**
```bash
cat > ~/.asoundrc << EOF
pcm.!default {
    type hw
    card 1
}
ctl.!default {
    type hw
    card 1
}
EOF
```

### 8. Configurar MIDI

**Listar puertos MIDI:**
```bash
# Instalar utilidades MIDI
sudo apt install -y alsa-utils

# Listar puertos MIDI
aconnect -l
amidi -l
```

**Probar MIDI:**
```bash
# Monitor de eventos MIDI
aseqdump
# Presiona teclas en tu teclado MIDI para ver eventos
```

## Control por Arduino (Opcional)

### 9. Configurar Arduino

**Instalar Arduino IDE en Raspberry Pi:**
```bash
sudo apt install -y arduino

# O usar línea de comandos:
sudo apt install -y arduino-mk
```

**Código Arduino (copiar a tu Arduino):**
```cpp
// Ver archivo arduino_controller.ino que se creará después
```

**Configurar comunicación serie:**
```bash
# Agregar usuario al grupo dialout
sudo usermod -a -G dialout pi

# Configurar puerto serie
sudo systemctl disable getty@ttyAMA0.service
sudo systemctl disable bluetooth
echo 'enable_uart=1' | sudo tee -a /boot/config.txt
```

## Configuración del Sistema

### 10. Optimizaciones de Performance

**Configurar CPU Governor:**
```bash
# Configurar para performance
echo 'performance' | sudo tee /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor

# Hacer permanente
echo 'governor=performance' | sudo tee -a /boot/cmdline.txt
```

**Configurar swappiness:**
```bash
echo 'vm.swappiness=10' | sudo tee -a /etc/sysctl.conf
```

**Deshabilitar servicios innecesarios:**
```bash
sudo systemctl disable bluetooth
sudo systemctl disable wifi-powersave@wlan0.service
sudo systemctl disable dphys-swapfile
```

### 11. Configurar Inicio Automático

**Crear servicio systemd:**
```bash
sudo tee /etc/systemd/system/jupiter8.service << EOF
[Unit]
Description=Jupiter-8 Synthesizer
After=sound.target
Requires=sound.target

[Service]
Type=simple
User=pi
Group=audio
WorkingDirectory=/home/pi/jupiter8
ExecStart=/home/pi/jupiter8/start_synth.sh
Restart=always
RestartSec=5
Environment=HOME=/home/pi
Environment=JACK_NO_AUDIO_RESERVATION=1

[Install]
WantedBy=multi-user.target
EOF

# Habilitar servicio
sudo systemctl daemon-reload
sudo systemctl enable jupiter8.service
```

## Testing y Verificación

### 12. Pruebas del Sistema

**Probar audio:**
```bash
# Generar tono de prueba
speaker-test -t wav -c 2

# O usar JACK
jack_simple_client
```

**Probar MIDI:**
```bash
# En una terminal:
cd ~/jupiter8
python3 -c "
import mido
print('Puertos MIDI disponibles:')
for port in mido.get_input_names():
    print(f'  {port}')
"
```

**Probar sintetizador:**
```bash
cd ~/jupiter8
python3 jupiter8_synth.py
```

### 13. Solución de Problemas Comunes

**Audio no funciona:**
```bash
# Verificar tarjeta de audio
aplay -l

# Verificar volumen
amixer
alsamixer

# Reiniciar audio
sudo systemctl restart alsa-state
```

**JACK no inicia:**
```bash
# Verificar configuración
jack_control status

# Logs de JACK
journalctl -u jack

# Reiniciar JACK
killall jackd
jackd -d alsa -d hw:1 -r 48000 -p 256 -n 2
```

**Latencia alta:**
```bash
# Reducir buffer size
# Editar ~/.config/jack/conf.xml
# Cambiar period de 256 a 128 o 64

# Verificar configuración RT
ulimit -r
# Debe mostrar 95
```

**MIDI no detectado:**
```bash
# Verificar USB
lsusb

# Verificar permisos
ls -l /dev/midi*

# Reconectar dispositivo
sudo modprobe snd-usb-audio
```

## Scripts de Mantenimiento

### 14. Crear Scripts Útiles

**Script de monitoreo:**
```bash
cat > ~/jupiter8/monitor.sh << 'EOF'
#!/bin/bash
echo "=== Jupiter-8 System Status ==="
echo "CPU Usage: $(top -bn1 | grep "Cpu(s)" | awk '{print $2}' | cut -d'%' -f1)%"
echo "Memory: $(free -h | awk '/^Mem:/ {print $3 "/" $2}')"
echo "Temperature: $(vcgencmd measure_temp)"
echo ""
echo "Audio Devices:"
aplay -l
echo ""
echo "MIDI Devices:"
amidi -l
echo ""
echo "JACK Status:"
jack_control status 2>/dev/null || echo "JACK not running"
echo ""
echo "Jupiter-8 Process:"
pgrep -f jupiter8_synth.py > /dev/null && echo "Running" || echo "Not running"
EOF

chmod +x ~/jupiter8/monitor.sh
```

**Script de backup:**
```bash
cat > ~/jupiter8/backup_presets.sh << 'EOF'
#!/bin/bash
BACKUP_DIR="/home/pi/jupiter8_backups"
mkdir -p $BACKUP_DIR
DATE=$(date +%Y%m%d_%H%M%S)
cp /home/pi/jupiter8/jupiter8_presets.json $BACKUP_DIR/presets_$DATE.json
echo "Backup created: $BACKUP_DIR/presets_$DATE.json"
EOF

chmod +x ~/jupiter8/backup_presets.sh
```

## Uso Diario

### 15. Comandos Esenciales

**Iniciar sistema:**
```bash
# Inicio manual
~/jupiter8/start_synth.sh

# O si está configurado como servicio
sudo systemctl start jupiter8

# Ver logs
journalctl -f -u jupiter8
```

**Cambiar presets:**
- Usar teclado MIDI: Program Change 0-15
- Usar controles Arduino: Botones 1-4
- En software: Modificar jupiter8_presets.json

**Monitorear sistema:**
```bash
~/jupiter8/monitor.sh
```

**Actualizar código:**
```bash
cd ~/jupiter8
# Copiar nuevos archivos
sudo systemctl restart jupiter8
```

## ¡Listo para Tocar!

Tu Jupiter-8 emulator está configurado. Conecta tu teclado MIDI y interface de audio, y disfruta de los clásicos sonidos del Jupiter-8.

**Controles MIDI soportados:**
- Note On/Off: Tocar notas
- CC74: Filter Cutoff  
- CC71: Filter Resonance
- CC7: Master Volume
- Program Change: Cambiar presets (0-15)

**¿Problemas?** Revisa la sección de solución de problemas o ejecuta `~/jupiter8/monitor.sh` para diagnóstico.