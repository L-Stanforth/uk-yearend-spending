# Phase 3 review, chunk 3: accessibility

**Standard:** WCAG 2.1 AA | **Date:** 02/01/2027 | **Site:** the strict build of `site/` against `data-2026-11-r4`, all six pages at their default filters

## What I checked
- **In-page checks on every page:** text contrast for every visible text node against its real background, names for links, buttons and form controls, landmarks, heading order, page titles and language, duplicate ids, positive tabindex, and whether each chart has a text alternative. I wrote the checks myself and ran them in the browser, rather than loading an outside scanner.
- **Keyboard:** the tab order on the home page, the focus indicator on links and buttons, and picking a filter value with the keyboard alone.
- **Reflow:** every page at 320 CSS pixels wide (the same as 400% zoom).
- **Charts:** the theme's colours against white (1.4.11), and whether each chart has a table with the same data.

## Summary
**Issues found:** 11 | **Critical:** 0 | **Major:** 5 | **Minor:** 6

What passes: every page has a title, `lang="en"`, one `main` landmark, one h1 and headings in order. Every link and button has a name. Body text, headings, captions and table text all pass contrast. Every page reflows at 320px except one control, and the data tables scroll inside their own box, which WCAG allows. Focus moves in a logical order and is always visible.

Six of the issues come from the Legacy Evidence components the site pins (40.1.8, ADR 0018), not from my pages. I can only fix those by patching the components or by working around them.

I've fixed the five in my own pages and theme (issues 1 to 5, see [What I fixed](#what-i-fixed)). The other six are left as known limits of Legacy Evidence.

## Findings

#### Perceivable
| # | Issue | WCAG criterion | Severity | Where | Recommendation |
|---|-------|---------------|----------|-------|----------------|
| 1 | Five charts have no text alternative and no table with the same data: the March index by year (Home), both cash vs accruals scatter plots (Phasing), underspend by year (Budget vs actual) and the late spend-up scatter plot (Forecast accuracy). The charts are canvases, so a screen reader finds nothing there. | 1.1.1 Non-text content | 🟡 Major | My pages | Add a table under each, as the other eleven charts already have. |
| 2 | Two chart colours are under 3:1 against white: non-pay and cash orange `#f47230` (2.88:1) and the "Named departments" grey `#9c9c9c` (2.75:1). | 1.4.11 Non-text contrast | 🟡 Major | `evidence.config.yaml` | Darken them to about `#e8662a` (3.3:1) and `#8f8f8f` (3.2:1), then rerun the colour-blind palette check. |
| 3 | The green comparison on the home page tiles (▲ +0.01 vs year before) is 3.30:1, where small text needs 4.5:1. | 1.4.3 Contrast | 🟡 Major | Evidence's BigValue | Set a darker positive colour in the theme, such as `#15803d` (5.0:1), if the pinned version reads one; otherwise use a text-only comparison. |
| 4 | Series are told apart by colour alone: pay and non-pay, cash and accruals, and the selected department against the named departments. The legend names them, but only by a swatch. | 1.4.1 Use of colour | 🟢 Minor | My pages | Where a chart has a table (issue 1), the table carries the same information. Direct labels or marker shapes would go further. |
| 5 | At 320px, the "Published figures" dropdown on Data and method is wider than the screen, and the page's main area clips it. Moving focus to it shifts the whole page sideways, cutting off the start of each line, with no way to scroll back. | 1.4.10 Reflow | 🟡 Major | My page (long option text) | Shorten the option labels so the control fits in 320px. |
| 6 | None of the charts has an accessible name (the 16 canvases have no `role` or `aria-label`). | 1.1.1 Non-text content | 🟢 Minor | Evidence's charts | With issue 1 fixed, each chart has a heading and a table, so this matters less. A fix needs a patched component. |

#### Operable
| # | Issue | WCAG criterion | Severity | Where | Recommendation |
|---|-------|---------------|----------|-------|----------------|
| 7 | After a value is picked from a dropdown, focus drops to the page body instead of going back to the dropdown, so a keyboard user starts again from the top of the page. | 2.4.3 Focus order | 🟡 Major | Evidence's Dropdown | Patch the component to return focus to its button. |
| 8 | There's no skip link, so a keyboard user tabs through the logo, the menu, seven sidebar links and the breadcrumb before the filters on every page. The headings and the `main` landmark give screen reader users a way past them. | 2.4.1 Bypass blocks | 🟢 Minor | Evidence's layout | Add a "Skip to content" link in a custom layout. |

#### Understandable
| # | Issue | WCAG criterion | Severity | Where | Recommendation |
|---|-------|---------------|----------|-------|----------------|
| 9 | The data tables' search boxes have only a placeholder ("Search"), and their page-number inputs have no label at all (Phasing, Forecast accuracy, Data and method). | 3.3.2 Labels or instructions | 🟢 Minor | Evidence's DataTable | Patch the component to add an `aria-label` to each. |

#### Robust
| # | Issue | WCAG criterion | Severity | Where | Recommendation |
|---|-------|---------------|----------|-------|----------------|
| 10 | "March as first reported" on Phasing is a checkbox inside a button: two tab stops for one control, and the checkbox itself has no name. | 4.1.2 Name, role, value | 🟢 Minor | Evidence's Checkbox | Patch the component, or use a two-option dropdown instead. |
| 11 | The sidebar links aren't in a `nav` landmark, so screen reader users can't jump to or past the site's navigation. | 1.3.1 Info and relationships | 🟢 Minor | Evidence's layout | Wrap the sidebar in `nav` in a custom layout, with the skip link (issue 8). |

## Colour contrast check
| Element | Foreground | Background | Ratio | Required | Pass? |
|---------|-----------|------------|-------|----------|-------|
| Body text, headings, captions, table text | theme text colours | white | ≥ 4.5:1 | 4.5:1 | ✅ |
| Positive comparison on a tile | `#16a34a` | white | 3.30:1 | 4.5:1 | ❌ |
| Pay, accruals, selected and "fell" blue | `#257de0` | white | 4.13:1 | 3:1 | ✅ |
| "Rose" red | `#ec4647` | white | 3.79:1 | 3:1 | ✅ |
| Non-pay and cash orange | `#f47230` | white | 2.88:1 | 3:1 | ❌ |
| "Named departments" grey | `#9c9c9c` | white | 2.75:1 | 3:1 | ❌ |
| Link focus outline | `#e59700` | white | about 2.2:1 | none in 2.1 | ✅ (2.4.11 in WCAG 2.2 would ask for more) |

## Keyboard navigation
| Element | Tab order | Enter/Space | Escape | Arrow keys |
|---------|-----------|-------------|--------|------------|
| Logo, menu, sidebar links | 1–10, in reading order | Follow the link | — | — |
| Filter dropdowns | After the sidebar, left to right | Opens the list, picks a value | Closes the list | Move through the values |
| Links in the text | After the filters, in reading order | Follow the link | — | — |
| Charts | Not focusable | — | — | — |

## Screen reader
I didn't test with VoiceOver or NVDA. The names and roles above come from the accessibility tree, which is what a screen reader reads, but the order things are announced in and how the dropdowns sound still need a real check.

## Priority fixes
1. **Tables for the five charts without one (issue 1):** without them, a screen reader user can't get the trend in the March index, underspend by year, or either scatter plot at all.
2. **Chart and comparison colours (issues 2 and 3):** these affect low-vision readers on every chart with an orange or grey series, and on the home page tiles. It's a theme change and one colour check.
3. **The 320px dropdown (issue 5):** a short label fixes the one page that doesn't reflow.
4. **Evidence's components (issues 6 to 11):** focus going back to the dropdown matters most. These need a patched component or a custom layout, so they're a decision of their own: patch the pinned version, or leave them as known limits of Legacy Evidence and say so on the site.

## What I fixed
| # | Fix | Checked by |
|---|-----|------------|
| 1 | Tables under the March index by year (Home), underspend by year (Budget vs actual) and the late spend-up scatter plot (Forecast accuracy). The two cash vs accruals charts on Phasing already had their values (K07, K08, K30) in the KPI table further down, so the text under them now links to it rather than repeating it. | Every chart on the site now has a table with its data. |
| 2 | Orange `#f47230` → `#e0601c` (3.58:1) and grey `#9c9c9c` → `#8f8f8f` (3.23:1), light mode only, as the site has no dark mode. | The dataviz palette validator: blue and the new orange pass every check (colour-blind separation ΔE 27.2). With the grey added, everything passes except its chroma floor, which only says it reads as grey, as it's meant to for context. |
| 3 | A `positive` colour of `#15803d` in the theme, which the pinned BigValue reads for its comparison. No component patch needed. | 5.02:1. The in-page check finds no contrast failures on any page. |
| 4 | No change of its own: with issue 1 fixed, every chart's series are named in a table as well as by colour. | As issue 1. |
| 5 | The dropdown shows "PSS November 2026" for Public Spending Statistics, and the text below spells out the abbreviation. The filter still uses the full name. | At 320px the control ends at 309px and the page doesn't scroll sideways. The reconciliation sentence and table still follow the dropdown. |

