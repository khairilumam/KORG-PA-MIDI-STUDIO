"""
Scaffold and inspection helper for korg_pa_github_release_kit.zip.

Note: Only metadata (file names and byte sizes) from the archive is available
in the conversation context, not the original file contents. This script
creates the directory structure and starter templates matching the archive entries.
"""

from pathlib import Path
import json

EXPECTED_ENTRIES = {
    "GITHUB_BUILD_GUIDE.md": 1611,
    ".gitignore": 57,
    "CMakeLists.txt": 262,
    "config/korg_pa_daw_setup.json": 10106,
    "src/korg_pa_engine.ts": 6292,
    "src/korg_pa_architecture.hpp": 2537,
    "src/main.cpp": 3037,
    ".github/workflows/build-windows.yml": 1407,
}

TEMPLATES = {
    "GITHUB_BUILD_GUIDE.md": "# Korg PA GitHub Build Guide\n\nAdd build and release instructions here.\n",
    ".gitignore": "build/\nnode_modules/\ndist/\n*.o\n*.obj\n",
    "CMakeLists.txt": """cmake_minimum_required(VERSION 3.16)
project(korg_pa_release VERSION 0.1.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

add_executable(korg_pa_app
    src/main.cpp
)
target_include_directories(korg_pa_app PRIVATE src)
""",
    "config/korg_pa_daw_setup.json": json.dumps(
        {
            "device": "Korg PA Series",
            "sample_rate": 48000,
            "buffer_size": 256,
            "midi": {"input": "", "output": ""},
        },
        indent=2,
    )
    + "\n",
    "src/korg_pa_engine.ts": """export interface KorgPaConfig {
  device: string;
  sampleRate: number;
  bufferSize: number;
}

export class KorgPaEngine {
  constructor(private readonly config: KorgPaConfig) {}

  init(): void {
    // Initialize engine state
  }
}
""",
    "src/korg_pa_architecture.hpp": """#pragma once

namespace korg_pa {

struct EngineConfig {
    int sample_rate{48000};
    int buffer_size{256};
};

}  // namespace korg_pa
""",
    "src/main.cpp": """#include <iostream>
#include "korg_pa_architecture.hpp"

int main() {
    korg_pa::EngineConfig cfg;
    std::cout << "Korg PA Engine ready (sample_rate=" << cfg.sample_rate << ")\n";
    return 0;
}
""",
    ".github/workflows/build-windows.yml": """name: Build Windows

on:
  push:
    branches: [ main ]
  pull_request:
    branches: [ main ]

jobs:
  build:
    runs-on: windows-latest
    steps:
      - uses: actions/checkout@v4
      - name: Configure CMake
        run: cmake -B build -A x64
      - name: Build
        run: cmake --build build --config Release
""",
}


def scaffold_kit(target_dir: Path = Path("korg_pa_release_kit")) -> None:
    """Create directories and starter files for the release kit."""
    for rel_path, content in TEMPLATES.items():
        file_path = target_dir / rel_path
        file_path.parent.mkdir(parents=True, exist_ok=True)
        if not file_path.exists():
            file_path.write_text(content, encoding="utf-8")
    print(f"Scaffolded {len(TEMPLATES)} files into '{target_dir}'.")


if __name__ == "__main__":
    scaffold_kit()
