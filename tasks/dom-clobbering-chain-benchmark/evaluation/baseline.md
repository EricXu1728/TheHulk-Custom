# Seeded local benchmark

Flows are summed across rounds and can repeat. Attributed counts are scanner associations with injected targets. Neither measure establishes independent discovery or complete chain recognition.

## baseline · `321efae96226`

10/10 completed, 10 with flows, 0 inconclusive.

10 pages had flows in round zero. All rounds combined recorded 28 flows.

Median completed runtime was 25.23 s per page.

| Case | Observation | Rounds | Round zero | Flows | Attributed | Seconds | Sink reasons |
|---|---|---:|---:|---:|---:|---:|---|
| D01 | observed | 2 | 2 | 4 | 2 | 26.34 | SINK-TO-SCRIPT-SRC |
| D02 | observed | 2 | 2 | 4 | 2 | 25.23 | SINK-TO-SCRIPT-SRC |
| D03 | observed | 2 | 1 | 2 | 1 | 25.24 | SINK-TO-SCRIPT-SRC |
| D04 | observed | 2 | 1 | 2 | 1 | 25.33 | SINK-TO-EVAL |
| D05 | observed | 2 | 3 | 6 | 3 | 25.23 | SINK-TO-DOM-ELEMENT-INNERHTML |
| D06 | observed | 2 | 1 | 2 | 1 | 25.23 | SINK-TO-SCRIPT-SRC |
| D07 | observed | 2 | 1 | 2 | 1 | 25.08 | SINK-TO-DOCUMENT-WRITE |
| D08 | observed | 2 | 1 | 2 | 1 | 25.18 | SINK-TO-FUNCTION |
| D09 | observed | 2 | 1 | 2 | 1 | 25.13 | SINK-TO-INSERTADJACENTHTML |
| D10 | observed | 2 | 1 | 2 | 1 | 25.08 | SINK-TO-SCRIPT-TEXT |

## Interpretation

On December 22, 2026, the existing scanner ran against ten safety-adjusted local pages with their original seeded markup retained. Each round recorded 14 entries. Every page had the same count and multiset of sink reasons in both rounds. This comparison does not establish identical traces or causality. The second round added zero pages with observations and zero new sink categories. This baseline can track regressions in seeded observation, but it is already at the ceiling for pages with any flow.

All ten independent labels remain pending. There are no reviewed negative controls. Precision, recall, specificity, F1 and complete-chain accuracy are unavailable. Only one scanner revision was measured.
