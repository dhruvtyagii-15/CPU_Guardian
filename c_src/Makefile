# MinGW-w64 Makefile example (build procmon.dll)
CC = x86_64-w64-mingw32-gcc
CFLAGS = -O2 -shared -Wall -Wl,--add-stdcall-alias
LDFLAGS = -lpsapi
SRC = process_monitor_windows.c
TARGET = procmon.dll

all:
	$(CC) $(CFLAGS) -o $(TARGET) $(SRC) $(LDFLAGS)

clean:
	rm -f $(TARGET)
