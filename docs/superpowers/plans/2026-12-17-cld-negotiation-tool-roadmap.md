# Roadmap: riparia as a CLD + negotiation analysis tool

Date: 2026-12-17
Status: direction set by Muhammad; the order and the fixes below are
proposals. Nothing in this roadmap has been built yet.
Background: `docs/feedback/2026-12-17-cld-negotiation-feedback.md`

## Start here

**Next action: step 1, draft the "no deal" definition and the new BATNA
calculation for Muhammad to review. Do not change the game before that.**

1. Run the app: double-click `start-local.command`.
2. Read "BATNA and score" in the feedback file, then the docs pages
   `/docs/system` and `/docs/limits`.
3. Decide the open questions under step 1.

## Steps

### [ ] 1. Fix the BATNA

Why first: step 3 shows the BATNA moving, so it has to mean something.

- [ ] Decide: what happens without a deal? (Now: almost upstream's wish list.)
- [ ] Decide: which costs of failed talks count, and how large are they?
- [ ] Rescale downstream's river results so good and bad treaties differ.
- [ ] BATNA = score of the no-deal situation, on the same scale as offers.
- [ ] Show the breakdown of score and BATNA in the app.
- [ ] Retune the scripted opponent, then update docs, `LIMITATIONS.md` and the
      tests that lock today's numbers.

Done when both sides can meet offers worse than their BATNA, the zone of
possible agreement is neither nearly all nor nearly none of the packages,
and a player can see where the number comes from.

Code: `period_batnas` in `src/riparia/dynamics.py`, `src/riparia/payoffs.py`,
and `parties`, `batna_shift`, `impasse_package` in both scenario YAML files.

### [ ] 2. Justify the CLD

- [ ] Evidence table: one row per link (sign, delay, source, confidence,
      alternative considered).
- [ ] Remove or flip each link and record whether conclusions change.
- [ ] Muhammad reviews the draft reference map (23 variables, 38 links).

### [ ] 3. Let users change the CLD

- [ ] Switch one link off or change its strength; show BATNA and number of
      possible deals before and after.

### [ ] 4. Co-creation

- [ ] Each side maps its own view ("Map your understanding"), then the tool
      compares, the sides merge, and they negotiate on the joint CLD.

### [ ] 5. Test with experts

- [ ] Online session, 5-10 negotiation experts, survey; link to the Raiffa
      Academy. Check ethics approval and consent first.

Later: scientific figure, paper outline, small AI extraction trial.

## Ask the reviewers

- "One can't turn this" into a score: the CLD, the BATNA or the co-creation?
- "If nothing was objected": no agreement reached?
- "Not exactly this tool but something like this": change the water case or
  the game format?

## Housekeeping

- All work since commit 67be653 is uncommitted on `feat/systems-treaty-game`.
- The repo is public: decide whether the feedback file should be pushed.
- Layout has not been checked by eye in a browser.
- Hosting is undecided (Render free or Fly.io were suggested).
