# The firmware on the host.  `make` builds and runs both tests, every time:
#   test_prologix  the "++" layer and the bus engine against a simulated instrument
#   test_wire      the board's pin layer too, against the transceivers' function
#                  tables: no two drivers on one wire, nothing into unpowered chips;
#                  and again as GPiBridge Lite (`test_wire lite`), its pins the bus:
#                  never driven high, nothing asserted off the bus; their recordings
#                  of the bus are then read by sigrok's own IEEE-488 decoder
#                  (sigrok_check.py; skipped without sigrok-cli)
# and builds sim_board, the firmware behind a pseudo-terminal, which the
# bring-up scripts' own tests run against (pytest ../../bringup), and which
# compat_check.py gives to other people's Prologix code: PyVISA (pyvisa-py) and
# PyMeasure (skipped without them; `make compat-venv` once puts them in .venv here).
CFLAGS = -std=c11 -D_GNU_SOURCE -Wall -Wextra -Wno-unused-parameter -g -I../src -fsanitize=address,undefined
HEADERS = ../src/*.h sim_bus.h wire_model.h
PROTOCOL = ../src/gpib.c ../src/prologix.c ../src/bringup.c
BOARD = ../src/gpib.c ../src/hal_rp2350.c ../src/bringup.c ../src/capture.c sim_bus.c wire_model.c

all: run_prologix run_wire sim_board run_compat

test_prologix: $(PROTOCOL) sim_bus.c test_prologix.c $(HEADERS)
	$(CC) $(CFLAGS) -o $@ $(PROTOCOL) sim_bus.c test_prologix.c

test_wire: $(BOARD) test_wire.c $(HEADERS) stubs/*/*.h
	$(CC) $(CFLAGS) -DSIM_NO_HAL -Istubs -o $@ $(BOARD) test_wire.c

sim_board: $(BOARD) ../src/prologix.c sim_board.c $(HEADERS) stubs/*/*.h
	$(CC) $(CFLAGS) -O1 -DSIM_NO_HAL -Istubs -o $@ $(BOARD) ../src/prologix.c sim_board.c

run_prologix: test_prologix
	./test_prologix

run_wire: test_wire
	mkdir -p out
	./test_wire
	./test_wire lite
	./test_wire no_r21
	python3 sigrok_check.py

run_compat: sim_board
	mkdir -p out
	python3 compat_check.py

compat-venv:
	python3 -m venv .venv
	.venv/bin/pip install -q pyserial pyvisa pyvisa-py pymeasure

clean:
	rm -rf test_prologix test_wire sim_board out
.PHONY: all run_prologix run_wire run_compat compat-venv clean
