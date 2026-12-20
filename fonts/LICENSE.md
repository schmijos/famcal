Arial is not in the repository: its license only allows passing on Microsoft's original installer.
bin/setup downloads arial32.exe from the corefonts project (checksum as in the AUR package ttf-ms-fonts)
and unpacks Arial.TTF and Arialbd.TTF into fonts/arial/, which git ignores; bin/dev push copies them to the Pi.
