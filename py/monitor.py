import ctypes
import os
import sys

# Try locate DLL: first look for Windows DLL, then fallback to Linux SO if present
base = os.path.dirname(__file__)
win_dll = os.path.join(base, "..", "c_src", "procmon.dll")
linux_so = os.path.join(base, "..", "c_src", "libprocmon.so")
lib_path = None
if os.path.exists(win_dll) and sys.platform.startswith('win'):
    lib_path = win_dll
elif os.path.exists(linux_so):
    lib_path = linux_so
else:
    raise FileNotFoundError("No backend library found. Build procmon.dll (Windows) or libprocmon.so (Linux) in c_src/")

lib = ctypes.CDLL(lib_path)

lib.get_process_list.argtypes = [ctypes.c_char_p, ctypes.c_int]
lib.get_process_list.restype = ctypes.c_int
lib.kill_process.argtypes = [ctypes.c_int]
lib.kill_process.restype = ctypes.c_int

def get_process_list():
    size = 8 * 1024 * 1024
    buf = ctypes.create_string_buffer(size)
    ret = lib.get_process_list(buf, size)
    if ret <= 0:
        return []
    data = buf.value.decode('utf-8', errors='ignore')
    lines = [line for line in data.splitlines() if line.strip()]
    procs = []
    for line in lines:
        parts = line.split('|')
        if len(parts) != 4: continue
        try:
            pid = int(parts[0])
            comm = parts[1]
            proc_time = int(parts[2])
            rss_kb = int(parts[3])
        except:
            continue
        procs.append({
            'pid': pid,
            'name': comm,
            'proc_time': proc_time,
            'rss_kb': rss_kb
        })
    return procs

def kill(pid):
    return lib.kill_process(pid) == 0
