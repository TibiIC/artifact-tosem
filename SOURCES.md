# Sources of the case studies

The 12 specifications are in `code/case-studies/<case study>/original.spectra`,
each with its 5 violation traces `violation_trace_0.txt` … `violation_trace_4.txt` (60 in all) and
`traces.json` (how each trace was generated).

| Case study | Source | Our changes |
|---|---|---|
| AMBA | The AHB arbiter [2], from the Spectra corpus [4], `SpectraSynthesizer/spectra-specs`, `cimattiAnalyzing/realizable/amba_ahb_realizable_amba_ahb_3` | translated into the Boolean fragment our tool supports |
| Arbiter | The arbiter of Buckworth et al. [3], a variant of the arbiter of Piterman et al. [7] | its single assumption, the liveness formula `GF(a)`, which no finite trace violates, strengthened to `G(a)` |
| ColorSort | Spectra corpus [4], SYNTECH15 collection [5] | translated into the Boolean fragment |
| Elevator | Spectra corpus [4], SYNTECH15 collection [5] | translated into the Boolean fragment |
| GenBuf | The generalised buffer [2], from the Spectra corpus [4], `cimattiAnalyzing/realizable/gen_buf_realizable_5_genbuf` | translated into the Boolean fragment |
| Gyro | Spectra corpus [4], SYNTECH15 collection [5] | translated into the Boolean fragment |
| Lift | The lift of Bloem et al. [2], from the benchmarks of Buckworth et al. [3] | the four constraints on the floor variables (`one_floor`, `one_floor_only1/2/3`) are declared as guarantees, since they constrain only system variables |
| Minepump | The mine pump of Kramer et al. [6], the motivating example of the paper | — |
| Minepump Liv | Minepump extended with liveness formulas (ours) | — |
| PCar | Spectra corpus [4], SYNTECH15 collection [5] | translated into the Boolean fragment |
| Traffic Single | Benchmarks of Buckworth et al. [3] | — |
| Traffic Updated | Benchmarks of Buckworth et al. [3] | assumptions as in the paper's evaluation |

The violation traces are ours. Each is produced by running a controller synthesised for the
specification against an environment that follows the assumptions for 5 steps and then acts
at random, until it violates an assumption (Section 6.1 of the paper; generator
`code/spec_repair/diagnosis/controller_trace_generation.py`, seeds 0–4).

## References

1. The specifications of the evaluation of [3]: https://github.com/tbuckworth/Adapting-Specifications-for-Reactive-Controllers
2. R. Bloem, B. Jobstmann, N. Piterman, A. Pnueli, Y. Sa'ar. Synthesis of Reactive(1) Designs. *Journal of Computer
   and System Sciences* 78(3):911–938, 2012.
3. T. Buckworth, D. Alrajeh, J. Kramer, S. Uchitel. Adapting Specifications for Reactive Controllers. *SEAMS 2023*,
   pp. 1–12, IEEE. Its specifications are those of [1].
4. S. Maoz, J. O. Ringert. Spectra: a Specification Language for Reactive Systems. *Software and Systems Modeling*
   20(5):1553–1586, 2021. Corpus: https://github.com/SpectraSynthesizer/spectra-specs
5. S. Maoz, J. O. Ringert. On Well-Separation of GR(1) Specifications. *FSE 2016*, pp. 362–372, ACM.
   doi:10.1145/2950290.2950300
6. J. Kramer, J. Magee, M. Sloman, A. Lister. CONIC: an Integrated Approach to Distributed Computer Control Systems.
   *IEE Proceedings E (Computers and Digital Techniques)* 130(1):1–10, 1983.
7. N. Piterman, A. Pnueli, Y. Sa'ar. Synthesis of Reactive(1) Designs. *VMCAI 2006*, pp. 364–380, Springer.
