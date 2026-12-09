"""
KORG PA MIDI Studio v2.2.1 — Piano Roll Professional Update
All modules in one Windows desktop application:
- MIDI Song / Piano Roll
- 64-track MIDI note editing
- Marker Editor
- Style Section Planner
- STY Reader / Binary Inspector (read-only)
- MIDI import/export
- Per-track REC / MUTE / SOLO controls
- Per-track MIDI input/output device and channel routing
- Piano Roll: extended snap grid, copy/paste, duplicate, transpose, humanize
- Multi-note selection and Piano Roll keyboard shortcuts
- USB MIDI device discovery and test note

Requires: Python 3.10+, mido, python-rtmidi
Run: py korg_pa_midi_studio.py

Important: Native KORG .STY decoding/writing is not yet implemented.
The STY module currently inspects binary data and prepares analysis reports.
The 64-track MIDI workspace is not the same as 64 simultaneous KORG Style tracks;
native Style track/CV mapping still requires verified model-specific format research.
"""
from __future__ import annotations
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
import json, time, random, copy

try:
    import mido
except ImportError:
    mido = None

APP_VERSION = "2.2.1"
PPQ = 480
BAR_TICKS = PPQ * 4
TRACKS = [
    "Drum", "Percussion", "Bass", "Acc1 Guitar", "Acc2 Strings",
    "Acc3 Organ", "Acc4 Pad", "Acc5 Other", "Keyboard"
] + [f"Track {i}" for i in range(10, 65)]
_BASE_COLORS = ["#ff5b62", "#f2a33a", "#42d878", "#3988ff", "#b05cff",
                "#20c8d8", "#8de34c", "#d6b53b", "#e5e8ef", "#f078c8",
                "#9bceff", "#ff986b", "#8ad5b5", "#c5a4ff", "#d5d86a", "#f2f2f2"]
COLORS = [_BASE_COLORS[i % len(_BASE_COLORS)] for i in range(len(TRACKS))]

class Note:
    def __init__(self, track, channel, pitch, velocity, start, length):
        self.track, self.channel, self.pitch = track, channel, pitch
        self.velocity, self.start, self.length = velocity, start, length

class Marker:
    def __init__(self, name, bar):
        self.name, self.bar = name, bar

class StyleElement:
    def __init__(self, name, bars=2, pattern_path=""):
        self.name, self.bars, self.pattern_path = name, bars, pattern_path
        self.notes = []

STYLE_NAMES = ["Intro 1", "Intro 2", "Intro 3", "Variation 1", "Variation 2",
               "Variation 3", "Variation 4", "Fill In 1", "Fill In 2", "Fill In 3", "Fill In 4",
               "Break", "Ending 1", "Ending 2", "Ending 3"]

class KorgStudio(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"KORG PA MIDI Studio v{APP_VERSION}")
        self.geometry("1380x880")
        self.minsize(1050, 700)
        self.configure(bg="#151a23")
        self.notes = []
        self.markers = [Marker("Intro", 1), Marker("Verse 1", 9), Marker("Chorus", 17)]
        self.style_elements = [StyleElement(n) for n in STYLE_NAMES]
        self.current_track = tk.IntVar(value=0)
        self.snap = tk.IntVar(value=120)
        self.tempo = tk.IntVar(value=120)
        self.time_signature = tk.StringVar(value="4/4")
        self._drag = None
        self.selected_notes = set()
        self.note_clipboard = []
        self.zoom_x = 1.0
        self.zoom_y = 1.0
        self.playing = False
        self.paused = False
        self.play_tick = 0
        self.play_after_id = None
        self.play_port = None
        self.play_ports = {}
        self.recording = False
        self.record_input = None
        self.record_inputs = []
        self.record_active = {}
        # Independent controls and MIDI routing for each Song/Piano Roll track.
        self.track_settings = {
            i: {"rec": False, "mute": False, "solo": False,
                "in_device": "All MIDI Inputs", "in_channel": "All",
                "out_device": "Default", "out_channel": str((i % 16) + 1),
                "midi_thru": False}
            for i in range(len(TRACKS))
        }
        self.sty_path = None
        self.sty_data = b""
        self._show_splash()
        self._build_ui()
        self.draw_roll()
        self.refresh_markers()
        self.refresh_style_elements()
        self.refresh_midi_ports()
        self._bind_piano_shortcuts()

    def _show_splash(self):
        splash = tk.Toplevel(self)
        splash.overrideredirect(True); splash.configure(bg="#101722")
        splash.geometry("520x230+450+280")
        tk.Label(splash, text="KORG", bg="#101722", fg="#e8edf5", font=("Segoe UI", 34, "bold")).pack(pady=(34,0))
        tk.Label(splash, text="PA MIDI STUDIO", bg="#101722", fg="#59b9ff", font=("Segoe UI", 20, "bold")).pack()
        tk.Label(splash, text=f"PROFESSIONAL MIDI WORKSPACE  •  v{APP_VERSION}", bg="#101722", fg="#aab8ca", font=("Segoe UI", 9)).pack(pady=12)
        bar=ttk.Progressbar(splash, mode="indeterminate", length=300); bar.pack(pady=8); bar.start(12)
        self.after(850, splash.destroy)

    # ---------- UI ----------
    def _build_ui(self):
        style = ttk.Style(self)
        try: style.theme_use("clam")
        except tk.TclError: pass
        style.configure("TFrame", background="#151a23")
        style.configure("TLabel", background="#151a23", foreground="#e8edf5")
        style.configure("TButton", padding=5)
        style.configure("Treeview", background="#202938", foreground="white",
                        fieldbackground="#202938", rowheight=24)
        style.configure("Treeview.Heading", background="#344258", foreground="white")
        style.configure("TNotebook", background="#151a23")
        style.configure("TNotebook.Tab", padding=(12, 8))

        head = tk.Frame(self, bg="#202938", padx=16, pady=10)
        head.pack(fill="x")
        tk.Label(head, text="KORG PA MIDI STUDIO", bg="#202938", fg="white",
                 font=("Segoe UI", 19, "bold")).pack(side="left")
        tk.Label(head, text=f"UNIFIED WORKSPACE  •  v{APP_VERSION}",
                 bg="#202938", fg="#91b5e8", font=("Segoe UI", 10, "bold")).pack(side="left", padx=22)

        toolbar = ttk.Frame(self, padding=8)
        toolbar.pack(fill="x")
        ttk.Button(toolbar, text="New Song", command=self.new_song).pack(side="left", padx=2)
        ttk.Button(toolbar, text="Open MIDI", command=self.open_midi).pack(side="left", padx=2)
        ttk.Button(toolbar, text="Export MIDI", command=self.export_midi).pack(side="left", padx=2)
        ttk.Label(toolbar, text="Tempo").pack(side="left", padx=(18, 4))
        ttk.Spinbox(toolbar, from_=30, to=300, width=6, textvariable=self.tempo).pack(side="left")
        ttk.Label(toolbar, text="Time").pack(side="left", padx=(12, 4))
        ttk.Combobox(toolbar, width=6, state="readonly", values=["4/4","3/4","6/8","2/4"],
                     textvariable=self.time_signature).pack(side="left")

        self.tabs = ttk.Notebook(self)
        self.tabs.pack(fill="both", expand=True, padx=10, pady=5)
        self.song_tab = ttk.Frame(self.tabs, padding=8)
        self.marker_tab = ttk.Frame(self.tabs, padding=8)
        self.style_tab = ttk.Frame(self.tabs, padding=8)
        self.sty_tab = ttk.Frame(self.tabs, padding=8)
        self.midi_tab = ttk.Frame(self.tabs, padding=8)
        self.track_tab = ttk.Frame(self.tabs, padding=8)
        self.tabs.add(self.song_tab, text="Song / Piano Roll")
        self.tabs.add(self.marker_tab, text="Marker Editor")
        self.tabs.add(self.style_tab, text="Style Creator")
        self.tabs.add(self.sty_tab, text="STY Reader")
        self.tabs.add(self.midi_tab, text="USB MIDI")
        self.tabs.add(self.track_tab, text="Track Control")
        self._build_song_tab()
        self._build_marker_tab()
        self._build_style_tab()
        self._build_sty_tab()
        self._build_midi_tab()
        self._build_track_tab()

        self.status = tk.StringVar(value="Ready • Unified workspace loaded.")
        tk.Label(self, textvariable=self.status, bg="#202938", fg="#b7c8df",
                 anchor="w", padx=12, pady=7).pack(fill="x")

    def _build_song_tab(self):
        row = ttk.Frame(self.song_tab); row.pack(fill="x", pady=(0,5))
        ttk.Label(row, text="Track").pack(side="left")
        self.track_combo = ttk.Combobox(row, state="readonly", width=17, values=TRACKS)
        self.track_combo.current(0); self.track_combo.pack(side="left", padx=5)
        self.track_combo.bind("<<ComboboxSelected>>", self.on_track_change)
        ttk.Label(row, text="Snap").pack(side="left", padx=(8,3))
        self.snap_combo = ttk.Combobox(row, state="readonly", width=8, values=["1/1","1/2","1/4","1/8","1/16","1/32","1/64","1/128","1/8T","1/16T","1/32T","1/8D","1/16D","1/32D"])
        self.snap_combo.current(4); self.snap_combo.pack(side="left")
        self.snap_combo.bind("<<ComboboxSelected>>", self.on_snap_change)
        ttk.Button(row, text="Quantize", command=self.quantize_track).pack(side="left", padx=5)
        ttk.Button(row, text="Glue", command=self.glue_notes).pack(side="left", padx=3)
        ttk.Button(row, text="Copy", command=self.copy_notes).pack(side="left", padx=2)
        ttk.Button(row, text="Paste", command=self.paste_notes).pack(side="left", padx=2)
        ttk.Button(row, text="Duplicate", command=self.duplicate_notes).pack(side="left", padx=2)
        ttk.Button(row, text="− Semitone", command=lambda:self.transpose_notes(-1)).pack(side="left", padx=2)
        ttk.Button(row, text="+ Semitone", command=lambda:self.transpose_notes(1)).pack(side="left", padx=2)
        ttk.Button(row, text="Humanize", command=self.humanize_notes).pack(side="left", padx=2)
        ttk.Button(row, text="Block Select", command=lambda:self.set_tool("select")).pack(side="left", padx=3)
        ttk.Button(row, text="Draw", command=lambda:self.set_tool("draw")).pack(side="left", padx=3)
        ttk.Button(row, text="−", width=3, command=lambda:self.change_zoom(0.8)).pack(side="left", padx=(10,1))
        ttk.Button(row, text="+", width=3, command=lambda:self.change_zoom(1.25)).pack(side="left", padx=1)
        self.note_label_mode=tk.StringVar(value="Note Name")
        ttk.Combobox(row, textvariable=self.note_label_mode, state="readonly", width=11, values=["Note Name","Piano Keys"]).pack(side="left", padx=6)
        self.note_label_mode.trace_add("write", lambda *_:self.draw_roll())

        transport=ttk.Frame(self.song_tab); transport.pack(fill="x", pady=(0,5))
        ttk.Button(transport,text="▶ Play",command=self.play).pack(side="left",padx=2)
        ttk.Button(transport,text="Ⅱ Pause",command=self.pause).pack(side="left",padx=2)
        ttk.Button(transport,text="■ Stop",command=self.stop).pack(side="left",padx=2)
        ttk.Button(transport,text="● Start Armed Track Recording",command=self.toggle_record).pack(side="left",padx=2)
        ttk.Label(transport,text="Velocity").pack(side="left",padx=(14,3))
        self.velocity_var=tk.IntVar(value=100)
        ttk.Spinbox(transport,from_=0,to=127,width=5,textvariable=self.velocity_var,command=self.apply_velocity).pack(side="left")
        ttk.Button(transport,text="Apply",command=self.apply_velocity).pack(side="left",padx=3)
        ttk.Label(transport,text="Sustain / Length").pack(side="left",padx=(10,3))
        self.length_var=tk.IntVar(value=480)
        ttk.Spinbox(transport,from_=30,to=19200,increment=30,width=7,textvariable=self.length_var,command=self.apply_length).pack(side="left")
        ttk.Button(transport,text="Apply",command=self.apply_length).pack(side="left",padx=3)
        self.tool_mode="draw"

        body=ttk.Frame(self.song_tab); body.pack(fill="both",expand=True)
        self.roll=tk.Canvas(body,bg="#111722",highlightthickness=0,scrollregion=(0,0,2200,900))
        self.roll.grid(row=0,column=0,sticky="nsew")
        self.vscroll=ttk.Scrollbar(body,orient="vertical",command=self.roll.yview); self.vscroll.grid(row=0,column=1,sticky="ns")
        self.hscroll=ttk.Scrollbar(body,orient="horizontal",command=self.roll.xview); self.hscroll.grid(row=1,column=0,sticky="ew")
        self.roll.configure(xscrollcommand=self.hscroll.set,yscrollcommand=self.vscroll.set)
        body.rowconfigure(0,weight=1);body.columnconfigure(0,weight=1)
        self.roll.bind("<Button-1>", self.roll_click)
        self.roll.bind("<Double-Button-1>", self.roll_double_click)
        self.roll.bind("<B1-Motion>", self.roll_drag)
        self.roll.bind("<ButtonRelease-1>", lambda e:self.finish_drag())
        self.roll.bind("<Button-3>", self.roll_delete)
        self.roll.bind("<Configure>", lambda e:self.draw_roll())

    def set_tool(self, mode):
        self.tool_mode=mode; self.status.set(f"Piano Roll tool: {mode}")

    def _bind_piano_shortcuts(self):
        # Scope editing shortcuts to the Piano Roll canvas so text fields and spinboxes
        # retain their normal keyboard behavior.
        self.roll.bind("<Control-c>", lambda e:self.copy_notes())
        self.roll.bind("<Control-v>", lambda e:self.paste_notes())
        self.roll.bind("<Control-d>", lambda e:self.duplicate_notes())
        self.roll.bind("<Control-a>", lambda e:self.select_all_notes())
        self.roll.bind("<Delete>", lambda e:self.delete_selected_notes())
        self.roll.bind("<Control-Up>", lambda e:self.transpose_notes(1))
        self.roll.bind("<Control-Down>", lambda e:self.transpose_notes(-1))

    def _editable_notes(self):
        if self.selected_notes:
            return [n for n in self.notes if n in self.selected_notes]
        return [n for n in self.notes if n.track == self.current_track.get()]

    def select_all_notes(self):
        self.selected_notes={n for n in self.notes if n.track==self.current_track.get()}
        self.draw_roll(); self.status.set(f"Selected {len(self.selected_notes)} notes.")

    def delete_selected_notes(self):
        # Delete is selection-only; never erase an entire track because nothing is selected.
        targets=[n for n in self.notes if n in self.selected_notes]
        if not targets:return
        for n in targets:
            if n in self.notes:self.notes.remove(n)
        self.selected_notes.clear();self.draw_roll();self.status.set(f"Deleted {len(targets)} notes.")

    def copy_notes(self):
        targets=self._editable_notes()
        if not targets:return
        origin=min(n.start for n in targets)
        self.note_clipboard=[{"track":n.track,"channel":n.channel,"pitch":n.pitch,"velocity":n.velocity,
                              "start":n.start-origin,"length":n.length} for n in targets]
        self.status.set(f"Copied {len(self.note_clipboard)} note(s). Paste starts at the next bar.")

    def paste_notes(self):
        if not self.note_clipboard:return
        current=self._editable_notes()
        end=max((n.start+n.length for n in current),default=0)
        # Paste at the next bar boundary, retaining relative phrase timing.
        base=((end+BAR_TICKS-1)//BAR_TICKS)*BAR_TICKS if current else 0
        created=[]
        for d in self.note_clipboard:
            n=Note(self.current_track.get(),d["channel"],d["pitch"],d["velocity"],base+d["start"],d["length"])
            created.append(n);self.notes.append(n)
        self.selected_notes=set(created);self.draw_roll()
        self.status.set(f"Pasted {len(created)} note(s) at bar {base//BAR_TICKS+1}.")

    def duplicate_notes(self):
        targets=self._editable_notes()
        if not targets:return
        start=min(n.start for n in targets);end=max(n.start+n.length for n in targets)
        offset=max(BAR_TICKS,end-start)
        created=[]
        for n in targets:
            dup=Note(n.track,n.channel,n.pitch,n.velocity,n.start+offset,n.length)
            self.notes.append(dup);created.append(dup)
        self.selected_notes=set(created);self.draw_roll()
        self.status.set(f"Duplicated {len(created)} note(s).")

    def transpose_notes(self,semitones):
        targets=self._editable_notes()
        if not targets:return
        for n in targets:n.pitch=max(24,min(108,n.pitch+int(semitones)))
        self.draw_roll();self.status.set(f"Transposed {len(targets)} note(s) by {semitones:+d} semitone(s).")

    def humanize_notes(self):
        targets=self._editable_notes()
        if len(targets)<2:
            self.status.set("Select at least two notes to humanize.");return
        for n in targets:
            n.start=max(0,n.start+random.randint(-12,12))
            n.velocity=max(1,min(127,n.velocity+random.randint(-5,5)))
        self.draw_roll();self.status.set(f"Humanized timing and velocity of {len(targets)} notes.")

    def change_zoom(self, factor):
        self.zoom_x=max(.4,min(3.0,self.zoom_x*factor));self.zoom_y=max(.6,min(2.0,self.zoom_y*factor))
        self.draw_roll()

    def apply_velocity(self):
        for n in self.notes:
            if n in self.selected_notes or (not self.selected_notes and n.track==self.current_track.get()):
                n.velocity=max(0,min(127,int(self.velocity_var.get())))
        self.draw_roll()

    def apply_length(self):
        for n in self.notes:
            if n in self.selected_notes or (not self.selected_notes and n.track==self.current_track.get()):
                n.length=max(1,int(self.length_var.get()))
        self.draw_roll()

    def glue_notes(self):
        group=sorted([n for n in self.notes if n.track==self.current_track.get() and (not self.selected_notes or n in self.selected_notes)],key=lambda n:(n.pitch,n.start))
        merged=[]
        for n in group:
            if merged and merged[-1].pitch==n.pitch and merged[-1].start+merged[-1].length>=n.start:
                prev=merged[-1];prev.length=max(prev.start+prev.length,n.start+n.length)-prev.start
                self.notes.remove(n)
            else: merged.append(n)
        self.selected_notes=set(merged);self.draw_roll();self.status.set("Adjacent/overlapping notes glued.")

    def play(self):
        if self.playing:return
        if not self.notes:
            self.status.set("No MIDI notes to play.");return
        if not mido:
            messagebox.showerror("MIDI Playback","Install mido and python-rtmidi to play through a MIDI output.");return
        try:
            names={self._output_name_for_track(n.track) for n in self.notes if self._track_is_audible(n.track)}
            names.discard(None)
            if not names: raise RuntimeError("No MIDI output is assigned to audible tracks.")
            self.play_ports={name:mido.open_output(name) for name in names}
        except Exception as e:
            for port in self.play_ports.values():
                try: port.close()
                except Exception: pass
            self.play_ports={}; messagebox.showerror("MIDI Playback",str(e));return
        self.playing=True;self.paused=False
        if self.play_tick==0:self.play_tick=min((n.start for n in self.notes),default=0)
        self._play_step();self.status.set("MIDI playback running with per-track MUTE/SOLO and routing.")

    def _play_step(self):
        if not self.playing:return
        if not self.paused:
            bpm=max(30,min(300,int(self.tempo.get())))
            old_tick=self.play_tick;new_tick=old_tick+max(1,int(PPQ*bpm/60/20))
            try:
                for n in self.notes:
                    if not self._track_is_audible(n.track): continue
                    name=self._output_name_for_track(n.track); port=self.play_ports.get(name)
                    if port is None: continue
                    channel=max(0,min(15,int(self.track_settings[n.track]["out_channel"])-1))
                    if old_tick < n.start <= new_tick:
                        port.send(mido.Message("note_on",channel=channel,note=n.pitch,velocity=max(1,n.velocity)))
                    if old_tick < n.start+n.length <= new_tick:
                        port.send(mido.Message("note_off",channel=channel,note=n.pitch,velocity=0))
            except Exception as e:
                self.status.set(f"MIDI output error: {e}");self.stop();return
            self.play_tick=new_tick
            if self.play_tick>max(n.start+n.length for n in self.notes):
                self.stop();return
            self.draw_roll()
        self.play_after_id=self.after(50,self._play_step)

    def pause(self):
        if self.playing:self.paused=not self.paused;self.status.set("Playback paused." if self.paused else "Playback resumed.")

    def stop(self):
        self.playing=False;self.paused=False;self.play_tick=0
        if self.play_after_id:
            try:self.after_cancel(self.play_after_id)
            except Exception:pass
            self.play_after_id=None
        for port in list(self.play_ports.values()):
            try:
                for ch in range(16):port.send(mido.Message("control_change",channel=ch,control=123,value=0))
                port.close()
            except Exception:pass
        self.play_ports={}; self.play_port=None
        self.draw_roll();self.status.set("Playback stopped.")

    def toggle_record(self):
        if self.recording:
            self.recording=False
            for port in self.record_inputs:
                try: port.close()
                except Exception: pass
            self.record_inputs=[]; self.record_input=None
            self.status.set("MIDI IN recording stopped.");return
        if not mido:
            messagebox.showerror("MIDI IN","Install mido and python-rtmidi first.");return
        armed=[i for i,st in self.track_settings.items() if st["rec"]]
        if not armed:
            messagebox.showwarning("MIDI IN","Arm at least one track using its REC control first.");return
        try:
            available=mido.get_input_names()
            wanted=set()
            for i in armed:
                dev=self.track_settings[i]["in_device"]
                if dev=="All MIDI Inputs": wanted.update(available)
                elif dev in available: wanted.add(dev)
            if not wanted: raise RuntimeError("No selected MIDI input device is available.")
            self.record_active={}; self.recording=True
            for name in wanted:
                port=mido.open_input(name,callback=lambda msg,device=name:self._record_message(msg,device))
                self.record_inputs.append(port)
            self.record_input=self.record_inputs[0] if self.record_inputs else None
            self.status.set(f"Recording MIDI IN to {len(armed)} armed track(s).")
        except Exception as e:
            self.recording=False
            for port in self.record_inputs:
                try:port.close()
                except Exception:pass
            self.record_inputs=[]; messagebox.showerror("MIDI IN",str(e))

    def _record_message(self,msg,device_name=None):
        if not self.recording:return
        now=int(time.monotonic()*PPQ*max(30,int(self.tempo.get()))/60)
        channel=getattr(msg,"channel",0); note_num=getattr(msg,"note",0)
        for idx,st in self.track_settings.items():
            if not st["rec"]: continue
            if st["in_device"] not in ("All MIDI Inputs",device_name): continue
            if st["in_channel"]!="All" and int(st["in_channel"])-1!=channel: continue
            key=(idx,channel,note_num)
            if msg.type=="note_on" and msg.velocity>0:
                self.record_active[key]=(now,msg.velocity)
            elif msg.type in ("note_off","note_on") and key in self.record_active:
                start,velocity=self.record_active.pop(key)
                n=Note(idx,channel,note_num,velocity,max(0,start),max(60,now-start))
                self.after(0,lambda note=n:self._append_recorded_note(note))
            if st["midi_thru"] and self._track_is_audible(idx) and msg.type in ("note_on","note_off"):
                try:
                    outname=self._output_name_for_track(idx)
                    if outname:
                        with mido.open_output(outname) as out:
                            out.send(msg.copy(channel=max(0,min(15,int(st["out_channel"])-1))))
                except Exception: pass

    def _append_recorded_note(self,n):
        self.notes.append(n);self.draw_roll()

    def _build_marker_tab(self):
        row = ttk.Frame(self.marker_tab); row.pack(fill="x", pady=8)
        self.marker_name = tk.StringVar(value="New Marker")
        self.marker_bar = tk.IntVar(value=1)
        ttk.Label(row, text="Name").pack(side="left")
        ttk.Entry(row, textvariable=self.marker_name, width=24).pack(side="left", padx=5)
        ttk.Label(row, text="Bar").pack(side="left")
        ttk.Spinbox(row, from_=1, to=9999, textvariable=self.marker_bar, width=8).pack(side="left", padx=5)
        ttk.Button(row, text="Add Marker", command=self.add_marker).pack(side="left", padx=4)
        ttk.Button(row, text="Delete Selected", command=self.delete_marker).pack(side="left", padx=4)
        self.marker_tree = ttk.Treeview(self.marker_tab, columns=("bar","tick"), show="tree headings")
        self.marker_tree.heading("#0", text="Marker Name")
        self.marker_tree.heading("bar", text="Bar")
        self.marker_tree.heading("tick", text="Absolute Tick")
        self.marker_tree.column("#0", width=320)
        self.marker_tree.pack(fill="both", expand=True)

    def _build_style_tab(self):
        ttk.Label(self.style_tab, text="Style Creator / Section Planner",
                  font=("Segoe UI",13,"bold")).pack(anchor="w", pady=5)
        ttk.Label(self.style_tab, text="Plan arranger elements and import a MIDI pattern into a selected section. "
                    "Native .STY decoding and writing are future milestones.",
                  foreground="#9eb1cc").pack(anchor="w", pady=(0,8))
        body = ttk.Frame(self.style_tab); body.pack(fill="both", expand=True)
        self.style_tree = ttk.Treeview(body, columns=("bars","notes"), show="tree headings")
        self.style_tree.heading("#0", text="Style Element")
        self.style_tree.heading("bars", text="Length (bars)")
        self.style_tree.heading("notes", text="Pattern notes")
        self.style_tree.column("#0", width=300)
        self.style_tree.column("bars", width=120, anchor="center")
        self.style_tree.column("notes", width=120, anchor="center")
        self.style_tree.pack(side="left", fill="both", expand=True)
        side = ttk.Frame(body, padding=12); side.pack(side="left", fill="y")
        self.style_bars = tk.IntVar(value=2)
        ttk.Label(side, text="Section length").pack(anchor="w")
        ttk.Spinbox(side, from_=1, to=64, textvariable=self.style_bars, width=9).pack(anchor="w", pady=4)
        ttk.Button(side, text="Apply Length", command=self.apply_style_length).pack(fill="x", pady=3)
        ttk.Button(side, text="Import MIDI Pattern", command=self.import_style_pattern).pack(fill="x", pady=3)
        ttk.Button(side, text="Export Style Plan JSON", command=self.export_style_plan).pack(fill="x", pady=3)
        ttk.Button(side, text="Load Pattern into Piano Roll", command=self.load_style_pattern).pack(fill="x", pady=3)

    def _build_sty_tab(self):
        row = ttk.Frame(self.sty_tab); row.pack(fill="x", pady=5)
        ttk.Button(row, text="Open .STY", command=self.open_sty).pack(side="left", padx=3)
        ttk.Button(row, text="Save Analysis Report", command=self.save_sty_report).pack(side="left", padx=3)
        self.sty_file_label = tk.StringVar(value="No .STY file loaded")
        ttk.Label(self.sty_tab, textvariable=self.sty_file_label).pack(anchor="w", pady=5)
        self.sty_notebook = ttk.Notebook(self.sty_tab); self.sty_notebook.pack(fill="both", expand=True)
        self.sty_summary = self._text_tab("Summary")
        self.sty_hex = self._text_tab("Hex Viewer")
        self.sty_strings = self._text_tab("Strings")
        self.sty_signatures = self._text_tab("MIDI Signature Scan")

    def _text_tab(self, name):
        frame = ttk.Frame(self.sty_notebook, padding=5)
        self.sty_notebook.add(frame, text=name)
        txt = tk.Text(frame, bg="#101722", fg="#dce7f5", insertbackground="white",
                      wrap="none", font=("Consolas",9))
        txt.pack(fill="both", expand=True)
        return txt

    def _build_midi_tab(self):
        ttk.Label(self.midi_tab, text="USB MIDI Output", font=("Segoe UI",13,"bold")).pack(anchor="w", pady=6)
        row=ttk.Frame(self.midi_tab); row.pack(fill="x", pady=8)
        self.port_var=tk.StringVar()
        self.port_combo=ttk.Combobox(row,textvariable=self.port_var,width=72,state="readonly")
        self.port_combo.pack(side="left",padx=5)
        ttk.Button(row,text="Refresh Devices",command=self.refresh_midi_ports).pack(side="left")
        ttk.Button(self.midi_tab,text="Send Test Note C4",command=self.send_test_note).pack(anchor="w",pady=5)
        ttk.Button(self.midi_tab,text="All Notes Off",command=self.all_notes_off).pack(anchor="w",pady=5)
        ttk.Label(self.midi_tab,text="Select the KORG USB-MIDI output port that sends to the keyboard MIDI IN. "
                  "Install the official KORG USB-MIDI driver if the device is not listed.",
                  wraplength=900).pack(anchor="w",pady=12)

    def _build_track_tab(self):
        """64-track control matrix. Double-click REC/MUTE/SOLO cells to toggle."""
        ttk.Label(self.track_tab, text="64-Track Control & MIDI Routing",
                  font=("Segoe UI", 13, "bold")).pack(anchor="w", pady=(0, 6))
        ttk.Label(self.track_tab, text="Double-click REC, MUTE, or SOLO to toggle. Select a row to edit its MIDI routing.",
                  foreground="#9eb1cc").pack(anchor="w", pady=(0, 8))
        wrap = ttk.Frame(self.track_tab); wrap.pack(fill="both", expand=True)
        cols = ("rec", "mute", "solo", "in_ch", "out_ch", "in_dev", "out_dev")
        self.track_tree = ttk.Treeview(wrap, columns=cols, show="tree headings", height=18)
        self.track_tree.heading("#0", text="Track")
        headings = {"rec":"REC", "mute":"MUTE", "solo":"SOLO", "in_ch":"IN CH",
                    "out_ch":"OUT CH", "in_dev":"MIDI INPUT", "out_dev":"MIDI OUTPUT"}
        widths = {"rec":55,"mute":60,"solo":60,"in_ch":65,"out_ch":70,"in_dev":210,"out_dev":210}
        for c in cols:
            self.track_tree.heading(c, text=headings[c]); self.track_tree.column(c, width=widths[c], anchor="center")
        self.track_tree.column("#0", width=180)
        ybar=ttk.Scrollbar(wrap,orient="vertical",command=self.track_tree.yview)
        xbar=ttk.Scrollbar(wrap,orient="horizontal",command=self.track_tree.xview)
        self.track_tree.configure(yscrollcommand=ybar.set,xscrollcommand=xbar.set)
        self.track_tree.grid(row=0,column=0,sticky="nsew"); ybar.grid(row=0,column=1,sticky="ns"); xbar.grid(row=1,column=0,sticky="ew")
        wrap.rowconfigure(0,weight=1); wrap.columnconfigure(0,weight=1)
        self.track_tree.bind("<Double-1>", self._track_tree_click)
        self.track_tree.bind("<<TreeviewSelect>>", self._track_tree_select)
        panel=ttk.LabelFrame(self.track_tab,text="Selected Track Routing",padding=10); panel.pack(fill="x",pady=(8,0))
        self.route_track_label=tk.StringVar(value="Track 1")
        ttk.Label(panel,textvariable=self.route_track_label,font=("Segoe UI",10,"bold")).grid(row=0,column=0,columnspan=4,sticky="w",pady=(0,6))
        self.route_in_device=tk.StringVar(value="All MIDI Inputs")
        self.route_in_channel=tk.StringVar(value="All")
        self.route_out_device=tk.StringVar(value="Default")
        self.route_out_channel=tk.StringVar(value="1")
        self.route_thru=tk.BooleanVar(value=False)
        ttk.Label(panel,text="Input Device").grid(row=1,column=0,sticky="w")
        self.route_in_device_combo=ttk.Combobox(panel,textvariable=self.route_in_device,state="readonly",width=34)
        self.route_in_device_combo.grid(row=1,column=1,sticky="ew",padx=5,pady=3)
        ttk.Label(panel,text="Input Channel").grid(row=1,column=2,sticky="w",padx=(10,0))
        ttk.Combobox(panel,textvariable=self.route_in_channel,state="readonly",width=10,
                     values=["All"]+[str(i) for i in range(1,17)]).grid(row=1,column=3,sticky="w",padx=5)
        ttk.Label(panel,text="Output Device").grid(row=2,column=0,sticky="w")
        self.route_out_device_combo=ttk.Combobox(panel,textvariable=self.route_out_device,state="readonly",width=34)
        self.route_out_device_combo.grid(row=2,column=1,sticky="ew",padx=5,pady=3)
        ttk.Label(panel,text="Output Channel").grid(row=2,column=2,sticky="w",padx=(10,0))
        ttk.Combobox(panel,textvariable=self.route_out_channel,state="readonly",width=10,
                     values=[str(i) for i in range(1,17)]).grid(row=2,column=3,sticky="w",padx=5)
        ttk.Checkbutton(panel,text="MIDI Thru (input → output)",variable=self.route_thru).grid(row=3,column=0,columnspan=2,sticky="w",pady=4)
        ttk.Button(panel,text="Apply Routing to Track",command=self.apply_track_routing).grid(row=3,column=2,columnspan=2,sticky="e",padx=5)
        panel.columnconfigure(1,weight=1)
        self.refresh_track_tree()

    def refresh_track_tree(self):
        if not hasattr(self,"track_tree"): return
        for item in self.track_tree.get_children(): self.track_tree.delete(item)
        for i,name in enumerate(TRACKS):
            st=self.track_settings[i]
            self.track_tree.insert("","end",iid=str(i),text=name,values=(
                "●" if st["rec"] else "○", "ON" if st["mute"] else "—",
                "ON" if st["solo"] else "—", st["in_channel"], st["out_channel"],
                st["in_device"], st["out_device"]))
        if not self.track_tree.selection(): self.track_tree.selection_set(str(self.current_track.get()))

    def _track_tree_click(self,event):
        item=self.track_tree.identify_row(event.y); col=self.track_tree.identify_column(event.x)
        if not item: return
        self.track_tree.selection_set(item); idx=int(item); st=self.track_settings[idx]
        if col=="#1": st["rec"]=not st["rec"]
        elif col=="#2": st["mute"]=not st["mute"]
        elif col=="#3": st["solo"]=not st["solo"]
        else: return
        self.refresh_track_tree()

    def _track_tree_select(self,_=None):
        sel=self.track_tree.selection()
        if not sel:return
        idx=int(sel[0]); self.route_track_label.set(TRACKS[idx])
        st=self.track_settings[idx]
        self.route_in_device.set(st["in_device"]); self.route_in_channel.set(st["in_channel"])
        self.route_out_device.set(st["out_device"]); self.route_out_channel.set(st["out_channel"])
        self.route_thru.set(st["midi_thru"])

    def apply_track_routing(self):
        sel=self.track_tree.selection()
        if not sel:return
        idx=int(sel[0]); st=self.track_settings[idx]
        st.update(in_device=self.route_in_device.get(),in_channel=self.route_in_channel.get(),
                  out_device=self.route_out_device.get(),out_channel=self.route_out_channel.get(),
                  midi_thru=bool(self.route_thru.get()))
        self.refresh_track_tree(); self.status.set(f"MIDI routing updated: {TRACKS[idx]}.")

    def _track_is_audible(self,track_index):
        st=self.track_settings[track_index]
        if st["mute"]: return False
        soloed={i for i,v in self.track_settings.items() if v["solo"]}
        return not soloed or track_index in soloed

    def _silence_track(self,track_index):
        if not self.playing or not mido:return
        name=self._output_name_for_track(track_index); port=self.play_ports.get(name)
        if port is None:return
        channel=max(0,min(15,int(self.track_settings[track_index]["out_channel"])-1))
        try:
            for note in self.notes:
                if note.track==track_index and note.start<=self.play_tick<note.start+note.length:
                    port.send(mido.Message("note_off",channel=channel,note=note.pitch,velocity=0))
        except Exception: pass

    def _output_name_for_track(self,track_index):
        chosen=self.track_settings[track_index]["out_device"]
        if chosen!="Default": return chosen
        if getattr(self,"port_var",None) and self.port_var.get(): return self.port_var.get()
        ports=mido.get_output_names() if mido else []
        return ports[0] if ports else None

    # ---------- Piano Roll ----------
    def on_track_change(self, _=None):
        self.current_track.set(self.track_combo.current()); self.draw_roll()

    def on_snap_change(self, _=None):
        grid={"1/1":1920,"1/2":960,"1/4":480,"1/8":240,"1/16":120,"1/32":60,
              "1/64":30,"1/128":15,"1/8T":160,"1/16T":80,"1/32T":40,
              "1/8D":360,"1/16D":180,"1/32D":90}
        self.snap.set(grid.get(self.snap_combo.get(),120))

    def pitch_y(self,p): return int((535-(p-36)*8)*self.zoom_y)
    def tick_x(self,t): return int(78+t/120*22*self.zoom_x)
    def x_tick(self,x): return max(0,int((x-78)/(22*self.zoom_x)*120))
    def pitch_name(self,p): return ["C","C#","D","D#","E","F","F#","G","G#","A","A#","B"][p%12]+str(p//12-1)

    def draw_roll(self):
        if not hasattr(self,"roll"): return
        c=self.roll;c.delete("all")
        w=max(2200,self.tick_x(32*BAR_TICKS)+200);h=max(900,self.pitch_y(24)+120)
        c.configure(scrollregion=(0,0,w,h))
        c.create_rectangle(0,0,78,h,fill="#1b2533",outline="")
        for p in range(24,109):
            y=self.pitch_y(p);black=p%12 in (1,3,6,8,10)
            if self.note_label_mode.get()=="Piano Keys":
                c.create_rectangle(0,y-4,76,y+4,fill="#05080d" if black else "#e8edf5",outline="#526174")
                c.create_text(38,y,text=self.pitch_name(p),fill="#fff" if black else "#182130",font=("Segoe UI",7))
            else:c.create_text(38,y,text=self.pitch_name(p),fill="#aab8ca",font=("Segoe UI",8))
            c.create_rectangle(78,y-4,w,y+4,fill="#182130" if black else "#131c29",outline="")
            c.create_line(78,y+4,w,y+4,fill="#273448")
        for b in range(65):
            x=self.tick_x(b*BAR_TICKS)
            c.create_line(x,18,x,h,fill="#53647b" if b%4==0 else "#29374a",width=2 if b%4==0 else 1)
            c.create_text(x+4,10,text=str(b+1),anchor="w",fill="#d8e2ef")
        for n in self.notes:
            if n.track!=self.current_track.get():continue
            x1=self.tick_x(n.start);x2=max(x1+5,self.tick_x(n.start+n.length));y=self.pitch_y(n.pitch)
            color=COLORS[n.track%len(COLORS)];outline="#ffffff" if n in self.selected_notes else "#526174"
            c.create_rectangle(x1,y-5,x2,y+5,fill=color,outline=outline,width=2 if n in self.selected_notes else 1)
            c.create_rectangle(x1,y+7,x1+max(2,n.velocity/127*18),y+10,fill="#58b8ff",outline="")
        if self.playing:
            x=self.tick_x(self.play_tick);c.create_line(x,0,x,h,fill="#ff5252",width=2)

    def hit_note(self,x,y):
        x=self.roll.canvasx(x);y=self.roll.canvasy(y)
        for n in reversed(self.notes):
            if n.track==self.current_track.get():
                x1=self.tick_x(n.start);x2=self.tick_x(n.start+n.length);yy=self.pitch_y(n.pitch)
                if x1-2<=x<=x2+3 and yy-8<=y<=yy+8:return n
        return None

    def roll_click(self,e):
        self.roll.focus_set()
        x=self.roll.canvasx(e.x);y=self.roll.canvasy(e.y);n=self.hit_note(e.x,e.y)
        if self.tool_mode=="select":
            if n and (e.state & 0x0004):
                if n in self.selected_notes:self.selected_notes.remove(n)
                else:self.selected_notes.add(n)
                self.draw_roll();return
            self._drag={"mode":"select","x":x,"y":y};self.selected_notes=set();return
        if n:
            self.selected_notes={n};self.velocity_var.set(n.velocity);self.length_var.set(n.length)
            self._drag={"n":n,"mode":"resize" if abs(self.tick_x(n.start+n.length)-x)<10 else "move","x":x,"y":y,"start":n.start,"length":n.length,"pitch":n.pitch}
        else:self._drag=None

    def roll_double_click(self,e):
        if self.tool_mode!="draw":return
        x=self.roll.canvasx(e.x);y=self.roll.canvasy(e.y)
        if x<78:return
        pitch=max(24,min(108,round((535*self.zoom_y-y)/(8*self.zoom_y)+36)))
        q=max(1,self.snap.get());start=max(0,round(self.x_tick(x)/q)*q)
        n=Note(self.current_track.get(),self.current_track.get()%16,pitch,max(0,min(127,int(self.velocity_var.get()))),start,max(q,int(self.length_var.get()) if self.length_var.get()>0 else q))
        self.notes.append(n);self.selected_notes={n};self.draw_roll()

    def roll_drag(self,e):
        if not self._drag:return
        d=self._drag
        if d["mode"]=="select":
            x=self.roll.canvasx(e.x);y=self.roll.canvasy(e.y);x1,x2=sorted((d["x"],x));y1,y2=sorted((d["y"],y))
            self.selected_notes={n for n in self.notes if n.track==self.current_track.get() and x1<=self.tick_x(n.start)<=x2 and y1<=self.pitch_y(n.pitch)<=y2}
            self.draw_roll();self.roll.delete("selection");self.roll.create_rectangle(d["x"],d["y"],x,y,outline="#58b8ff",dash=(3,2),tags="selection");return
        n=d["n"];x=self.roll.canvasx(e.x);y=self.roll.canvasy(e.y);dx=self.x_tick(x)-self.x_tick(d["x"]);q=max(1,self.snap.get())
        if d["mode"]=="resize":n.length=max(q,round((d["length"]+dx)/q)*q)
        else:
            n.start=max(0,round((d["start"]+dx)/q)*q)
            n.pitch=max(24,min(108,d["pitch"]-round((y-d["y"])/(8*self.zoom_y))))
        self.draw_roll()

    def finish_drag(self):
        self._drag=None;self.draw_roll()

    def roll_delete(self,e):
        n=self.hit_note(e.x,e.y)
        if n in self.notes:
            self.notes.remove(n);self.selected_notes.discard(n);self.draw_roll()

    def quantize_track(self):
        q=max(1,self.snap.get())
        for n in self.notes:
            if n.track==self.current_track.get():
                n.start=max(0,round(n.start/q)*q);n.length=max(q,round(n.length/q)*q)
        self.draw_roll();self.status.set("Current track quantized.")

    # ---------- Markers ----------
    def refresh_markers(self):
        if not hasattr(self,"marker_tree"):return
        for i in self.marker_tree.get_children():self.marker_tree.delete(i)
        for i,m in enumerate(sorted(self.markers,key=lambda x:x.bar)):
            self.marker_tree.insert("","end",iid=str(i),text=m.name,values=(m.bar,(m.bar-1)*BAR_TICKS))

    def add_marker(self):
        name=self.marker_name.get().strip()
        if name:
            self.markers.append(Marker(name,int(self.marker_bar.get())));self.refresh_markers()

    def delete_marker(self):
        sel=self.marker_tree.selection()
        if sel:
            m=sorted(self.markers,key=lambda x:x.bar)[int(sel[0])]
            self.markers.remove(m);self.refresh_markers()

    # ---------- Style Planner ----------
    def refresh_style_elements(self):
        for i in self.style_tree.get_children():self.style_tree.delete(i)
        for i,s in enumerate(self.style_elements):
            self.style_tree.insert("","end",iid=str(i),text=s.name,values=(s.bars,len(s.notes)))

    def selected_style(self):
        sel=self.style_tree.selection()
        return self.style_elements[int(sel[0])] if sel else None

    def apply_style_length(self):
        s=self.selected_style()
        if not s:messagebox.showinfo("Select element","Select a Style element first.");return
        s.bars=max(1,int(self.style_bars.get()));self.refresh_style_elements()

    def import_style_pattern(self):
        if not mido:messagebox.showerror("Dependency","Install requirements.txt first.");return
        s=self.selected_style()
        if not s:messagebox.showinfo("Select element","Select a Style element first.");return
        p=filedialog.askopenfilename(filetypes=[("MIDI files","*.mid *.midi")])
        if not p:return
        try:
            mid=mido.MidiFile(p);s.notes=[]
            for ti,tr in enumerate(mid.tracks):
                t=0;active={}
                for msg in tr:
                    t+=msg.time
                    if msg.type=="note_on" and msg.velocity>0:active[(msg.channel,msg.note)]=(t,msg.velocity)
                    elif msg.type in ("note_off","note_on"):
                        key=(msg.channel,msg.note)
                        if key in active:
                            st,v=active.pop(key)
                            s.notes.append({"track":ti,"channel":msg.channel,"pitch":msg.note,
                                            "velocity":v,"start":st,"length":max(1,t-st)})
            s.pattern_path=p;self.refresh_style_elements()
            self.status.set(f"Pattern imported into {s.name}.")
        except Exception as e:messagebox.showerror("Import pattern",str(e))

    def load_style_pattern(self):
        s=self.selected_style()
        if not s:messagebox.showinfo("Select element","Select a Style element first.");return
        if not s.notes:messagebox.showinfo("Empty pattern","Import a MIDI pattern into this element first.");return
        self.notes=[n for n in self.notes if n.track!=self.current_track.get()]
        for d in s.notes:
            self.notes.append(Note(self.current_track.get(),d["channel"],d["pitch"],d["velocity"],d["start"],d["length"]))
        self.tabs.select(self.song_tab);self.draw_roll()

    def export_style_plan(self):
        p=filedialog.asksaveasfilename(defaultextension=".json",filetypes=[("Style plan","*.json")],
                                       initialfile="KORG_PA_Style_Plan.json")
        if not p:return
        payload={"app":"KORG PA MIDI Studio","version":APP_VERSION,
                 "format":"editable-style-plan-json","not_native_korg_sty":True,
                 "sections":[{"name":s.name,"bars":s.bars,"pattern_path":s.pattern_path,"notes":s.notes}
                             for s in self.style_elements]}
        Path(p).write_text(json.dumps(payload,indent=2),encoding="utf-8")
        self.status.set("Style plan JSON exported.")

    # ---------- STY Reader ----------
    @staticmethod
    def extract_strings(data,min_len=4):
        out=[];buf=bytearray();start=0
        for i,b in enumerate(data):
            if 32<=b<=126:
                if not buf:start=i
                buf.append(b)
            else:
                if len(buf)>=min_len:out.append((start,buf.decode("ascii","replace")))
                buf.clear()
        if len(buf)>=min_len:out.append((start,buf.decode("ascii","replace")))
        return out

    def open_sty(self):
        p=filedialog.askopenfilename(filetypes=[("KORG Style","*.STY *.sty"),("All files","*.*")])
        if not p:return
        try:self.sty_data=Path(p).read_bytes();self.sty_path=p
        except Exception as e:messagebox.showerror("STY read error",str(e));return
        d=self.sty_data
        self.sty_file_label.set(f"{Path(p).name}  |  {len(d):,} bytes")
        self.set_text(self.sty_summary,
            "KORG PA MIDI STUDIO — STY FILE INSPECTOR\n"
            "========================================\n"
            f"File: {Path(p).name}\nSize: {len(d):,} bytes ({len(d)/1024:.2f} KiB)\n"
            f"First 64 bytes: {d[:64].hex(' ').upper()}\n\n"
            "Status: Binary file opened read-only.\n"
            "This build inspects raw structure; it does not yet decode KORG arranger sections,\n"
            "CV/NTT/RTR parameters, or native Style track events.\n\n"
            "Next: analyze genuine PA700 samples to map the container and section records.")
        rows=[]
        for off in range(0,min(len(d),8192),16):
            chunk=d[off:off+16];hx=" ".join(f"{b:02X}" for b in chunk)
            asc="".join(chr(b) if 32<=b<=126 else "." for b in chunk)
            rows.append(f"{off:08X}  {hx:<47} |{asc}|")
        if len(d)>8192:rows.append(f"\n[First 8192 bytes shown; total file size {len(d):,} bytes.]")
        self.set_text(self.sty_hex,"\n".join(rows))
        strings=self.extract_strings(d)
        self.set_text(self.sty_strings,"\n".join(f"0x{o:08X}  {s}" for o,s in strings) or "No printable strings found.")
        scans=[]
        for sig in (b"MThd",b"MTrk"):
            offs=[];pos=0
            while True:
                pos=d.find(sig,pos)
                if pos<0:break
                offs.append(pos);pos+=1
            scans.append(f"{sig.decode()}: {len(offs)} occurrence(s)")
            scans.extend(f"  Offset 0x{o:08X} ({o})" for o in offs[:200])
        scans += ["","Note: signature presence/absence alone does not decode a KORG Style."]
        self.set_text(self.sty_signatures,"\n".join(scans))
        self.tabs.select(self.sty_tab)
        self.status.set("STY file opened read-only. Original file was not modified.")

    @staticmethod
    def set_text(widget,text):
        widget.delete("1.0","end");widget.insert("end",text)

    def save_sty_report(self):
        if not self.sty_data:messagebox.showinfo("No STY","Open a .STY file first.");return
        p=filedialog.asksaveasfilename(defaultextension=".txt",filetypes=[("Text report","*.txt")],
                                       initialfile=Path(self.sty_path).stem+"_analysis.txt")
        if not p:return
        d=self.sty_data
        lines=["KORG PA MIDI STUDIO — STY ANALYSIS",f"Filename: {Path(self.sty_path).name}",
               f"Size: {len(d)} bytes",f"Header: {d[:128].hex(' ').upper()}","",
               "Printable strings:"]
        lines += [f"0x{o:08X}: {s}" for o,s in self.extract_strings(d)]
        Path(p).write_text("\n".join(lines),encoding="utf-8")
        self.status.set("STY analysis report saved.")

    # ---------- MIDI file ----------
    def make_midi(self):
        if not mido:raise RuntimeError("MIDI library missing. Run: py -m pip install -r requirements.txt")
        mid=mido.MidiFile(type=1,ticks_per_beat=PPQ)
        meta=mido.MidiTrack();mid.tracks.append(meta)
        bpm=max(30,min(300,int(self.tempo.get())))
        meta.append(mido.MetaMessage("set_tempo",tempo=int(60000000/bpm),time=0))
        n,d=map(int,self.time_signature.get().split("/"))
        meta.append(mido.MetaMessage("time_signature",numerator=n,denominator=d,time=0))
        events=[]
        for m in self.markers:
            events.append(((m.bar-1)*BAR_TICKS,0,mido.MetaMessage("marker",text=m.name,time=0)))
        events.sort(key=lambda x:x[0]);last=0
        for tick,_,msg in events:msg.time=tick-last;meta.append(msg);last=tick
        for ti,name in enumerate(TRACKS):
            tr=mido.MidiTrack();mid.tracks.append(tr);ev=[]
            for note in self.notes:
                if note.track==ti:
                    out_ch=max(0,min(15,int(self.track_settings[ti]["out_channel"])-1))
                    ev.append((note.start,1,mido.Message("note_on",channel=out_ch,note=note.pitch,velocity=note.velocity)))
                    ev.append((note.start+note.length,0,mido.Message("note_off",channel=out_ch,note=note.pitch,velocity=0)))
            ev.sort(key=lambda x:(x[0],x[1]));last=0
            for tick,_,msg in ev:msg.time=tick-last;tr.append(msg);last=tick
            tr.append(mido.MetaMessage("end_of_track",time=0))
        return mid

    def export_midi(self):
        p=filedialog.asksaveasfilename(defaultextension=".mid",filetypes=[("MIDI","*.mid")],
                                       initialfile="KORG_PA_Song.mid")
        if not p:return
        try:self.make_midi().save(p);self.status.set("MIDI exported successfully.")
        except Exception as e:messagebox.showerror("Export MIDI",str(e))

    def open_midi(self):
        if not mido:messagebox.showerror("Dependency","Install requirements.txt first.");return
        p=filedialog.askopenfilename(filetypes=[("MIDI","*.mid *.midi")])
        if not p:return
        try:
            mid=mido.MidiFile(p);self.notes=[];self.markers=[]
            for ti,tr in enumerate(mid.tracks):
                absolute=0;active={}
                for msg in tr:
                    absolute+=msg.time
                    if msg.type=="marker":self.markers.append(Marker(msg.text,absolute//BAR_TICKS+1))
                    elif msg.type=="note_on" and msg.velocity>0:active[(msg.channel,msg.note)]=(absolute,msg.velocity)
                    elif msg.type in ("note_off","note_on"):
                        key=(msg.channel,msg.note)
                        if key in active:
                            st,v=active.pop(key)
                            self.notes.append(Note(max(0,min(len(TRACKS)-1,ti-1)),msg.channel,msg.note,v,st,max(1,absolute-st)))
            self.draw_roll();self.refresh_markers();self.status.set("MIDI file opened.")
        except Exception as e:messagebox.showerror("Open MIDI",str(e))

    # ---------- USB MIDI ----------
    def refresh_midi_ports(self):
        if not mido:
            self.port_combo["values"]=[]
            self.status.set("Install MIDI dependencies to enable USB MIDI.")
            return
        try:
            ports=mido.get_output_names(); inputs=mido.get_input_names(); self.port_combo["values"]=ports
            if ports and self.port_var.get() not in ports:self.port_var.set(ports[0])
            if hasattr(self,"route_in_device_combo"):
                self.route_in_device_combo["values"]=["All MIDI Inputs"]+inputs
                self.route_out_device_combo["values"]=["Default"]+ports
            self.status.set(f"Detected {len(ports)} MIDI output and {len(inputs)} MIDI input port(s).")
        except Exception as e:self.status.set(f"MIDI port scan error: {e}")

    def send_test_note(self):
        if not mido or not self.port_var.get():
            messagebox.showwarning("MIDI Output","Select a MIDI output port first.");return
        try:
            with mido.open_output(self.port_var.get()) as port:
                port.send(mido.Message("note_on",channel=0,note=60,velocity=85))
                time.sleep(.25)
                port.send(mido.Message("note_off",channel=0,note=60,velocity=0))
            self.status.set("Test note C4 sent.")
        except Exception as e:messagebox.showerror("MIDI Output",str(e))

    def all_notes_off(self):
        if not mido or not self.port_var.get():return
        try:
            with mido.open_output(self.port_var.get()) as port:
                for ch in range(16):port.send(mido.Message("control_change",channel=ch,control=123,value=0))
            self.status.set("All Notes Off sent.")
        except Exception as e:messagebox.showerror("MIDI Output",str(e))

    def new_song(self):
        if messagebox.askyesno("New Song","Clear current MIDI notes and markers?"):
            self.notes=[];self.markers=[];self.draw_roll();self.refresh_markers()
            self.status.set("New song workspace created.")

if __name__=="__main__":
    KorgStudio().mainloop()
