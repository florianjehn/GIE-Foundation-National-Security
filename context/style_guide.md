# Style guide: GIE Foundation

How to make slides, figures, web pages and texts that look and sound like the **GIE Foundation**. The GIE Foundation is an independent policy and research think tank (501(c)(4), Washington, DC) working on stability and resilience in democracies: drivers of instability, European resilience, AI and democracy, financial geopolitics. Website: https://www.giefoundation.net/

**Name:** always write *GIE Foundation*. Never an abbreviation of it, never the name written out in full.

This guide is written for LLM assistants (and humans) producing material for the GIE Foundation. The slide template is `gie_foundation_template.pptx`; its example slides show how each layout is meant to be used.

---

## 1. The idea: Roman minimalism

A serious think tank look with two clear influences:

- **Japanese minimalism** (woodblock prints): a pale stone ground, flat fields of one ink colour, lots of empty space, and one small warm accent like the red seal on a print.
- **Rome** (Cole's *Course of Empire*, Roman architecture, strategy-game art): shows in **form and structure**. The **arch** (a doorway) is the signature shape. It runs through the deck as a line or a flat shape: a hairline doorway on the teal title, section and closing slides and on statement slides, a teal doorway on quote slides, an arcade for key numbers, small tablets for recommendations, and a tiny arch around every slide number. Inscription-style spaced capitals, Roman numerals and a thin plinth under arches and pictures complete it.

The two meet in flat, block-print-like compositions: a teal colour field with white type and a fine doorway outline. The teal fields open, structure and close a talk. Content, figure, chart, table and picture slides have no large arch, only the small number arch, so the evidence carries them.

It should look composed and slightly monumental, never like a game menu or a museum poster. No laurel wreaths, column clip art, marble textures, meander bands, Trajan-style fonts or gold. When in doubt, remove an element.

## 2. Colour

### Tokens

| Role | Name | Hex | Use |
|---|---|---|---|
| Background | Stone | `#F4F4F3` | Default background for slides and web sections |
| Panel | White | `#FFFFFF` | Panels, white-background figures, cards on the web |
| **Primary** | **Teal** | `#329190` | Logo colour. Title rule, numerals, key numbers, chart highlight, large text only |
| Text teal | Deep teal | `#1F6463` | Teal for small text: labels, links, table headers |
| Headings | Charcoal | `#4F4F4F` | Titles and headings, second-level text |
| Body | Black | `#000000` | Body text |
| Secondary text | Muted | `#6B6B69` | Credits, sources, captions, footer, slide numbers |
| Line | Hairline | `#D6D6D3` | Rules, column lines, table lines, grid |
| **Accent** | **Terracotta** | `#A8533B` | The one warm accent: at most one element per slide (a highlighted number, a second chart series) |
| Data | Pale teal | `#A9D3D2` | De-emphasized/context bars |
| Data | Travertine | `#C9B99A` | Fifth chart series only |
| Data | Context grey | `#BDBDBA` | "Other" in charts, never a category of its own |

Teal, white, stone, charcoal and black are the colours the GIE Foundation gave us; the rest are derived from them or from the mood board (terracotta from the bonsai print and Roman brick, travertine from Roman stone).

### Rules
- **Mostly stone, black and charcoal.** Teal appears in small, sharp doses (one rule, numbers, one bar). Terracotta at most once per slide, often not at all: a highlighted number or the second chart series. Never as a decorative mark.
- **Highlight by contrast**: everything else pale teal or grey, the one thing that matters teal (or terracotta if teal is already taken by the series).
- Contrast on stone (WCAG): black 19.1, charcoal 7.4, deep teal 6.2, muted 4.9, terracotta 4.8. These are fine for text at any size. **Teal is 3.4:1**: only for text of 24 pt and up (titles, numerals, key numbers), never for small labels or links; use deep teal there. Pale teal and travertine are never text colours.
- **Teal fields**: the title slide without a picture, section and closing slides have a full teal background with white text (3.8:1, so large text only: titles, numerals, lead lines of 20 pt and up). The white logo is used there. No other full-colour backgrounds.
- No other colours, no gradients, shadows, glows or textures.

## 3. Typography

- **One family: Roboto** (as on the website). Hierarchy through weight, size and space:
  - **Roboto Light**: large type (title slide 40–44 pt, statements 32–36 pt, quotes 30 pt, key numbers 60 pt, section numerals 120 pt), lead text 18 pt
  - **Roboto Regular**: slide titles 30 pt, body 20 pt (second level 17 pt), tables 16 pt, credits 8 pt
  - **Roboto Medium**: only the small spaced-caps labels
- **Inscription labels**: kicker above the title, author line, column heads, table headers, footer items. All caps, 9 pt (10 pt in tables), letter-spaced ~0.3 em (`spc="300"` in pptx, `letter-spacing: 0.3em; text-transform: uppercase;` on the web), deep teal or muted. A few words only, never sentences. This is the main Roman reference: it echoes carved capitals.
- **Roman numerals** for sections (I, II, III …) and numbered policy recommendations. On section slides the numeral sits between two short teal bars (the overline/underline that Roman inscriptions used to mark numbers); without them a sans-serif "II" reads like a pause icon. Arabic numerals for everything else (slide numbers, data, dates).
- **No bold for emphasis**, no italics except for titles of works. Emphasis through colour (one teal or terracotta word or number) or by giving the point its own slide.
- **Sentence case** for titles and headings (*"Why democracies cope better with crises"*). The website uses title case in article titles; slides and new pages use sentence case.
- Left-aligned text; centred only on the closing slide. Line spacing ~1.1 for body text.
- Numbers: space before % (`48 %`), `~` for approximations, `×` for multiples, en dash for ranges (`1–2 years`).
- Fallback when Roboto is missing: Arial/Helvetica. Install Roboto (Google Fonts, free) on machines that present GIE Foundation slides; the template uses the family names `Roboto`, `Roboto Light` and `Roboto Medium`, which come with the static Roboto font files.

## 4. Shapes and structure

The full kit. Nothing outside this list.

1. **The arch**: a rectangle with a semicircular top (pptx custom geometry, see `arch_geom` in the build script; CSS `border-radius: 999px 999px 0 0` on a tall box or `clip-path`). Always a true semicircle (the radius is half the width), never squashed. Uses:
   - **Doorway outline**: a hairline arch (open at the bottom) on a plinth. On teal slides in pale teal (empty on the title slide, holding the numeral on section slides, the closing line on the closing slide); on statement slides in teal, standing on the base line at the right.
   - **Teal doorway**: a flat teal arch on quote slides, holding a white quotation mark.
   - **Arcade**: three white arches side by side for key numbers.
   - **Tablets**: small teal arches with white Roman numerals for policy recommendations.
   - **Number arch**: a small teal hairline arch around the slide number in the footer, on every slide with a footer.
2. **Plinth**: a thin teal (white on teal, charcoal under a teal arch) bar slightly wider than the arch or picture, directly below it. Every arch and every tall title/statement picture stands on one.
3. **Title rule**: a short teal bar (0.55 in × ~2 pt) under the title. Once per slide.
4. **Base line**: a full-width hairline above the footer (logo left, slide number in its arch right). Doorways stand on it.
5. **Column lines**: vertical hairlines between columns on two-column slides.
6. **Inscription bars**: two short bars framing a Roman numeral (section slides).
7. Bullets: a teal en dash (–); second level a grey en dash.

Arches are flat shapes only. **Pictures are never cropped to an arch** (it looks odd); they stay sharp rectangles.

Not allowed: large empty white arches (they read as holes; white arches only when they hold content, as in the arcade), rounded rectangles, circles, icons as decoration, drop shadows, textures (marble, paper, parchment), Roman ornament (laurels, meanders, column clip art, eagles, SPQR), Japanese ornament (enso circles, cherry blossoms, brush strokes), more than one large arch type per slide (the small number arch doesn't count).

## 5. Layout

- 16:9 (13.33 × 7.5 in). Margins 0.75 in left/right. Kicker at 0.6 in, title bottom at ~1.7 in, title rule at 1.88 in, content from 2.2 in, sources at 6.55 in, base line at 6.86 in, footer below it.
- **Leave space empty.** A slide that is half empty is fine; it is the Japanese half of the look. Never fill space with extra decoration or by making text bigger.
- Rhythm: a talk alternates calm stone content slides with a few strong ones (teal title/section slides, the arcade, quote). Don't put the strong ones back to back.
- One idea per slide. When in doubt, split.
- Symmetry and order: elements line up on the margins and a column grid. Asymmetric splits (text left, picture column right) are welcome; the order comes from alignment, not from centring everything.
- Picture and text side by side, never text on top of a busy picture.

## 6. Pictures and figures

- **Mood**: calm, classical, a little dramatic in the light. Good sources:
  - Public-domain paintings (PD-Art), e.g. Thomas Cole's *The Course of Empire* (the series on the mood board), Hubert Robert, Piranesi etchings, Caspar David Friedrich, Japanese woodblock prints (Hokusai, Hiroshige, Kawase Hasui), via Wikimedia Commons, the Met Open Access, Rijksmuseum or Art Institute of Chicago (CC0).
  - Photos of Roman/classical architecture with a clear license (Wikimedia Commons with CC BY/BY-SA or public domain, Unsplash licence). Prefer calm, low-saturation shots (overcast, early morning) over postcard sunsets.
  - NASA imagery (public domain), e.g. Black Marble night lights, which the GIE Foundation already uses on its website.
- **Copyrighted art is off limits**: the game covers and concept art (Total War, StarCraft, the Napoleonic paintings), *Avatar* and Pinterest pins on the mood board are references for the feel only.
- Sharp rectangular crops, tall for title, contact and statement pictures (pick tall subjects: a column, a tower, a figure). Never arch-shaped or circular crops, no filters or duotones. Keep the subject in view when cropping (`insert_picture(..., focus_x=...)` in the build script).
- **Every picture needs a credit** (logo excepted): 8 pt muted text directly under the picture, e.g. `Image: Thomas Cole, The Course of Empire: Desolation, 1836 (public domain)`, `Image: NASA Earth Observatory, Black Marble 2012 (public domain)`, `Figure: Xia et al. 2022, Nature Food (CC BY 4.0)`. Check source and license before using a picture; if unclear, ask.
- A picture has to show what the slide is about (a parliament chamber for "legislatures", not a random facade).
- Figures from papers: prefer redrawn versions in the chart style below. White-background figures sit on a white panel or get redrawn on stone.

## 7. Slides

Use `gie_foundation_template.pptx`. Its example slides show how each layout is meant to be used.

| Layout | Use | Placeholders (idx) |
|---|---|---|
| `GIE Foundation Title` | Opening slide with a tall picture on a plinth | title, 10 kicker, 11 subtitle, 14 author line, 13 picture, 12 credit |
| `GIE Foundation Title no Image` | Teal field, white type, doorway outline | title, 10, 11, 14 |
| `GIE Foundation Section` | Teal field, Roman numeral in a niche | 10 numeral, title, 11 description |
| `GIE Foundation Content` | Title and bullets | 10 kicker, title, 1 text, 12 source |
| `GIE Foundation Content Image` | Bullets with a tall rectangular picture | 10, title, 1, 13 picture, 12 credit |
| `GIE Foundation Two Columns` | Claim/response, before/after | 10, title, 15/16 column heads, 1/2 text |
| `GIE Foundation Statement` | One sentence that matters, doorway outline | title, 11 line below, 12 source |
| `GIE Foundation Statement Image` | Statement next to a tall picture | 13 picture, 12 credit, title, 11 |
| `GIE Foundation Key Numbers` | Three numbers in an arcade of arches | 10, title, 20–22 numbers, 23–25 labels, 12 source |
| `GIE Foundation Quote` | Quote next to a teal doorway | title (quote), 11 attribution |
| `GIE Foundation Text Chart` | Short text and a native chart | 10, title, 1, 14 chart, 12 source |
| `GIE Foundation Text Table` | Lead line and a table | 10, title, 11 lead, 14 table, 12 source |
| `GIE Foundation Figure` | One large figure | 10, title, 13 picture, 12 credit |
| `GIE Foundation Recommendations` | Up to four policy recommendations on teal tablets I–IV | 10, title, 30–33 |
| `GIE Foundation Contact` | Thank you, contact lines, tall picture | title, 40 contact lines, 13 picture, 12 credit |
| `GIE Foundation Closing` | Teal field, closing line in an arch, white logo | title |

- Remove placeholders you don't fill (empty kicker, empty source line), so no prompt text is left.
- Key numbers: teal by default; colour the one number the slide is about terracotta.
- Native charts: pale teal bars with one teal bar, data labels on the bars, no value axis, no grid, category axis as a hairline, Roboto 12 pt. Tables: no fills, spaced-caps deep-teal header, hairlines between rows.
- Contact details: the template uses placeholders (`name@example.org`). Ask for the real address. Use `giefoundation.net`; the office address on the website is 1717 N Street NW, Washington, DC.
- Check every render (LibreOffice: `soffice --headless --convert-to pdf`) for overflow, leftover prompt text, missing credits and anything that breaks sections 2–6.

## 8. Charts and plots

- **Categorical order: teal, terracotta, charcoal, pale teal, travertine.** At most five categories; group the rest into "Other" in context grey, or use small multiples.
- **Highlight**: all bars/lines pale teal or context grey, the one that matters teal.
- Sequential data and maps: stone → pale teal → teal → deep teal. Diverging: terracotta ↔ stone ↔ teal. No rainbow/jet.
- No vertical grid lines through bars, no box around the axes, no tick marks. Light horizontal hairlines only when values have to be read off the axis; otherwise label the bars directly.
- Label lines at their ends instead of using a legend; if a legend is needed, no frame.
- Plot titles left-aligned, charcoal, sentence case, ideally stating the finding (*"Share of people living in autocracies has doubled since 2005"*). Axis labels muted, units in parentheses.
- Roboto throughout; background stone for slides and web, white for print/journal figures. PNG at 300 dpi, SVG/PDF for print.
- Maps: Winkel Tripel or Equal Earth, coastlines as muted hairlines.
- Every figure gets a source line where it is used.

## 9. Web

The site runs on Squarespace with Roboto and a card-based layout. New pages and future redesigns should follow these tokens:

```css
:root {
  --stone: #F4F4F3;  --white: #FFFFFF;  --teal: #329190;  --deep-teal: #1F6463;
  --charcoal: #4F4F4F;  --black: #000000;  --muted: #6B6B69;
  --hairline: #D6D6D3;  --terracotta: #A8533B;
  --font: "Roboto", "Helvetica Neue", Arial, sans-serif;
}
body { background: var(--stone); color: var(--black); font-family: var(--font);
       font-size: 1.0625rem; line-height: 1.65; font-weight: 400; }
h1, h2 { color: var(--charcoal); font-weight: 300; letter-spacing: 0; }
h3 { color: var(--charcoal); font-weight: 400; }
h2::after { content: ""; display: block; width: 3rem; height: 2px;
            margin-top: 0.6rem; background: var(--teal); }
a { color: var(--deep-teal); text-underline-offset: 3px; }
a:hover { color: var(--teal); }
.label, nav a { font-weight: 500; font-size: 0.75rem; letter-spacing: 0.3em;
                text-transform: uppercase; color: var(--muted); }
.card { background: var(--white); padding: 1.75rem; }
.button { border: 1px solid var(--deep-teal); color: var(--deep-teal);
          padding: 0.7rem 1.4rem; font-weight: 500; font-size: 0.75rem;
          letter-spacing: 0.3em; text-transform: uppercase; background: none; }
hr { border: 0; border-top: 1px solid var(--hairline); }
* { border-radius: 0 !important; box-shadow: none !important; }
.arch { aspect-ratio: 3 / 5; background: var(--teal);
        border-radius: 9999px 9999px 0 0 !important; }   /* flat shape, never on <img> */
.plinth { height: 3px; background: var(--teal); margin: 0 -0.5rem; }
```
- Text width ~42 rem for commentaries, generous space between sections.
- Commentary lists: date and author as spaced-caps labels, title in sentence case, one-line teaser, "Read more →" link. Thumbnails optional, rectangular, credited.
- Hero images: calm and credited. Either full width (the Black Marble map works well) or a tall picture beside the heading on a plinth; always rectangular. A flat teal `.arch` block can stand beside a heading as decoration. Section dividers on long pages can use a teal field with white text, like the section slides.
- Must work at phone width without horizontal scrolling.

## 10. Writing: the GIE Foundation house voice

GIE Foundation texts speak as an institution ("we", "the GIE Foundation") for an audience of policymakers, researchers and the informed public. The model is the evidence style of the essay on democracies in crisis (https://florianjehn.github.io/Societal_Collapse/2026-02-02-democracies_crisis/) and the GIE Foundation's commentaries, with a disciplined slide style: say the claim plainly, back it up, name the limits, recommend something concrete. Before writing a lot, read that essay and one or two recent commentaries.

**Test for every paragraph and slide:** *Would a careful researcher say this out loud to a minister?* If it sounds like a press release, a manifesto or a polished AI summary, rewrite it.

**Structure of a commentary**
- Open with something concrete: an event, a date, a number (*"In July 2026, the Chinese frontier model developer Moonshot AI released Kimi K3 under open weights."*). Then say in one or two sentences what the piece argues.
- Headings are claims or plain questions in sentence case: *"Strong democracies are a necessity for crisis management"*, *"Why wargaming?"*, *"Europe's lag"*. Avoid the "Topic: subtitle" colon pattern.
- Build the case: historical evidence → current evidence → counterarguments → what follows. Present studies one at a time: what they did, what they found, the catch.
- End with **numbered policy recommendations**: who should do what, one per point, concrete enough to check later (*"Parliaments: set up a standing AI oversight commission"*). Then a short conclusion and an author-date reference list with DOIs/URLs.

**Voice**
- Plain and direct, first person plural: *"We think"*, *"In our view"*, *"We could not find any study on X"*. Take a position; the GIE Foundation argues for democracy, oversight and resilience and says so.
- Calibrated hedging: hedge where the evidence is thin, not everywhere. Name the limits openly where they matter, sometimes right after a claim, sometimes in a paragraph or section of their own on counterarguments and limits (*"This is more speculative"*, *"Attribution to AI is not yet established"*). Don't attach a caveat to every sentence, and still say what follows.
- Numbers with context: *"~72 % of the world's population (so roughly 5.8 billion people)"*. Cite sources (author-date) for every number.
- Define jargon in one plain line the first time it appears (*"This is called state capacity: the ability of a state to actually do what it decides."*), with an everyday picture where one exists.
- Signposts in the style of that essay: *"Put simply,"*, *"From a historical perspective,"*, *"Once again, this indicates…"*, *"This is quite concerning"*, *"quite"*, *"pretty much"*, *"Still,"*, *"Though,"*, *"This means"*.
- Sentences: mix long, well-built sentences with short ones that land the point (*"Democratic participation is time-intensive."*). Cut stacked clauses; if a sentence needs two semicolons, split it.
- Humour: rare and dry, mostly in word choice; none in policy recommendations. No sarcasm about named people or countries. No swearing.
- Spelling: American English (the GIE Foundation is US-registered), -ize/-yze (organize, analyze). Use the same spelling throughout a piece.

**Slides and talks**
- Titles short and conversational but serious. Mix: a question (*"Why do democracies cope better?"*), the finding as a statement (*"Autocracies decide faster, and worse"*), a plain label for sections (*"What the evidence says"*). A series of related slides can use an arrow: *"Drivers of instability→AI"*.
- **Less text than you think**: 3–4 bullets of ~3–7 words, no full stops, no sub-bullets if avoidable. Statement and quote slides: 1–2 lines. Details, dates and caveats go into the speaker notes.
- Useful formats: `→` for chains (*"Faster decisions → more errors"*), `>` for rankings, *"Term: plain explanation"*, claim/response columns.
- Full reference at the bottom of the slide whenever a finding comes from a paper.
- Speaker notes are short bullet fragments (3–6): the point, the number, the catch, the transition. Never a script.

**Don't**
- No aphorisms or poetic closers (*"Institutions fail slowly, then all at once"*, *"Democracy dies in silence"*). Closers are short and literal: *"Resilience is built before the crisis"*, *"Now we have to put in the work."*
- No colons or em-dashes used as dramatic pivots (*"To put it plainly and starkly: the arms race framing is a trap."*, *"1945: the bomb"*). State the claim directly: *"The arms race framing is a trap."*
- No three-part slogans (*"Enforce now, recalibrate deliberately, defer nothing"*) and no polished triads of abstract labels.
- No both-sides hedging that ends nowhere. Say what we think and why.
- No full sentences with periods in slide bullets, no meta text on slides.
- Avoid AI-sounding vocabulary and constructions: crucial, landscape, lens, delve, underscores, profound, pivotal, nuanced, navigate, robust (unless statistical), Moreover, Furthermore, Additionally, Importantly, "In short", "not only … but also", "it's not X, it's Y", "The question is not whether … but …", "reveals a fundamental tension", "in an increasingly complex world". Some existing commentaries use these; don't copy them.

## 11. Checklist

- [ ] Stone background (teal fields only on section and closing slides), black/charcoal text, terracotta at most once per slide; no colours outside section 2
- [ ] Teal never used for text below 24 pt (deep teal instead)
- [ ] Roboto only; Light for large type, Medium only for spaced-caps labels; no bold/italic emphasis; sentence case
- [ ] Arches are flat shapes (never picture crops), true semicircles on a plinth, at most one large arch type per slide, none on figure/chart/table/picture slides; no circles, no ornaments, textures or rounded rectangles
- [ ] Every picture public domain or licensed, with a credit; no game/book art from the mood board
- [ ] Every finding and number has a reference
- [ ] Charts: ≤5 categories in the fixed order, one highlight, direct labels, no vertical grid lines
- [ ] Text passes the "say it out loud to a minister" test; slide bullets are short fragments
- [ ] Rendered and inspected (overflow, prompt text left over, contrast)

## 12. Code conventions

Build scripts: Python 3.13 with **uv** (`uv sync`, `uv run python src/<module>.py`, never conda or bare pip), reusable logic in `src/`, PEP 8 + Ruff (line length 88, rules E/F/I), short functions with docstrings (summary, `Arguments:`, `Returns:`), `print()` instead of logging, no unit tests (outputs are checked visually). The template is built by `src/gie_foundation_template.py` with the tokens in `src/gie_foundation_palette.py`. Never claim a deck works without rendering and inspecting it.
