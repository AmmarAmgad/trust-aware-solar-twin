"""Virtual ESP32 devices: read simulated sensors, sign, buffer and publish over MQTT (task P1.4).

Two identities per site from day one: the main panel device and the reference panel device, each
with its own KeyProvider instance and topic scope.
"""
