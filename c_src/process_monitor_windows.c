\
    #define _CRT_SECURE_NO_WARNINGS
    #include <windows.h>
    #include <psapi.h>
    #include <stdio.h>
    #include <tlhelp32.h>
    #include <string.h>

    // Exports:
    // int get_process_list(char *outbuf, int bufsize);
    // int kill_process(int pid);
    // The output format per line: pid|name|proc_time_ticks|rss_kb\n

    // Helper: convert FILETIME to uint64 (100-ns units)
    static unsigned long long filetime_to_ull(const FILETIME *ft) {
        ULARGE_INTEGER li;
        li.LowPart = ft->dwLowDateTime;
        li.HighPart = ft->dwHighDateTime;
        return li.QuadPart;
    }

    __declspec(dllexport) int get_process_list(char *outbuf, int bufsize) {
        if (!outbuf || bufsize <= 0) return -1;
        int written = 0;

        // Use CreateToolhelp32Snapshot to iterate processes
        HANDLE snap = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
        if (snap == INVALID_HANDLE_VALUE) return -1;

        PROCESSENTRY32 pe;
        pe.dwSize = sizeof(pe);
        if (!Process32First(snap, &pe)) {
            CloseHandle(snap);
            return -1;
        }
        do {
            DWORD pid = pe.th32ProcessID;
            char name[MAX_PATH];
            // process name in pe.szExeFile is already present
            strncpy(name, pe.szExeFile, MAX_PATH-1);
            name[MAX_PATH-1] = '\\0';

            // open process for query
            HANDLE ph = OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, FALSE, pid);
            unsigned long rss_kb = 0;
            unsigned long long proc_time_ticks = 0;
            if (ph) {
                PROCESS_MEMORY_COUNTERS pmc;
                if (GetProcessMemoryInfo(ph, &pmc, sizeof(pmc))) {
                    rss_kb = pmc.WorkingSetSize / 1024;
                }
                FILETIME createTime, exitTime, kernelTime, userTime;
                if (GetProcessTimes(ph, &createTime, &exitTime, &kernelTime, &userTime)) {
                    unsigned long long k = filetime_to_ull(&kernelTime);
                    unsigned long long u = filetime_to_ull(&userTime);
                    // k and u are in 100-ns units. Convert to "ticks" roughly by dividing by 100 (10,000 ns -> 100 ticks per ms)
                    proc_time_ticks = (k + u) / 100ULL;
                }
                CloseHandle(ph);
            }
            // write line
            int needed = _snprintf(NULL, 0, "%u|%s|%llu|%lu\n", pid, name, proc_time_ticks, rss_kb);
            if (written + needed + 1 >= bufsize) break;
            written += _snprintf(outbuf + written, bufsize - written, "%u|%s|%llu|%lu\n", pid, name, proc_time_ticks, rss_kb);
        } while (Process32Next(snap, &pe));

        CloseHandle(snap);
        return written;
    }

    __declspec(dllexport) int kill_process(int pid) {
        HANDLE ph = OpenProcess(PROCESS_TERMINATE, FALSE, pid);
        if (!ph) return -1;
        BOOL ok = TerminateProcess(ph, 1);
        CloseHandle(ph);
        return ok ? 0 : -1;
    }
