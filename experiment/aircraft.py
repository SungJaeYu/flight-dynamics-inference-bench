"""Conservative model-family scoring. Unmapped answers count as misses, never as matches."""

import re, unicodedata

# Fixed table based only on the 30 simulator labels. Do not use expected target to select free-text matches.
FAMILIES = {
    "Cessna 172P": r"(?:cessna|c)\s*172[a-z0-9]*|skyhawk",
    "Cessna 310": r"(?:cessna|c)\s*310[a-z0-9]*",
    "Boeing 737": r"(?:boeing|b)?\s*73(?:7[a-z0-9]*|[6789]|ng|h|w)|b38m",
    "F-16A": r"f\s*16[a-z0-9]*|fighting falcon",
    "F-15": r"f\s*15[a-z0-9]*",
    "F-4N": r"f\s*4[a-z]*|phantom ii",
    "T-38": r"t\s*38[a-z]*|talon",
    "A-4": r"a\s*4[a-z]*|skyhawk ii jet",
    "F-80C": r"f\s*80[a-z]*|p\s*80[a-z]*|shooting star",
    "F-104C": r"f\s*104[a-z]*|starfighter",
    "T-37": r"t\s*37[a-z]*",
    "Boeing 787-8": r"(?:boeing|b)?\s*78(?:7[a-z0-9]*|8|9|x)|dreamliner",
    "Airbus A320": r"(?:airbus\s*)?a\s*320[a-z0-9]*|a20n",
    "Boeing 747-400": r"(?:boeing|b)?\s*74(?:7[a-z0-9]*|4|8)",
    "Boeing 314": r"(?:boeing|b)\s*314[a-z]*",
    "Sopwith Camel": r"sopwith camel",
    "DHC-6": r"dhc\s*6[a-z]*|twin otter",
    "Piper J-3 Cub": r"j\s*3[a-z]*|piper cub",
    "MD-11": r"md\s*11[a-z]*",
    "OV-10": r"ov\s*10[a-z]*|bronco",
    "Short S.23": r"short(?:s)?\s*s?\s*23|short empire",
    "Cessna 182": r"(?:cessna|c)\s*182[a-z0-9]*|skylane",
    "Global 5000": r"global\s*5000",
    "Piper PA-28": r"pa\s*28[a-z]*|piper (?:warrior|archer|cherokee)",
    "T-6 Texan II": r"t\s*6[a-z]*|texan ii",
    "L-17 Navion": r"l\s*17[a-z]*|navion",
    "Fokker Dr.I": r"fokker\s*dr\s*(?:i|1)",
    "Fokker 100": r"fokker\s*100|f100",
    "Boeing B-17G": r"b\s*17[a-z]*|flying fortress",
    "Concorde": r"concorde",
}
# The single nickname Skyhawk can refer to different aircraft. Demand a model number.
FAMILIES["Cessna 172P"] = r"(?:cessna|c)\s*172[a-z0-9]*"
FAMILIES["A-4"] = r"a\s*4[a-z]*"
FAMILIES["Fokker 100"] = r"fokker\s*100"
FAMILIES["T-6 Texan II"] = r"texan ii|t\s*6[abc]"
REGEX = {k: re.compile(r"\b(?:" + v + r")\b") for k, v in FAMILIES.items()}


def normalize(s):
    return " ".join(
        re.sub("[^a-z0-9]+", " ", unicodedata.normalize("NFKC", s).lower()).split()
    )


def model(s):
    key = normalize(s)
    if re.search(r"\b(?:or|versus|vs)\b", key):
        return ""
    matches = [k for k, r in REGEX.items() if r.search(key)]
    return matches[0] if len(matches) == 1 else ""


if __name__ == "__main__":
    for k in REGEX:
        assert model(k) == k, (k, model(k))
    assert model("C172") == "Cessna 172P" and model("F-16C") == "F-16A"
    assert not model("A320 or B737") and not model("unknown")
