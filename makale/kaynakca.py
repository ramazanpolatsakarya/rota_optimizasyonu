"""Kaynakça araçları: Mendeley'e aktarılacak dosyalar, atıf denetimi ve atıf listesi.

Kullanım (proje kökünden, belge üretildikten sonra):
    python makale/kaynakca.py --belge "../Ön Çalışma-2.docx"

Üretilenler (makale/ klasörüne):
  kaynaklar.bib, kaynaklar.ris  Mendeley Reference Manager'a "Add new > Import library" ile aktarılır.
  atif_listesi.md               Metindeki her atıfın bölümü, paragrafı ve kaynak anahtarı; atıflar Word'de
                                Mendeley Cite ile eklenirken kullanılır.
Denetim: metinde geçip kaynakçada olmayan ya da kaynakçada olup metinde geçmeyen kaynak varsa çıkış kodu 1.
Numaralı biçimde ([1], [2–4]) numaralar belge.js'in yazdığı makale/cikti/atif_sirasi.json ile kaynaklara eşlenir;
bu dosya denetlenen belgeyle birlikte üretilmiş olmalıdır (belge.js'i aynı çıktı yoluyla yeniden çalıştırın).
"""
import argparse
import json
import os
import re
import sys
import zipfile
from xml.etree import ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)["kaynaklar"]


# ---------------------------------------------------------------- BibTeX
def bib_escape(s):
    return s.replace("\\", "\\\\").replace("&", "\\&").replace("%", "\\%").replace("#", "\\#").replace("_", "\\_")


def bib_names(names):
    return " and ".join(f"{fam}, {ini}" for fam, ini in names)


def to_bib(r):
    kind = {"article": "article", "book": "book", "chapter": "inproceedings", "thesis": "mastersthesis",
            "report": "techreport", "webpage": "misc"}[r["type"]]
    f = []
    if r.get("org"):
        f.append(("author", "{" + r["org"] + "}"))
    else:
        f.append(("author", bib_names(r["authors"])))
    f.append(("title", r["title"]))
    if r["type"] == "article":
        f.append(("journal", r["container"]))
    elif r["type"] == "chapter":
        f.append(("booktitle", r["container"]))
        if r.get("editors"):
            f.append(("editor", bib_names(r["editors"])))
    if r.get("year") not in (None, "t.y."):
        f.append(("year", str(r["year"])))
    for key, field in (("volume", "volume"), ("issue", "number"), ("publisher", "publisher"), ("place", "address")):
        if r.get(key) and not (r["type"] == "report" and key == "publisher"):
            f.append((field, r[key]))
    if r.get("pages"):
        f.append(("pages", r["pages"].replace("–", "--")))
    if r["type"] == "thesis":
        f += [("school", r["institution"]), ("type", r["degree"])]
    if r["type"] == "report":
        f.append(("institution", r["publisher"]))
        if r.get("number"):
            f.append(("number", r["number"]))
        if r.get("series"):
            f.append(("series", r["series"]))
    if r.get("doi"):
        f.append(("doi", r["doi"]))
    if r.get("url"):
        f.append(("url", r["url"]))
    if r.get("accessed_iso"):
        f.append(("urldate", r["accessed_iso"]))
    if r.get("placeholder"):
        f.append(("note", r["placeholder"]))
    body = ",\n".join(f"  {k} = {{{v if k in ('author', 'url', 'doi') else bib_escape(v)}}}" for k, v in f)
    return f"@{kind}{{{r['id']},\n{body}\n}}\n"


# ---------------------------------------------------------------- RIS
def to_ris(r):
    ty = {"article": "JOUR", "book": "BOOK", "chapter": "CPAPER", "thesis": "THES", "report": "RPRT",
          "webpage": "ELEC"}[r["type"]]
    lines = [("TY", ty)]
    if r.get("org"):
        lines.append(("AU", r["org"] + ","))
    else:
        lines += [("AU", f"{fam}, {ini}") for fam, ini in r["authors"]]
    lines.append(("TI", r["title"]))
    if r.get("container"):
        lines.append(("T2", r["container"]))
        if r["type"] == "article":
            lines.append(("JO", r["container"]))
    for fam, ini in r.get("editors", []):
        lines.append(("ED", f"{fam}, {ini}"))
    if r.get("year") not in (None, "t.y."):
        lines.append(("PY", str(r["year"])))
    if r.get("volume"):
        lines.append(("VL", r["volume"]))
    if r.get("issue"):
        lines.append(("IS", r["issue"]))
    if r.get("pages"):
        sp, _, ep = r["pages"].partition("–")
        lines.append(("SP", sp))
        if ep:
            lines.append(("EP", ep))
    if r["type"] == "thesis":
        lines += [("PB", r["institution"]), ("M3", r["degree"])]
    elif r.get("publisher"):
        lines.append(("PB", r["publisher"]))
    if r.get("place"):
        lines.append(("CY", r["place"]))
    if r.get("number"):
        lines.append(("M1", r["number"]))
    if r.get("series"):
        lines.append(("T3", r["series"]))
    if r.get("doi"):
        lines.append(("DO", r["doi"]))
    if r.get("url"):
        lines.append(("UR", r["url"]))
    if r.get("accessed_iso"):
        lines.append(("Y2", r["accessed_iso"]))
    if r.get("placeholder"):
        lines.append(("N1", r["placeholder"]))
    lines.append(("ER", ""))
    return "\r\n".join(f"{k}  - {v}" for k, v in lines) + "\r\n\r\n"


# ---------------------------------------------------------------- belge metni
def paragraphs(docx):
    """(bölüm başlığı, paragraf no, metin) üçlüleri; kaynakça bölümü hariç."""
    root = ET.fromstring(zipfile.ZipFile(docx).read("word/document.xml"))
    section, k, out = "Başlangıç", 0, []
    for p in root.iter(W + "p"):
        style = p.find(W + "pPr/" + W + "pStyle")
        text = "".join(t.text or "" for t in p.iter(W + "t")).strip()
        if not text:
            continue
        if style is not None and style.get(W + "val", "").startswith("Heading"):
            section, k = text, 0
            if text.upper().startswith("KAYNAKLAR"):
                break
            continue
        k += 1
        out.append((section, k, text))
    return out


def cite_patterns(r):
    name, _, year = r["cite"].rpartition(", ")
    n, y = re.escape(name), re.escape(year)
    return re.compile(rf"{n}(?:['’][a-zçğıöşü]+)?(?:, {y}| \({y}\))")  # Türkçe ek: Yoshihara'nın (1998)


# Atıf olmayan "Ad (yıl)" kalıpları: UNESCO Geçici Listesi'ne giriş yılları (Giriş, 1. paragraf)
IGNORE = {"Alahan Manastırı (2000)", "Mamure Kalesi (2012)", "Antik Kenti (2014)"}
SUFFIX = re.compile(r"['’][a-zçğıöşü]+$")
PAREN = re.compile(r"\(([^()]*?(?:\b\d{4}[a-z]?|t\.y\.)[^()]*?)\)")
NARR = re.compile(r"([A-ZÇĞİÖŞÜ][\w'’\-]+(?: (?:vd\.|ve [A-ZÇĞİÖŞÜ][\w'’\-]+(?: [A-ZÇĞİÖŞÜ][\w'’\-]+)?|[A-ZÇĞİÖŞÜ][\w'’\-]+))?) \((\d{4})\)")


def check(refs, paras):
    """Her paragraftaki atıfları kaynaklara eşler; kaynakçada olmayan olası atıfları da toplar."""
    pats = {r["id"]: cite_patterns(r) for r in refs}
    known = {r["cite"] for r in refs} | {f"{r['cite'].rpartition(', ')[0]} ({r['cite'].rpartition(', ')[2]})" for r in refs}
    hits, unknown = [], []
    for sec, k, text in paras:
        found = {rid: m.start() for rid, pat in pats.items() if (m := pat.search(text))}
        ids = sorted(found, key=found.get)  # paragraftaki geçiş sırası
        if ids:
            hits.append((sec, k, text, ids))
        for grp in PAREN.findall(text):
            for part in grp.split(";"):
                part = re.sub(r"^\s*(?:ör\.|bkz\.)\s*", "", part.strip())
                if re.fullmatch(r".+?, (?:\d{4}[a-z]?|t\.y\.)", part) and part not in known:
                    unknown.append((sec, k, part))
        for name, year in NARR.findall(text):
            name = SUFFIX.sub("", name)
            if f"{name} ({year})" not in known | IGNORE:
                unknown.append((sec, k, f"{name} ({year})"))
    used = {rid for *_, ids in hits for rid in ids}
    unused = [r["id"] for r in refs if r["id"] not in used]
    return hits, unknown, unused


BRACKET = re.compile(r"\[(\d+(?:\s*[–-]\s*\d+)?(?:\s*,\s*\d+(?:\s*[–-]\s*\d+)?)*)\]")


def expand(group):
    """'1, 3–5' → [1, 3, 4, 5]"""
    nums = []
    for part in group.split(","):
        bounds = re.split(r"\s*[–-]\s*", part.strip())
        nums += range(int(bounds[0]), int(bounds[-1]) + 1)
    return nums


def check_numbered(refs, paras, order):
    """Numaralı atıfları atıf sırasıyla kaynaklara eşler; numaraya çevrilmemiş yazar–yıl atıflarını da yakalar."""
    hits, unknown = [], []
    for sec, k, text in paras:
        ids = []
        for m in BRACKET.finditer(text):
            for n in expand(m.group(1)):
                if 1 <= n <= len(order):
                    if order[n - 1] not in ids:
                        ids.append(order[n - 1])
                else:
                    unknown.append((sec, k, f"[{n}] atıf sırasında yok"))
        if ids:
            hits.append((sec, k, text, ids))
    left, _, _ = check(refs, paras)
    unknown += [(sec, k, f"numaraya çevrilmemiş atıf: {i}") for sec, k, _, ids in left for i in ids]
    known = {r["id"] for r in refs}
    unknown += [("Atıf sırası", 0, f"kaynaklar.json'da olmayan kaynak: {i}") for i in order if i not in known]
    used = {i for *_, ids in hits for i in ids}
    return hits, unknown, [r["id"] for r in refs if r["id"] not in used]


def write_list(path, refs, hits, order=None):
    by_id = {r["id"]: r for r in refs}
    lines = ["# Atıf listesi", "",
             "Metindeki her atıfın yeri ve Mendeley'deki karşılığı. `makale/kaynakca.py` ile üretilir; elle düzenlemeyin.", "",
             "Word'de Mendeley Cite ile çalışırken her satırdaki düz metin atıfı silip aynı kaynağı Mendeley Cite'tan ekleyin. Kaynaklar paragraftaki geçiş sırasıyla verilmiştir. "
             "Numaralı biçimde köşeli parantez içindeki numara belgedeki numaradır; Mendeley Cite'ta numaralı bir stil seçildiğinde numaralar yeniden verilir. "
             "Kaynak anahtarı, `kaynaklar.bib` dosyasındaki kaydın adıdır.", ""]
    section = None
    for sec, k, text, ids in hits:
        if sec != section:
            lines += ([""] if section else []) + [f"## {sec}", ""]
            section = sec
        start = " ".join(text.split()[:9])
        label = (lambda i: f"[{order.index(i) + 1}] {by_id[i]['cite']}") if order else (lambda i: by_id[i]['cite'])
        cites = "; ".join(f"{label(i)} → `{i}`" for i in ids)
        lines.append(f"- ¶{k} — “{start} …”: {cites}")
    lines += ["", f"Toplam {len(hits)} paragrafta {sum(len(h[3]) for h in hits)} kaynak atfı; "
              f"{len({i for h in hits for i in h[3]})} farklı kaynak.", ""]
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))


def main():
    ap = argparse.ArgumentParser(description="kaynaklar.bib/.ris üretir, atıfları denetler, atıf listesini yazar.")
    ap.add_argument("--kaynaklar", default=os.path.join(HERE, "kaynaklar.json"))
    ap.add_argument("--belge", default=os.path.join(HERE, "cikti", "Ön Çalışma-2.docx"))
    ap.add_argument("--cikti", default=HERE, help="Çıktı klasörü")
    ap.add_argument("--sira", default=os.path.join(HERE, "cikti", "atif_sirasi.json"),
                    help="belge.js'in yazdığı atıf sırası; varsa atıflar numaralı biçimde denetlenir")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    refs = load(args.kaynaklar)

    with open(os.path.join(args.cikti, "kaynaklar.bib"), "w", encoding="utf-8", newline="\n") as f:
        f.write("% Makale kaynakları; makale/kaynaklar.json'dan makale/kaynakca.py ile üretilir.\n\n")
        f.write("\n".join(to_bib(r) for r in refs))
    with open(os.path.join(args.cikti, "kaynaklar.ris"), "w", encoding="utf-8", newline="") as f:
        f.write("".join(to_ris(r) for r in refs))

    paras = paragraphs(args.belge)
    order = None
    if os.path.exists(args.sira):
        with open(args.sira, encoding="utf-8") as f:
            sira = json.load(f)
        same = os.path.normcase(os.path.abspath(sira["belge"])) == os.path.normcase(os.path.abspath(args.belge))
        if not same:
            print(f"Atıf sırası başka bir belgeye ait ({sira['belge']}); belge.js'i bu belge için yeniden çalıştırın.")
            sys.exit(2)
        order = sira["sira"]
    hits, unknown, unused = check_numbered(refs, paras, order) if order else check(refs, paras)
    write_list(os.path.join(args.cikti, "atif_listesi.md"), refs, hits, order)
    print(f"{len(refs)} kaynak → kaynaklar.bib, kaynaklar.ris; {len(hits)} paragrafta atıf → atif_listesi.md")
    if unused:
        print("Kaynakçada olup metinde atıflanmayan:", ", ".join(unused))
    if unknown:
        print("Kaynakçada karşılığı bulunamayan olası atıflar:")
        for sec, k, part in unknown:
            print(f"  {sec} ¶{k}: {part}")
    sys.exit(1 if unused or (order and unknown) else 0)


if __name__ == "__main__":
    main()
