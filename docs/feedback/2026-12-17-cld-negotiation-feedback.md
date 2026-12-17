# Feedback on the prototype, and how to address it

Recorded 2026-12-17. The original notes are kept word for word at the end.
"My reading" marks an interpretation that still needs checking with the
people who gave the feedback.

## Direction

Develop riparia from a single water-treaty game into a tool for
understanding negotiation through causal loop diagrams (CLDs) and Raiffa's
negotiation analysis. The Indus game becomes its first worked case.

**Working question for a paper:** does building and changing a shared CLD
help negotiating parties see their alternatives, and the deals open to
them, differently from negotiation analysis alone?

## Summary

| # | Theme | What was said | What exists now | What to do | Priority |
|---|---|---|---|---|---|
| 1 | BATNA and score | What should be objective? What if nothing is agreed? | BATNA is an assumed 45 plus shifts | Derive it from a defined no-deal outcome and show the working | First |
| 2 | Justifying the CLD | Why this way and not another way? | Four loops, short stories, no evidence per link | Evidence table, one row per link | First |
| 3 | Changing the CLD | "CLD input change" | Diagram is fixed | Let users change a link and see BATNA and possible deals move | Second |
| 4 | Co-creation | Value lies in different sides getting together | Not built; "Map your understanding" is planned | Each side maps alone, then compare and merge | Second |
| 5 | Scientific diagram | This complexity is fine; one scientific diagram | 4-loop diagram, 23-variable draft map | One publication-quality figure | Second |
| 6 | Expert test | Online event, 5-10 negotiation experts, survey | Pre/post quiz and room dashboard | Session plan and survey | Third |
| 7 | Raiffa Academy | Make the link clear | Mentioned in the design only | One-page statement of the link | Third |
| 8 | AI extraction | AI that extracts a CLD is interesting | Not built | Small trial against a hand-coded CLD | Later |
| 9 | Paper | Could be a good paper if it is a convincing proof of concept | None | Outline once 1-3 are done | Later |

## 1. BATNA and score

**Problems found in the current model (period 1, Indus scenario):**

- The BATNA (45, shifted by storage and grievance) is not calculated from
  what happens without a deal. Scored like an offer, no deal is worth 93.5
  upstream and 59.2 downstream, against BATNAs of 47 and 44.
- **Downstream can never see red.** Its worst possible package scores 56.4
  and its BATNA can never rise above 54. Every offer beats its BATNA, so
  for downstream the BATNA plays no part in the decision.
- The no-deal package is almost upstream's wish list: large dam, fill any
  time, no data, no dispute mechanism. Failure therefore looks excellent
  for upstream, whose best possible package scores 97.1.
- Downstream gets about 52 of its 100 points from river outcomes that
  hardly differ between packages in an average year.

**Swapping in the no-deal score alone is not enough.** Only 61 of 8,640
packages would then be better for both sides, because upstream would have
almost nothing to gain from a treaty.

**Proposed fix, in order:**

1. Define "no deal" as a realistic situation, not upstream's wish list.
2. Add the costs of failure that the score leaves out (delay, legal,
   political, lost finance) as visible, named terms.
3. Rescale downstream's river outcomes so that good and bad treaties differ.
4. Set BATNA = the score of that no-deal situation, on the same scale as
   offers, recalculated each period.
5. Show the breakdown behind both numbers in the app.

**Done when** each side can meet offers worse than its BATNA, the zone of
possible agreement is neither nearly everything nor nearly nothing, and a
player can open the number and see where it comes from.

**What can be objective:** the river outcomes and the rule for calculating
the score. **What cannot:** the weights, which are each party's priorities.
Those should be elicited from the parties, or varied in a sensitivity
test, and labelled as judgements.

## 2. Justifying the CLD

One row per link: cause, effect, sign, delay, source, confidence, and the
alternative considered. Evidence can come from literature, treaty cases
(Baglihar, Kishenganga) and experts. Then test which links matter: remove
or flip each one and see whether the conclusions change.

Two limits to state openly: a CLD is one defensible view of the system, not
the only correct one; and these links currently rest on the author's
judgement.

## 3 and 4. Changing the CLD, and building it together

The distinctive step is joining the two methods:

1. Each side builds its own CLD by answering questions about the basin.
2. The tool overlays them: shared links, missing links, opposite signs.
3. The sides discuss the differences and agree a joint CLD.
4. The joint CLD changes the model, so BATNAs and possible deals move.
5. They negotiate, then compare the result with the first maps.

Start smaller: let a user switch one existing link off or change its
strength, and show the BATNA and the number of possible deals before and
after. This depends on theme 1.

## 5. Scientific diagram

My reading: the present complexity is acceptable, and one clear scientific
figure should carry the argument. Proposed figure: the CLD on the left, the
deal space with BATNAs on the right, and arrows showing which loop moves
which BATNA.

## 6. Expert test

Online, about 90 minutes, 5-10 negotiation experts: introduce, play one
period, change the CLD, discuss, survey. Suggested survey topics:

- Is the CLD plausible? Which link would you change?
- Is the BATNA clear and reasonable?
- Did the CLD show something that negotiation analysis alone would not?
- Would you use this in teaching or practice? What stops you?

Five to ten people give feedback on usefulness and design, not proof that
the tool improves negotiation. Check ethics approval and consent before
collecting data for a paper.

## 8. AI extraction

Give an AI model negotiation text, have it propose links with the quoted
passage behind each one, and have a person accept or reject them. Measure
agreement with a hand-coded CLD. It could also supply evidence for theme 2.

## Starting references

Each title, author and year was checked against a bibliographic index; the
papers have not yet been read for this project.

- Vennix (1995), Building consensus in strategic decision making: System
  dynamics as a group support system. *Group Decision and Negotiation*.
  doi:10.1007/bf01409778
- Vennix (1996), *Group Model Building: Facilitating Team Learning Using
  System Dynamics*.
- Kim & Andersen (2012), Building confidence in causal maps generated from
  purposive text data. doi:10.1002/sdr.1480
- Hosseinichimeh et al. (2024), From text to map: a system dynamics bot for
  constructing causal loop diagrams. doi:10.1002/sdr.1782

## To clarify with the reviewers

1. "One can't turn this [into a score]": the CLD, the BATNA, or the value of
   co-creation?
2. "If nothing was objected": no agreement reached, or nobody challenged the
   numbers? My reading is no agreement.
3. "Not exactly this tool but something like this": which part should
   change, the water case or the game format?
4. Who at the Raiffa Academy would own or host the expert session?
5. "Sociological": a sociological view of negotiation, or a discipline to
   include among the experts?

## Original notes

> How CLDs will be helpful and co-creation process in decision sciences and negotiation sciences
>
> The fact itself that different sides get together
>
> CLD input change
>
> This BATNA - what should be objective
>
> If nothing was objected
>
> This complexity of diagram is fine ,
>
> One possibility of scientific diagram
>
> Developing this kind of score — it is now , sore , and if we think about turning to a score
>
> one can't turn this
>
> If this can be a convincing prototype and proof of concept
>
> It could eb a good paper
>
> Exactly that illustration
>
> See how much it can do
>
> Justifying why is that this way or its not that way
>
> Not exactly thes tool but something like this,
>
> Ideally also testing it,
>
> Advantage of Raiffa academy
>
> Online event , invite 5 - 10 experts in negotiation
>
> Do a survey
>
> Evaluate and d yea this is useful
>
> Sociological
>
> Clear link with Raiffa academy this
>
> How to justify this particular CLD
>
> AI tool that and it extracts the CLD diagram interesting
