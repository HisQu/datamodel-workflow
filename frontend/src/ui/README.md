# ui/

Reusable presentational components: a person's avatar (`avatars/`, its generated default in `avatars/generated/`), buttons, content renderers, controls, feedback, form fields and sections (`forms/`), layout primitives, overlays and Tailwind class constants. Which job each one owns, and the lint check that keeps hand-built copies out, is in `../../shared-components.json`. None loads a feature, the session or a call to the server: the app supplies such remedies (`npm run check:ui-boundary`).
