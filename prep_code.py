"""How the four added files were made. Not part of the notebook: run these steps in the course notebook (Session 3) where df, DATA_DIR and the feature cell exist.
The notebook itself only loads the finished files from this repository."""


# ====================================================================================================
# 1. listing_240.json: listing text, product type and main picture link of the 240 products
# ====================================================================================================
# 1. Find the raw product file
PRODUCTS_PATH = DATA_DIR / "brand_products.jsonl.gz"
if not PRODUCTS_PATH.exists():
    found = list(DATA_DIR.parent.rglob("brand_products.jsonl.gz")) + list(DATA_DIR.parent.parent.rglob("brand_products.jsonl.gz"))
    assert found, "brand_products.jsonl.gz not found: copy it from your Session 2 data/ folder into this data/ folder or set PRODUCTS_PATH."
    PRODUCTS_PATH = found[0]
print("Product file:", PRODUCTS_PATH)

# 2. Build the listing file for the products of the dashboard
ids = set(df["parent_asin"])
def clean(t): return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(str(t)))).strip()
listing = {}
with gzip.open(PRODUCTS_PATH, "rt", encoding="utf-8") as f:
    for line in f:
        p = json.loads(line)
        if p["parent_asin"] not in ids:
            continue
        imgs = p.get("images") or []
        main = next((i for i in imgs if i.get("variant") == "MAIN"), imgs[0] if imgs else {})
        path = p.get("categories") or []
        listing[p["parent_asin"]] = {
            "title": clean(p.get("title") or ""),
            "features": [clean(x) for x in (p.get("features") or [])],
            "description": [clean(x) for x in (p.get("description") or [])],
            "details": p.get("details") or {},
            "price": p.get("price"), "store": p.get("store"),
            "main_image": main.get("large") or main.get("hi_res"),
            "product_type": path[2] if len(path) > 2 else "Other"}          # the type of Session 2: the third level of the category path
out = DATA_DIR / "listing_240.json"
out.write_text(json.dumps(listing, ensure_ascii=False), encoding="utf-8")
has_text = sum(bool(v["features"] or v["description"]) for v in listing.values())
has_img = sum(bool(v["main_image"]) for v in listing.values())
print(f"\n[1] {len(listing)} of {len(ids)} dashboard products found; {has_text} have listing text; {has_img} have a main image; file {out.stat().st_size/1e6:.2f} MB")
print(pd.Series({a: v["product_type"] for a, v in listing.items()}).value_counts().head(12))


# ====================================================================================================
# 2. review_asin.json: the item (asin) each dashboard review is about
# ====================================================================================================
# Which item (asin) each dashboard review is about: the same id formula as in Session 2, so the two files match exactly
import hashlib
import pandas as pd

REV_PATH = PRODUCTS_PATH.parent / "brand_reviews.jsonl.gz"
assert REV_PATH.exists(), "brand_reviews.jsonl.gz not found next to the product file: set REV_PATH."
pids, all_ids = set(df["parent_asin"]), set(df["id"])
parts = []
for ch in pd.read_json(REV_PATH, lines=True, chunksize=100_000, convert_dates=False):
    ch = ch[ch["parent_asin"].isin(pids)]
    ch = ch.assign(id=[hashlib.sha1(f"{a}{u}{t}".encode()).hexdigest()[:16]
                       for a, u, t in zip(ch["parent_asin"], ch["user_id"], ch["timestamp"])])
    parts.append(ch[ch["id"].isin(all_ids)][["id", "asin"]])
amap = pd.concat(parts, ignore_index=True)
first = amap.drop_duplicates("id", keep="first").set_index("id")["asin"]      # a duplicate row has the same item; keep the first, as Session 2 does
assert set(first.index) == all_ids, "the ids differ from the dashboard's"
asin_out = DATA_DIR / "review_asin.json"
asin_out.write_text(json.dumps({"asin": first.to_dict()}), encoding="utf-8")
print(f"\n[2] {len(first):,} reviews matched to an item (dashboard has {len(df):,}); file {asin_out.stat().st_size/1e6:.2f} MB")
print(f"    products with more than one item: {int(df.assign(item=df['id'].map(first)).groupby('parent_asin')['item'].nunique().gt(1).sum())} of {df['parent_asin'].nunique()}")


# ====================================================================================================
# 3. listing_images.json: the 240 main pictures, shrunk, as one file
# ====================================================================================================
import base64, io
from concurrent.futures import ThreadPoolExecutor
from PIL import Image

IMAGES_FILE = DATA_DIR / "listing_images.json"
MAX_SIDE, QUALITY = 512, 75                       # longest side in pixels, JPEG quality
LISTING_PREP = json.loads((DATA_DIR / "listing_240.json").read_text(encoding="utf-8"))


def url_of(x):
    """The picture link, whatever shape the file stored it in."""
    if isinstance(x, str):
        return x
    if isinstance(x, list):
        return url_of(x[0]) if x else None
    if isinstance(x, dict):
        return url_of(x.get("large") or x.get("hi_res") or x.get("thumb") or next(iter(x.values()), None))
    return None


def fetch(item):
    asin, url = item
    for _ in range(3):                                                    # a few tries: a picture server can be busy
        try:
            r = requests.get(url, timeout=20, headers={"User-Agent": "Mozilla/5.0"})
            if r.status_code == 200 and r.headers.get("content-type", "").startswith("image/"):
                img = Image.open(io.BytesIO(r.content)).convert("RGB")
                img.thumbnail((MAX_SIDE, MAX_SIDE))
                out = io.BytesIO()
                img.save(out, "JPEG", quality=QUALITY)
                return asin, base64.b64encode(out.getvalue()).decode(), None
            err = f"status {r.status_code}"
        except Exception as e:
            err = str(e)[:80]
    return asin, None, err


links = {a: url_of(v.get("main_image")) for a, v in LISTING_PREP.items()}
print("How the first one is stored:", repr(next(iter(LISTING_PREP.values())).get("main_image"))[:200])
todo = [(a, u) for a, u in links.items() if u]
print(f"{len(todo)} of {len(LISTING_PREP)} products have a picture link; downloading ...")
with ThreadPoolExecutor(max_workers=8) as pool:
    done = list(pool.map(fetch, todo))
pictures = {a: b64 for a, b64, _ in done if b64}
failed = {a: err for a, b64, err in done if not b64}
IMAGES_FILE.write_text(json.dumps({"max_side": MAX_SIDE, "images": pictures}), encoding="utf-8")
print(f"✔ {len(pictures)} pictures saved in {IMAGES_FILE.name} ({IMAGES_FILE.stat().st_size / 1e6:.1f} MB). "
      f"{len(failed)} failed" + (f": {dict(list(failed.items())[:5])}" if failed else "."))
print("Products without a link:", len(LISTING_PREP) - len(todo))

# One look at what the model makes of three of them (about $0.001). Set to False to skip.
TRY_MODEL = True
if TRY_MODEL and CLIENT is not None and pictures:
    sample = list(pictures.items())[:3]
    blocks = [b for n, (a, data) in enumerate(sample, 1) for b in (
        {"type": "text", "text": f"Picture {n}:"}, {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": data}})]
    before = spend_usd()
    msg = CLIENT.messages.create(model=CLAUDE_MODEL, max_tokens=1500, messages=[{"role": "user", "content": blocks + [
        {"type": "text", "text": "For each picture, say in one line what product it shows, its main colours, and any text you can read on the package."}]}])
    print("".join(b.text for b in msg.content if b.type == "text"))
    print(f"Cost ${spend_usd() - before:.4f}")


# ====================================================================================================
# 4. listing_findings.json: one saved model run over all candidate reviews (needs the feature cell to have run)
# ====================================================================================================
# PREP, not part of the submission. Run it after the feature cell. It reads every candidate review of the three concrete needs once and saves
# what the model found, with the quotes already checked by code. First ONLY_BRAND = "Aveeno" (about 5 cents), then None for all brands.
from concurrent.futures import ThreadPoolExecutor, as_completed

FINDINGS_FILE = DATA_DIR / "listing_findings.json"
ONLY_BRAND = None                                  # every brand
CONCRETE_NEEDS = GAP_NEEDS                         # all six needs, so the pool is the 8,099 candidates of the live tab
BATCH, WORKERS = 25, 8

pool = df[df["labelled"] & df["needs_unmet"].map(lambda needs: any(n in needs for n in CONCRETE_NEEDS))]
if ONLY_BRAND:
    pool = pool[pool["brand"] == ONLY_BRAND]
batches = []
for _, g in pool.groupby("parent_asin"):          # one product per batch, so its listing is sent once
    for k in range(0, len(g), BATCH):
        batches.append(g.iloc[k:k + BATCH].reset_index(drop=True))

saved = json.loads(FINDINGS_FILE.read_text(encoding="utf-8")) if FINDINGS_FILE.exists() else {"meta": {"cost_usd": 0.0}, "results": {}}
results = saved["results"]
todo = [b for b in batches if not set(b["id"]) <= set(results)]
print(f"{len(pool):,} candidate reviews ({ONLY_BRAND or 'all brands'}), {len(batches)} batches, {len(batches) - len(todo)} already done, {len(todo)} to run.")


def run_batch(read):
    """One call for one batch. Returns the result of every review in it, or {} if the model's answer stayed malformed (those reviews are run again next time)."""
    answer = None
    for _ in range(2):
        answer = ask_about(read)
        if answer is not None:
            break
    if answer is None:
        return {}
    out = {}
    for f in answer["items"]:
        if not 0 <= f["i"] < len(read) or read["id"][f["i"]] in out:
            continue
        issues = problems_in(f, read)
        g = {**f, "category": "dropped_by_code"} if issues else regroup(f, read)
        out[read["id"][f["i"]]] = {"group": g["category"], "family": f["family"], "parent_asin": read["parent_asin"][f["i"]], "item": ASIN_OF.get(read["id"][f["i"]]),
                                   "promise_quote": "" if issues else f["promise_quote"], "review_quote": "" if issues else f["review_quote"]}
    for i, rid in enumerate(read["id"]):          # reviews the model did not return are kept as such, not hidden
        out.setdefault(rid, {"group": "not_returned", "family": "none", "parent_asin": read["parent_asin"][i], "item": ASIN_OF.get(rid), "promise_quote": "", "review_quote": ""})
    return out


start = spend_usd()
with ThreadPoolExecutor(max_workers=WORKERS) as pool_of_workers:
    futures = [pool_of_workers.submit(run_batch, b) for b in todo]
    for n, fut in enumerate(as_completed(futures), 1):
        results.update(fut.result())
        saved["meta"] = {"model": CLAUDE_MODEL, "needs": list(CONCRETE_NEEDS), "built": dt.datetime.now().isoformat(timespec="seconds"),
                         "prompt_hash": hashlib.sha1((GAP_SYSTEM + json.dumps(GAP_SCHEMA, sort_keys=True)).encode()).hexdigest()[:12],
                         "cost_usd": round(saved["meta"].get("cost_usd", 0.0) + 0, 5)}
        FINDINGS_FILE.write_text(json.dumps({"meta": saved["meta"], "results": results}, ensure_ascii=False), encoding="utf-8")      # saved after every batch
        if n % 20 == 0 or n == len(futures):
            print(f"  {n}/{len(futures)} batches · cost so far ${spend_usd() - start:.4f}")
saved["meta"]["cost_usd"] = round(saved["meta"].get("cost_usd", 0.0) + spend_usd() - start, 5)
FINDINGS_FILE.write_text(json.dumps({"meta": saved["meta"], "results": results}, ensure_ascii=False), encoding="utf-8")

# Check: every stored quote is in its review and in its listing, and the numbers add up
text_of, bad = df.set_index("id")["text"], 0
for rid, r in results.items():
    if r["group"] in ORDER:
        bad += norm(r["review_quote"]) not in norm(text_of[rid])
        bad += r["group"] != UNVERIFIED and norm(r["promise_quote"]) not in norm(listing_text(r["parent_asin"]))
assert bad == 0, f"{bad} stored quotes are not in the data"
counts = Counter(r["group"] for r in results.values())
print(f"✔ {len(results):,} reviews in {FINDINGS_FILE.name} ({FINDINGS_FILE.stat().st_size / 1e6:.2f} MB), every stored quote found in the data. Cost of this run: ${spend_usd() - start:.4f}")
print(dict(counts))

