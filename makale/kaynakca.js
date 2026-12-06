// Kaynakça: kaynaklar.json'daki kayıtları APA 7 (Türkçe) biçiminde yazar.
// Çıktı belge.js'in satır içi biçim etiketlerini kullanır: <i>…</i> italik, <ph>…</ph> sarı yer tutucu.
const fs = require("fs");
const path = require("path");

function load(file = path.join(__dirname, "kaynaklar.json")) {
  return JSON.parse(fs.readFileSync(file, "utf8")).kaynaklar;
}

// APA 7: 1–20 yazarın hepsi; 21 ve üstünde ilk 19 yazar, üç nokta ve son yazar.
function authorList(r) {
  if (r.org) return r.org;
  const names = r.authors.map(([family, initials]) => `${family}, ${initials}`);
  if (names.length === 1) return names[0];
  if (names.length <= 20) return `${names.slice(0, -1).join(", ")}, & ${names[names.length - 1]}`;
  return `${names.slice(0, 19).join(", ")}, . . . ${names[names.length - 1]}`;
}

const editorList = (eds) =>
  `${eds.map(([family, initials]) => `${initials} ${family}`).join(", ")} (Ed.)`;

const link = (r) => (r.doi ? ` https://doi.org/${r.doi}` : r.url ? ` ${r.url}` : "");
const end = (s) => (/[.?!]$/.test(s) ? s : `${s}.`);

function render(r) {
  const head = r.org ? `${r.org}. (${r.year}).` : `${authorList(r)} (${r.year}).`;
  const ph = r.placeholder ? ` <ph>${r.placeholder}</ph>` : "";
  switch (r.type) {
    case "article": {
      const vol = r.volume ? `, ${r.volume}` : "";
      const issue = r.issue ? (r.volume ? `(${r.issue})` : `, (${r.issue})`) : "";
      const pages = r.pages ? `, ${r.pages}` : "";
      return `${head} ${end(r.title)} <i>${r.container}${vol}</i>${issue}${pages}.${ph}${link(r)}`;
    }
    case "book":
      return `${head} <i>${r.title}</i>. ${end(r.publisher)}${ph}${link(r)}`;
    case "chapter": {
      const eds = r.editors ? `${editorList(r.editors)}, ` : "";
      const pages = r.pages ? ` (ss. ${r.pages})` : "";
      const pub = r.publisher ? ` ${end(r.publisher)}` : "";
      return `${head} ${end(r.title)} ${eds}<i>${r.container}</i> içinde${pages}.${pub}${ph}${link(r)}`;
    }
    case "thesis":
      return `${head} <i>${r.title}</i> [${r.degree}, ${r.institution}].${ph}${link(r)}`;
    case "report": {
      const extra = [r.number, r.series].filter(Boolean).map((x) => ` (${x})`).join("");
      return `${head} <i>${r.title}</i>${extra}. ${end(r.publisher)}${ph}${link(r)}`;
    }
    case "webpage":
      return `${head} <i>${r.title}</i>. ${r.accessed} tarihinde ${r.url} adresinden erişildi.${ph}`;
    default:
      throw new Error(`Bilinmeyen kaynak türü: ${r.type} (${r.id})`);
  }
}

// Türk alfabesine göre yazar, aynı yazarda yıl sırası.
const collator = new Intl.Collator("tr", { sensitivity: "base", ignorePunctuation: true });
function sorted(refs) {
  return [...refs].sort((a, b) => collator.compare(authorList(a), authorList(b))
    || String(a.year).localeCompare(String(b.year)));
}

// ---------------------------------------------------------------- Politeknik Dergisi (numaralı) biçimi
// Yazım kurallarındaki örnek: Sözen A., Özbaş E., ... and Boran K., ''Başlık'', Dergi, 44: 73-80, (2014).
function authorsPoliteknik(r) {
  if (r.org) return r.org;
  const names = r.authors.map(([family, initials]) => `${family} ${initials}`);
  return names.length === 1 ? names[0] : `${names.slice(0, -1).join(", ")} and ${names[names.length - 1]}`;
}

function renderPoliteknik(r) {
  const parts = [authorsPoliteknik(r), `“${r.title}”`];
  const ph = r.placeholder ? [`<ph>${r.placeholder}</ph>`] : [];
  switch (r.type) {
    case "article": {
      const vol = r.volume ? `${r.volume}${r.issue ? `(${r.issue})` : ""}` : (r.issue || "");
      parts.push(`<i>${r.container}</i>`, [vol, r.pages].filter(Boolean).join(": "));
      break;
    }
    case "book":
      parts.push(r.publisher, r.place);
      break;
    case "chapter":
      parts.push(r.event || r.container, r.place, r.pages, ...ph);
      break;
    case "thesis":
      parts.push(r.degree, [r.institution, r.institute].filter(Boolean).join(" "));
      break;
    case "report":
      parts.push(r.number || r.series, r.publisher, r.place);
      break;
    case "webpage":
      return `${parts.join(", ")}, ${r.url}, (Erişim tarihi: ${r.accessed}).`;
    default:
      throw new Error(`Bilinmeyen kaynak türü: ${r.type} (${r.id})`);
  }
  if (r.type !== "chapter") parts.push(...ph);
  return `${parts.filter(Boolean).join(", ")}, (${r.year}).`;
}

// ---------------------------------------------------------------- yazar–yıl atıflarını numaralı [n] biçime çevirme
// Metin yazar–yıl biçiminde yazılır (kaynaklar.json'daki "cite"); numaralar ilk geçiş sırasına göre verilir.
//   parantez içi:  (Bellman, 1962; Held ve Karp, 1962) → [3, 4]   (ör. ...; ...) → [..]
//                  (<i>…</i>, GSX; Sengoku ve Yoshihara, 1998) → (<i>…</i>, GSX) [7]
//   anlatı:        Kuzu vd. (2014) → Kuzu vd. [5]
function numberer(refs) {
  const esc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const keys = refs.map((r) => {
    const i = r.cite.lastIndexOf(", ");
    return { id: r.id, name: r.cite.slice(0, i), year: r.cite.slice(i + 2) };
  });
  const byCite = new Map(keys.map((k) => [`${k.name}, ${k.year}`, k.id]));
  const narrative = keys.map((k) => ({ ...k, re: new RegExp(`${esc(k.name)}(['’][a-zçğıöşü]+)? \\(${esc(k.year)}\\)`, "g") }));
  const order = [];
  const num = (id) => { let i = order.indexOf(id); if (i < 0) { order.push(id); i = order.length - 1; } return i + 1; };
  const fmt = (ns) => {
    ns = [...new Set(ns)].sort((a, b) => a - b);
    const out = [];
    for (let i = 0; i < ns.length;) {
      let j = i;
      while (j + 1 < ns.length && ns[j + 1] === ns[j] + 1) j++;
      out.push(j - i >= 2 ? `${ns[i]}–${ns[j]}` : ns.slice(i, j + 1).join(", "));
      i = j + 1;
    }
    return `[${out.join(", ")}]`;
  };
  const strip = (p) => p.trim().replace(/^(ör\.|bkz\.)\s*/, "");

  function convert(text) {
    // 1) Numaralar metindeki geçiş sırasıyla verilir: önce tüm atıfların yerini topla.
    const found = [];
    for (const m of text.matchAll(/\(([^()]*)\)/g)) {
      let off = m.index + 1;
      for (const part of m[1].split(";")) {
        const id = byCite.get(strip(part));
        if (id) found.push({ at: off, id });
        off += part.length + 1;
      }
    }
    for (const k of narrative) for (const m of text.matchAll(k.re)) found.push({ at: m.index, id: k.id });
    found.sort((a, b) => a.at - b.at).forEach((f) => num(f.id));
    // 2) Değiştir.
    text = text.replace(/\(([^()]*)\)/g, (whole, inner) => {
      const ids = [], rest = [];
      for (const part of inner.split(";")) {
        const id = byCite.get(strip(part));
        if (id) ids.push(id); else rest.push(part.trim());
      }
      if (!ids.length) return whole;
      return (rest.length ? `(${rest.join("; ")}) ` : "") + fmt(ids.map(num));
    });
    for (const k of narrative) text = text.replace(k.re, (m, suf) => `${k.name}${suf || ""} [${num(k.id)}]`);
    return text;
  }
  return { convert, order };
}

module.exports = { load, render, sorted, authorList, renderPoliteknik, numberer };
