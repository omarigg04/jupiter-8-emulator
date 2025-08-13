#!/usr/bin/env python3
"""
Jupiter-8 Synthesizer Emulator
Emulación del sintetizador Roland Jupiter-8 para Raspberry Pi
"""

import numpy as np
import sounddevice as sd
import threading
import time
import json
import os
from collections import deque
import mido

class Oscillator:
    def __init__(self, sample_rate=48000):
        self.sample_rate = sample_rate
        self.phase = 0.0
        self.frequency = 440.0
        self.waveform = 'sawtooth'
        self.amplitude = 0.5
        
    def set_frequency(self, freq):
        self.frequency = freq
        
    def set_waveform(self, waveform):
        self.waveform = waveform
        
    def generate(self, num_samples):
        t = np.arange(num_samples) / self.sample_rate
        omega = 2 * np.pi * self.frequency
        
        if self.waveform == 'sawtooth':
            samples = 2 * ((self.phase + omega * t) % (2 * np.pi)) / (2 * np.pi) - 1
        elif self.waveform == 'square':
            samples = np.sign(np.sin(self.phase + omega * t))
        elif self.waveform == 'triangle':
            phase_mod = (self.phase + omega * t) % (2 * np.pi)
            samples = 2 * np.abs(2 * phase_mod / (2 * np.pi) - 1) - 1
        elif self.waveform == 'sine':
            samples = np.sin(self.phase + omega * t)
        else:
            samples = np.zeros(num_samples)
            
        self.phase = (self.phase + omega * num_samples / self.sample_rate) % (2 * np.pi)
        return samples * self.amplitude

class Filter:
    def __init__(self, sample_rate=48000):
        self.sample_rate = sample_rate
        self.cutoff = 1000.0
        self.resonance = 0.1
        self.filter_type = 'lowpass'
        
        # Filtro estado-variable (State Variable Filter)
        self.low = 0.0
        self.band = 0.0
        self.high = 0.0
        
    def set_cutoff(self, cutoff):
        self.cutoff = max(20, min(cutoff, self.sample_rate / 2))
        
    def set_resonance(self, resonance):
        self.resonance = max(0.1, min(resonance, 0.99))
        
    def process(self, samples):
        output = np.zeros_like(samples)
        
        # Coeficientes del filtro
        f = 2 * np.sin(np.pi * self.cutoff / self.sample_rate)
        q = self.resonance
        
        for i, sample in enumerate(samples):
            # State variable filter
            self.low += f * self.band
            self.high = sample - self.low - q * self.band
            self.band += f * self.high
            
            if self.filter_type == 'lowpass':
                output[i] = self.low
            elif self.filter_type == 'bandpass':
                output[i] = self.band
            elif self.filter_type == 'highpass':
                output[i] = self.high
            else:
                output[i] = sample
                
        return output

class Envelope:
    def __init__(self, sample_rate=48000):
        self.sample_rate = sample_rate
        self.attack = 0.1
        self.decay = 0.2
        self.sustain = 0.7
        self.release = 0.5
        
        self.stage = 'idle'
        self.level = 0.0
        self.target = 0.0
        self.rate = 0.0
        
    def trigger(self):
        self.stage = 'attack'
        self.target = 1.0
        self.rate = 1.0 / (self.attack * self.sample_rate)
        
    def release_trigger(self):
        self.stage = 'release'
        self.target = 0.0
        self.rate = -self.level / (self.release * self.sample_rate)
        
    def process(self, num_samples):
        output = np.zeros(num_samples)
        
        for i in range(num_samples):
            if self.stage == 'attack':
                self.level += self.rate
                if self.level >= 1.0:
                    self.level = 1.0
                    self.stage = 'decay'
                    self.target = self.sustain
                    self.rate = -(1.0 - self.sustain) / (self.decay * self.sample_rate)
                    
            elif self.stage == 'decay':
                self.level += self.rate
                if self.level <= self.sustain:
                    self.level = self.sustain
                    self.stage = 'sustain'
                    self.rate = 0.0
                    
            elif self.stage == 'sustain':
                self.level = self.sustain
                
            elif self.stage == 'release':
                self.level += self.rate
                if self.level <= 0.0:
                    self.level = 0.0
                    self.stage = 'idle'
                    self.rate = 0.0
                    
            output[i] = self.level
            
        return output

class Voice:
    def __init__(self, sample_rate=48000):
        self.sample_rate = sample_rate
        self.note = 60
        self.velocity = 127
        self.active = False
        
        # Osciladores (Jupiter-8 tiene 2 por voz)
        self.osc1 = Oscillator(sample_rate)
        self.osc2 = Oscillator(sample_rate)
        
        # Sub-oscilador
        self.sub_osc = Oscillator(sample_rate)
        
        # Filtro
        self.filter = Filter(sample_rate)
        
        # Envolventes
        self.amp_env = Envelope(sample_rate)
        self.filter_env = Envelope(sample_rate)
        
        # Configuración inicial como Jupiter-8
        self.osc1.set_waveform('sawtooth')
        self.osc2.set_waveform('sawtooth')
        self.sub_osc.set_waveform('square')
        
        # Mix levels
        self.osc1_level = 0.5
        self.osc2_level = 0.5
        self.sub_level = 0.3
        
    def note_on(self, note, velocity):
        self.note = note
        self.velocity = velocity
        self.active = True
        
        # Calcular frecuencias
        freq = 440 * (2 ** ((note - 69) / 12))
        self.osc1.set_frequency(freq)
        self.osc2.set_frequency(freq * 1.007)  # Slightly detuned
        self.sub_osc.set_frequency(freq * 0.5)  # Sub octave
        
        # Trigger envolventes
        self.amp_env.trigger()
        self.filter_env.trigger()
        
    def note_off(self):
        self.amp_env.release_trigger()
        self.filter_env.release_trigger()
        
    def is_active(self):
        return self.active and self.amp_env.stage != 'idle'
        
    def generate(self, num_samples):
        if not self.active:
            return np.zeros(num_samples)
            
        # Generar osciladores
        osc1_out = self.osc1.generate(num_samples) * self.osc1_level
        osc2_out = self.osc2.generate(num_samples) * self.osc2_level
        sub_out = self.sub_osc.generate(num_samples) * self.sub_level
        
        # Mix osciladores
        mixed = osc1_out + osc2_out + sub_out
        
        # Aplicar filtro con envolvente
        filter_env = self.filter_env.process(num_samples)
        for i in range(num_samples):
            filter_cutoff = self.filter.cutoff * (1.0 + filter_env[i] * 2.0)
            self.filter.set_cutoff(filter_cutoff)
            
        filtered = self.filter.process(mixed)
        
        # Aplicar envolvente de amplitud
        amp_env = self.amp_env.process(num_samples)
        output = filtered * amp_env
        
        # Verificar si la voz está inactiva
        if self.amp_env.stage == 'idle':
            self.active = False
            
        return output

class Jupiter8Synth:
    def __init__(self, sample_rate=48000, buffer_size=256):
        self.sample_rate = sample_rate
        self.buffer_size = buffer_size
        
        # 8 voces como el Jupiter-8 original
        self.voices = [Voice(sample_rate) for _ in range(8)]
        self.voice_allocator = 0
        
        # MIDI
        self.midi_input = None
        self.midi_channel = 1
        
        # Parámetros globales
        self.master_volume = 0.7
        self.master_tune = 0.0
        
        # Preset system
        self.current_preset = 0
        self.presets = []
        self.load_presets()
        
        # Audio thread
        self.audio_thread = None
        self.running = False
        
    def load_presets(self):
        """Cargar presets desde archivo JSON"""
        preset_file = "jupiter8_presets.json"
        if os.path.exists(preset_file):
            with open(preset_file, 'r') as f:
                self.presets = json.load(f)
        else:
            # Crear presets por defecto
            self.create_default_presets()
            
    def create_default_presets(self):
        """Crear banco de presets inspirados en el Jupiter-8"""
        self.presets = [
            {
                "name": "Classic Brass",
                "osc1_wave": "sawtooth",
                "osc2_wave": "sawtooth",
                "osc1_level": 0.6,
                "osc2_level": 0.4,
                "sub_level": 0.2,
                "filter_cutoff": 1200,
                "filter_resonance": 0.3,
                "amp_attack": 0.01,
                "amp_decay": 0.3,
                "amp_sustain": 0.7,
                "amp_release": 0.8
            },
            {
                "name": "Poly Strings",
                "osc1_wave": "sawtooth",
                "osc2_wave": "sawtooth",
                "osc1_level": 0.5,
                "osc2_level": 0.5,
                "sub_level": 0.1,
                "filter_cutoff": 2000,
                "filter_resonance": 0.2,
                "amp_attack": 0.8,
                "amp_decay": 0.5,
                "amp_sustain": 0.6,
                "amp_release": 1.2
            },
            {
                "name": "Lead Synth",
                "osc1_wave": "sawtooth",
                "osc2_wave": "square",
                "osc1_level": 0.7,
                "osc2_level": 0.3,
                "sub_level": 0.4,
                "filter_cutoff": 800,
                "filter_resonance": 0.6,
                "amp_attack": 0.05,
                "amp_decay": 0.2,
                "amp_sustain": 0.8,
                "amp_release": 0.3
            },
            {
                "name": "Bass Foundation",
                "osc1_wave": "square",
                "osc2_wave": "sawtooth",
                "osc1_level": 0.6,
                "osc2_level": 0.4,
                "sub_level": 0.8,
                "filter_cutoff": 400,
                "filter_resonance": 0.4,
                "amp_attack": 0.01,
                "amp_decay": 0.4,
                "amp_sustain": 0.5,
                "amp_release": 0.6
            }
        ]
        
        # Guardar presets
        with open("jupiter8_presets.json", 'w') as f:
            json.dump(self.presets, f, indent=2)
    
    def load_preset(self, preset_num):
        """Cargar un preset específico"""
        if 0 <= preset_num < len(self.presets):
            preset = self.presets[preset_num]
            
            for voice in self.voices:
                voice.osc1.set_waveform(preset["osc1_wave"])
                voice.osc2.set_waveform(preset["osc2_wave"])
                voice.osc1_level = preset["osc1_level"]
                voice.osc2_level = preset["osc2_level"]
                voice.sub_level = preset["sub_level"]
                
                voice.filter.set_cutoff(preset["filter_cutoff"])
                voice.filter.set_resonance(preset["filter_resonance"])
                
                voice.amp_env.attack = preset["amp_attack"]
                voice.amp_env.decay = preset["amp_decay"]
                voice.amp_env.sustain = preset["amp_sustain"]
                voice.amp_env.release = preset["amp_release"]
                
            self.current_preset = preset_num
            print(f"Preset cargado: {preset['name']}")
    
    def note_on(self, note, velocity):
        """Activar nota MIDI"""
        # Buscar voz libre
        for voice in self.voices:
            if not voice.is_active():
                voice.note_on(note, velocity)
                return
                
        # Si no hay voces libres, usar voice stealing
        oldest_voice = min(self.voices, key=lambda v: v.amp_env.level)
        oldest_voice.note_on(note, velocity)
        
    def note_off(self, note):
        """Desactivar nota MIDI"""
        for voice in self.voices:
            if voice.active and voice.note == note:
                voice.note_off()
                
    def control_change(self, controller, value):
        """Procesar mensajes MIDI CC"""
        normalized_value = value / 127.0
        
        if controller == 74:  # Filter Cutoff
            cutoff = 100 + normalized_value * 4000
            for voice in self.voices:
                voice.filter.set_cutoff(cutoff)
                
        elif controller == 71:  # Filter Resonance
            resonance = 0.1 + normalized_value * 0.8
            for voice in self.voices:
                voice.filter.set_resonance(resonance)
                
        elif controller == 7:  # Master Volume
            self.master_volume = normalized_value
            
    def generate_audio(self, num_samples):
        """Generar audio de todas las voces"""
        output = np.zeros(num_samples)
        
        for voice in self.voices:
            if voice.is_active():
                voice_output = voice.generate(num_samples)
                output += voice_output
                
        # Aplicar volumen maestro
        output *= self.master_volume
        
        # Soft clipping para evitar distorsión
        output = np.tanh(output * 0.5)
        
        return output
        
    def audio_callback(self, outdata, frames, time, status):
        """Callback de audio para sounddevice"""
        if status:
            print(f"Audio status: {status}")
            
        audio_data = self.generate_audio(frames)
        outdata[:, 0] = audio_data  # Left channel
        outdata[:, 1] = audio_data  # Right channel (mono)
        
    def start_audio(self):
        """Iniciar motor de audio"""
        try:
            self.audio_stream = sd.OutputStream(
                samplerate=self.sample_rate,
                channels=2,
                blocksize=self.buffer_size,
                callback=self.audio_callback,
                latency='low'
            )
            self.audio_stream.start()
            self.running = True
            print(f"Audio iniciado: {self.sample_rate}Hz, buffer {self.buffer_size}")
            
        except Exception as e:
            print(f"Error iniciando audio: {e}")
            
    def stop_audio(self):
        """Detener motor de audio"""
        self.running = False
        if hasattr(self, 'audio_stream'):
            self.audio_stream.stop()
            self.audio_stream.close()
            
    def start_midi(self, port_name=None):
        """Iniciar entrada MIDI"""
        try:
            if port_name:
                self.midi_input = mido.open_input(port_name, callback=self.midi_callback)
            else:
                # Usar primer puerto disponible
                ports = mido.get_input_names()
                if ports:
                    self.midi_input = mido.open_input(ports[0], callback=self.midi_callback)
                    print(f"MIDI conectado: {ports[0]}")
                else:
                    print("No hay puertos MIDI disponibles")
                    
        except Exception as e:
            print(f"Error iniciando MIDI: {e}")
            
    def midi_callback(self, message):
        """Callback para mensajes MIDI"""
        if message.type == 'note_on' and message.velocity > 0:
            self.note_on(message.note, message.velocity)
        elif message.type == 'note_off' or (message.type == 'note_on' and message.velocity == 0):
            self.note_off(message.note)
        elif message.type == 'control_change':
            self.control_change(message.control, message.value)
        elif message.type == 'program_change':
            self.load_preset(message.program)
            
    def run(self):
        """Ejecutar sintetizador"""
        print("=== Jupiter-8 Synthesizer Emulator ===")
        print("Presets disponibles:")
        for i, preset in enumerate(self.presets):
            print(f"  {i}: {preset['name']}")
            
        self.load_preset(0)  # Cargar primer preset
        self.start_audio()
        self.start_midi()
        
        try:
            print("\nSintetizador ejecutándose. Presiona Ctrl+C para salir.")
            while self.running:
                time.sleep(0.1)
                
        except KeyboardInterrupt:
            print("\nDeteniendo sintetizador...")
            
        finally:
            self.stop_audio()
            if self.midi_input:
                self.midi_input.close()

if __name__ == "__main__":
    synth = Jupiter8Synth()
    synth.run()