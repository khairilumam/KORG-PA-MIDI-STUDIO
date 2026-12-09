#include <iostream>
#include <string>
#include <vector>
#include "korg_pa_architecture.hpp"

using namespace korg_pa_daw;

static void printStyleMode(const StyleModeState& style) {
    std::cout << "=== [STYLE MODE] KORG PA (" << style.profile.osVersion << ") - 8 Track ===\n";
    for (const auto& t : style.tracks) {
        std::cout << "  CH " << static_cast<int>(t.midiChannel)
                  << " | " << t.name
                  << " | Bank MSB/LSB: " << static_cast<int>(t.bankMsb) << "/" << static_cast<int>(t.bankLsb)
                  << " | PC: " << static_cast<int>(t.programChange) << "\n";
    }
}

static void printMidiSongMode(const MidiSongModeState& song) {
    std::cout << "\n=== [MIDI SONG MODE] 16 Track Independen ===\n";
    for (const auto& t : song.tracks) {
        std::cout << "  Track " << static_cast<int>(t.trackIndex)
                  << " -> MIDI Ch " << static_cast<int>(t.midiChannel)
                  << " | Out: " << t.outputPort
                  << " | PC: " << static_cast<int>(t.programChange) << "\n";
    }
}

static void printDawExtendedMode(const DawExtendedModeState& ext) {
    std::cout << "\n=== [DAW EXTENDED MODE] Max 64 Track Internal (No Direct 64-Ch KORG Send) ===\n";
    for (const auto& t : ext.tracks) {
        std::string routeDesc = "INTERNAL_ONLY";
        if (t.route.targetType == ExtendedTargetType::Style8) {
            routeDesc = "STYLE_8 -> CH " + std::to_string(static_cast<int>(t.route.targetSlot));
        } else if (t.route.targetType == ExtendedTargetType::MidiSong16) {
            routeDesc = "MIDI_SONG_16 -> Track " + std::to_string(static_cast<int>(t.route.targetSlot));
        }
        std::cout << "  ExtTrack #" << static_cast<int>(t.internalId)
                  << " (" << t.name << ") => " << routeDesc << "\n";
    }
}

int main() {
    HardwareProfile profile{KorgModel::Pa4X, "3.1.0"};

    StyleModeState styleState;
    styleState.profile = profile;

    MidiSongModeState songState;
    songState.profile = profile;
    for (int i = 0; i < 16; ++i) {
        songState.tracks[i] = MidiSongTrack{
            static_cast<uint8_t>(i + 1),
            static_cast<uint8_t>(i + 1),
            "Song Track " + std::to_string(i + 1),
            "KORG_PA_USB_MIDI_OUT_1",
            static_cast<uint8_t>((i + 1 == 10) ? 120 : 121),
            0,
            0,
            false,
            false
        };
    }

    DawExtendedModeState extState;
    extState.profile = profile;
    extState.tracks = {
        DawExtendedTrack{1, "Internal Kick Layer", {ExtendedTargetType::Style8, 9}},
        DawExtendedTrack{2, "Internal Bass Synth", {ExtendedTargetType::Style8, 11}},
        DawExtendedTrack{3, "Lead Brass Layer", {ExtendedTargetType::MidiSong16, 1}},
        DawExtendedTrack{4, "Scratch Pad", {ExtendedTargetType::InternalOnly, 0}}
    };

    printStyleMode(styleState);
    printMidiSongMode(songState);
    printDawExtendedMode(extState);

    std::cout << "\nKorgPaDawStudio initialized successfully.\n";
    return 0;
}
