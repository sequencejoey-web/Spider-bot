# Termux boot connection

This installs the `pwrp` private connection command in Termux:Boot startup.

## Run Spider-bot with Internet search

From the Spider-bot repository, run:

```sh
./termux/run-with-search-key.sh
```

The script prompts for your Brave Search API key without echoing it or saving
it to shell history, then launches the app. Get the key from the Brave Search
API account portal. Keep the key private. Use `./Main` if you want to run the
app without Internet search.

1. Install Termux:Boot from the same source as Termux and open it once.
2. Ensure `pwrp` is installed and authenticated in Termux.
3. Store the private connection ID in a file outside the repository:

   ```sh
   mkdir -p "$HOME/.config/pwrp"
   umask 077
   printf '%s\n' 'YOUR_PRIVATE_CONNECTION_ID' > "$HOME/.config/pwrp/private-connect-id"
   chmod 600 "$HOME/.config/pwrp/private-connect-id"
   ```

4. Copy this `termux` directory onto the Android device, then run:

   ```sh
   sh termux/install-boot.sh
   ```

5. Disable battery optimization for Termux and Termux:Boot if Android delays or
   stops the connection after reboot.

The boot script reads the ID from `~/.config/pwrp/private-connect-id`, waits ten
seconds for startup networking, then connects to the `personal` workspace.

The connection command runs as the boot script's foreground process. Verify
that it stays running and reconnects as expected on the target device.
