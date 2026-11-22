# The firmware on the host.  `make` builds and runs the tests, every time:
#   test_board     which board, from R21 and GP29's divider (src/board_id.c): every
#                  assigned and reserved ID across resistor, pull and ADC tolerances,
#                  rev A's bare pin, the faults; and the saved settings' frozen layout
#   test_prologix  the "++" layer and the bus engine against a simulated instrument
#   test_usbtmc    the USBTMC front end the same way, this side playing the USB host; then
#                  again with each of four mistakes built in, which it must catch
#   test_wire      the board's pin layer too, against the transceivers' function
#                  tables: no two drivers on one wire, nothing into unpowered chips;
#                  and again as GPiBridge Lite (`test_wire lite`), its pins the bus:
#                  never driven high, nothing asserted off the bus; their recordings
#                  of the bus are then read by sigrok's own IEEE-488 decoder
#                  (sigrok_check.py; skipped without sigrok-cli)
# and builds sim_board, the firmware behind a pseudo-terminal, which the
# bring-up scripts' own tests run against (pytest ../../bringup), and which
# compat_check.py gives to other people's Prologix code: PyVISA (pyvisa-py), PyMeasure
# and prologix-gpib-async (skipped without them; `make compat-venv` once puts them in
# .venv here).
CFLAGS = -std=c11 -D_GNU_SOURCE -Wall -Wextra -Wno-unused-parameter -g -I../src -fsanitize=address,undefined
HEADERS = ../src/*.h sim_bus.h wire_model.h
PROTOCOL = ../src/gpib.c ../src/prologix.c ../src/bringup.c
TMC = $(PROTOCOL) ../src/usbtmc.c
BOARD = ../src/gpib.c ../src/hal_rp2350.c ../src/board_id.c ../src/bringup.c ../src/capture.c sim_bus.c wire_model.c

all: run_board run_prologix run_usbtmc run_wire sim_board run_compat

test_board: ../src/board_id.c test_board.c ../src/board_id.h ../src/prologix.h
	$(CC) $(CFLAGS) -o $@ ../src/board_id.c test_board.c -lm

test_prologix: $(PROTOCOL) sim_bus.c test_prologix.c $(HEADERS)
	$(CC) $(CFLAGS) -o $@ $(PROTOCOL) sim_bus.c test_prologix.c

test_usbtmc: $(TMC) sim_bus.c test_usbtmc.c $(HEADERS)
	$(CC) $(CFLAGS) -O1 -o $@ $(TMC) sim_bus.c test_usbtmc.c

test_wire: $(BOARD) test_wire.c $(HEADERS) stubs/*/*.h
	$(CC) $(CFLAGS) -DSIM_NO_HAL -Istubs -o $@ $(BOARD) test_wire.c -lm

sim_board: $(BOARD) ../src/prologix.c sim_board.c $(HEADERS) stubs/*/*.h
	$(CC) $(CFLAGS) -O1 -DSIM_NO_HAL -Istubs -o $@ $(BOARD) ../src/prologix.c sim_board.c -lm

run_board: test_board
	./test_board

run_prologix: test_prologix
	./test_prologix

run_usbtmc: test_usbtmc
	./test_usbtmc

run_wire: test_wire
	mkdir -p out
	./test_wire
	./test_wire lite
	./test_wire no_r21
	./test_wire revb
	./test_wire revb_lite
	./test_wire future
	./test_wire id_conflict
	python3 sigrok_check.py

run_compat: sim_board
	mkdir -p out
	python3 compat_check.py

# On demand, not in the default run: EZGPIB and KE5FX's toolkit under Wine against a copy of
# sim_board (wine/README.md: what it needs, and what it cannot show)
wine-check: sim_board
	python3 wine/wine_check.py

compat-venv:
	python3 -m venv .venv
	.venv/bin/pip install -q pyserial pyvisa pyvisa-py pymeasure prologix-gpib-async

clean:
	rm -rf test_board test_prologix test_usbtmc test_wire sim_board out
.PHONY: all wine-check run_board run_prologix run_usbtmc run_wire run_compat compat-venv clean
