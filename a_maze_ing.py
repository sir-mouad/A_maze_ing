import sys
import random

def parsing():
    config = {}
    file_name = sys.argv[1]
    with open(file_name) as f:
        for line in f:
            line = line.strip()
            if '#' in line:
                continue
            key, value = line.split("=")
            config[key] = value
    try:
        width = int(config["WIDTH"])
        height = int(config["HEIGHT"])
        entry = tuple(map(int, config["ENTRY"].split(",")))
        exit = tuple(map(int, config["EXIT"].split(",")))
        if isinstance(config["OUTPUT_FILE"], str) and ".txt" in config["OUTPUT_FILE"]:
            OUTPUT_FILE = config["OUTPUT_FILE"]
        else:
            raise TypeError("must be a string an end with .txt")
        perfect = config["PERFECT"]
        if perfect == "True" or perfect == "False":
            if perfect == "True":
                perfect = True
            else:
                perfect = False
        else:
            raise ValueError("True or False nothing else")
    except Exception as e:
        print(e)
        return
    return width, height, entry, exit, OUTPUT_FILE, perfect


