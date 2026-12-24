# AtomS3 3D Mouse

Turns an M5Stack AtomS3 into a small USB 3D mouse using its 6-axis IMU.

The model follows your movement. It turns as you turn the device and stops
when you stop. The match is not exactly one to one: set the speed in 3DxWare.

| Do this | Get this |
|---|---|
| Tilt or twist | Rotate the model |
| Hold the screen and tilt | Pan |
| Hold the screen and twist | Zoom |
| Double-click the screen | Pause or resume |
| Triple-click the screen | Set the current angle as level |

## Printed ball and desk base

Files are in `print/`: a 60 mm ball that holds the AtomS3, and a 70 mm cup it
turns in. Print the ball flat top down, no supports, in PLA. The 3MF holds the
settings (set up for a Bambu P1S); the STL files do not.

Not yet printed. The cable slot and button notches are not checked against a
real AtomS3. The AtomS3 sits loosely and can fall out if the ball is turned
over. Use a thin, flexible USB cable. Have someone qualified check the design
before it is used.

## Printed left-hand handle

`print/atoms3-mouse-handle.3mf` (or `.stl`) holds the AtomS3 under your left
thumb, screen 60 degrees from flat, USB port facing down.
`atoms3-mouse-all.3mf` has the ball, base and handle together. No supports.
Use a straight USB-C plug with a body no bigger than 12 x 7 x 25 mm; the cable
runs down the handle and out of the foot. The port position is not confirmed
against a real AtomS3, and the handle may tip when stood on a desk. Not yet
printed. Have someone qualified check the design before it is used.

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

**Setting level (for the left-hand handle).** Hold it the way you use it and
click the screen three times. Keep still while it says "Keep still". The angle
is saved. For the ball, triple-click once with it sitting level.

Keep the device still for the first second after plugging it in, while the gyro
calibrates. Then install 3Dconnexion's 3DxWare on the computer.

## Test the motion logic on a PC

    cd test && g++ -std=c++17 -I../src test_motion.cpp && ./a.out

## A note on USB IDs

3DxWare only accepts 3Dconnexion vendor IDs, so this firmware borrows one by
default. That is for personal use only. Do not sell or distribute devices that
use it. Remove `-DUSE_3DCONNEXION_ID` in `platformio.ini` to turn it off.
