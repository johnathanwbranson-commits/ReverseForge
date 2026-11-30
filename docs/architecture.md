# Architecture

ReverseForge is a local Windows desktop orchestrator. The reverseforge.py launcher loads src/reverseforge_app/ui/app.py; the root launch commands remain compatible.

| Area | Responsibility |
| --- | --- |
| core/ | Fingerprints, engine configuration, jobs, budgets, cancellation, update checks, native one-click coordination |
| engines/ | Native procedure inventory, feature evidence, external dependency setup |
| web/ | Browser observation, scope, JavaScript AST, adaptive budgets, graphics, behavior, structured evidence |
| reports/ | Native evidence packs and coding-agent handoff reports |
| ui/ | Tkinter workbench, web workspace, readiness wizard |
| resources/ | Icon, Java inventory helper, JavaScript AST helper |
| VERSION | Single current application/build version source |

Native analysis reads artifacts and launches external inspection tools. Web analysis executes authorized page code in a separate browser; origin filtering is not a security sandbox. Observations, inference, and independent implementation proposals are distinct. Reports stay local and must be reviewed before sharing. Neither engine reconstructs complete original source or guarantees behavioral equivalence.

tests/unit/ contains offline tests; tests/integration/ holds explicitly invoked local fixtures. scripts/ contains build and test tooling; packaging/ contains installer and WinGet definitions. docs/ is also the GitHub Pages publishing root. Root guide URLs are retained for compatibility. Old binaries live in tagged GitHub Releases.
