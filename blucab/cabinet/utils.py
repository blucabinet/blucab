import re


def natural_name_key(obj_or_name):
    name = getattr(obj_or_name, "name", obj_or_name) or ""
    return [
        int(part) if part.isdigit() else part.casefold()
        for part in re.split(r"(\d+)", name)
    ]
