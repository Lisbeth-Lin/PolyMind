# PolyMind Design V3.0 — Editorial Workspace
## Design decisions
- Separate public product narrative, interactive workspace and engineering/evaluation documentation.
- Paper & Ink: #F7F6F2, #FFFFFF, #202620, #626B62, #DEDFD8, #315844.
- Original Convergence mark; system serif and sans-serif fonts (no CDN, no font files distributed).
- Avoid gradients, decorative cards and continuous animations. Status colors retain meaning.
- Homepage uses a synthetic product illustration with explicit labeling, six controllable workflow steps and five interactive feature views.
- Workspace keeps existing simulation logic, edge-reveal menu, stable storage key, mobile navigation and report exports. Inspector state is independent of Run state.
- Native CSS, IntersectionObserver for restrained section reveal, reduced-motion support.
## Routes
- / index.html
- /prototype/index.html
- /architecture/index.html
- /evaluation/index.html
## Boundaries
This is a presentation release, not the production backend. Real model results and engineering performance remain unmeasured.
## Reference directions
Resurf (editorial product presentation), Pairio (interaction-led explanation), Linear (workspace hierarchy), DialKit (controls as explanation), Hustla (typographic restraint), Scout Graphics (case study narrative). Original implementation, no copied reference source code.
