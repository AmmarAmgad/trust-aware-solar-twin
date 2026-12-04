"""Shared contracts used by every component.

- Message format v1 and signing (contract C1): drafted in P0.3, built in P1.1.
- KeyProvider (C2): one key per device identity, main and reference never share; built in P1.2.
- Sensor and Clock (C3): defined in P0.7, built in P1.2.

Real hardware replaces the simulated implementations in P6 without changing these interfaces.
"""
