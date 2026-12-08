"""ROGMINAL graphical client. Run with Python 3.11 or newer."""
import os
os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT', '1')

if __name__ == '__main__':
    from rogminal.app import main
    main()
