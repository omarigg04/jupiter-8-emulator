#!/usr/bin/env python3
"""
Jupiter-8 Synthesizer Web Controller
Servidor web para control remoto desde smartphone/tablet
"""

from flask import Flask, render_template, request, jsonify, send_from_directory
import json
import os
import sys
import threading
import time
import socket
from jupiter8_synth import Jupiter8Synth

app = Flask(__name__)

class Jupiter8WebController:
    def __init__(self):
        self.synth = None
        self.synth_thread = None
        self.running = False
        
    def start_synth(self):
        """Iniciar sintetizador en hilo separado"""
        try:
            self.synth = Jupiter8Synth()
            self.synth_thread = threading.Thread(target=self.synth.run)
            self.synth_thread.daemon = True
            self.synth_thread.start()
            self.running = True
            print("Sintetizador iniciado correctamente")
        except Exception as e:
            print(f"Error iniciando sintetizador: {e}")
            self.running = False

# Instancia global del controlador
controller = Jupiter8WebController()

@app.route('/')
def index():
    """Página principal del controlador"""
    return render_template('jupiter8.html')

@app.route('/api/presets')
def get_presets():
    """Obtener lista de presets disponibles"""
    if controller.synth:
        return jsonify(controller.synth.presets)
    else:
        return jsonify([])

@app.route('/api/preset/<int:preset_id>', methods=['POST'])
def load_preset(preset_id):
    """Cargar un preset específico"""
    if controller.synth and 0 <= preset_id < len(controller.synth.presets):
        controller.synth.load_preset(preset_id)
        return jsonify({
            "status": "ok", 
            "preset": preset_id,
            "name": controller.synth.presets[preset_id]['name']
        })
    else:
        return jsonify({"status": "error", "message": "Preset no válido"}), 400

@app.route('/api/control', methods=['POST'])
def control():
    """Enviar comando de control al sintetizador"""
    if not controller.synth:
        return jsonify({"status": "error", "message": "Sintetizador no disponible"}), 503
    
    try:
        data = request.json
        param = data.get('param')
        value = float(data.get('value', 0))
        
        if param == 'filter_cutoff':
            # Mapear a rango del filtro (100Hz - 4000Hz)
            cutoff = max(100, min(4000, value))
            for voice in controller.synth.voices:
                voice.filter.set_cutoff(cutoff)
                
        elif param == 'filter_resonance':
            # Mapear a rango de resonancia (0.1 - 0.9)
            resonance = max(0.1, min(0.9, value))
            for voice in controller.synth.voices:
                voice.filter.set_resonance(resonance)
                
        elif param == 'master_volume':
            # Mapear volumen maestro (0.0 - 1.0)
            volume = max(0.0, min(1.0, value))
            controller.synth.master_volume = volume
            
        elif param == 'osc1_level':
            level = max(0.0, min(1.0, value))
            for voice in controller.synth.voices:
                voice.osc1_level = level
                
        elif param == 'osc2_level':
            level = max(0.0, min(1.0, value))
            for voice in controller.synth.voices:
                voice.osc2_level = level
                
        elif param == 'sub_level':
            level = max(0.0, min(1.0, value))
            for voice in controller.synth.voices:
                voice.sub_level = level
                
        elif param == 'attack':
            attack = max(0.01, min(5.0, value))
            for voice in controller.synth.voices:
                voice.amp_env.attack = attack
                
        elif param == 'decay':
            decay = max(0.01, min(5.0, value))
            for voice in controller.synth.voices:
                voice.amp_env.decay = decay
                
        elif param == 'sustain':
            sustain = max(0.0, min(1.0, value))
            for voice in controller.synth.voices:
                voice.amp_env.sustain = sustain
                
        elif param == 'release':
            release = max(0.01, min(5.0, value))
            for voice in controller.synth.voices:
                voice.amp_env.release = release
                
        else:
            return jsonify({"status": "error", "message": f"Parámetro no reconocido: {param}"}), 400
            
        return jsonify({"status": "ok", "param": param, "value": value})
        
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/api/status')
def status():
    """Obtener estado actual del sintetizador"""
    if not controller.synth:
        return jsonify({
            "synth_running": False,
            "voices_active": 0,
            "current_preset": 0,
            "cpu_temp": get_cpu_temp(),
            "memory_usage": get_memory_usage()
        })
    
    try:
        voices_active = len([v for v in controller.synth.voices if v.is_active()])
        
        return jsonify({
            "synth_running": controller.running,
            "voices_active": voices_active,
            "current_preset": controller.synth.current_preset,
            "preset_name": controller.synth.presets[controller.synth.current_preset]['name'],
            "master_volume": controller.synth.master_volume,
            "cpu_temp": get_cpu_temp(),
            "memory_usage": get_memory_usage(),
            "midi_connected": controller.synth.midi_input is not None
        })
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/api/midi/test', methods=['POST'])
def test_midi():
    """Probar nota MIDI"""
    if not controller.synth:
        return jsonify({"status": "error", "message": "Sintetizador no disponible"}), 503
        
    try:
        data = request.json
        note = int(data.get('note', 60))  # Do central por defecto
        velocity = int(data.get('velocity', 100))
        duration = float(data.get('duration', 0.5))
        
        # Tocar nota
        controller.synth.note_on(note, velocity)
        
        # Programar note off
        def note_off():
            time.sleep(duration)
            controller.synth.note_off(note)
        
        threading.Thread(target=note_off, daemon=True).start()
        
        return jsonify({"status": "ok", "note": note, "velocity": velocity})
        
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/api/save_preset', methods=['POST'])
def save_preset():
    """Guardar configuración actual como preset"""
    if not controller.synth:
        return jsonify({"status": "error", "message": "Sintetizador no disponible"}), 503
        
    try:
        data = request.json
        name = data.get('name', f'Custom Preset {len(controller.synth.presets)}')
        
        # Obtener configuración actual de la primera voz
        voice = controller.synth.voices[0]
        
        new_preset = {
            "name": name,
            "description": "Preset creado desde web interface",
            "osc1_wave": voice.osc1.waveform,
            "osc2_wave": voice.osc2.waveform,
            "osc1_level": voice.osc1_level,
            "osc2_level": voice.osc2_level,
            "sub_level": voice.sub_level,
            "filter_cutoff": voice.filter.cutoff,
            "filter_resonance": voice.filter.resonance,
            "amp_attack": voice.amp_env.attack,
            "amp_decay": voice.amp_env.decay,
            "amp_sustain": voice.amp_env.sustain,
            "amp_release": voice.amp_env.release
        }
        
        # Agregar a la lista de presets
        controller.synth.presets.append(new_preset)
        
        # Guardar a archivo
        with open('jupiter8_presets.json', 'w') as f:
            json.dump(controller.synth.presets, f, indent=2)
            
        preset_id = len(controller.synth.presets) - 1
        
        return jsonify({
            "status": "ok", 
            "preset_id": preset_id,
            "name": name,
            "message": "Preset guardado exitosamente"
        })
        
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

def get_cpu_temp():
    """Obtener temperatura del CPU"""
    try:
        with open('/sys/class/thermal/thermal_zone0/temp', 'r') as f:
            temp = int(f.read()) / 1000
        return f"{temp:.1f}°C"
    except:
        return "N/A"

def get_memory_usage():
    """Obtener uso de memoria"""
    try:
        with open('/proc/meminfo', 'r') as f:
            lines = f.readlines()
            
        total = int([line for line in lines if 'MemTotal' in line][0].split()[1])
        available = int([line for line in lines if 'MemAvailable' in line][0].split()[1])
        used = total - available
        
        return f"{used//1024}MB/{total//1024}MB ({int(used/total*100)}%)"
    except:
        return "N/A"

def get_local_ip():
    """Obtener IP local"""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except:
        return "127.0.0.1"

# Crear template HTML si no existe
def create_html_template():
    """Crear template HTML para la interfaz web"""
    templates_dir = os.path.join(os.path.dirname(__file__), 'templates')
    os.makedirs(templates_dir, exist_ok=True)
    
    html_content = '''<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Jupiter-8 Controller</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        body {
            background: linear-gradient(135deg, #1a1a1a 0%, #2d2d2d 100%);
            color: white;
            font-family: 'Arial', sans-serif;
            min-height: 100vh;
            padding: 20px;
        }
        
        .container {
            max-width: 1200px;
            margin: 0 auto;
        }
        
        .header {
            text-align: center;
            margin-bottom: 30px;
        }
        
        .title {
            font-size: 3em;
            color: #ff6600;
            text-shadow: 0 0 20px rgba(255, 102, 0, 0.5);
            margin-bottom: 10px;
        }
        
        .subtitle {
            font-size: 1.2em;
            color: #cccccc;
        }
        
        .section {
            background: rgba(255, 255, 255, 0.1);
            border-radius: 15px;
            padding: 20px;
            margin-bottom: 20px;
            backdrop-filter: blur(10px);
            border: 1px solid rgba(255, 255, 255, 0.2);
        }
        
        .section h2 {
            color: #ff6600;
            margin-bottom: 15px;
            font-size: 1.5em;
        }
        
        .preset-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 15px;
            margin-bottom: 20px;
        }
        
        .preset-btn {
            background: linear-gradient(135deg, #333 0%, #555 100%);
            border: 2px solid #666;
            color: white;
            padding: 15px;
            border-radius: 10px;
            cursor: pointer;
            transition: all 0.3s ease;
            font-size: 1em;
            text-align: center;
        }
        
        .preset-btn:hover {
            background: linear-gradient(135deg, #555 0%, #777 100%);
            border-color: #ff6600;
            transform: translateY(-2px);
        }
        
        .preset-btn.active {
            background: linear-gradient(135deg, #ff6600 0%, #ff8833 100%);
            border-color: #ffaa55;
            box-shadow: 0 0 20px rgba(255, 102, 0, 0.5);
        }
        
        .controls-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
            gap: 20px;
        }
        
        .control-group {
            background: rgba(0, 0, 0, 0.3);
            padding: 15px;
            border-radius: 10px;
            border: 1px solid rgba(255, 255, 255, 0.1);
        }
        
        .control-label {
            display: block;
            margin-bottom: 10px;
            font-weight: bold;
            color: #ff6600;
        }
        
        .slider {
            width: 100%;
            height: 8px;
            border-radius: 5px;
            background: #333;
            outline: none;
            -webkit-appearance: none;
            margin-bottom: 10px;
        }
        
        .slider::-webkit-slider-thumb {
            -webkit-appearance: none;
            appearance: none;
            width: 20px;
            height: 20px;
            border-radius: 50%;
            background: #ff6600;
            cursor: pointer;
            box-shadow: 0 0 10px rgba(255, 102, 0, 0.5);
        }
        
        .slider::-moz-range-thumb {
            width: 20px;
            height: 20px;
            border-radius: 50%;
            background: #ff6600;
            cursor: pointer;
            border: none;
            box-shadow: 0 0 10px rgba(255, 102, 0, 0.5);
        }
        
        .value-display {
            text-align: center;
            font-size: 1.1em;
            color: #cccccc;
        }
        
        .test-section {
            text-align: center;
        }
        
        .test-btn {
            background: linear-gradient(135deg, #006600 0%, #00aa00 100%);
            border: none;
            color: white;
            padding: 15px 30px;
            border-radius: 10px;
            cursor: pointer;
            font-size: 1.1em;
            margin: 5px;
            transition: all 0.3s ease;
        }
        
        .test-btn:hover {
            background: linear-gradient(135deg, #00aa00 0%, #00cc00 100%);
            transform: translateY(-2px);
        }
        
        .status-bar {
            position: fixed;
            bottom: 0;
            left: 0;
            right: 0;
            background: rgba(0, 0, 0, 0.9);
            padding: 10px 20px;
            font-size: 0.9em;
            border-top: 1px solid #333;
            z-index: 1000;
        }
        
        .status-item {
            display: inline-block;
            margin-right: 20px;
        }
        
        .connected {
            color: #00ff00;
        }
        
        .disconnected {
            color: #ff0000;
        }
        
        @media (max-width: 768px) {
            .title {
                font-size: 2em;
            }
            
            .preset-grid {
                grid-template-columns: repeat(2, 1fr);
            }
            
            .controls-grid {
                grid-template-columns: 1fr;
            }
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1 class="title">JUPITER-8</h1>
            <p class="subtitle">Synthesizer Controller</p>
        </div>
        
        <div class="section">
            <h2>🎛️ Presets</h2>
            <div class="preset-grid" id="presetGrid">
                <!-- Presets cargados dinámicamente -->
            </div>
        </div>
        
        <div class="section">
            <h2>🎚️ Controls</h2>
            <div class="controls-grid">
                <div class="control-group">
                    <label class="control-label" for="filterCutoff">Filter Cutoff</label>
                    <input type="range" min="100" max="4000" value="1200" class="slider" id="filterCutoff">
                    <div class="value-display" id="cutoffValue">1200 Hz</div>
                </div>
                
                <div class="control-group">
                    <label class="control-label" for="filterResonance">Filter Resonance</label>
                    <input type="range" min="0.1" max="0.9" step="0.01" value="0.3" class="slider" id="filterResonance">
                    <div class="value-display" id="resonanceValue">30%</div>
                </div>
                
                <div class="control-group">
                    <label class="control-label" for="masterVolume">Master Volume</label>
                    <input type="range" min="0" max="1" step="0.01" value="0.7" class="slider" id="masterVolume">
                    <div class="value-display" id="volumeValue">70%</div>
                </div>
                
                <div class="control-group">
                    <label class="control-label" for="attack">Attack</label>
                    <input type="range" min="0.01" max="3" step="0.01" value="0.1" class="slider" id="attack">
                    <div class="value-display" id="attackValue">0.1s</div>
                </div>
                
                <div class="control-group">
                    <label class="control-label" for="decay">Decay</label>
                    <input type="range" min="0.01" max="3" step="0.01" value="0.3" class="slider" id="decay">
                    <div class="value-display" id="decayValue">0.3s</div>
                </div>
                
                <div class="control-group">
                    <label class="control-label" for="sustain">Sustain</label>
                    <input type="range" min="0" max="1" step="0.01" value="0.7" class="slider" id="sustain">
                    <div class="value-display" id="sustainValue">70%</div>
                </div>
            </div>
        </div>
        
        <div class="section">
            <h2>🎵 Test MIDI</h2>
            <div class="test-section">
                <button class="test-btn" onclick="playNote(60)">Do</button>
                <button class="test-btn" onclick="playNote(62)">Re</button>
                <button class="test-btn" onclick="playNote(64)">Mi</button>
                <button class="test-btn" onclick="playNote(65)">Fa</button>
                <button class="test-btn" onclick="playNote(67)">Sol</button>
                <button class="test-btn" onclick="playNote(69)">La</button>
                <button class="test-btn" onclick="playNote(71)">Si</button>
                <button class="test-btn" onclick="playNote(72)">Do+</button>
            </div>
        </div>
    </div>
    
    <div class="status-bar">
        <span class="status-item">🎹 <span id="voicesStatus">0/8 voces</span></span>
        <span class="status-item">🎛️ <span id="presetStatus">Preset 0</span></span>
        <span class="status-item">🌡️ <span id="tempStatus">--°C</span></span>
        <span class="status-item">💾 <span id="memoryStatus">--</span></span>
        <span class="status-item">🔌 <span id="midiStatus" class="disconnected">MIDI: ✗</span></span>
    </div>
    
    <script>
        let currentPreset = 0;
        
        // Cargar presets al inicio
        loadPresets();
        
        // Actualizar estado cada segundo
        setInterval(updateStatus, 1000);
        
        async function loadPresets() {
            try {
                const response = await fetch('/api/presets');
                const presets = await response.json();
                
                const grid = document.getElementById('presetGrid');
                grid.innerHTML = '';
                
                presets.forEach((preset, index) => {
                    const btn = document.createElement('button');
                    btn.className = 'preset-btn';
                    btn.innerHTML = `<strong>${index}</strong><br>${preset.name}`;
                    btn.onclick = () => loadPreset(index);
                    grid.appendChild(btn);
                });
            } catch (error) {
                console.error('Error cargando presets:', error);
            }
        }
        
        async function loadPreset(presetId) {
            try {
                const response = await fetch(`/api/preset/${presetId}`, { method: 'POST' });
                const result = await response.json();
                
                if (result.status === 'ok') {
                    currentPreset = presetId;
                    updatePresetButtons();
                }
            } catch (error) {
                console.error('Error cargando preset:', error);
            }
        }
        
        function updatePresetButtons() {
            document.querySelectorAll('.preset-btn').forEach((btn, index) => {
                btn.className = index === currentPreset ? 'preset-btn active' : 'preset-btn';
            });
        }
        
        async function sendControl(param, value) {
            try {
                await fetch('/api/control', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ param: param, value: value })
                });
            } catch (error) {
                console.error('Error enviando control:', error);
            }
        }
        
        async function playNote(note) {
            try {
                await fetch('/api/midi/test', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ note: note, velocity: 100, duration: 0.5 })
                });
            } catch (error) {
                console.error('Error tocando nota:', error);
            }
        }
        
        async function updateStatus() {
            try {
                const response = await fetch('/api/status');
                const status = await response.json();
                
                document.getElementById('voicesStatus').textContent = `${status.voices_active}/8 voces`;
                document.getElementById('presetStatus').textContent = `Preset ${status.current_preset}: ${status.preset_name}`;
                document.getElementById('tempStatus').textContent = status.cpu_temp;
                document.getElementById('memoryStatus').textContent = status.memory_usage;
                
                const midiStatus = document.getElementById('midiStatus');
                if (status.midi_connected) {
                    midiStatus.textContent = 'MIDI: ✓';
                    midiStatus.className = 'connected';
                } else {
                    midiStatus.textContent = 'MIDI: ✗';
                    midiStatus.className = 'disconnected';
                }
                
            } catch (error) {
                console.error('Error actualizando estado:', error);
            }
        }
        
        // Event listeners para controles
        document.getElementById('filterCutoff').oninput = function() {
            const value = this.value;
            document.getElementById('cutoffValue').textContent = value + ' Hz';
            sendControl('filter_cutoff', parseInt(value));
        };
        
        document.getElementById('filterResonance').oninput = function() {
            const value = this.value;
            document.getElementById('resonanceValue').textContent = Math.round(value * 100) + '%';
            sendControl('filter_resonance', parseFloat(value));
        };
        
        document.getElementById('masterVolume').oninput = function() {
            const value = this.value;
            document.getElementById('volumeValue').textContent = Math.round(value * 100) + '%';
            sendControl('master_volume', parseFloat(value));
        };
        
        document.getElementById('attack').oninput = function() {
            const value = this.value;
            document.getElementById('attackValue').textContent = value + 's';
            sendControl('attack', parseFloat(value));
        };
        
        document.getElementById('decay').oninput = function() {
            const value = this.value;
            document.getElementById('decayValue').textContent = value + 's';
            sendControl('decay', parseFloat(value));
        };
        
        document.getElementById('sustain').oninput = function() {
            const value = this.value;
            document.getElementById('sustainValue').textContent = Math.round(value * 100) + '%';
            sendControl('sustain', parseFloat(value));
        };
    </script>
</body>
</html>'''
    
    with open(os.path.join(templates_dir, 'jupiter8.html'), 'w', encoding='utf-8') as f:
        f.write(html_content)

if __name__ == '__main__':
    print("=== Jupiter-8 Web Controller ===")
    
    # Crear template HTML
    create_html_template()
    
    # Iniciar sintetizador
    print("Iniciando sintetizador...")
    controller.start_synth()
    
    # Esperar un momento para que se inicie
    time.sleep(2)
    
    # Obtener IPs
    local_ip = get_local_ip()
    
    print("\n🎹 Jupiter-8 Web Controller iniciado")
    print(f"📱 Acceso desde smartphone: http://{local_ip}:5000")
    print(f"💻 Acceso local: http://localhost:5000")
    print(f"🌐 Acceso por hostname: http://raspberrypi.local:5000")
    print("\n📋 Funciones disponibles:")
    print("   • Control de presets")
    print("   • Ajuste de parámetros en tiempo real")
    print("   • Test de notas MIDI")
    print("   • Monitoreo del sistema")
    print("\n⚠️  Presiona Ctrl+C para detener\n")
    
    try:
        app.run(host='0.0.0.0', port=5000, debug=False)
    except KeyboardInterrupt:
        print("\n🛑 Deteniendo servidor web...")
        if controller.synth:
            controller.synth.stop_audio()
    except Exception as e:
        print(f"❌ Error en servidor web: {e}")
    finally:
        print("👋 Jupiter-8 Web Controller cerrado")