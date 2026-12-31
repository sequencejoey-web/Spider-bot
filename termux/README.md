# Termux boot connection

This installs the `pwrp` private connection command in Termux:Boot startup.

1. Install Termux:Boot from the same source as Termux and open it once.
2. Ensure `pwrp` is installed and authenticated in Termux.
3. Copy this `termux` directory onto the Android device, then run:

   ```sh
   bash termux/install-and-run.sh
   ```

   If there is no saved ID, the script prompts for it without echoing and saves
   it in a private config file outside the repository. The script requires
   `pwrp` to already be installed and authenticated in Termux.

4. Disable battery optimization for Termux and Termux:Boot if Android delays or
   stops the connection after reboot.

The boot script reads the ID from `~/.config/pwrp/private-connect-id`, waits ten
seconds for startup networking, then connects to the `personal` workspace.

The installer installs the boot script and starts the connection immediately.
The connection command runs as the boot script's foreground process after
reboot. Verify that it stays running and reconnects as expected on the target
device.
