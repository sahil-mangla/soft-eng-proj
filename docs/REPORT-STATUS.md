# Report status against the UCS503L structure

Estimated by artefact completeness (a chapter written and backed by evidence = 100%).
All twelve chapters and both appendices are written. The D1 phase 2 (SUMO) work is finished and the report
was rewritten around its result: the corridor's contribution is a guaranteed cross-traffic bound and
tuning-free operation, not speed (see Chapter 12).

| Ch | Title | Status | Notes |
| --- | --- | --- | --- |
| 1 | Introduction | Done | Matches 1.1 to 1.7. Original objectives kept; 1.4.1 states the hypothesis and what became of it |
| 2 | Feasibility Study | Done | Matches 2.1 to 2.6; notes that both simulators were used |
| 3 | SDLC Model Selection | Written | Iterative with evaluation; execution shown through five iterations; iteration 5 is the SUMO port and re-measurement (not yet committed) |
| 4 | Requirements Engineering | Written | 15 FR, 10 NFR (with measured values), traceability. Elicitation says plainly that no interviews were held |
| 5 | System Analysis | Written | Existing vs proposed system, use-case diagram, 7 use-case descriptions |
| 6 | System Design | Written | Architecture, UML (as built), state diagrams, deployment, ER (no database, explained), DFD, interface with screenshots; appendices A and B hold the pre-build drawings; D9 class diagram rewritten to match the code |
| 7 | Planning and Management | Written, **one gap** | WBS, schedule, Gantt, risk register done. **Task allocation (7.4) left blank for the team**: it is not recorded anywhere |
| 8 | Implementation | Written | Stack, modules, algorithms, validation table, error handling, security |
| 9 | Software Testing | Written | Plan, objectives, strategy, unit, integration, system, acceptance against the five objectives |
| 10 | Test Case Design | Written | 37 black-box cases with actual results, 19 browser checks, 23 defects, execution summary (144 tests), coverage 97.1% / 94.3%, performance, security |
| 11 | Deployment and Maintenance | Written | Install, troubleshooting from real problems, user manual, four maintenance types |
| 12 | Conclusion | Written | Honest: corridor ties a tuned reactive controller; its contribution is the guaranteed bound and no tuning; recovery shows no effect; literature 43% / 21% not reproduced; objective 2 second half not met |

**Remaining before submission:** fill Chapter 7.4; decide whether to keep the note on AI-assisted review in 3.4;
convert Mermaid and PlantUML to images if the course needs a PDF; have the team read Chapters 3 and 7 for
accuracy about who did what and when.

## Defects

The defect log (23 defects with severity, priority, cause, correction and retest, plus the test-case defects) is in [Chapter 10.5](report/Chapter10-Test-Case-Design-and-Management.md#105-defect-and-bug-management); it is the single source of truth.
