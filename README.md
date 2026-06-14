# CPU Guardian — Smart Task Manager (Windows)

**Overview**
Windows version of CPU Guardian. Low-level process scanning and termination is implemented in C using Windows APIs and exposed to Python using `ctypes`. The GUI and AI remain in Python (PyQt5 + scikit-learn).

**Important**
- This version targets **Windows** and requires a C compiler that can build a DLL (MinGW-w64 recommended).
- Build the C DLL before running the Python app.

**Build with MinGW-w64 (example)**
1. Install MinGW-w64 and ensure `gcc` is on PATH.
2. Open a MinGW shell (or use MSYS2) then run:
   ```bash
   cd c_src
   make
   ```
   This attempts to build `procmon.dll`.

**Build with MSVC (Visual Studio)**
- You can build the DLL using Visual Studio; the code is plain Win32 API and should compile in MSVC. Create a DLL project and compile `process_monitor_windows.c`.

**Run**
1. Create Python venv and install deps:
   ```powershell
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt
   ```
2. Ensure `procmon.dll` is in `c_src\` (or next to `py\monitor.py`), then:
   ```powershell
   python py\app.py
   ```

**Notes**
- The C DLL exposes `int get_process_list(char *outbuf, int bufsize)` and `int kill_process(int pid)` with the same textual format used in the Linux version: `pid|name|proc_time_ticks|rss_kb\n`.
- `proc_time_ticks` is the sum of user+kernel times in 100-ns units divided by 100 (to approximate ticks) so the Python side can compute deltas similarly.
