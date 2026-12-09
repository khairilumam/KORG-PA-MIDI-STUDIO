#pragma once
#include <array>
#include <cstdint>
#include <string>
#include <vector>

namespace korg_pa_daw {

enum class KorgModel { Pa300, Pa600, Pa700, Pa900, Pa1000, Pa4X, Pa5X };

struct HardwareProfile {
    KorgModel model = KorgModel::Pa4X;
    std::string osVersion = "3.1.0";
};

// STYLE MODE: Tepat 8 Track (MIDI Channel 9..16)
enum class StyleTrackRole : uint8_t {
    Drum = 9,
    Percussion = 10,
    Bass = 11,
    Acc1 = 12,
    Acc2 = 13,
    Acc3 = 14,
    Acc4 = 15,
    Acc5 = 16
};

struct StyleTrack {
    uint8_t midiChannel; // Terkunci 9..16
    StyleTrackRole role;
    std::string name;
    uint8_t bankMsb = 121;
    uint8_t bankLsb = 0;
    uint8_t programChange = 0;
    bool mute = false;
    bool solo = false;
};

struct StyleModeState {
    HardwareProfile profile;
    std::array<StyleTrack, 8> tracks{{
        {9,  StyleTrackRole::Drum,       "Drum",       120, 0, 0,  false, false},
        {10, StyleTrackRole::Percussion, "Percussion", 120, 0, 48, false, false},
        {11, StyleTrackRole::Bass,       "Bass",       121, 2, 33, false, false},
        {12, StyleTrackRole::Acc1,       "Acc 1",      121, 1, 0,  false, false},
        {13, StyleTrackRole::Acc2,       "Acc 2",      121, 4, 25, false, false},
        {14, StyleTrackRole::Acc3,       "Acc 3",      121, 3, 48, false, false},
        {15, StyleTrackRole::Acc4,       "Acc 4",      121, 1, 89, false, false},
        {16, StyleTrackRole::Acc5,       "Acc 5",      121, 2, 61, false, false}
    }};
};

// MIDI SONG MODE: 16 Track Independen (Track 1..16)
struct MidiSongTrack {
    uint8_t trackIndex;   // 1..16
    uint8_t midiChannel;  // 1..16
    std::string name;
    std::string outputPort;
    uint8_t bankMsb = 121;
    uint8_t bankLsb = 0;
    uint8_t programChange = 0;
    bool mute = false;
    bool solo = false;
};

struct MidiSongModeState {
    HardwareProfile profile;
    std::array<MidiSongTrack, 16> tracks;
};

// DAW EXTENDED MODE: Hingga 64 Track Internal (Wajib di-route ke 8 Style / 16 Song sebelum ke KORG)
enum class ExtendedTargetType { InternalOnly, Style8, MidiSong16 };

struct ExtendedRoute {
    ExtendedTargetType targetType = ExtendedTargetType::InternalOnly;
    uint8_t targetSlot = 0; // 9..16 untuk Style8, 1..16 untuk MidiSong16
};

struct DawExtendedTrack {
    uint8_t internalId; // 1..64
    std::string name;
    ExtendedRoute route;
};

struct DawExtendedModeState {
    HardwareProfile profile;
    std::vector<DawExtendedTrack> tracks; // Maksimal 64
};

} // namespace korg_pa_daw
