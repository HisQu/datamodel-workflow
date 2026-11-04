---
name: ui-review
description: Judge a DMW screen's UI/UX as Johannes asks (4 Nov 2026): meaning first, then the process made visible, then focus and craft. Use for every UI/UX review of DMW screens, by Sol reviewers or anyone else.
---

# UI/UX review

Judge what a historian or data modeller sees on screen, not the code.

1. **Meaning first.** Every item shown must be graspable for what it means. What can't be understood is noise, however correct it is. Meaning comes from replacing, never from adding text.
2. **The process made visible.** A Run shows how it and its process schema work: where each step starts and ends, what it takes in and gives out, what data exists after it, what a fork from there starts with, and provenance that matches the view.
3. **Focus.** What the current decision needs is in view; the rest folds away without being lost. Less is more.
4. **Established practice.** Nielsen's heuristics, WCAG 2.2 AA, Gestalt grouping and visual hierarchy, progressive disclosure and cognitive load, and how leading tools solve the same problem.
5. **The app's intent decides, and is never read freely.** Read the screen's section of `v2/docs/intent-map.md` first. Where it names a reference, study the reference itself (pull it if it's open source), say back in your own words what it does, and check the screen against that. Where his intent reads two ways, ask. A general standard never overrides his recorded intent.

**How:** look at the main views in both themes (retro and light), before and after each change. For each finding, name the exact element, the principle it breaks, and a neutral remark. Rate out of 10. Only a clear improvement counts.
