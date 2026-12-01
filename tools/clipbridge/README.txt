Deskflow clipboard bridge (KDE Wayland clipboard workaround)
============================================================

Why
---
KDE Plasma 6.6.7 ships xdg-desktop-portal-kde with InputCapture v1 only.
v1 does not support the portal Clipboard interface, so deskflow receives
remote clipboard data fine but cannot publish it to the Wayland selection
(SetSelection returns "Invalid session"). This bridge bypasses the portal:

    deskflow-core --Unix socket--> clipbridge.py --wl-copy--> Wayland selection

Files
-----
  clipbridge.py   Python bridge, listens on /run/user/1000/deskflow-clip.sock
                  and runs wl-copy for each received JSON message.
  clipbridge.log  Runtime log.

Deploy (user systemd, no root needed)
--------------------------------------
  systemd-run --user --unit=deskflow-clipbridge \
    --setenv=WAYLAND_DISPLAY=wayland-0 \
    --setenv=XDG_RUNTIME_DIR=/run/user/1000 \
    python3 /mnt/tools/tools/deskflow-clipbridge/clipbridge.py

Verify
------
  systemctl --user status deskflow-clipbridge
  ls -l /run/user/1000/deskflow-clip.sock
  tail -f /mnt/tools/tools/deskflow-clipbridge/clipbridge.log

Stop / rollback
---------------
  systemctl --user stop deskflow-clipbridge
  Deskflow without the bridge still does keyboard/mouse sharing; only
  clipboard sync back to this host stops working.

Note
----
deskflow-core was patched (DESKFLOW-CLIP-DUMP markers) to push received
clipboard text to the socket. Patch details in
/mnt/tools/tools/backup/clipboard-fix-revert.txt.
