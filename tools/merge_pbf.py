"""Merges several (sorted) OSM PBF extracts into one sorted PBF without duplicates.

Geofabrik country extracts overlap along borders; Valhalla fails on the duplicates
("invalid vector subscript") when given multiple files, so we k-way merge by id.

Usage: python merge_pbf.py <out.osm.pbf> <in1.osm.pbf> [in2 ...]

Obytné ulice (highway=residential) so značkou nad 30 km/h dostanú maxspeed:practical=30 – Valhalla s ňou počíta
čas, rýchlostný limit (maxspeed) ostáva. "50" na sídliskovej ulici je len všeobecný limit v obci, nie skutočná
rýchlosť: inak navigácia kľučkovala bočnými ulicami sídliska (Piesočná 50 → Slowackého) namiesto ulice, ktorá vedie
priamo na hlavnú cestu (Vietnamská 30 → Ivanská cesta).
"""
import heapq
import os
import sys
import time

import osmium

PRACTICAL = 30


def practical(w):
    """Cesta s doplnenou maxspeed:practical, alebo None (bez zmeny)."""
    t = w.tags
    if t.get("highway") != "residential" or "maxspeed:practical" in t:
        return None
    ms = (t.get("maxspeed") or "").strip().lower()
    v = 50 if ms.endswith(":urban") else (int(ms) if ms.isdigit() else 0)
    if v <= PRACTICAL:
        return None
    tags = {tg.k: tg.v for tg in t}
    tags["maxspeed:practical"] = str(PRACTICAL)
    return w.replace(tags=tags)


out, files = sys.argv[1], sys.argv[2:]
if os.path.exists(out):
    os.remove(out)

writer = osmium.SimpleWriter(out)
t0 = time.time()
for kind, add in ((osmium.osm.NODE, writer.add_node), (osmium.osm.WAY, writer.add_way),
                  (osmium.osm.RELATION, writer.add_relation)):
    streams = [iter(osmium.FileProcessor(f, kind)) for f in files]
    last = None
    n = 0
    for o in heapq.merge(*streams, key=lambda x: x.id):
        if o.id == last:
            continue
        last = o.id
        if kind == osmium.osm.WAY:
            o = practical(o) or o
        add(o)
        n += 1
        if n % 20_000_000 == 0:
            print(f"  {kind} {n / 1e6:.0f}M ({time.time() - t0:.0f}s)", flush=True)
    print(f"{kind}: {n} objects ({time.time() - t0:.0f}s)", flush=True)
writer.close()
print(f"done {os.path.getsize(out) / 1e6:.0f} MB", flush=True)
