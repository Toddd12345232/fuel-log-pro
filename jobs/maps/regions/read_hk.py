#!/usr/bin/env python3
"""Downloads the official open data behind Hong Kong's two lists into a folder; the weekly job on GitHub runs it. Then:
  python3 -I ../nearby/hk_list.py <folder> hk-fuel.json          python3 -I ../parking/build_data.py <folder> hk-park.json

  python3 -I read_hk.py <folder>

Sources and terms: DATA.GOV.HK and the CSDI Portal (commercial use allowed, name them), OpenStreetMap (ODbL) for the petrol stations only. About 35 MB, once a week.
Any file that can't be read, or is far too small, stops it: the lists people have stay as they are."""
import concurrent.futures as cf, glob, json, os, shutil, subprocess, sys, tempfile, time, zipfile
HERE = os.path.dirname(os.path.abspath(__file__)); D = sys.argv[1]; HA = "https://www.housingauthority.gov.hk/datagovhk/"
F = {   # file: (address, at least so many bytes)
  "basic.json": ("https://resource.data.one.gov.hk/td/carpark/basic_info_all.json", 300_000), "vac.json": ("https://resource.data.one.gov.hk/td/carpark/vacancy_all.json", 40_000),
  "meters.csv": ("https://resource.data.one.gov.hk/td/psiparkingspaces/spaceinfo/parkingspaces.csv", 2_000_000), "roads.zip": ("https://static.data.gov.hk/td/road-network-v2/RdNet_IRNP.gdb.zip", 8_000_000),
  "places.zip": ("https://open.hkmapservice.gov.hk/OpenData/directDownload?productName=iGeoCom&sheetName=iGeoCom&productFormat=CSV", 1_000_000),
  "gpa.json": ("https://www.gpa.gov.hk/doc/psi/ds/psi-t-cp_ENG.json", 5_000), "wk.json": ("https://openapi.westkowloon.hk/datagovhk/carpark", 1_000), "hol.json": ("https://www.1823.gov.hk/common/ical/en.json", 4_000),
  "prh-estates.json": (HA + "prh-estates.json", 200_000), "hos-courts.json": (HA + "hos-courts.json", 10_000), "flatted-factory.json": (HA + "flatted-factory.json", 500), "shopping-centres.json": (HA + "shopping-centres.json", 2_000),
  "chargers.json": ("https://ev-charger.epd.gov.hk/resource/ev_charger_avail/evca_ver_1_0.json", 1_000_000), "prices.json": ("https://www.consumer.org.hk/pricewatch/oilwatch/opendata/oilprice.json", 500)}
OSM = '[out:json][timeout:60];area["ISO3166-2"="CN-HK"][admin_level=3]->.a;nwr["amenity"="fuel"](area.a);out center tags;'
def trust():   # the Lands Department's server leaves out one certificate of its chain (Hongkong Post e-Cert SSL CA 3 - 17, checked against the root on 2 Jan 2027); Linux needs it
    b = "/etc/ssl/certs/ca-certificates.crt"
    if not os.path.exists(b): return []
    f = tempfile.NamedTemporaryFile("w", suffix=".pem", delete=False); f.write(open(b).read() + "\n" + open(HERE + "/hongkong-post-ca.pem").read()); f.close(); return ["--cacert", f.name]
CA = trust()
def get(name):
    u, least = F[name]; p = f"{D}/{name}"
    for n in range(4):   # the chargers' file is often cut off for a minute or more
        r = subprocess.run(["/usr/bin/curl", "-sfL", "--compressed", "-m", "120", *CA, "-A", "fuel-map-builder/1.0", "-o", p, u]); ok = not r.returncode and os.path.getsize(p) >= least
        if ok and name.endswith(".json"):
            try: json.loads(open(p, encoding="utf-8-sig").read(), strict=False)
            except ValueError: ok = False
        if ok: return f"{name} {os.path.getsize(p)}"
        time.sleep(10 + 20 * n)
    sys.exit(f"no answer, or not whole: {name} ({r.returncode})")
if __name__ == "__main__":
    os.makedirs(D, exist_ok=True)
    with cf.ThreadPoolExecutor(5) as e: print("; ".join(e.map(get, F)))
    for z, to in (("roads.zip", "gdb"), ("places.zip", "ig")):
        shutil.rmtree(f"{D}/{to}", ignore_errors=True); zipfile.ZipFile(f"{D}/{z}").extractall(f"{D}/{to}")
    for f, to in ((glob.glob(f"{D}/gdb/**/RdNet_IRNP.gdb", recursive=True), f"{D}/gdb/RdNet_IRNP.gdb"), (glob.glob(f"{D}/ig/**/iGeoCOM_POI.csv", recursive=True), f"{D}/ig/iGeoCOM_POI.csv")):
        if not f: sys.exit("not in the zip: " + to)
        if f[0] != to: shutil.move(f[0], to)
    for n in range(4):
        r = subprocess.run(["/usr/bin/curl", "-sf", "-m", "90", "-A", "fuel-map-builder/1.0", "--data-urlencode", "data=" + OSM, "-o", D + "/stations.json", "https://overpass-api.de/api/interpreter"])
        if not r.returncode and len(json.load(open(D + "/stations.json", encoding="utf-8"))["elements"]) > 120: break
        time.sleep(20)
    else: sys.exit("no answer from OpenStreetMap")
    print("all here")
