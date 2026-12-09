// korg_pa_engine.ts
// Setup Engine: KORG PA Series DAW (Style Mode 8-Track, MIDI Song 16-Track, DAW Extended 64-Track)

export type KorgPaModel = "Pa300" | "Pa600" | "Pa700" | "Pa900" | "Pa1000" | "Pa4X" | "Pa5X";

export interface KorgHardwareTarget {
  model: KorgPaModel;
  osVersion: string;
}

export type StyleChannel = 9 | 10 | 11 | 12 | 13 | 14 | 15 | 16;

export interface StyleTrackConfig {
  readonly midiChannel: StyleChannel;
  readonly role: "DRUM" | "PERCUSSION" | "BASS" | "ACC1" | "ACC2" | "ACC3" | "ACC4" | "ACC5";
  name: string;
  bankMsb: number;
  bankLsb: number;
  programChange: number;
  ntr: "ROOT_TRANS" | "ROOT_FIXED" | "GUITAR";
  ntt: "PARALLEL" | "FIXED" | "I_FIFTH" | "MELODY";
}

export interface MidiSongTrackConfig {
  readonly trackIndex: number; // 1..16
  name: string;
  midiChannel: number;         // 1..16
  outputPort: string;
  bankMsb: number;
  bankLsb: number;
  programChange: number;
}

export type ExtendedRouteTarget =
  | { mode: "STYLE_8"; styleChannel: StyleChannel }
  | { mode: "MIDI_SONG_16"; songTrackIndex: number }
  | { mode: "INTERNAL_ONLY" };

export interface DawExtendedTrackConfig {
  readonly internalTrackId: number; // 1..64
  name: string;
  route: ExtendedRouteTarget;
}

export interface SongSectionBlueprint {
  title: string;
  type: "INTRO" | "VERSE" | "PRECHORUS" | "CHORUS" | "BRIDGE" | "OUTRO";
  startTick: number;
  variation?: "A" | "B";
  autoFillBefore?: boolean;
  styleElement?: "I1" | "I2" | "I3" | "V1" | "V2" | "V3" | "V4" | "BRK" | "E1" | "E2" | "E3";
  chordVariation?: "CV1" | "CV2" | "CV3" | "CV4" | "CV5" | "CV6";
}

export function createDefaultStyleWorkspace(target: KorgHardwareTarget) {
  const tracks: StyleTrackConfig[] = [
    { midiChannel: 9, role: "DRUM", name: "Drum", bankMsb: 120, bankLsb: 0, programChange: 0, ntr: "ROOT_FIXED", ntt: "FIXED" },
    { midiChannel: 10, role: "PERCUSSION", name: "Percussion", bankMsb: 120, bankLsb: 0, programChange: 48, ntr: "ROOT_FIXED", ntt: "FIXED" },
    { midiChannel: 11, role: "BASS", name: "Bass", bankMsb: 121, bankLsb: 2, programChange: 33, ntr: "ROOT_TRANS", ntt: "I_FIFTH" },
    { midiChannel: 12, role: "ACC1", name: "Acc 1", bankMsb: 121, bankLsb: 1, programChange: 0, ntr: "ROOT_TRANS", ntt: "PARALLEL" },
    { midiChannel: 13, role: "ACC2", name: "Acc 2", bankMsb: 121, bankLsb: 4, programChange: 25, ntr: "ROOT_TRANS", ntt: "PARALLEL" },
    { midiChannel: 14, role: "ACC3", name: "Acc 3", bankMsb: 121, bankLsb: 3, programChange: 48, ntr: "ROOT_TRANS", ntt: "PARALLEL" },
    { midiChannel: 15, role: "ACC4", name: "Acc 4", bankMsb: 121, bankLsb: 1, programChange: 89, ntr: "ROOT_TRANS", ntt: "PARALLEL" },
    { midiChannel: 16, role: "ACC5", name: "Acc 5", bankMsb: 121, bankLsb: 2, programChange: 61, ntr: "ROOT_TRANS", ntt: "MELODY" },
  ];
  return { mode: "STYLE_MODE" as const, target, tracks };
}

export function createDefaultMidiSongWorkspace(target: KorgHardwareTarget) {
  const tracks: MidiSongTrackConfig[] = Array.from({ length: 16 }, (_, idx) => {
    const trackIndex = idx + 1;
    return {
      trackIndex,
      name: `Song Track ${trackIndex}`,
      midiChannel: trackIndex,
      outputPort: "KORG_PA_USB_MIDI_OUT_1",
      bankMsb: trackIndex === 10 ? 120 : 121,
      bankLsb: 0,
      programChange: 0,
    };
  });
  return { mode: "MIDI_SONG_MODE" as const, target, tracks };
}

export function generateAutoMarkers(
  sections: SongSectionBlueprint[],
  ppqn = 960,
  beatsPerBar = 4
) {
  const counters: Record<string, number> = {};
  const songMarkers: Array<{ tick: number; code: string; label: string; smfMeta06: string }> = [];
  const styleMarkers: Array<{ tick: number; styleCode: string; label: string }> = [];
  const fillTicks = beatsPerBar * ppqn;

  sections.forEach((sec, idx) => {
    counters[sec.type] = (counters[sec.type] ?? 0) + 1;
    const prefixMap: Record<SongSectionBlueprint["type"], string> = {
      INTRO: "INT",
      VERSE: "VRS",
      PRECHORUS: "PRC",
      CHORUS: "CHR",
      BRIDGE: "BRG",
      OUTRO: "END",
    };

    if (sec.autoFillBefore && sec.startTick >= fillTicks && idx > 0) {
      const fillCode = sec.variation === "B" ? "FIL-B" : "FIL-A";
      songMarkers.push({
        tick: sec.startTick - fillTicks,
        code: fillCode,
        label: `Auto Fill -> ${sec.title}`,
        smfMeta06: `${fillCode}: Fill`,
      });
      const styleFill = sec.styleElement === "V2" ? "F2" : sec.styleElement === "V3" ? "F3" : sec.styleElement === "V4" ? "F4" : "F1";
      styleMarkers.push({
        tick: sec.startTick - fillTicks,
        styleCode: styleFill,
        label: `Style Fill ${styleFill}`,
      });
    }

    const code = `${prefixMap[sec.type]}-${sec.variation ?? counters[sec.type]}`;
    songMarkers.push({
      tick: sec.startTick,
      code,
      label: sec.title,
      smfMeta06: `${code}: ${sec.title}`,
    });

    if (sec.styleElement) {
      const cv = sec.chordVariation ? `-${sec.chordVariation}` : "";
      styleMarkers.push({
        tick: sec.startTick,
        styleCode: `${sec.styleElement}${cv}`,
        label: `${sec.title} (${sec.styleElement}${cv})`,
      });
    }
  });

  return { songMarkers, styleMarkers };
}

export function routeExtendedToKorg(extendedTracks: DawExtendedTrackConfig[]) {
  if (extendedTracks.length > 64) {
    throw new Error("DAW Extended Mode maksimal 64 track internal.");
  }

  const styleRoutes = new Map<StyleChannel, DawExtendedTrackConfig[]>();
  const songRoutes = new Map<number, DawExtendedTrackConfig[]>();

  for (const track of extendedTracks) {
    if (track.route.mode === "STYLE_8") {
      const ch = track.route.styleChannel;
      if (ch < 9 || ch > 16) {
        throw new Error(`Channel ${ch} tidak valid untuk Style Mode KORG PA (wajib CH 9-16).`);
      }
      const list = styleRoutes.get(ch) ?? [];
      list.push(track);
      styleRoutes.set(ch, list);
    } else if (track.route.mode === "MIDI_SONG_16") {
      const idx = track.route.songTrackIndex;
      if (idx < 1 || idx > 16) {
        throw new Error(`Song Track ${idx} tidak valid untuk MIDI Song Mode KORG PA (wajib 1-16).`);
      }
      const list = songRoutes.get(idx) ?? [];
      list.push(track);
      songRoutes.set(idx, list);
    }
  }

  return { styleRoutes, songRoutes };
}
