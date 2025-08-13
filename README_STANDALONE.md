# Jupiter-8 Emulator - Configuración Standalone (Independiente)

## ¿Por Qué Standalone?

Un sintetizador debe ser **un instrumento musical**, no una computadora que requiere SSH. Aquí tienes **4 opciones** para hacer tu Jupiter-8 completamente independiente:

## Opción 1: Arranque Automático (Más Simple) ⭐

### Configuración: El sintetizador inicia automáticamente al encender

**Ventajas:**
- ✅ Encender y tocar inmediatamente
- ✅ No necesitas monitor, teclado o SSH
- ✅ Control total desde Arduino + MIDI
- ✅ Configuración más simple

**Implementación:**

```bash
# En la Raspberry Pi (vía SSH solo una vez para configurar):

# 1. Crear servicio de arranque automático
sudo tee /etc/systemd/system/jupiter8-autostart.service << EOF
[Unit]
Description=Jupiter-8 Synthesizer Auto Start
After=network.target sound.target
Wants=network.target

[Service]
Type=simple
User=pi
Group=audio
WorkingDirectory=/home/pi/jupiter8
ExecStartPre=/bin/sleep 10
ExecStart=/home/pi/jupiter8/start_synth.sh
Restart=always
RestartSec=5
Environment=HOME=/home/pi
Environment=JACK_NO_AUDIO_RESERVATION=1
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
EOF

# 2. Habilitar arranque automático
sudo systemctl daemon-reload
sudo systemctl enable jupiter8-autostart.service

# 3. Probar (opcional)
sudo systemctl start jupiter8-autostart.service
sudo systemctl status jupiter8-autostart.service

# 4. Verificar logs si hay problemas
sudo journalctl -f -u jupiter8-autostart.service
```

**Uso diario:**
1. Conectar interface de audio y teclado MIDI
2. Encender Raspberry Pi
3. Esperar ~30 segundos
4. ¡Tocar! El display Arduino muestra el estado

## Opción 2: Display Touch + Raspberry Pi OS Desktop

### Hardware adicional necesario:
- **Pantalla touch 7"** para Raspberry Pi (~$80)
- **Carcasa oficial** con pantalla integrada

**Ventajas:**
- ✅ Control visual completo
- ✅ Navegación por presets en pantalla
- ✅ Configuración fácil de audio/MIDI
- ✅ Monitor de performance en tiempo real

**Software adicional:**

```python
# jupiter8_gui.py - Interfaz gráfica touch
import tkinter as tk
from tkinter import ttk
import threading

class Jupiter8GUI:
    def __init__(self, synth):
        self.synth = synth
        self.root = tk.Tk()
        self.root.title("Jupiter-8 Synthesizer")
        self.root.geometry("800x480")  # Pantalla 7"
        self.root.configure(bg='#1a1a1a')
        
        self.create_interface()
        
    def create_interface(self):
        # Título
        title = tk.Label(self.root, text="JUPITER-8", 
                        font=("Arial", 32, "bold"),
                        fg="#ff6600", bg="#1a1a1a")
        title.pack(pady=10)
        
        # Frame de presets
        preset_frame = tk.Frame(self.root, bg="#1a1a1a")
        preset_frame.pack(pady=20)
        
        tk.Label(preset_frame, text="PRESETS", 
                font=("Arial", 16), fg="white", bg="#1a1a1a").pack()
        
        # Botones de presets en grid 4x4
        self.preset_buttons = []
        for i in range(16):
            row = i // 4
            col = i % 4
            
            btn = tk.Button(preset_frame, 
                           text=f"{i}\n{self.synth.presets[i]['name'][:8]}",
                           font=("Arial", 12),
                           width=12, height=3,
                           command=lambda x=i: self.load_preset(x),
                           bg="#333333", fg="white",
                           activebackground="#555555")
            btn.grid(row=row, column=col, padx=5, pady=5)
            self.preset_buttons.append(btn)
        
        # Frame de controles
        control_frame = tk.Frame(self.root, bg="#1a1a1a")
        control_frame.pack(pady=20, fill="x")
        
        # Sliders principales
        self.create_slider(control_frame, "Filter Cutoff", 0, 4000, 1200)
        self.create_slider(control_frame, "Filter Resonance", 0, 100, 30)
        self.create_slider(control_frame, "Master Volume", 0, 100, 70)
        
        # Estado del sistema
        status_frame = tk.Frame(self.root, bg="#1a1a1a")
        status_frame.pack(side="bottom", fill="x")
        
        self.status_label = tk.Label(status_frame, 
                                   text="Sistema: Iniciando...",
                                   font=("Arial", 12),
                                   fg="#00ff00", bg="#1a1a1a")
        self.status_label.pack(side="left", padx=10)
        
        # Actualización de estado
        self.update_status()
        
    def create_slider(self, parent, name, min_val, max_val, default):
        frame = tk.Frame(parent, bg="#1a1a1a")
        frame.pack(side="left", padx=20)
        
        tk.Label(frame, text=name, font=("Arial", 10),
                fg="white", bg="#1a1a1a").pack()
        
        slider = tk.Scale(frame, from_=min_val, to=max_val, 
                         orient="vertical", length=150,
                         bg="#333333", fg="white", troughcolor="#555555")
        slider.set(default)
        slider.pack()
        
        return slider
    
    def load_preset(self, preset_num):
        self.synth.load_preset(preset_num)
        
        # Actualizar botones
        for i, btn in enumerate(self.preset_buttons):
            if i == preset_num:
                btn.configure(bg="#ff6600", activebackground="#ff8833")
            else:
                btn.configure(bg="#333333", activebackground="#555555")
    
    def update_status(self):
        # Actualizar estado cada segundo
        cpu_temp = self.get_cpu_temp()
        voices_active = len([v for v in self.synth.voices if v.is_active()])
        
        status = f"CPU: {cpu_temp}°C | Voces: {voices_active}/8 | MIDI: {'✓' if self.synth.midi_input else '✗'}"
        self.status_label.configure(text=status)
        
        self.root.after(1000, self.update_status)
    
    def get_cpu_temp(self):
        try:
            with open('/sys/class/thermal/thermal_zone0/temp', 'r') as f:
                temp = int(f.read()) / 1000
            return f"{temp:.1f}"
        except:
            return "N/A"
    
    def run(self):
        self.root.mainloop()

# Integración con el sintetizador principal
if __name__ == "__main__":
    from jupiter8_synth import Jupiter8Synth
    
    # Iniciar sintetizador en hilo separado
    synth = Jupiter8Synth()
    synth_thread = threading.Thread(target=synth.run)
    synth_thread.daemon = True
    synth_thread.start()
    
    # Iniciar GUI
    gui = Jupiter8GUI(synth)
    gui.run()
```

## Opción 3: Control desde Smartphone/Tablet 📱

### Crear una app web que se conecta por WiFi

```python
# jupiter8_webapp.py - Servidor web para control remoto
from flask import Flask, render_template, request, jsonify
import json

app = Flask(__name__)

class Jupiter8WebController:
    def __init__(self, synth):
        self.synth = synth
        
    @app.route('/')
    def index():
        return render_template('jupiter8.html')
    
    @app.route('/api/presets')
    def get_presets():
        return jsonify(self.synth.presets)
    
    @app.route('/api/preset/<int:preset_id>', methods=['POST'])
    def load_preset(preset_id):
        self.synth.load_preset(preset_id)
        return jsonify({"status": "ok", "preset": preset_id})
    
    @app.route('/api/control', methods=['POST'])
    def control():
        data = request.json
        param = data.get('param')
        value = data.get('value')
        
        if param == 'filter_cutoff':
            self.synth.set_filter_cutoff(value)
        elif param == 'filter_resonance':
            self.synth.set_filter_resonance(value)
        elif param == 'master_volume':
            self.synth.master_volume = value
            
        return jsonify({"status": "ok"})
    
    @app.route('/api/status')
    def status():
        return jsonify({
            "voices_active": len([v for v in self.synth.voices if v.is_active()]),
            "current_preset": self.synth.current_preset,
            "cpu_temp": self.get_cpu_temp()
        })

if __name__ == '__main__':
    # Obtener IP local
    import socket
    hostname = socket.gethostname()
    local_ip = socket.gethostbyname(hostname)
    
    print(f"Jupiter-8 Web Controller:")
    print(f"http://{local_ip}:5000")
    print(f"http://raspberrypi.local:5000")
    
    app.run(host='0.0.0.0', port=5000)
```

```html
<!-- templates/jupiter8.html -->
<!DOCTYPE html>
<html>
<head>
    <title>Jupiter-8 Controller</title>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
        body { 
            background: #1a1a1a; 
            color: white; 
            font-family: Arial; 
            margin: 0; 
            padding: 20px;
        }
        .header { 
            text-align: center; 
            color: #ff6600; 
            font-size: 2em; 
            margin-bottom: 30px;
        }
        .preset-grid {
            display: grid;
            grid-template-columns: repeat(4, 1fr);
            gap: 10px;
            margin-bottom: 30px;
        }
        .preset-btn {
            background: #333;
            border: none;
            color: white;
            padding: 15px;
            border-radius: 5px;
            cursor: pointer;
            transition: background 0.2s;
        }
        .preset-btn:hover { background: #555; }
        .preset-btn.active { background: #ff6600; }
        
        .control-section {
            margin-bottom: 20px;
        }
        .slider-container {
            margin: 10px 0;
        }
        .slider {
            width: 100%;
            height: 40px;
            background: #333;
            border-radius: 20px;
            outline: none;
        }
        .status {
            position: fixed;
            bottom: 10px;
            left: 10px;
            background: rgba(0,0,0,0.8);
            padding: 10px;
            border-radius: 5px;
            font-size: 0.9em;
        }
    </style>
</head>
<body>
    <div class="header">JUPITER-8 SYNTHESIZER</div>
    
    <div class="preset-grid" id="presetGrid">
        <!-- Presets cargados dinámicamente -->
    </div>
    
    <div class="control-section">
        <h3>Filter Cutoff</h3>
        <div class="slider-container">
            <input type="range" min="100" max="4000" value="1200" 
                   class="slider" id="filterCutoff">
            <span id="cutoffValue">1200 Hz</span>
        </div>
    </div>
    
    <div class="control-section">
        <h3>Filter Resonance</h3>
        <div class="slider-container">
            <input type="range" min="0" max="100" value="30" 
                   class="slider" id="filterResonance">
            <span id="resonanceValue">30%</span>
        </div>
    </div>
    
    <div class="control-section">
        <h3>Master Volume</h3>
        <div class="slider-container">
            <input type="range" min="0" max="100" value="70" 
                   class="slider" id="masterVolume">
            <span id="volumeValue">70%</span>
        </div>
    </div>
    
    <div class="status" id="status">
        Conectando...
    </div>
    
    <script>
        // JavaScript para control en tiempo real
        let currentPreset = 0;
        
        // Cargar presets
        fetch('/api/presets')
            .then(response => response.json())
            .then(presets => {
                const grid = document.getElementById('presetGrid');
                presets.forEach((preset, index) => {
                    const btn = document.createElement('button');
                    btn.className = 'preset-btn';
                    btn.textContent = `${index}\n${preset.name}`;
                    btn.onclick = () => loadPreset(index);
                    grid.appendChild(btn);
                });
            });
        
        // Cargar preset
        function loadPreset(presetId) {
            fetch(`/api/preset/${presetId}`, { method: 'POST' })
                .then(() => {
                    currentPreset = presetId;
                    updatePresetButtons();
                });
        }
        
        // Actualizar botones de preset
        function updatePresetButtons() {
            document.querySelectorAll('.preset-btn').forEach((btn, index) => {
                btn.className = index === currentPreset ? 'preset-btn active' : 'preset-btn';
            });
        }
        
        // Controles sliders
        document.getElementById('filterCutoff').oninput = function() {
            const value = this.value;
            document.getElementById('cutoffValue').textContent = value + ' Hz';
            sendControl('filter_cutoff', value);
        };
        
        document.getElementById('filterResonance').oninput = function() {
            const value = this.value;
            document.getElementById('resonanceValue').textContent = value + '%';
            sendControl('filter_resonance', value / 100);
        };
        
        document.getElementById('masterVolume').oninput = function() {
            const value = this.value;
            document.getElementById('volumeValue').textContent = value + '%';
            sendControl('master_volume', value / 100);
        };
        
        // Enviar control
        function sendControl(param, value) {
            fetch('/api/control', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ param: param, value: value })
            });
        }
        
        // Actualizar estado
        function updateStatus() {
            fetch('/api/status')
                .then(response => response.json())
                .then(data => {
                    document.getElementById('status').textContent = 
                        `Voces: ${data.voices_active}/8 | Preset: ${data.current_preset} | CPU: ${data.cpu_temp}°C`;
                });
        }
        
        setInterval(updateStatus, 1000);
    </script>
</body>
</html>
```

## Opción 4: VNC para Acceso Remoto Completo

### Configurar VNC para acceso desde cualquier dispositivo

```bash
# Habilitar VNC en Raspberry Pi
sudo raspi-config
# Interface Options → VNC → Enable

# Configurar resolución fija (para acceso headless)
sudo raspi-config
# Advanced Options → Resolution → 1920x1080

# Instalar RealVNC Viewer en tu teléfono/tablet/PC
# Conectar a: raspberrypi.local:5900
```

## Opción Recomendada: Combinación 💡

**Para máxima practicidad, combina Opción 1 + Opción 3:**

1. **Arranque automático** para uso diario
2. **Control Arduino** para cambios rápidos en vivo  
3. **App web** desde smartphone para configuración avanzada
4. **SSH solo** para mantenimiento ocasional

**Configuración final:**

```bash
# Script de configuración completa
cat > ~/jupiter8/setup_standalone.sh << 'EOF'
#!/bin/bash

echo "Configurando Jupiter-8 para uso standalone..."

# 1. Arranque automático
sudo systemctl enable jupiter8-autostart.service

# 2. Crear hotspot WiFi (opcional)
sudo apt install hostapd dnsmasq -y

# 3. Servidor web automático
sudo tee /etc/systemd/system/jupiter8-web.service << EOL
[Unit]
Description=Jupiter-8 Web Controller
After=jupiter8-autostart.service

[Service]
Type=simple
User=pi
WorkingDirectory=/home/pi/jupiter8
ExecStart=/home/pi/jupiter8_env/bin/python jupiter8_webapp.py
Restart=always

[Install]
WantedBy=multi-user.target
EOL

sudo systemctl enable jupiter8-web.service

echo "Configuración completa. Reinicia para probar:"
echo "1. El sintetizador inicia automáticamente"
echo "2. Control web en: http://raspberrypi.local:5000"
echo "3. Control físico desde Arduino"

EOF

chmod +x ~/jupiter8/setup_standalone.sh
```

**Uso final:**
1. **Encender** → Sintetizador listo en 30 segundos
2. **Tocar** → Control desde Arduino + MIDI
3. **Configurar** → Desde smartphone: `http://raspberrypi.local:5000`
4. **Mantener** → SSH solo cuando necesites actualizar

¡Ahora tienes un sintetizador verdaderamente independiente! 🎹