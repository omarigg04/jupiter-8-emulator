#!/usr/bin/env python3
"""
Jupiter-8 Dual Display Controller
Maneja sincronización entre OLED Arduino y Touch Raspberry Pi
"""

import threading
import time
import json
import tkinter as tk
from tkinter import ttk
import serial
from jupiter8_synth import Jupiter8Synth

class SharedState:
    """Estado compartido entre ambas pantallas"""
    def __init__(self):
        self.current_preset = 0
        self.preset_name = "Classic Brass"
        self.last_param_changed = None
        self.last_param_value = 0
        self.performance_mode = True
        self.edit_mode = False
        self.setup_mode = False
        
        # Estado del sintetizador
        self.voices_active = 0
        self.cpu_temp = "0°C"
        self.master_volume = 0.7
        
        # Control de sincronización
        self.lock = threading.Lock()
        self.update_callbacks = []
        
    def update_preset(self, preset_num, preset_name):
        with self.lock:
            self.current_preset = preset_num
            self.preset_name = preset_name
            self._notify_update('preset_changed')
    
    def update_parameter(self, param_name, value):
        with self.lock:
            self.last_param_changed = param_name
            self.last_param_value = value
            self._notify_update('param_changed')
    
    def set_mode(self, mode):
        with self.lock:
            self.performance_mode = (mode == 'performance')
            self.edit_mode = (mode == 'edit')
            self.setup_mode = (mode == 'setup')
            self._notify_update('mode_changed')
    
    def _notify_update(self, event_type):
        for callback in self.update_callbacks:
            try:
                callback(event_type)
            except Exception as e:
                print(f"Error in update callback: {e}")

class ArduinoInterface:
    """Interfaz para comunicación con Arduino y OLED"""
    def __init__(self, shared_state, port='/dev/ttyAMA0', baudrate=115200):
        self.shared_state = shared_state
        self.port = port
        self.baudrate = baudrate
        self.serial_port = None
        self.running = False
        self.receive_thread = None
        
        # Callbacks para diferentes tipos de mensajes
        self.message_handlers = {
            'POT': self._handle_pot_change,
            'PRESET': self._handle_preset_change,
            'CMD': self._handle_command,
            'PING': self._handle_ping
        }
        
    def start(self):
        """Iniciar comunicación con Arduino"""
        try:
            self.serial_port = serial.Serial(self.port, self.baudrate, timeout=1)
            self.running = True
            
            self.receive_thread = threading.Thread(target=self._receive_loop)
            self.receive_thread.daemon = True
            self.receive_thread.start()
            
            print("✅ Arduino interface iniciado")
            return True
            
        except Exception as e:
            print(f"❌ Error iniciando Arduino interface: {e}")
            return False
    
    def stop(self):
        """Detener comunicación"""
        self.running = False
        if self.serial_port and self.serial_port.is_open:
            self.serial_port.close()
    
    def _receive_loop(self):
        """Loop principal de recepción de mensajes"""
        while self.running:
            try:
                if self.serial_port and self.serial_port.in_waiting:
                    line = self.serial_port.readline().decode('utf-8').strip()
                    if line:
                        self._process_message(line)
                time.sleep(0.01)  # 10ms
            except Exception as e:
                print(f"Error en recepción Arduino: {e}")
                time.sleep(0.1)
    
    def _process_message(self, message):
        """Procesar mensaje recibido del Arduino"""
        if ':' in message:
            msg_type = message.split(':')[0]
            if msg_type in self.message_handlers:
                self.message_handlers[msg_type](message)
        else:
            # Mensajes simples como PING
            if message in self.message_handlers:
                self.message_handlers[message](message)
    
    def _handle_pot_change(self, message):
        """Manejar cambio de potenciómetro: POT:index:value:name"""
        try:
            parts = message.split(':')
            if len(parts) >= 4:
                pot_index = int(parts[1])
                value = int(parts[2])
                param_name = parts[3]
                
                # Actualizar estado compartido
                self.shared_state.update_parameter(param_name, value)
                
                print(f"🎛️ {param_name}: {value}")
                
        except Exception as e:
            print(f"Error procesando cambio de pot: {e}")
    
    def _handle_preset_change(self, message):
        """Manejar cambio de preset: PRESET:number"""
        try:
            preset_num = int(message.split(':')[1])
            # El nombre se actualizará desde el sintetizador
            self.shared_state.update_preset(preset_num, f"Preset {preset_num}")
            print(f"🎼 Preset cambiado: {preset_num}")
            
        except Exception as e:
            print(f"Error procesando cambio de preset: {e}")
    
    def _handle_command(self, message):
        """Manejar comandos: CMD:command_name"""
        try:
            command = message.split(':')[1]
            print(f"⚡ Comando recibido: {command}")
            
            if command == "TOGGLE_MODE":
                # Cambiar modo de display
                if self.shared_state.performance_mode:
                    self.shared_state.set_mode('edit')
                elif self.shared_state.edit_mode:
                    self.shared_state.set_mode('setup')
                else:
                    self.shared_state.set_mode('performance')
                    
        except Exception as e:
            print(f"Error procesando comando: {e}")
    
    def _handle_ping(self, message):
        """Responder a ping"""
        self.send_message("PONG")
    
    def send_message(self, message):
        """Enviar mensaje al Arduino"""
        try:
            if self.serial_port and self.serial_port.is_open:
                self.serial_port.write((message + '\n').encode('utf-8'))
                return True
        except Exception as e:
            print(f"Error enviando mensaje al Arduino: {e}")
        return False
    
    def send_preset_update(self, preset_num, preset_name):
        """Enviar actualización de preset al Arduino"""
        self.send_message(f"PRESET_NAME:{preset_name}")
    
    def send_display_message(self, message):
        """Enviar mensaje para mostrar en OLED"""
        self.send_message(f"DISPLAY:{message}")

class TouchInterface:
    """Interfaz touch de Raspberry Pi"""
    def __init__(self, shared_state):
        self.shared_state = shared_state
        self.root = None
        self.widgets = {}
        self.current_view = 'performance'
        
        # Registrar callback para actualizaciones
        self.shared_state.update_callbacks.append(self._on_state_update)
    
    def start(self):
        """Iniciar interfaz gráfica"""
        self.root = tk.Tk()
        self.root.title("Jupiter-8 Control Center")
        self.root.geometry("800x480")  # Pantalla típica 7"
        self.root.configure(bg='#1a1a1a')
        
        self._create_interface()
        return True
    
    def run(self):
        """Ejecutar loop principal de GUI"""
        if self.root:
            self.root.mainloop()
    
    def _create_interface(self):
        """Crear interfaz completa"""
        # Frame principal
        main_frame = tk.Frame(self.root, bg='#1a1a1a')
        main_frame.pack(fill='both', expand=True, padx=10, pady=10)
        
        # Header con título y modo
        self._create_header(main_frame)
        
        # Tabs para diferentes vistas
        self._create_tabs(main_frame)
        
        # Status bar
        self._create_status_bar(main_frame)
        
        # Iniciar actualizaciones periódicas
        self._schedule_updates()
    
    def _create_header(self, parent):
        """Crear header con título y controles de modo"""
        header_frame = tk.Frame(parent, bg='#1a1a1a')
        header_frame.pack(fill='x', pady=(0, 10))
        
        # Título
        title_label = tk.Label(header_frame, text="JUPITER-8 CONTROL CENTER",
                              font=("Arial", 20, "bold"),
                              fg="#ff6600", bg="#1a1a1a")
        title_label.pack(side='left')
        
        # Botones de modo
        mode_frame = tk.Frame(header_frame, bg='#1a1a1a')
        mode_frame.pack(side='right')
        
        self.mode_buttons = {}
        modes = [('Performance', 'performance'), ('Edit', 'edit'), ('Setup', 'setup')]
        
        for mode_text, mode_key in modes:
            btn = tk.Button(mode_frame, text=mode_text,
                           command=lambda m=mode_key: self._switch_mode(m),
                           bg='#333333', fg='white', font=("Arial", 10),
                           padx=15, pady=5)
            btn.pack(side='left', padx=2)
            self.mode_buttons[mode_key] = btn
        
        self._update_mode_buttons()
    
    def _create_tabs(self, parent):
        """Crear tabs para diferentes funciones"""
        notebook = ttk.Notebook(parent)
        notebook.pack(fill='both', expand=True, pady=10)
        
        # Tab 1: Presets
        self.preset_frame = tk.Frame(notebook, bg='#2a2a2a')
        notebook.add(self.preset_frame, text='Presets')
        self._create_preset_tab()
        
        # Tab 2: Real-time Controls
        self.controls_frame = tk.Frame(notebook, bg='#2a2a2a')
        notebook.add(self.controls_frame, text='Controls')
        self._create_controls_tab()
        
        # Tab 3: System
        self.system_frame = tk.Frame(notebook, bg='#2a2a2a')
        notebook.add(self.system_frame, text='System')
        self._create_system_tab()
        
        self.notebook = notebook
    
    def _create_preset_tab(self):
        """Crear tab de gestión de presets"""
        # Grid de presets
        presets_grid = tk.Frame(self.preset_frame, bg='#2a2a2a')
        presets_grid.pack(fill='both', expand=True, padx=20, pady=20)
        
        # Título
        tk.Label(presets_grid, text="Preset Library",
                font=("Arial", 16, "bold"),
                fg="#ff6600", bg="#2a2a2a").pack(pady=(0, 20))
        
        # Grid 4x4 de presets
        self.preset_buttons = []
        button_frame = tk.Frame(presets_grid, bg='#2a2a2a')
        button_frame.pack()
        
        for i in range(16):
            row = i // 4
            col = i % 4
            
            btn = tk.Button(button_frame,
                           text=f"{i:02d}\nPreset {i}",
                           font=("Arial", 10),
                           width=12, height=4,
                           command=lambda x=i: self._load_preset(x),
                           bg="#333333", fg="white",
                           activebackground="#555555")
            btn.grid(row=row, column=col, padx=5, pady=5)
            self.preset_buttons.append(btn)
        
        # Controles de preset
        control_frame = tk.Frame(presets_grid, bg='#2a2a2a')
        control_frame.pack(pady=20)
        
        tk.Button(control_frame, text="Save Current",
                 command=self._save_current_preset,
                 bg="#006600", fg="white", padx=20).pack(side='left', padx=5)
        
        tk.Button(control_frame, text="Export All",
                 command=self._export_presets,
                 bg="#666600", fg="white", padx=20).pack(side='left', padx=5)
        
        tk.Button(control_frame, text="Import",
                 command=self._import_presets,
                 bg="#660066", fg="white", padx=20).pack(side='left', padx=5)
    
    def _create_controls_tab(self):
        """Crear tab de controles en tiempo real"""
        controls_grid = tk.Frame(self.controls_frame, bg='#2a2a2a')
        controls_grid.pack(fill='both', expand=True, padx=20, pady=20)
        
        # Título
        tk.Label(controls_grid, text="Real-time Parameter Control",
                font=("Arial", 16, "bold"),
                fg="#ff6600", bg="#2a2a2a").pack(pady=(0, 20))
        
        # Frame para sliders
        sliders_frame = tk.Frame(controls_grid, bg='#2a2a2a')
        sliders_frame.pack(fill='both', expand=True)
        
        # Crear sliders para parámetros principales
        self.control_vars = {}
        controls = [
            ("Filter Cutoff", "filter_cutoff", 100, 4000, 1200),
            ("Filter Resonance", "filter_resonance", 0, 100, 30),
            ("Master Volume", "master_volume", 0, 100, 70),
            ("Attack", "attack", 1, 300, 10),
            ("Decay", "decay", 1, 300, 30),
            ("Sustain", "sustain", 0, 100, 70),
            ("Release", "release", 1, 500, 50),
            ("OSC Mix", "osc_mix", 0, 100, 50)
        ]
        
        for i, (name, key, min_val, max_val, default) in enumerate(controls):
            row = i // 4
            col = i % 4
            
            frame = tk.Frame(sliders_frame, bg='#2a2a2a')
            frame.grid(row=row, column=col, padx=10, pady=10, sticky='nsew')
            
            tk.Label(frame, text=name, font=("Arial", 10, "bold"),
                    fg="white", bg="#2a2a2a").pack()
            
            var = tk.DoubleVar(value=default)
            self.control_vars[key] = var
            
            slider = tk.Scale(frame, from_=min_val, to=max_val,
                             orient='vertical', length=150,
                             variable=var,
                             command=lambda val, k=key: self._on_slider_change(k, val),
                             bg="#333333", fg="white", troughcolor="#555555")
            slider.pack()
            
            value_label = tk.Label(frame, text=str(default),
                                  font=("Arial", 9),
                                  fg="#cccccc", bg="#2a2a2a")
            value_label.pack()
            self.control_vars[f"{key}_label"] = value_label
        
        # Configurar grid weights
        for i in range(4):
            sliders_frame.columnconfigure(i, weight=1)
        for i in range(2):
            sliders_frame.rowconfigure(i, weight=1)
    
    def _create_system_tab(self):
        """Crear tab de información del sistema"""
        system_grid = tk.Frame(self.system_frame, bg='#2a2a2a')
        system_grid.pack(fill='both', expand=True, padx=20, pady=20)
        
        # Título
        tk.Label(system_grid, text="System Information & Diagnostics",
                font=("Arial", 16, "bold"),
                fg="#ff6600", bg="#2a2a2a").pack(pady=(0, 20))
        
        # Info del sistema
        info_frame = tk.Frame(system_grid, bg='#2a2a2a')
        info_frame.pack(fill='x', pady=10)
        
        self.system_labels = {}
        system_info = [
            ("CPU Temperature", "cpu_temp"),
            ("Memory Usage", "memory_usage"),
            ("Voices Active", "voices_active"),
            ("Audio Device", "audio_device"),
            ("MIDI Device", "midi_device"),
            ("Arduino Status", "arduino_status")
        ]
        
        for i, (label_text, key) in enumerate(system_info):
            row_frame = tk.Frame(info_frame, bg='#2a2a2a')
            row_frame.pack(fill='x', pady=5)
            
            tk.Label(row_frame, text=label_text + ":",
                    font=("Arial", 12, "bold"),
                    fg="white", bg="#2a2a2a", width=15, anchor='w').pack(side='left')
            
            value_label = tk.Label(row_frame, text="--",
                                  font=("Arial", 12),
                                  fg="#00ff00", bg="#2a2a2a", anchor='w')
            value_label.pack(side='left', fill='x', expand=True)
            self.system_labels[key] = value_label
        
        # Botones de control
        button_frame = tk.Frame(system_grid, bg='#2a2a2a')
        button_frame.pack(pady=20)
        
        tk.Button(button_frame, text="Restart Audio",
                 command=self._restart_audio,
                 bg="#006600", fg="white", padx=20).pack(side='left', padx=5)
        
        tk.Button(button_frame, text="Reset Arduino",
                 command=self._reset_arduino,
                 bg="#660000", fg="white", padx=20).pack(side='left', padx=5)
        
        tk.Button(button_frame, text="System Log",
                 command=self._show_system_log,
                 bg="#000066", fg="white", padx=20).pack(side='left', padx=5)
    
    def _create_status_bar(self, parent):
        """Crear barra de estado"""
        status_frame = tk.Frame(parent, bg='#333333', height=30)
        status_frame.pack(fill='x', side='bottom')
        status_frame.pack_propagate(False)
        
        self.status_label = tk.Label(status_frame,
                                    text="System Ready",
                                    font=("Arial", 10),
                                    fg="#00ff00", bg="#333333")
        self.status_label.pack(side='left', padx=10, pady=5)
        
        # Indicadores de estado
        self.status_indicators = tk.Frame(status_frame, bg='#333333')
        self.status_indicators.pack(side='right', padx=10, pady=5)
        
        self.arduino_indicator = tk.Label(self.status_indicators,
                                         text="🔌 Arduino: ✓",
                                         font=("Arial", 9),
                                         fg="#00ff00", bg="#333333")
        self.arduino_indicator.pack(side='right', padx=5)
    
    def _switch_mode(self, mode):
        """Cambiar modo de operación"""
        self.shared_state.set_mode(mode)
        self._update_mode_buttons()
    
    def _update_mode_buttons(self):
        """Actualizar apariencia de botones de modo"""
        for mode_key, button in self.mode_buttons.items():
            if ((mode_key == 'performance' and self.shared_state.performance_mode) or
                (mode_key == 'edit' and self.shared_state.edit_mode) or
                (mode_key == 'setup' and self.shared_state.setup_mode)):
                button.configure(bg='#ff6600', activebackground='#ff8833')
            else:
                button.configure(bg='#333333', activebackground='#555555')
    
    def _load_preset(self, preset_num):
        """Cargar preset"""
        # Actualizar estado compartido
        self.shared_state.update_preset(preset_num, f"Preset {preset_num}")
        
        # Actualizar botones
        for i, btn in enumerate(self.preset_buttons):
            if i == preset_num:
                btn.configure(bg='#ff6600', activebackground='#ff8833')
            else:
                btn.configure(bg='#333333', activebackground='#555555')
        
        self.status_label.configure(text=f"Loaded Preset {preset_num}")
    
    def _on_slider_change(self, param_key, value):
        """Manejar cambio en slider"""
        try:
            val = float(value)
            self.shared_state.update_parameter(param_key, val)
            
            # Actualizar label del valor
            if f"{param_key}_label" in self.control_vars:
                self.control_vars[f"{param_key}_label"].configure(text=f"{val:.0f}")
                
        except Exception as e:
            print(f"Error en slider change: {e}")
    
    def _save_current_preset(self):
        """Guardar preset actual"""
        self.status_label.configure(text="Preset saved successfully")
    
    def _export_presets(self):
        """Exportar presets"""
        self.status_label.configure(text="Presets exported")
    
    def _import_presets(self):
        """Importar presets"""
        self.status_label.configure(text="Presets imported")
    
    def _restart_audio(self):
        """Reiniciar audio"""
        self.status_label.configure(text="Audio system restarted")
    
    def _reset_arduino(self):
        """Reset Arduino"""
        self.status_label.configure(text="Arduino reset")
    
    def _show_system_log(self):
        """Mostrar log del sistema"""
        self.status_label.configure(text="System log opened")
    
    def _schedule_updates(self):
        """Programar actualizaciones periódicas"""
        self._update_system_info()
        if self.root:
            self.root.after(1000, self._schedule_updates)  # Cada segundo
    
    def _update_system_info(self):
        """Actualizar información del sistema"""
        try:
            # Actualizar labels del sistema
            if hasattr(self, 'system_labels'):
                self.system_labels['voices_active'].configure(
                    text=f"{self.shared_state.voices_active}/8")
                self.system_labels['cpu_temp'].configure(
                    text=self.shared_state.cpu_temp)
                # ... más actualizaciones
                
        except Exception as e:
            print(f"Error actualizando system info: {e}")
    
    def _on_state_update(self, event_type):
        """Callback para actualizaciones de estado"""
        if not self.root:
            return
            
        try:
            if event_type == 'preset_changed':
                # Actualizar display de preset actual
                pass
            elif event_type == 'param_changed':
                # Actualizar controls si es necesario
                pass
            elif event_type == 'mode_changed':
                self._update_mode_buttons()
                
        except Exception as e:
            print(f"Error en state update callback: {e}")

class DualDisplayController:
    """Controlador principal para sistema dual display"""
    def __init__(self):
        self.shared_state = SharedState()
        self.arduino = ArduinoInterface(self.shared_state)
        self.touch = TouchInterface(self.shared_state)
        self.synth = None
        
    def start(self):
        """Iniciar sistema completo"""
        print("🚀 Iniciando Jupiter-8 Dual Display System...")
        
        # Iniciar sintetizador
        print("🎹 Iniciando sintetizador...")
        self.synth = Jupiter8Synth()
        synth_thread = threading.Thread(target=self.synth.run)
        synth_thread.daemon = True
        synth_thread.start()
        
        # Iniciar Arduino interface
        print("🔌 Conectando Arduino...")
        arduino_ok = self.arduino.start()
        
        # Iniciar touch interface
        print("📱 Iniciando interfaz touch...")
        touch_ok = self.touch.start()
        
        if arduino_ok and touch_ok:
            print("✅ Sistema dual display iniciado correctamente")
            print("\n📋 Pantallas configuradas:")
            print("   🎛️ OLED Arduino: Control en tiempo real")
            print("   📱 Touch Pi: Gestión y configuración")
            print("\n🎹 ¡Listo para tocar!")
            
            # Ejecutar interfaz touch (bloquea hasta cerrar)
            self.touch.run()
        else:
            print("❌ Error iniciando sistema")
    
    def stop(self):
        """Detener sistema"""
        print("🛑 Deteniendo sistema...")
        self.arduino.stop()
        if self.synth:
            self.synth.stop_audio()

if __name__ == "__main__":
    controller = DualDisplayController()
    
    try:
        controller.start()
    except KeyboardInterrupt:
        print("\n⚡ Interrupción del usuario")
    except Exception as e:
        print(f"❌ Error en sistema: {e}")
    finally:
        controller.stop()
        print("👋 Jupiter-8 Dual Display cerrado")