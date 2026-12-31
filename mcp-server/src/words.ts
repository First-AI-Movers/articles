/**
 * Word matching for Ask, without a model.
 *
 * Visitors say "company", "staff" and "rules"; the articles say "SME", "team" and
 * "governance". Both sides are reduced to the same concepts: a word loses its ending
 * ("invoices" -> "invoic"), and everyday words share one concept with the archive's own.
 */

const STOPWORDS = new Set(
  (
    "the and for are but not you your with what when where which who whom why how " +
    "does did doing done can could should would will shall may might must about into " +
    "from that this these those than then there their them they have has had was were " +
    "been being its our ours out over under very just also any all some such only own " +
    "same too more most other like get got make made use used using tell know want need " +
    "much many way ways thing things really actually please help whether because " +
    "good best makes require requires required apply applies follow today " +
    "even already let lets set simple little expect each month happens happen everything around " +
    "somewhere someone everyone anyone people ask asking asked myself themselves ourselves new " +
    "come comes give go goes going think look looks day daily here there really don doesn isn " +
    "didn won one two stop keep keeps turn"
  ).split(" ")
);

/** Several words with one meaning, joined before the text is split into words. */
const PHRASES: Array<[RegExp, string]> = [
  [/\b(?:small|medium|mid)[ -]?(?:sized? )?(?:(?:and|or|&) medium[ -]?(?:sized? )?)?(?:compan(?:y|ies)|business(?:es)?|firms?|enterprises?|offices?|shops?|teams?)\b/g, " sme "],
  [/\bmodel context protocol\b/g, " mcp "],
  [/\bretrieval[ -]augmented generation\b/g, " rag "],
  [/\b(?:eu )?ai act\b/g, " aiact "],
  [/\bartificial intelligence\b/g, " ai "],
  [/\b(?:pay|pays|paid|paying) off\b/g, " roi "],
  [/\b(?:return on investment|worth (?:it|the money|paying))\b/g, " roi "],
  [/\b(?:roll|rolls|rolled|rolling)[ -]out\b/g, " rollout "],
  [/\b(?:save|saves|saved|saving) (?:\w+ )?(?:time|hours)\b/g, " productivity "],
  [/\bpersonal data\b/g, " privacy "],
  [/\b(?:made|make|makes|making)(?: \w+)? up\b/g, " hallucination "],
  [/\bjob (?:applications?|applicants?|candidates?|interviews?)\b/g, " hiring "],
  [/\b(?:european|eu|new) (?:\w+ )?ai (?:law|rules|regulation)s?\b/g, " aiact "],
];

/** Each line is one concept. */
const SAME_MEANING = [
  "sme smb company business firm organization office shop",
  "staff employee worker colleague workforce team",
  "governance govern policy rule guideline guardrail oversight",
  "legal law lawyer attorney compliance regulation regulatory",
  "cost price pricing budget pay fee expensive cheap spend money",
  "roi profit payback worth",
  "safe safely safety secure security protect protection",
  "privacy private confidential gdpr",
  "training train learn literacy teach course upskill",
  "adoption adopt start begin beginner introduce implement implementation rollout roadmap",
  "customer client",
  "email mail inbox",
  "accounting bookkeeping accountant invoice finance financial",
  "choose select selection pick compare comparison evaluate evaluation",
  "vendor supplier provider",
  "risk danger dangerous worry worried",
  "data information",
  "replace replacement job",
  "productivity productive efficiency efficient faster",
  "answer reply respond response",
  "chatbot bot robot",
  "hiring hr hire recruit recruitment recruiting applicant candidate",
  "document file paperwork",
  "hallucination mistake error wrong pitfall",
  "tool app software platform",
];

/** A question that names AI, or a tool or law the archive is about, is in its field. */
const FIELD =
  /\b(?:ai|a\.i\.|artificial intelligence|chat ?gpt|openai|claude|anthropic|copilot|gemini|llms?|gpt|agents?|agentic|chatbots?|bots?|automat\w+|zapier|n8n|gdpr)\b/i;

export function isInField(question: string): boolean {
  return FIELD.test(question);
}

/** Strip common English endings. Both sides pass through it, so it need not give real words. */
export function stem(word: string): string {
  if (word.length <= 3) return word;
  let w = word.replace(/is(e|es|ed|ing|ation|ations)$/, "iz$1");
  if (w.endsWith("ies") && w.length > 4) w = w.slice(0, -3) + "y";
  else if (/(?:ss|sh|ch|x|z)es$/.test(w)) w = w.slice(0, -2);
  else if (/[^su]s$/.test(w)) w = w.slice(0, -1);
  if (w.endsWith("ation") && w.length > 7) w = w.slice(0, -5);
  else if (w.endsWith("ing") && w.length > 5) w = w.slice(0, -3);
  else if (w.endsWith("ed") && w.length > 4) w = w.slice(0, -2);
  if (/([bdgklmnprt])\1$/.test(w)) w = w.slice(0, -1);
  return w.length > 3 && w.endsWith("e") ? w.slice(0, -1) : w;
}

const CONCEPT_OF = new Map<string, string>();
for (const line of SAME_MEANING) {
  const words = line.split(" ");
  for (const word of words) CONCEPT_OF.set(stem(word), words[0]);
}

/** The distinct concepts of a text, without filler words. */
export function concepts(text: string): Set<string> {
  let t = text.toLowerCase();
  for (const [phrase, word] of PHRASES) t = t.replace(phrase, word);
  const found = new Set<string>();
  for (const word of t.match(/[\p{L}\p{N}]+/gu) ?? []) {
    if (word.length < 3 || STOPWORDS.has(word)) continue;
    const s = stem(word);
    found.add(CONCEPT_OF.get(s) ?? s);
  }
  return found;
}

const SHARED = new Set(CONCEPT_OF.values());

/** "Cost", "start" and "staff" are asked about everything; "gvisor" or "rag" is a subject. */
export function isSubject(concept: string): boolean {
  return !SHARED.has(concept);
}
