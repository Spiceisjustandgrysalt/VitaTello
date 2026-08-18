Any advice is extremely appreciated!

VitaTello
=================
![Logo](https://user-images.githubusercontent.com/28653965/109829663-08a85c00-7c3e-11eb-8789-47c1145680da.png)
 
 What does this do?
===================
 
  This is meant to become a remote control app for PS Vita.
  It currently can fly Tello using analog sticks, takeoff(X), land(O) and turn off the engines in case of emergency (△).
  You can also change speed to 5m/s (SELECT) and 10m/s (START - default).
  UDP communication is based on psxdev's [debugnet](https://github.com/psxdev/debugnet).
  
Testing without a drone
===================

  `tools/fake_tello.py` pretends to be a Tello: it answers commands on UDP 8889
  and streams state packets to UDP 8890, so the control and (upcoming) telemetry
  code can be worked on without a drone in the room.

```
python3 tools/fake_tello.py     # -v also logs every rc packet
```

  By default the app talks to a real Tello at 192.168.10.1. Point it somewhere
  else at build time instead of editing the source:

```
cmake -DTELLO_IP=127.0.0.1 -DTELLO_PORT=8889 ..
```

## In Vita3K

  [Vita3K](https://vita3k.org/) runs this well enough to be useful. Everything
  debugnet needs is really implemented there rather than stubbed - `sceNetInit`,
  `sceNetSocket`, `sceNetConnect`, `sceNetSend`, and also `sceNetBind` and
  `sceNetRecvfrom` for the telemetry work - all of it on top of the host's own
  sockets. So build with `-DTELLO_IP=127.0.0.1`, start the fake Tello on the same
  machine, and the whole loop can be debugged on a PC.

  Because those are host sockets, a PC joined to a real Tello's access point
  should be able to fly it from inside the emulator as well, with no override
  needed. That has not been tried yet - test it somewhere with plenty of space.

  What the emulator will *not* tell you:

  - **Latency.** How quickly commands actually reach the drone is a hardware and
    protocol question; emulator timings say nothing about it.
  - **Stick feel.** A desktop gamepad has a different response curve to the Vita's
    sticks, so `stickDeadzone` and `stickMultiplier` still need tuning on hardware.
  - **WiFi signal.** `sceNetCtlInetGetInfo` only implements a handful of info
    codes in Vita3K; the IP address is one of them, RSSI and SSID are not.
    Battery and the rest of the telemetry arrive over UDP, so those are fine.
  - **Video.** Video decode is emulated but diverges from hardware in accuracy and
    speed, so a working stream in Vita3K would not prove much.

## TO DO:
### High priority:
  - [ ] add debugScreen to help further development
  - [ ] receive telemetry from Tello, most importantly battery and WiFi signal
     - [ ] strip down current library and understand it better
     - [ ] create another app to experiment with UDP - [Vita UDP Playground](https://github.com/JacekJagosz/VitaUDPPlayground)
     - [ ] create (or hopefully find a suitable library) a UDP server on Vita - ~~transfer to [ENet](https://github.com/cgutman/enet/tree/master)~~ - turns out Enet uses custom protocol
  - [ ] figure out a way to display video stream (FFMPEG and SDL?)
  - [ ] add sport (high speed) mode - transfer to [Low-Level protocol](https://tellopilots.com/wiki/protocol/)
  - [ ] replace arbitrary delays when sending commands with something better
  - [ ] save photos and videos
### Low prioroty:
  - [x] ~~add pictures for LiveArea~~
  - [ ] add a config file or settings so you can change e.g. deadzone without recompiling
  - [ ] add Mode 1 controll scheme
  
  More to come! (hopefully)
