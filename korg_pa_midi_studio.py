"""
KORG PA MIDI Studio v1.0 — Unified Development Build
All modules in one Windows desktop application:
- MIDI Song / Piano Roll
- Multi-track note editing
- Marker Editor
- Style Section Planner
- STY Reader / Binary Inspector (read-only)
- MIDI import/export
- USB MIDI output device discovery and test note

Requires: Python 3.10+, mido, python-rtmidi
Run: py korg_pa_midi_studio.py

Important: Native KORG .STY decoding/writing is not yet implemented.
The STY module currently inspects binary data and prepares analysis reports.
"""
from __future__ import annotations
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
import json, time

try:
    import mido
except ImportError:
    mido = None

APP_VERSION = "1.0.0"
PPQ = 480
BAR_TICKS = PPQ * 4
TRACKS = ["Drum", "Percussion", "Bass", "Acc1 Guitar", "Acc2 Strings",
          "Acc3 Organ", "Acc4 Pad", "Acc5 Other", "Keyboard"]
COLORS = ["#ff5b62", "#f2a33a", "#42d878", "#3988ff", "#b05cff",
          "#20c8d8", "#8de34c", "#d6b53b", "#e5e8ef"]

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
               "Variation 3", "Variation 4", "Fill In 1", "Fill In 2", "Fill In 3",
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
        self.sty_path = None
        self.sty_data = b""
        self._build_ui()
        self.draw_roll()
        self.refresh_markers()
        self.refresh_style_elements()
        self.refresh_midi_ports()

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
        self.tabs.add(self.song_tab, text="Song / Piano Roll")
        self.tabs.add(self.marker_tab, text="Marker Editor")
        self.tabs.add(self.style_tab, text="Style Creator")
        self.tabs.add(self.sty_tab, text="STY Reader")
        self.tabs.add(self.midi_tab, text="USB MIDI")
        self._build_song_tab()
        self._build_marker_tab()
        self._build_style_tab()
        self._build_sty_tab()
        self._build_midi_tab()

        self.status = tk.StringVar(value="Ready • Unified workspace loaded.")
        tk.Label(self, textvariable=self.status, bg="#202938", fg="#b7c8df",
                 anchor="w", padx=12, pady=7).pack(fill="x")

    def _build_song_tab(self):
        row = ttk.Frame(self.song_tab); row.pack(fill="x", pady=(0,6))
        ttk.Label(row, text="Track").pack(side="left")
        self.track_combo = ttk.Combobox(row, state="readonly", width=18, values=TRACKS)
        self.track_combo.current(0); self.track_combo.pack(side="left", padx=5)
        self.track_combo.bind("<<ComboboxSelected>>", self.on_track_change)
        ttk.Label(row, text="Snap").pack(side="left", padx=(14,4))
        self.snap_combo = ttk.Combobox(row, state="readonly", width=8,
                                       values=["1/4","1/8","1/16","1/32"])
        self.snap_combo.current(2); self.snap_combo.pack(side="left")
        self.snap_combo.bind("<<ComboboxSelected>>", self.on_snap_change)
        ttk.Button(row, text="Quantize Track", command=self.quantize_track).pack(side="left", padx=10)
        ttk.Label(row, text="Click empty grid: add • drag note: move • drag right edge: resize • right-click: delete",
                  foreground="#9eb1cc").pack(side="left", padx=12)
        self.roll = tk.Canvas(self.song_tab, bg="#111722", highlightthickness=0)
        self.roll.pack(fill="both", expand=True)
        self.roll.bind("<Button-1>", self.roll_click)
        self.roll.bind("<B1-Motion>", self.roll_drag)
        self.roll.bind("<ButtonRelease-1>", lambda e: self.finish_drag())
        self.roll.bind("<Button-3>", self.roll_delete)
        self.roll.bind("<Configure>", lambda e: self.draw_roll())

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

    # ---------- Piano Roll ----------
    def on_track_change(self, _=None):
        self.current_track.set(self.track_combo.current()); self.draw_roll()

    def on_snap_change(self, _=None):
        self.snap.set({"1/4":480,"1/8":240,"1/16":120,"1/32":60}[self.snap_combo.get()])

    def pitch_y(self,p): return 535-(p-36)*8
    def tick_x(self,t): return 78+t/120*22
    def x_tick(self,x): return max(0,int((x-78)/22*120))
    def pitch_name(self,p): return ["C","C#","D","D#","E","F","F#","G","G#","A","A#","B"][p%12]+str(p//12-1)

    def draw_roll(self):
        if not hasattr(self,"roll"): return
        c=self.roll; c.delete("all")
        w=max(c.winfo_width(),900); h=max(c.winfo_height(),580)
        c.create_rectangle(0,0,78,h,fill="#1b2533",outline="")
        for p in range(36,85):
            y=self.pitch_y(p)
            if 18<=y<=550:
                c.create_rectangle(0,y-4,w,y+4,fill="#182130" if p%12 in (1,3,6,8,10) else "#131c29",outline="")
                c.create_text(38,y,text=self.pitch_name(p),fill="#aab8ca",font=("Segoe UI",8))
                c.create_line(78,y+4,w,y+4,fill="#273448")
        for b in range(33):
            x=self.tick_x(b*BAR_TICKS)
            if x<w:
                c.create_line(x,18,x,550,fill="#53647b" if b%4==0 else "#29374a",width=2 if b%4==0 else 1)
                c.create_text(x+4,10,text=str(b+1),anchor="w",fill="#d8e2ef")
        for beat in range(1,128):
            x=self.tick_x(beat*PPQ)
            if x<w: c.create_line(x,18,x,550,fill="#202d3e")
        for n in self.notes:
            if n.track!=self.current_track.get(): continue
            x1=self.tick_x(n.start); x2=max(x1+5,self.tick_x(n.start+n.length)); y=self.pitch_y(n.pitch)
            c.create_rectangle(x1,y-5,x2,y+5,fill=COLORS[n.track%len(COLORS)],outline="#f3f6fb")
            c.create_rectangle(x1,y+7,x1+max(2,n.velocity/127*18),y+10,fill="#58b8ff",outline="")
        c.create_text(8,h-12,text="Pitch",fill="#9eb0c8",anchor="w")

    def hit_note(self,x,y):
        for n in reversed(self.notes):
            if n.track==self.current_track.get():
                x1=self.tick_x(n.start); x2=self.tick_x(n.start+n.length); yy=self.pitch_y(n.pitch)
                if x1-2<=x<=x2+3 and yy-8<=y<=yy+8:return n
        return None

    def roll_click(self,e):
        n=self.hit_note(e.x,e.y)
        if n:
            self._drag={"n":n,"mode":"resize" if abs(self.tick_x(n.start+n.length)-e.x)<10 else "move",
                        "x":e.x,"y":e.y,"start":n.start,"length":n.length,"pitch":n.pitch}
        else:
            pitch=max(36,min(84,round((535-e.y)/8+36)))
            q=max(1,self.snap.get()); start=max(0,round(self.x_tick(e.x)/q)*q)
            n=Note(self.current_track.get(),self.current_track.get()%16,pitch,100,start,q)
            self.notes.append(n)
            self._drag={"n":n,"mode":"new","x":e.x,"y":e.y,"start":start,"length":q,"pitch":pitch}
            self.draw_roll()

    def roll_drag(self,e):
        if not self._drag:return
        d=self._drag;n=d["n"];dx=self.x_tick(e.x)-self.x_tick(d["x"]);q=max(1,self.snap.get())
        if d["mode"]=="resize":n.length=max(q,round((d["length"]+dx)/q)*q)
        else:
            n.start=max(0,round((d["start"]+dx)/q)*q)
            n.pitch=max(36,min(84,d["pitch"]-round((e.y-d["y"])/8)))
        self.draw_roll()

    def finish_drag(self): self._drag=None; self.draw_roll()
    def roll_delete(self,e):
        n=self.hit_note(e.x,e.y)
        if n in self.notes:self.notes.remove(n);self.draw_roll()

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
                    ev.append((note.start,1,mido.Message("note_on",channel=note.channel%16,note=note.pitch,velocity=note.velocity)))
                    ev.append((note.start+note.length,0,mido.Message("note_off",channel=note.channel%16,note=note.pitch,velocity=0)))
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
            ports=mido.get_output_names();self.port_combo["values"]=ports
            if ports and self.port_var.get() not in ports:self.port_var.set(ports[0])
            self.status.set(f"Detected {len(ports)} MIDI output port(s).")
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
