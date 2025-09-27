#!/usr/bin/python3
import argparse
import sys
from typing import Optional
from kiutils.footprint import Footprint, Pad

def column_name(c: int, alphabet: list[str]) -> str:
    alpha_sz = len(alphabet)
    n_letters = 1
    n_combinations = alpha_sz
    n_below = 0
    while n_combinations <= c:
        n_letters += 1
        n_below = n_combinations
        n_combinations += alpha_sz ** n_letters
    
    return "".join(
        alphabet[
            ((c - n_below) // (alpha_sz ** (n_letters-i-1))) % alpha_sz
        ] for i in range(n_letters)
    )

# currently doesn't deal well with spacings that aren't exact grids
# todo: do some signal processing magic to make these work (e.g. friction
# locked headers)
def guess_spacing(points: list[float]) -> tuple[float, float]:
    bins: dict[float, int] = {}
    for p in points:
        if p not in bins:
            bins[p] = 0
        bins[p] += 1
    bins_in_order = [(k, v) for k, v in bins.items()]
    bins_in_order.sort(key=lambda x: x[0])

    spacings = [(b[0] - a[0], b[1]+a[1])
                for a, b in zip(bins_in_order[:-1], bins_in_order[1:])]
    avg_spacing = sum(a*b for a, b in spacings) / sum(b for _, b in spacings)
    offset = bins_in_order[0][0]
    return avg_spacing, offset

def grid_snap(f: Footprint) -> list[tuple[int, int]]:
    x_pitch, x_offs = guess_spacing([p.position.X for p in fp.pads])
    y_pitch, y_offs = guess_spacing([p.position.Y for p in fp.pads])

    return [(
        round((p.position.X - x_offs) / x_pitch),
        round((p.position.Y - y_offs) / y_pitch)
    ) for p in fp.pads]

def prompt_ok(prompt: str, default: bool = False) -> bool:
    while True:
        res = input(f"{prompt} ({'Y' if default else 'y'}/{'n' if default else 'N'})")
        if res == "":
            return default
        elif res.lower() in ["y", "yes"]:
            return True
        elif res.lower() in ["n", "no"]:
            return False
        else:
            print("Please type yes or no")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("sym_files", nargs="+")
    parser.add_argument("--alphabet", default="ABCDEFGHIJKLMNOPQRSTUVWXYZ",
            help="Use alternate alphabet, for example to skip ambiguous letters")
    parser.add_argument("--zero-index", default=False, action='store_true',
            help="Start pin numbering from 0 instead of 1")
    args = parser.parse_args()

    for f in args.sym_files:
        print("Processing", f)
        fp = Footprint().from_file(f)
        pad_int_coords = grid_snap(f)
        n_col = max(p[0] for p in pad_int_coords) + 1
        n_row = max(p[1] for p in pad_int_coords) + 1

        grid_fill: list[list[Optional[Pad]]] = [[None]*n_col for _ in range(n_row)]
        for ind, (x, y) in enumerate(pad_int_coords):
            p = fp.pads[ind]
            if (q := grid_fill[y][x]) is not None:
                print(f"Pad {p.number} ({p.position.X}, {p.position.Y})"
                      f" conflicts with "
                      f"pad {q.number} ({q.position.X}, {q.position.Y})")
                sys.exit(-1)
            grid_fill[y][x] = p

        print("Discovered pad layout:")
        for row in grid_fill:
            print(" ".join(" " if p is None else "X" for p in row))
        
        if prompt_ok("Renumber pins?", True):
            columns = [column_name(i, args.alphabet) for i in range(n_col)]
            for ind, (x, y) in enumerate(pad_int_coords):
                fp.pads[ind].number = columns[x] + str(y if args.zero_index else y+1)
            fp.to_file(f)