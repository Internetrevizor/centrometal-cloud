"""PelTec and PelTec-lambda of the first generation (portal type "peltec"): error and warning codes.

From "Technical instructions using of REGULATION hot water boiler PelTec / PelTec-lambda", 4.0 History, pages 46-49.
A PelTec-lambda 36 (v2.87_30L) with a weak WiFi signal reported ``E36`` with the value "P6B351775": a letter and the
time on the controller's clock, in hexadecimal seconds.
"""

from __future__ import annotations

CODES = {
    "E1": "DHW sensor",
    "E2": "Buffer tank sensor (upper)",
    "E3": "Buffer tank sensor (lower)",
    "E4": "Flue gas sensor",
    "E5": "Outside temperature sensor",
    "E6": "Main flow sensor",
    "E7": "Return flow sensor",
    "E8": "Pellet supply tube temperature too high",
    "E9": "Boiler sensor",
    "E10": "Unknown boiler power",
    "E11": "Photocell",
    "E12": "Safety pressure switch",
    "E13": "Fan error",
    "E14": "Memory error",
    "E15": "Communication error with motherboard",
    "E16": "Communication error with sensor board",
    "E17": "Lambda probe error",
    "E18": "No flame in ignition phase",
    "E19": "Flame disappeared in working phase",
    "E20": "Flame disappeared (220 V)",
    "E21": "Grate cleaner error",
    "E22": "Fuel level",
    "E23": "Flame disappeared in ignition phase",
    "E24": "Flame disappeared in stabilisation phase",
    "E25": "Hydraulic crossover sensor",
    "E26": "Fuel sensor",
    "E27": "Communication error with CMNET",
    "E28": "Communication error with CMREG",
    "E29": "CM2K circuit sensor",
    "E30": "CM2K circuit corrector",
    "E31": "Pellet suction: the flap is not closed",
    "E32": "Pellet suction: no pellets in the big tank or room",
    "E33": "Pellet suction: the mole or feeder screw does not work",
    "E34": "Communication error with CMVAC",
    "E35": "Communication error with CM-GSM",
    "E36": "Communication error with WiFi",
    "W1": "Fuel level low",
    "W2": "No flame in ignition stage",
    "W5": "Factory settings loaded",
    "W6": "Low return temperature",
}


def code_name(parameter: str) -> str | None:
    """ "E36 Communication error with WiFi" for the parameter E36; None for one the manual does not list."""
    text = CODES.get(parameter)
    return f"{parameter} {text}" if text else None
