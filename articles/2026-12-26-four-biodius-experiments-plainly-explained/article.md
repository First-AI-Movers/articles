---
title: "Four Biodius Experiments, Plainly Explained: When We Tried to Break Our Own AI-Assisted Biology"
author: "Dr. Hernani Costa"
author_url: "https://drhernanicosta.com"
author_linkedin: "https://www.linkedin.com/in/hernani-costa-ai-ceo-firstaimovers/"
publication: "First AI Movers"
publication_url: "https://firstaimovers.com"
canonical_url: "https://radar.firstaimovers.com/four-biodius-experiments-plainly-explained"
published_date: "2026-12-26"
license: "CC BY 4.0"
---

> **TL;DR:** A short guide to four experiments in the Biodius preprint: a heavier system that did not win, a causal story left open, a signal that did not replicate.

AI can write a convincing biological story in minutes. On its own, it cannot tell you whether the story is true. The Biodius preprint reports four experiments built to ask one narrow question: can a research workflow make unsupported conclusions harder to keep?

This is a short guide to the longer plain-language article on the Biodius site. The preprint is a technical report and is not peer reviewed. Nothing here is medical information, and nothing here supports a clinical claim.

Read the full plain-language article: [When we tried to break our own AI-assisted biology: four experiments, plainly explained](https://biodius.com/research/four-experiments-plainly-explained/).

## The results in brief

The most useful results were often the unflattering ones. A heavier system did not beat a simpler one. A causal story could not be settled with the public data available. A strong early signal did not show up in an independent test. None of this validates a drug target.

- **A heavier system.** We compared an elaborate research architecture with a strong baseline AI researcher on a fixed rubric of five dimensions. The baseline did better at recovering known biology, and on the other four dimensions the two were equivalent. There was one evaluator and one domain, so the honest reading is narrow. For transparency, the author's organization, Hernani Holding B.V., owns the heavier system.
- **A causal story that could not be decided (H3).** A proposed chain of cause in ulcerative colitis ended as "not evaluable on available public data". That is not the same as "false". It means the public data cannot settle the question.
- **A strong signal that did not hold up.** In one dataset of gut-resident immune cells, a gene called TTPAL was supported in 3 of 66 groups of T cells, with PP4 up to about 0.992, and those groups overlap within one donor lineage. In an unrelated cohort of T cells from peripheral blood the highest PP4 was 0.031, and the final state was "single dataset only".

## The tissue caveat

Gut-resident and blood T cells are related but not interchangeable, and the discovery and the challenge used different ones. A blood result weakens general confidence in the discovery, but it does not rule out an effect in the gut. It also does not show that TTPAL is irrelevant or that the discovery was wrong. What would help is a genuinely independent gut-resident cohort.

## What this does and does not show

Frozen questions, clear evidence boundaries and independent challenges can keep negative, discordant and not-evaluable outcomes useful instead of hiding them. It does not support a therapeutic target, a clinical intervention, a diagnostic, a safety claim or a general-purpose drug-discovery system.

## Read further

The technical report is on Zenodo: [doi:10.5281/zenodo.23100159](https://doi.org/10.5281/zenodo.23100159) (version 1.1, open access under CC BY 4.0). Where this guide and the preprint differ, the preprint is the reference. Radar readers can follow the same method in three earlier pieces: [the technical report](https://radar.firstaimovers.com/falsification-first-ai-biological-target-assessment), [Not Evaluable Is a Result](https://radar.firstaimovers.com/not-evaluable-is-a-result) and [0.992 Was Not Replication](https://radar.firstaimovers.com/pp4-0992-was-not-replication). More about us is on the [about page](https://radar.firstaimovers.com/page/about).

Biodius is a research line of Hernani Holding B.V. AI assistance was used in drafting this guide.

<!-- structured-data
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "Article",
  "headline": "Four Biodius Experiments, Plainly Explained: When We Tried to Break Our Own AI-Assisted Biology",
  "description": "A short guide to four experiments in the Biodius preprint: a heavier system that did not win, a causal story left open, a signal that did not replicate.",
  "datePublished": "2026-12-26T08:26:56.093173+00:00",
  "dateModified": "2026-12-26T08:26:56.093173+00:00",
  "author": {
    "@type": "Person",
    "@id": "https://radar.firstaimovers.com/page/dr-hernani-costa#dr-hernani-costa",
    "name": "Dr. Hernani Costa",
    "url": "https://radar.firstaimovers.com/page/dr-hernani-costa"
  },
  "publisher": {
    "@type": "Organization",
    "name": "First AI Movers",
    "url": "https://radar.firstaimovers.com",
    "logo": {
      "@type": "ImageObject",
      "url": "https://radar.firstaimovers.com/favicon.ico"
    }
  },
  "mainEntityOfPage": {
    "@type": "WebPage",
    "@id": "https://radar.firstaimovers.com/four-biodius-experiments-plainly-explained"
  },
  "image": "https://images.unsplash.com/photo-1581093588401-fbb62a02f120?w=1200&h=630&fit=crop&q=80",
  "speakable": {
    "@type": "SpeakableSpecification",
    "cssSelector": [
      ".article-body \u003e p:first-of-type",
      ".article-body \u003e p:nth-of-type(2)"
    ],
    "xpath": [
      "/html/body//article//p[1]",
      "/html/body//article//p[2]"
    ]
  }
}
</script>
-->