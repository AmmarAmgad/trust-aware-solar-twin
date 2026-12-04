"""Gateway pipeline: Verifier and quarantine, digital twin, CUSUM, reference witness, diagnosis,
trust score, autonomous response and decisions.

Built across P1 (Verifier, twin), P2 (quarantine, reference check, CUSUM), P3 (features,
classifier, uncertainty, XAI, trust, response, soiling forecast) and P4 (cleaning and energy).
Never reads labels/.
"""
