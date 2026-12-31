#!/bin/sh
# Add the printer to CUPS and share it on the local network (AirPrint).
#   sudo sh install.sh PICO_ADDRESS PRINTER_NAME DRIVER
# Find DRIVER with: lpinfo -m | grep -i "your model"
set -eu
[ $# -eq 3 ] || { sed -n '2,4p' "$0"; exit 1; }
[ "$(id -u)" -eq 0 ] || { echo "Run it with sudo."; exit 1; }
here=$(cd "$(dirname "$0")" && pwd)
token_file=/etc/cups/picoprint-token

if [ ! -s "$token_file" ]; then
  printf 'PRINT_TOKEN from settings.toml: '
  read -r token
  [ -n "$token" ] || { echo "The token is empty."; exit 1; }
  (umask 077; printf '%s\n' "$token" > "$token_file")
fi

# mode 0700: CUPS runs the backend as root, so it can read the token
install -m 0700 -o root -g root "$here/picoprint" "$(cups-config --serverbin 2>/dev/null || echo /usr/lib/cups)/backend/picoprint"

# if the printer is off or out of paper, try again every minute for an hour
cupsctl --share-printers JobRetryInterval=60 JobRetryLimit=60
lpadmin -p "$2" -E -v "picoprint://$1/" -m "$3" -o printer-is-shared=true -o printer-error-policy=retry-job
echo "Done. Try it with: lp -d $2 file.pdf"
