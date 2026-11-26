# Project report

Structure follows *Software Engineering and Testing (UCS503L)*.

| Chapter | File |
| --- | --- |
| 1 Introduction | [Chapter1-Introduction.md](Chapter1-Introduction.md) |
| 2 Feasibility Study | [Chapter2-Feasibility-Study.md](Chapter2-Feasibility-Study.md) |
| 3 SDLC Model Selection | [Chapter3-SDLC-Model-Selection.md](Chapter3-SDLC-Model-Selection.md) |
| 4 Requirements Engineering | [Chapter4-Requirements-Engineering.md](Chapter4-Requirements-Engineering.md) |
| 5 System Analysis | [Chapter5-System-Analysis.md](Chapter5-System-Analysis.md) |
| 6 System Design | [Chapter6-System-Design.md](Chapter6-System-Design.md) |
| 7 Project Planning and Management | [Chapter7-Project-Planning-and-Management.md](Chapter7-Project-Planning-and-Management.md) |
| 8 Implementation | [Chapter8-Implementation.md](Chapter8-Implementation.md) |
| 9 Software Testing | [Chapter9-Software-Testing.md](Chapter9-Software-Testing.md) |
| 10 Test Case Design and Management | [Chapter10-Test-Case-Design-and-Management.md](Chapter10-Test-Case-Design-and-Management.md) |
| 11 Deployment and Maintenance | [Chapter11-Deployment-and-Maintenance.md](Chapter11-Deployment-and-Maintenance.md) |
| 12 Conclusion | [Chapter12-Conclusion.md](Chapter12-Conclusion.md) |
| Appendix A: design sheets | [Appendix-A-Design-Sheets.md](Appendix-A-Design-Sheets.md) |
| Appendix B: UML and DFD (PlantUML) | [Appendix-B-UML-and-DFD.md](Appendix-B-UML-and-DFD.md) |

Diagrams are Mermaid (render on GitHub and in VS Code) except Appendix B (PlantUML). Figures are in
`figures/`; tables of measured results are in `generated/` and are rewritten by the scripts named in
each file, so the chapters quote them rather than retype them. The SUMO experiments behind Chapter 12 are
`generated/sumo-*.json` and `generated/sumo-wait-bound.md`, produced by `python -m scripts.sumo_experiments`;
the figures `sumo-cycle-length.png` and `sumo-paired-vs-naive.png` come from the same script.

**The claim the report makes.** The corridor's measured contribution is a guaranteed, configurable bound
on cross-traffic waiting and operation without per-junction tuning, **not** faster ambulance transit; it
ties a well-tuned reactive controller, and graceful recovery shows no measurable effect (Chapter 1.4.1 and
Chapter 12). The original objectives in Chapter 1.4 are kept as written.

**Left for the team to complete:** Chapter 7.4 (who did which task, not recorded in the repository).
**Worth a second look before submission:** Chapter 3.4 mentions that reviews were AI-assisted; keep or
remove as the course's rules require.
