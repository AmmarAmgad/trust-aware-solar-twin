"""Shared contracts used by every component.

Stage 1 owners:
- Seat 1: message spec (topic, fields, canonical string order, HMAC-SHA256, sequence number,
  timestamp rule) and the shared signing library.
- Seat 7: KeyProvider interface; one key per device identity (main and reference never share a key).
- Seat 3: Sensor and Clock interfaces used by the virtual devices.

Real hardware replaces the simulated implementations in Stage 5 without changing these interfaces.
"""
