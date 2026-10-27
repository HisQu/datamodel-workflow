/** The approval page's style sheet (connector.md TA-1): served as a file, as the CSP allows no inline style. */
export const pageStyles = `
:root {
  --paper: #f2f4f1;
  --sheet: #fbfcfa;
  --ink: #1f2d28;
  --muted: #56645e;
  --rule: #c7cfca;
  --approve: #2e6a4e;
  --decline: #9a2b3a;
  --waiting: #b9821a;
  --focus: #1d5fa8;
  color-scheme: light;
}
* { box-sizing: border-box; }
html { background: var(--paper); color: var(--ink); }
body {
  margin: 0;
  font: 15px/1.55 "Segoe UI Variable Text", "Segoe UI", system-ui, -apple-system, sans-serif;
}
main { max-width: 46rem; margin: 0 auto; padding: 2.5rem 1.25rem 4rem; }
h1 { font-size: 1.95rem; line-height: 1.2; margin: 0 0 .4rem; font-weight: 650; letter-spacing: -.01em; }
h2 { font-size: 1.2rem; margin: 2.6rem 0 .8rem; font-weight: 650; }
h3 { font-size: 1.07rem; margin: 0; font-weight: 650; }
p { margin: .3rem 0; max-width: 68ch; }
.lock { color: var(--muted); margin-bottom: 1.6rem; }
.lock strong { color: var(--ink); }
code, .ref { font-family: "Cascadia Mono", Consolas, ui-monospace, monospace; font-size: .86em; overflow-wrap: anywhere; }
.slip {
  background: var(--sheet);
  border: 1px solid var(--rule);
  border-left: 5px solid var(--waiting);
  border-radius: 3px;
  padding: 1rem 1.15rem 1.05rem;
  margin: 0 0 1rem;
}
.slip.library { border-left-color: var(--ink); }
.vouch { font-weight: 600; margin: .35rem 0 .7rem; }
.vouch.thin { color: var(--decline); }
dl { display: grid; grid-template-columns: 9.5rem 1fr; gap: .2rem 1rem; margin: 0; }
dt { color: var(--muted); }
dd { margin: 0; overflow-wrap: anywhere; }
.actions { display: flex; flex-wrap: wrap; gap: .6rem; margin-top: 1rem; align-items: center; }
button {
  font: inherit; font-weight: 600; border-radius: 3px; padding: .45rem 1rem; cursor: pointer;
  border: 1px solid var(--ink); background: transparent; color: var(--ink);
}
button.approve { background: var(--approve); border-color: var(--approve); color: #fff; }
button.decline { border-color: var(--decline); color: var(--decline); }
button.later { border-color: transparent; color: var(--muted); text-decoration: underline; padding-inline: .3rem; }
button:hover { filter: brightness(.92); }
button:focus-visible, summary:focus-visible { outline: 3px solid var(--focus); outline-offset: 2px; }
button:disabled { opacity: .55; cursor: default; }
details { border-top: 1px solid var(--rule); padding: .5rem 0; }
details:last-of-type { border-bottom: 1px solid var(--rule); }
summary { cursor: pointer; }
summary .state { color: var(--muted); font-weight: 400; }
details dl { margin: .6rem 0 .3rem; }
.empty { color: var(--muted); }
.answers { width: 100%; border-collapse: collapse; }
.answers td { border-top: 1px solid var(--rule); padding: .55rem .5rem .55rem 0; vertical-align: top; }
.answers .note { color: var(--muted); font-size: .9em; }
.answer-approved { color: var(--approve); font-weight: 600; }
.answer-denied { color: var(--decline); font-weight: 600; }
.agent-ready { color: var(--approve); font-weight: 600; }
.agent-not_logged_in, .agent-not_installed, .agent-failed { color: var(--decline); font-weight: 600; }
.agent-off { font-weight: 600; }
.notice { border-left: 3px solid var(--approve); padding: .5rem .9rem; background: var(--sheet); margin: 0 0 1.2rem; }
.notice.problem { border-left-color: var(--decline); }
.rule { border-left: 3px solid var(--rule); padding-left: .9rem; }
.locked { margin-top: 3rem; }
@media (max-width: 34rem) {
  dl { grid-template-columns: 1fr; }
  dt { margin-top: .4rem; }
  .answers td:nth-child(3) { display: none; }
}
@media (prefers-reduced-motion: no-preference) {
  .notice { animation: arrive .25s ease-out; }
  @keyframes arrive { from { opacity: 0; transform: translateY(-4px); } }
}
`;
