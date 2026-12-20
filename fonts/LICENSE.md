Verdana is not in the repository: its license only allows passing on Microsoft's original installer.
bin/setup downloads verdan32.exe from the corefonts project (checksum as in the AUR package ttf-ms-fonts)
and unpacks Verdana.TTF and Verdanab.TTF into fonts/verdana/, which git ignores; bin/dev push copies them to the Pi.
