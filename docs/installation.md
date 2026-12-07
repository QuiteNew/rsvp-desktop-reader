# Installation

This page is for running the app from its source code. If you only want to use
it, you do not need any of this: install it from the
[Microsoft Store](https://apps.microsoft.com/detail/9N9FZHBCPF0G?hl=en-us&gl=US&ocid=pdpshare) on Windows,
or download a build from the
[Releases page](https://github.com/QuiteNew/rsvp-desktop-reader/releases), which
needs no Python.

Running from source requires Python 3.10 or newer.

```bash
git clone https://github.com/QuiteNew/rsvp-desktop-reader.git
cd rsvp-desktop-reader
```

## Windows

```bash
python -m venv venv
venv\Scripts\activate

python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## macOS

Homebrew's Python doesn't bundle `tkinter` - it needs the separate `python-tk`
formula, installed alongside Python itself:

```bash
brew install python@3.13 python-tk@3.13

/opt/homebrew/bin/python3.13 -m venv venv
source venv/bin/activate

python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Creating the virtual environment with the full interpreter path (rather than a
bare `python -m venv venv`) makes sure it's built from the Python you just
installed `tkinter` for, even if you have more than one Python on your Mac.

## Linux

Most distributions split Tkinter out of the base Python package too, so it
needs installing separately, before creating the virtual environment:

```bash
# Debian / Ubuntu
sudo apt install python3-tk

# Fedora
sudo dnf install python3-tkinter

# Arch
sudo pacman -S tk
```

```bash
python3 -m venv venv
source venv/bin/activate

python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## Verify it worked

```bash
python -c "import tkinter; print('Tk:', tkinter.TkVersion)"
python -c "import customtkinter; print('CustomTkinter:', customtkinter.__version__)"
python -c "import cryptography; print('cryptography:', cryptography.__version__)"
```

All three commands should print a version number with no errors. If the second
or third one fails, check that `pip` and `python` point at the same
interpreter - `python -m pip install ...` (rather than a bare `pip install ...`)
keeps them in sync.

`cryptography`, which `requirements.txt` installs together with its helpers
`cffi` and `pycparser`, is what lets the app import PDFs that are encrypted only
to stop printing or editing, a common case for files from Word or Acrobat.
Without it those PDFs are reported as password-protected, and some of the tests
fail.

The fonts the app uses (Fredoka and Quicksand, plus OpenDyslexic if you turn on
the font switch in Settings) are already bundled in `assets/fonts/` and
committed to this repo, so there's nothing extra to download. On Windows the
app registers them itself, just for this app, when it launches. On macOS and
Linux it can't, so it uses whichever of these fonts are installed on your
system and draws the text in a stand-in font for any it can't find. The app
works either way, it only looks different. If you want the intended look, or
want the OpenDyslexic switch to do anything, install the font files from
`assets/fonts/` on your system.

Then run it:

```bash
python main.py
```