# hello_dance — MPX-Dog WASM Skill
# Convenience wrapper around mpx.

MPX_HOST ?= 192.168.2.1
SRC := src/hello_dance.c
WASM := build/hello_dance.wasm

.PHONY: build upload run publish clean

build:
	mpx move build $(SRC)

upload:
	mpx move upload $(WASM) --ip $(MPX_HOST)

run:
	mpx move run hello_dance.wasm --ip $(MPX_HOST)

publish:
	mpx publish .

clean:
	rm -f build/*.wasm
