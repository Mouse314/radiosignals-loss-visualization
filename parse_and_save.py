"""Simple CLI: parse PROFILE.txt and save points to JSON.

Usage:
    python parse_and_save.py PROFILE.txt out.json

Optional:
    --earth-r <meters>
"""
import sys
import json
from profile_parser import parse_profile_file


def main(argv):
    if len(argv) < 3:
        print("Usage: python parse_and_save.py PROFILE.txt out.json [--earth-r <meters>]")
        return 1
    in_path = argv[1]
    out_path = argv[2]
    earth_r = None
    if '--earth-r' in argv:
        idx = argv.index('--earth-r')
        if idx + 1 < len(argv):
            earth_r = float(argv[idx + 1])

    pts = parse_profile_file(in_path, earth_r=earth_r) if earth_r else parse_profile_file(in_path)
    print(f'Parsed {len(pts)} points from {in_path}')

    # convert to plain dicts
    arr = [p.to_dict() for p in pts]
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(arr, f, ensure_ascii=False, indent=2)
    print(f'Wrote JSON to {out_path}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv))
