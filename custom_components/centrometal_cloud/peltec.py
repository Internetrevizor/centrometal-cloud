"""PelTec and PelTec-lambda of the first generation (portal type "peltec"): error and warning codes.

From "Technical instructions using of REGULATION hot water boiler PelTec / PelTec-lambda", 4.0 History, pages 46-49.
A PelTec-lambda 36 (v2.87_30L) with a weak WiFi signal reported ``E36`` with the value "P6B351775": a letter and the
time on the controller's clock, in hexadecimal seconds.

The names below come from three days of that boiler's history, eight burns, in the hydraulic configuration "4. BUF":

* ``B_REO`` is on for seven seconds while the burner grate moves from 0 to +100 and ``B_REC`` while it moves back,
  in the grate cleaning (C0) and nowhere else; ``B_bup`` is 1 except while the grate is between its two ends. On a
  PelTec II the same three are the DHW recirculation and the buffer's heat request: this boiler has neither;
* ``B_MPO`` and ``B_MPC`` are short pulses: after one of ``B_MPO`` alone the mixing valve position went up 46 times
  and down 8, after one of ``B_MPC`` alone down 90 times and up once;
* ``B_Out1`` is a hexadecimal mask ("a2", "100a"), not an on/off value;
* ``B_misP`` is the mixing valve position, 0 to 100, with 200.1 for forty seconds at each start from OFF.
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


NAMES = {
    "B_REO": "Burner Grate Opening",
    "B_REC": "Burner Grate Closing",
    "B_bup": "Burner Grate At Rest",
    "B_MPO": "Mixing Valve Opening",
    "B_MPC": "Mixing Valve Closing",
    "B_Out1": "Output Bitmask",
}


def code_name(parameter: str) -> str | None:
    """ "E36 Communication error with WiFi" for the parameter E36; None for one the manual does not list."""
    text = CODES.get(parameter)
    return f"{parameter} {text}" if text else None
