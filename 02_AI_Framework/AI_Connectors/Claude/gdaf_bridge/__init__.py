"""GDAF Claude Manual Bridge (P3 minimal).

Human-in-the-loop adapter: prepares prompt packages for the user to send to
Claude Free manually, and safely intakes the pasted result into quarantine.
It never contacts claude.ai and never writes into the main project.
Python standard library only (3.11+).
"""
__version__ = "0.1.0"
