#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
D='deploy/OMEPRASOUL - VST - GUNNSHOT/VST'; mkdir -p "$D" build
COMMON=(-std=c11 -O2 -fPIC -shared -fvisibility=hidden -ffreestanding -fno-stack-protector -fno-math-errno -fno-builtin -Wl,-z,defs)
clang "${COMMON[@]}" -o build/gunnshot-native.so src/gunnshot.c src/bank.S
clang --target=armv7-linux-gnueabihf -mcpu=cortex-a17 -mfpu=neon-vfpv4 -mfloat-abi=hard -fomit-frame-pointer "${COMMON[@]}" -nostdlib -fuse-ld=lld -Wl,-s -o "$D/gunnshot-arm32.so" src/gunnshot.c src/bank.S
clang --target=aarch64-linux-gnu -march=armv8-a "${COMMON[@]}" -nostdlib -fuse-ld=lld -Wl,-s -o "$D/gunnshot-arm64.so" src/gunnshot.c src/bank.S
file "$D/"*.so
