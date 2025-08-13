#!/bin/bash

# Jupiter-8 Synthesizer Emulator - Script de Instalación Automática
# Para Raspberry Pi 3B

set -e  # Salir si hay error

# Colores para output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Función para imprimir con colores
print_status() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

print_header() {
    echo -e "${BLUE}=== $1 ===${NC}"
}

# Verificar que se ejecuta en Raspberry Pi
check_system() {
    print_header "Verificando Sistema"
    
    if ! grep -q "Raspberry Pi" /proc/cpuinfo; then
        print_error "Este script está diseñado para Raspberry Pi"
        exit 1
    fi
    
    print_status "Sistema Raspberry Pi detectado"
    
    # Verificar conexión a internet
    if ! ping -c 1 google.com &> /dev/null; then
        print_error "No hay conexión a internet"
        exit 1
    fi
    
    print_status "Conexión a internet verificada"
}

# Actualizar sistema
update_system() {
    print_header "Actualizando Sistema"
    
    sudo apt update
    sudo apt upgrade -y
    
    print_status "Sistema actualizado"
}

# Instalar dependencias de audio
install_audio_deps() {
    print_header "Instalando Dependencias de Audio"
    
    sudo apt install -y \
        jackd2 \
        qjackctl \
        alsa-utils \
        libasound2-dev \
        libportaudio2 \
        libportaudiocpp0 \
        portaudio19-dev \
        python3-dev \
        python3-pip \
        git \
        cmake \
        pkg-config \
        python3-pyaudio
    
    print_status "Dependencias de audio instaladas"
}

# Configurar usuario y permisos
configure_user() {
    print_header "Configurando Usuario y Permisos"
    
    # Agregar usuario a grupos necesarios
    sudo usermod -a -G audio $USER
    sudo usermod -a -G dialout $USER
    
    # Configurar límites de tiempo real
    sudo tee /etc/security/limits.d/audio.conf > /dev/null << EOF
@audio   -  rtprio     95
@audio   -  memlock    unlimited
EOF

    print_status "Usuario configurado para audio de tiempo real"
}

# Instalar dependencias Python
install_python_deps() {
    print_header "Instalando Dependencias Python"
    
    pip3 install --user \
        numpy \
        sounddevice \
        mido \
        python-rtmidi \
        scipy \
        jack-client
    
    print_status "Dependencias Python instaladas"
}

# Configurar JACK Audio
configure_jack() {
    print_header "Configurando JACK Audio"
    
    # Crear directorio de configuración
    mkdir -p ~/.config/jack
    
    # Crear configuración de JACK
    cat > ~/.config/jack/conf.xml << EOF
<?xml version="1.0"?>
<jack>
  <engine>
    <option name="driver">alsa</option>
    <option name="device">hw:1</option>
    <option name="rate">48000</option>
    <option name="period">256</option>
    <option name="nperiods">2</option>
    <option name="duplex">false</option>
    <option name="capture">none</option>
    <option name="playback">hw:1</option>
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
EOF

    print_status "JACK Audio configurado"
}

# Configurar ALSA
configure_alsa() {
    print_header "Configurando ALSA"
    
    # Configurar tarjeta USB como default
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

    print_status "ALSA configurado para usar USB Audio"
}

# Crear directorio del proyecto
setup_project_dir() {
    print_header "Configurando Directorio del Proyecto"
    
    PROJECT_DIR="$HOME/jupiter8"
    mkdir -p "$PROJECT_DIR"
    cd "$PROJECT_DIR"
    
    print_status "Directorio del proyecto creado: $PROJECT_DIR"
}

# Crear script de inicio
create_start_script() {
    print_header "Creando Script de Inicio"
    
    cat > ~/jupiter8/start_synth.sh << 'EOF'
#!/bin/bash

# Configurar variables de entorno
export JACK_NO_AUDIO_RESERVATION=1
export PYTHONPATH=$PYTHONPATH:/home/pi/jupiter8

# Función para limpiar procesos al salir
cleanup() {
    echo "Deteniendo Jupiter-8..."
    pkill -f jupiter8_synth.py
    pkill jackd
    exit 0
}

# Configurar trap para limpieza
trap cleanup SIGINT SIGTERM

# Verificar si hay tarjeta de audio USB
if ! aplay -l | grep -q "card 1"; then
    echo "WARNING: No se detectó tarjeta de audio USB"
    echo "Usando salida de audio integrada"
    AUDIO_DEVICE="hw:0"
else
    echo "Tarjeta de audio USB detectada"
    AUDIO_DEVICE="hw:1"
fi

# Iniciar JACK si no está corriendo
if ! pgrep -x "jackd" > /dev/null; then
    echo "Iniciando JACK Audio con dispositivo $AUDIO_DEVICE..."
    jackd -d alsa -d $AUDIO_DEVICE -r 48000 -p 256 -n 2 &
    sleep 3
    
    # Verificar que JACK inició correctamente
    if ! pgrep -x "jackd" > /dev/null; then
        echo "ERROR: No se pudo iniciar JACK"
        exit 1
    fi
    echo "JACK iniciado correctamente"
else
    echo "JACK ya está ejecutándose"
fi

# Cambiar al directorio del sintetizador
cd /home/pi/jupiter8

# Verificar archivos necesarios
if [ ! -f "jupiter8_synth.py" ]; then
    echo "ERROR: jupiter8_synth.py no encontrado"
    exit 1
fi

if [ ! -f "jupiter8_presets.json" ]; then
    echo "WARNING: jupiter8_presets.json no encontrado, se creará automáticamente"
fi

# Mostrar información del sistema
echo "=== Información del Sistema ==="
echo "CPU Temperature: $(vcgencmd measure_temp 2>/dev/null || echo 'N/A')"
echo "Memory Usage: $(free -h | awk '/^Mem:/ {print $3 "/" $2}')"
echo "Audio Devices:"
aplay -l 2>/dev/null | grep -E "card [0-9]" || echo "No audio devices found"
echo "MIDI Devices:"
amidi -l 2>/dev/null || echo "No MIDI devices found"
echo ""

# Iniciar sintetizador
echo "Iniciando Jupiter-8 Synthesizer..."
echo "Presiona Ctrl+C para salir"
python3 jupiter8_synth.py

EOF

    chmod +x ~/jupiter8/start_synth.sh
    print_status "Script de inicio creado"
}

# Crear scripts de utilidad
create_utility_scripts() {
    print_header "Creando Scripts de Utilidad"
    
    # Script de monitoreo
    cat > ~/jupiter8/monitor.sh << 'EOF'
#!/bin/bash

echo "=== Jupiter-8 System Status ==="
echo "Date: $(date)"
echo "Uptime: $(uptime -p)"
echo "CPU Usage: $(top -bn1 | grep "Cpu(s)" | awk '{print $2}' | cut -d'%' -f1)%"
echo "Memory: $(free -h | awk '/^Mem:/ {print $3 "/" $2}')"
echo "Temperature: $(vcgencmd measure_temp 2>/dev/null || echo 'N/A')"
echo "Load Average: $(cat /proc/loadavg | cut -d' ' -f1-3)"
echo ""

echo "=== Audio System ==="
echo "Audio Devices:"
aplay -l 2>/dev/null || echo "No audio devices found"
echo ""
echo "ALSA Mixer:"
amixer get Master 2>/dev/null | grep -E "Playback|%" || echo "No master volume control"
echo ""

echo "=== MIDI System ==="
echo "MIDI Devices:"
amidi -l 2>/dev/null || echo "No MIDI devices found"
echo ""

echo "=== Process Status ==="
echo "JACK Status:"
if pgrep -x "jackd" > /dev/null; then
    echo "JACK is running (PID: $(pgrep jackd))"
    jack_control status 2>/dev/null || echo "Cannot get JACK status"
else
    echo "JACK is not running"
fi
echo ""

echo "Jupiter-8 Status:"
if pgrep -f "jupiter8_synth.py" > /dev/null; then
    echo "Jupiter-8 is running (PID: $(pgrep -f jupiter8_synth.py))"
else
    echo "Jupiter-8 is not running"
fi
echo ""

echo "=== Network ==="
echo "IP Address: $(hostname -I | awk '{print $1}')"
echo "Hostname: $(hostname)"
echo ""

echo "=== Disk Usage ==="
df -h / | tail -1 | awk '{print "Root: " $3 "/" $2 " (" $5 " used)"}'
df -h /home | tail -1 | awk '{print "Home: " $3 "/" $2 " (" $5 " used)"}'

EOF

    chmod +x ~/jupiter8/monitor.sh
    
    # Script de backup
    cat > ~/jupiter8/backup_presets.sh << 'EOF'
#!/bin/bash

BACKUP_DIR="$HOME/jupiter8_backups"
mkdir -p "$BACKUP_DIR"
DATE=$(date +%Y%m%d_%H%M%S)

if [ -f "$HOME/jupiter8/jupiter8_presets.json" ]; then
    cp "$HOME/jupiter8/jupiter8_presets.json" "$BACKUP_DIR/presets_$DATE.json"
    echo "Backup created: $BACKUP_DIR/presets_$DATE.json"
    
    # Mantener solo los últimos 10 backups
    ls -t "$BACKUP_DIR"/presets_*.json | tail -n +11 | xargs -r rm
    echo "Old backups cleaned up"
else
    echo "No presets file found to backup"
fi

EOF

    chmod +x ~/jupiter8/backup_presets.sh
    
    # Script de test
    cat > ~/jupiter8/test_system.sh << 'EOF'
#!/bin/bash

echo "=== Jupiter-8 System Test ==="

# Test 1: Python dependencies
echo "Testing Python dependencies..."
python3 -c "
import numpy
import sounddevice
import mido
print('✓ All Python dependencies OK')
" 2>/dev/null || echo "✗ Python dependencies missing"

# Test 2: Audio system
echo "Testing audio system..."
if aplay -l | grep -q "card"; then
    echo "✓ Audio devices detected"
else
    echo "✗ No audio devices found"
fi

# Test 3: MIDI system
echo "Testing MIDI system..."
if command -v amidi >/dev/null; then
    if amidi -l | grep -q "dir"; then
        echo "✓ MIDI system available"
    else
        echo "⚠ MIDI system available but no devices"
    fi
else
    echo "✗ MIDI system not available"
fi

# Test 4: Project files
echo "Testing project files..."
if [ -f "$HOME/jupiter8/jupiter8_synth.py" ]; then
    echo "✓ Synthesizer code found"
else
    echo "✗ Synthesizer code missing"
fi

if [ -f "$HOME/jupiter8/jupiter8_presets.json" ]; then
    echo "✓ Presets file found"
else
    echo "⚠ Presets file missing (will be created automatically)"
fi

# Test 5: Permissions
echo "Testing permissions..."
if groups | grep -q audio; then
    echo "✓ User in audio group"
else
    echo "✗ User not in audio group"
fi

echo ""
echo "Test completed. Check results above."

EOF

    chmod +x ~/jupiter8/test_system.sh
    
    print_status "Scripts de utilidad creados"
}

# Configurar servicio systemd
configure_service() {
    print_header "Configurando Servicio Systemd"
    
    sudo tee /etc/systemd/system/jupiter8.service > /dev/null << EOF
[Unit]
Description=Jupiter-8 Synthesizer Emulator
After=sound.target network.target
Requires=sound.target

[Service]
Type=simple
User=$USER
Group=audio
WorkingDirectory=/home/$USER/jupiter8
ExecStart=/home/$USER/jupiter8/start_synth.sh
Restart=always
RestartSec=10
Environment=HOME=/home/$USER
Environment=JACK_NO_AUDIO_RESERVATION=1
Environment=PYTHONPATH=/home/$USER/jupiter8
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
EOF

    sudo systemctl daemon-reload
    
    print_status "Servicio systemd configurado (no habilitado automáticamente)"
    print_warning "Para habilitar inicio automático: sudo systemctl enable jupiter8.service"
}

# Optimizaciones del sistema
optimize_system() {
    print_header "Aplicando Optimizaciones"
    
    # Configurar swappiness
    echo 'vm.swappiness=10' | sudo tee -a /etc/sysctl.conf > /dev/null
    
    # Deshabilitar servicios innecesarios para audio
    sudo systemctl disable bluetooth 2>/dev/null || true
    sudo systemctl disable dphys-swapfile 2>/dev/null || true
    
    # Configurar CPU governor (requiere reinicio)
    if ! grep -q "governor=performance" /boot/cmdline.txt; then
        sudo sed -i '$ s/$/ governor=performance/' /boot/cmdline.txt
    fi
    
    print_status "Optimizaciones aplicadas"
}

# Función principal
main() {
    print_header "Jupiter-8 Synthesizer - Instalación Automática"
    echo "Este script configurará tu Raspberry Pi para el sintetizador Jupiter-8"
    echo ""
    
    read -p "¿Continuar con la instalación? (y/N): " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        print_status "Instalación cancelada"
        exit 0
    fi
    
    check_system
    update_system
    install_audio_deps
    configure_user
    install_python_deps
    configure_jack
    configure_alsa
    setup_project_dir
    create_start_script
    create_utility_scripts
    configure_service
    optimize_system
    
    print_header "Instalación Completada"
    print_status "El sistema ha sido configurado exitosamente"
    print_warning "Se requiere reinicio para aplicar todas las configuraciones"
    echo ""
    echo "Próximos pasos:"
    echo "1. Copiar jupiter8_synth.py y jupiter8_presets.json al directorio ~/jupiter8/"
    echo "2. Conectar tu interface de audio USB"
    echo "3. Reiniciar el sistema: sudo reboot"
    echo "4. Ejecutar: ~/jupiter8/start_synth.sh"
    echo ""
    echo "Scripts disponibles:"
    echo "  ~/jupiter8/start_synth.sh     - Iniciar sintetizador"
    echo "  ~/jupiter8/monitor.sh         - Monitorear sistema"
    echo "  ~/jupiter8/test_system.sh     - Probar configuración"
    echo "  ~/jupiter8/backup_presets.sh  - Backup de presets"
    echo ""
    
    read -p "¿Reiniciar ahora? (y/N): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        print_status "Reiniciando sistema..."
        sudo reboot
    else
        print_warning "Recuerda reiniciar el sistema antes de usar el sintetizador"
    fi
}

# Ejecutar función principal
main "$@"