KORG PA MIDI Studio v1.0.0 — Unified Development Build

INSTALL:
1. Windows 10/11; install Python 3.10 or newer.
2. Extract the ZIP to a normal folder.
3. Open Command Prompt in that folder.
4. Run: py -m pip install -r requirements.txt
5. Run: py korg_pa_midi_studio.py

All modules are now inside one application:
- Song / Piano Roll
- Marker Editor
- Style Creator / Section Planner
- STY Reader
- USB MIDI

Piano Roll:
- Select track from dropdown.
- Click empty grid to add a note.
- Drag note body to move.
- Drag right edge to resize.
- Right-click note to delete.
- Quantize Track applies current snap.

STY Reader:
- Open .STY from the STY Reader tab.
- Review Summary, Hex Viewer, Strings, and MIDI Signature Scan.
- Save an analysis report for later decoder work.
- Original .STY is read-only and never modified.

KORG compatibility:
The .STY module is currently a binary inspector. It does not yet decode native
KORG arranger section records, CV/NTT/RTR or track data, and cannot save a native
.STY. A genuine PA700 sample Style file is needed to map and validate the format.
Never overwrite the only copy of a valuable Style file.

USB MIDI:
Connect with a USB data cable, install the official KORG USB-MIDI driver,
then select the output port that routes to the keyboard MIDI IN.
