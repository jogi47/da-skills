# Page sections

In this order. Section ids are the keys of the sources block's `sections` map and the `id` of each `<h2>`.

| Id | Title | Diagram | Worth knowing (and nothing else) |
| --- | --- | --- | --- |
| `lifecycle` | The lifecycle of an implementation task | Two rows of stage boxes with arrows, coloured by act / one go-ahead / ask every time | Which stages run without stopping once work is asked for |
| `routing` | How your words set the stopping point | Request phrase, arrow, outcome box (coloured) | Each kind of request (question, why, plan only, small edit, implement, ticket, finding) and where the agent stops |
| `stack-plan` | Which rules win, and where the plan goes | Precedence stack (widest at top); decision tree for plan location | Load order traps (rules that load late), the plan-before-code threshold |
| `ask-act` | Ask or act | Three-column spectrum A / B / C | The project's own lists; how the agent decides when two options exist |
| `environments` | What it may do in each environment | Matrix: actions (read, write, sign in, deploy) by environment, cells free / ask / never | Shared versus throwaway data, anything that writes to another environment by surprise |
| `run-prove` | Where it runs and what counts as proof | Decision tree for the run stack; change to proof map | What a proof must contain; what is never enough |
| `guards` | What physically stops it | Four bands: hard block, prompt, check, judgment only | Which rules have nothing behind them |
| `conflicts` | Conflicts worth fixing | One card per conflict, red border; green border with a date once fixed | Where, what the agent would do wrong, the smallest fix and its level |

Leave out a section the project has nothing for (a single-environment tool has no `environments`). Add a section
only when the project has a whole mechanism the list misses (for example a coordinator that hands work to child
sessions); give it an id and map it like the others.

Colour meaning is fixed across sections: green acts then reports, amber one go-ahead or a prompt, red every time or
never, blue a decision point or a check. Every diagram carries a short legend or labels that make the colour plain.
