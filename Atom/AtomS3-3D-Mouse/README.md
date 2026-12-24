# AtomS3 3D Mouse

Turns an M5Stack AtomS3 into a small USB 3D mouse using its 6-axis IMU.

| Do this | Get this |
|---|---|
| Tilt | Rotate |
| Hold the screen and tilt | Pan |
| Twist | Zoom |
| Click the screen | Set the current position as neutral |

## Status

First version. USB only. Bluetooth is not written yet. Not yet tested on
hardware or with 3DxWare. Movement directions may need flipping in
`src/motion.h`.

Needs an AtomS3 with an IMU (not the AtomS3 Lite).

## Build and flash

    pio run -t upload

Once this firmware is running there is no USB serial port. To flash again, hold
the reset button for about 2 seconds until the green light shows, then upload.
Press reset afterwards.

Or download `atoms3-3d-mouse-merged.bin` from the GitHub Actions run and write it
at address `0x0` with esptool.

Keep the device still for the first second after plugging it in, while the gyro
calibrates. Then install 3Dconnexion's 3DxWare on the computer.

## Test the motion logic on a PC

    cd test && g++ -std=c++17 -I../src test_motion.cpp && ./a.out

## A note on USB IDs

3DxWare only accepts 3Dconnexion vendor IDs, so this firmware borrows one by
default. That is for personal use only. Do not sell or distribute devices that
use it. Remove `-DUSE_3DCONNEXION_ID` in `platformio.ini` to turn it off.
