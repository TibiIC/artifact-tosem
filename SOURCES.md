# Sources of the case studies

The 11 specifications are in `code/input-files/case-studies/spectra/case_study_3/<case study>/original.spectra`,
each with its 5 violation traces `violation_trace_0.txt` … `violation_trace_4.txt` (55 in all) and
`traces.json` (how each trace was generated). `case_study_2/<case study>/original.spectra` is the same
specification; the trace generator (`code/scripts/generate_case_study_3.py`) copies it from there.

| Case study | Source | Our changes |
|---|---|---|
| AMBA | Spectra corpus [Maoz & Ringert 2021], `SpectraSynthesizer/spectra-specs`, `cimattiAnalyzing/realizable/amba_ahb_realizable_amba_ahb_3`; AHB arbiter [Bloem et al. 2012] | translated into the Boolean fragment our tool supports |
| ColorSort | Spectra corpus, SYNTECH15 collection [Maoz & Ringert 2016] | translated into the Boolean fragment |
| Elevator | Spectra corpus, SYNTECH15 collection | translated into the Boolean fragment |
| GenBuf | Spectra corpus, `cimattiAnalyzing/realizable/gen_buf_realizable_5_genbuf`; generalised buffer [Bloem et al. 2012] | translated into the Boolean fragment |
| Gyro | Spectra corpus, SYNTECH15 collection | translated into the Boolean fragment |
| Lift | Origin: the lift of Bloem et al. 2012. Taken from: the benchmarks of Buckworth et al. 2023 [1], public evaluation repository `tbuckworth/Adapting-Specifications-for-Reactive-Controllers` | the four constraints on the floor variables (`one_floor`, `one_floor_only1/2/3`) are declared as guarantees, since they constrain only system variables |
| Minepump | The mine pump [Kramer et al. 1983], the motivating example of the paper | — |
| Minepump Liv | Minepump extended with liveness formulas (ours) | — |
| PCar | Spectra corpus, SYNTECH15 collection | translated into the Boolean fragment |
| Traffic Single | Benchmarks of Buckworth et al. 2023 [1] | — |
| Traffic Updated | Benchmarks of Buckworth et al. 2023 [1] | assumptions as in the paper's evaluation |

The violation traces are ours: each is produced by running a controller synthesised for the
specification against an environment that follows the assumptions for 5 steps and then acts
at random, until it violates an assumption (Section 6.1 of the paper; generator
`code/spec_repair/diagnosis/controller_trace_generation.py`, seeds 0–4).

[1] T. Buckworth, D. Alrajeh, J. Kramer, S. Uchitel. Adapting Specifications for Reactive
Controllers. FormaliSE 2023. Their evaluation's specifications:
https://github.com/tbuckworth/Adapting-Specifications-for-Reactive-Controllers

The full references are those of the paper (Appendix C.1).
