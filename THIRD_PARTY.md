# Third-party software

Our own code (`code/`, `java/`, `experiments/`, `tables/`) is under the MIT licence, `code/LICENSE.txt`.

None of these is bundled. The Dockerfile downloads each from its official source at build time,
pinned to the version the paper's runs used.

| Component | Version | Source | Licence | Used for |
|---|---|---|---|---|
| Spectra CLI (SYNTECH, Tel Aviv University) | `spectra-cli.jar` at commit db4ec41 (sha256 checked; the same commit as upstream 5e75317, renamed by a later history rewrite; built 13 July 2022) | github.com/SpectraSynthesizer/spectra-cli | BSD-3-Clause | realisability, parsing, counter-strategies |
| Spectra extensions: unrealisable cores (Punch) | spectra-ext at 0b8d774 (May 2023), `tau.smlab.syntech.cores` | github.com/SpectraSynthesizer/spectra-ext | BSD-3-Clause | unrealisable cores |
| Spectra synthesiser: ddmin minimisers | spectra-synt at 2a6ac94, `tau.smlab.syntech.checks.ddmin` | github.com/SpectraSynthesizer/spectra-synt | BSD-3-Clause | core minimisation |
| clingo (Potassco) | 5.7.1 | github.com/potassco/clingo | MIT | ASP solving |
| FastLAS, multiple-solutions fork | 2.2.0, commit 459d32f | github.com/ilaspltd/FastLAS-FORK-multiple-sol | MIT | learning (FastLAS) |
| ILASP | 4.4.0, release binary | github.com/ilaspltd/ILASP-releases | ILASP's terms: https://www.ilasp.com/terms (statically linked clingo: MIT) | learning (ILASP) |
| Spot | 2.14.5, built with `--enable-max-accsets=128` | www.lrde.epita.fr/dload/spot/ | GPL-3.0-or-later | LTL implication and equivalence (`ltlfilt`), Python bindings |
| Eclipse Temurin JDK | 23.0.2+7 | adoptium.net | GPL-2.0 with Classpath Exception | runs Spectra |
| Python | 3.10.11, built from source | www.python.org/ftp/python/3.10.11/ | PSF-2.0 | runs our code |
| Python packages | see `requirements.txt` | PyPI; `ltlkit` (our LTL library, imported as `py_ltl`; source github.com/TibiIC/py-linear-temporal-logic, MIT) | clingo MIT, dd BSD-3-Clause, JPype1 Apache-2.0, networkx BSD-3-Clause, numpy BSD-3-Clause, pandas BSD-3-Clause, pyparsing MIT, tarjan LGPL-3.0, matplotlib PSF-based, pyvis BSD-3-Clause, Jinja2 BSD-3-Clause, ipython BSD-3-Clause, jsonpickle BSD-3-Clause, ltlkit MIT | |

Our own Java classes (`java/toolbox/cores/`, 4 files) are compiled together with the Spectra
sources above into `spectra_toolbox.jar` at build time.

`java/executor/controller.patch` is our change to SpectraSynthesizer/spectra-executor
(commit 4643fe6, BSD-3-Clause), needed only to regenerate the violation traces, which the
artifact already contains (see QUICKSTART.md, §7).

**Not included:** the tool of Buckworth et al. (SEAMS 2023), any modified version of it, and
any of its outputs. RQ2 needs it; see QUICKSTART.md.
