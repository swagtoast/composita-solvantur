# Questo file permette di lanciare il programma scrivendo
# "python -m metrica <sottocomando>" da terminale, invece di dover
# richiamare direttamente metrica/cli.py.
from metrica.cli import main

if __name__ == "__main__":
    main()
