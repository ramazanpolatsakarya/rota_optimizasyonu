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

module.exports = { load, render, sorted, authorList };
