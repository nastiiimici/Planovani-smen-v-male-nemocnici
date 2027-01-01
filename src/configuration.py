# Autorka: Anastasiia Liashenko
# AI: části vytvořené s AI jsou popsány v doc/documentation.md, kapitola 6.2.
import os
SHIFTS = ("DENNI", "NOCNI")
DAY = 0
NIGHT = 1
SHIFT_HOURS = 12
DAY_NAMES = ("pondělí", "úterý", "středa", "čtvrtek", "pátek", "sobota", "neděle")
class Rule:
    def __init__(self, rule_type, **data_values):
        self.type_value = rule_type
        self.data_values = data_values
class Config:
    def __init__(self, source, start, day_count):
        self.source = source
        self.start = start
        self.day_count = day_count
        self.doctor_list = []
        self.qualifications = []
        self.requirements = []
        self.rules = []
        self.shift_counts = [[0, 0] for _ in range(day_count)]
        self.settings = {}
        self.candidates = None
        self._rule_groups = None
        self._max_day = None
        self._remaining_total = None
        self._remaining_week = None
        self._remaining_doctor_week = None
        self._remaining_doctor_total = None
        self._doctor_day_caps = None
        self._doctor_priorities = None
        self._reason_cache = False
DIACRITICS = {
    "á": "a", "č": "c", "ď": "d", "é": "e", "ě": "e", "í": "i",
    "ň": "n", "ó": "o", "ř": "r", "š": "s", "ť": "t", "ú": "u",
    "ů": "u", "ý": "y", "ž": "z", "ä": "a", "ö": "o", "ü": "u",
}
def normalize_text(text):
    result = []
    for character in str(text).lower():
        result.append(DIACRITICS.get(character, character))
    return "".join(result)
def safe_filename(text, default_value="projekt"):
    characters = []
    for character in str(text).strip():
        lower = normalize_text(character)
        if lower.isalnum() or character == "-":
            characters.append(character if character.isascii() and character.isalnum() else lower)
        else:
            characters.append("_")
    name = "".join(characters)
    while "__" in name:
        name = name.replace("__", "_")
    name = name.strip("_")
    return name or default_value
def make_dir(path_value):
    if not path_value or os.path.isdir(path_value):
        return
    parent = os.path.dirname(path_value)
    if parent and not os.path.isdir(parent):
        make_dir(parent)
    os.mkdir(path_value)
def doctors_text(count):
    count = int(count)
    if count == 1:
        return "1 lékař"
    if 2 <= count <= 4:
        return "%d lékaři" % count
    return "%d lékařů" % count
