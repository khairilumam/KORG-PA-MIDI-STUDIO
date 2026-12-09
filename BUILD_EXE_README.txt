PAKET BUILD WINDOWS - KORG PA MIDI STUDIO v1.0

Tujuan
Membangun dua file Windows: KORG_PA_MIDI_Studio.exe (aplikasi mandiri) dan
KORG_PA_MIDI_Studio_Setup.exe (installer dengan opsi shortcut Desktop).

PENTING
Paket ini adalah sumber dan konfigurasi build. File EXE belum dibangun di sini.
Build dilakukan otomatis oleh GitHub Actions pada mesin Windows cloud. Python
hanya dipakai di mesin build tersebut; komputer Windows tujuan tidak perlu Python.

CARA MENDAPATKAN EXE DAN SETUP
1. Masuk ke github.com dan buat repository baru, misalnya korg-pa-midi-studio.
2. Ekstrak ZIP ini di komputer. Unggah seluruh ISI folder proyek ke repository,
   termasuk folder .github/workflows (pastikan file workflow ikut terunggah).
3. Buka tab Actions di repository. Jika diminta, aktifkan GitHub Actions.
4. Pilih workflow 'Build KORG PA MIDI Studio for Windows', lalu klik Run workflow.
5. Tunggu sampai proses berstatus hijau/success.
6. Buka hasil workflow tersebut. Pada bagian Artifacts unduh
   'KORG_PA_MIDI_Studio-Windows-x64' lalu ekstrak ZIP artifact itu.
7. Jalankan KORG_PA_MIDI_Studio_Setup.exe untuk memasang aplikasi, atau
   jalankan KORG_PA_MIDI_Studio.exe langsung.

CATATAN FITUR DAN PENGUJIAN
- USB MIDI membutuhkan driver KORG USB-MIDI yang sesuai pada Windows.
- STY Reader saat ini hanya pemeriksa biner read-only, bukan decoder penuh format
  native KORG; ekspor native .STY belum tersedia.
- Style Planner menyimpan rencana Style dalam JSON, bukan file .STY native.
- Build berhasil tidak otomatis membuktikan semua fungsi MIDI bekerja pada semua
  model PA. Uji koneksi dengan keyboard dan driver yang digunakan.
