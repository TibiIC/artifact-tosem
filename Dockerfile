# Reproduction image for the TOSEM paper's evaluation.
#
#   docker build --platform linux/amd64 -t spec-repair-tosem .
#   docker run --platform linux/amd64 --rm -it spec-repair-tosem bash experiments/smoke_test.sh
#
# Every third-party tool is fetched from its official source at build time and
# pinned to the version the paper's runs used (see THIRD_PARTY.md). Nothing of
# Buckworth et al.'s tool is included or fetched.
#
# linux/amd64 because ILASP is distributed as an x86-64 binary, and the paper's
# runs were on x86-64 (AMD EPYC 7742). On Apple Silicon Docker runs it under
# emulation, which works but is several times slower.

FROM ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential cmake git curl ca-certificates unzip patch \
        bison flex libboost-program-options-dev liblua5.1-0-dev \
        libssl-dev zlib1g-dev libbz2-dev liblzma-dev libffi-dev libsqlite3-dev libreadline-dev \
    && rm -rf /var/lib/apt/lists/*

ARG JOBS=4
ARG TOOLS=/opt/tools
RUN mkdir -p ${TOOLS}/bin /tmp/build

# --- Python 3.10.11 (python.org source), the version of the paper's runs ---------
# Ubuntu 22.04's own python3.10 is 3.10.12, so it is not used.
RUN curl -fsSL https://www.python.org/ftp/python/3.10.11/Python-3.10.11.tgz | tar -xz -C /tmp/build \
    && cd /tmp/build/Python-3.10.11 \
    && ./configure --prefix=/usr/local --with-ensurepip=install --enable-shared LDFLAGS="-Wl,-rpath,/usr/local/lib" \
    && make -j ${JOBS} && make install \
    && ln -sf /usr/local/bin/python3.10 /usr/local/bin/python \
    && rm -rf /tmp/build/Python-3.10.11

# --- Java 23 (Eclipse Temurin) ---------------------------------------------
RUN curl -fsSL "https://api.adoptium.net/v3/binary/version/jdk-23.0.2%2B7/linux/x64/jdk/hotspot/normal/eclipse" \
        -o /tmp/build/jdk.tgz \
    && mkdir -p /opt/jdk && tar -xzf /tmp/build/jdk.tgz -C /opt/jdk --strip-components=1 \
    && rm /tmp/build/jdk.tgz
ENV JAVA_HOME=/opt/jdk PATH=/opt/jdk/bin:${PATH}

# --- clingo 5.7.1 (Potassco), with Lua: FastLAS calls the clingo CLI with Lua scripts ---
RUN git clone --depth 1 --branch v5.7.1 --recurse-submodules --shallow-submodules \
        https://github.com/potassco/clingo.git /tmp/build/clingo \
    && cmake -S /tmp/build/clingo -B /tmp/build/clingo/build -DCMAKE_BUILD_TYPE=Release \
        -DCLINGO_BUILD_SHARED=ON -DCLINGO_INSTALL_LIB=ON -DCLINGO_BUILD_APPS=ON \
        -DCLINGO_BUILD_WITH_PYTHON=OFF -DCLINGO_BUILD_WITH_LUA=ON \
    && cmake --build /tmp/build/clingo/build -j ${JOBS} \
    && cmake --install /tmp/build/clingo/build --prefix /usr/local && ldconfig \
    && rm -rf /tmp/build/clingo

# --- FastLAS, multiple-solutions fork (ilaspltd/FastLAS-FORK-multiple-sol) ---
RUN git clone https://github.com/ilaspltd/FastLAS-FORK-multiple-sol.git /tmp/build/fastlas \
    && cd /tmp/build/fastlas && git checkout 459d32f \
    && cd FastLAS2/implementation && cmake . && make -j ${JOBS} \
    && install -m 755 FastLAS ${TOOLS}/bin/FastLAS-multi \
    && rm -rf /tmp/build/fastlas

# --- ILASP 4.4.0 (official release binary) ----------------------------------
RUN curl -fsSL https://github.com/ilaspltd/ILASP-releases/releases/download/v4.4.0/ILASP-4.4.0-ubuntu.tar.gz \
        -o /tmp/build/ilasp.tgz \
    && mkdir -p /tmp/build/ilasp && tar -xzf /tmp/build/ilasp.tgz -C /tmp/build/ilasp \
    && install -m 755 "$(find /tmp/build/ilasp -type f -name ILASP | head -n 1)" ${TOOLS}/bin/ILASP \
    && rm -rf /tmp/build/ilasp /tmp/build/ilasp.tgz
# ILASP links against libpython3.10.so (hence --enable-shared above): fail the build if any library is missing.
RUN ! ldd ${TOOLS}/bin/ILASP | grep "not found"

# --- Spot 2.14.5 with Python bindings, 128 acceptance sets as in our runs ----
RUN curl -fsSL https://www.lrde.epita.fr/dload/spot/spot-2.14.5.tar.gz | tar -xz -C /tmp/build \
    && cd /tmp/build/spot-2.14.5 \
    && ./configure --prefix=/usr/local --enable-max-accsets=128 --disable-devel PYTHON=/usr/local/bin/python3.10 \
    && make -j ${JOBS} && make install && ldconfig \
    && rm -rf /tmp/build/spot-2.14.5

# --- Spectra (SYNTECH, Tel Aviv University) -------------------------------
# spectra-cli.jar exactly as committed at db4ec41; its sha256 is the one of the jar the runs used.
RUN mkdir -p ${TOOLS}/spectra-cli/tau.smlab.syntech.Spectra.cli/lib \
    && curl -fsSL -o ${TOOLS}/spectra-cli/tau.smlab.syntech.Spectra.cli/lib/spectra-cli.jar \
        https://github.com/SpectraSynthesizer/spectra-cli/raw/db4ec4104c908f39907521b99d3441e74afec15c/tau.smlab.syntech.Spectra.cli/lib/spectra-cli.jar \
    && echo "a1d39f80536af75197c5aa155e17f56f0cfd249a49a47834167fb3dfec3d215b  ${TOOLS}/spectra-cli/tau.smlab.syntech.Spectra.cli/lib/spectra-cli.jar" | sha256sum -c -

# Our toolbox (java/toolbox, 4 classes) compiled with Spectra's unrealisable-core
# algorithms (spectra-ext 0b8d774, the May 2023 version our jar was built from)
# and their minimisers (spectra-synt 2a6ac94, checks.ddmin).
COPY java /opt/artifact/java
RUN git clone https://github.com/SpectraSynthesizer/spectra-ext.git /tmp/build/spectra-ext \
    && git -C /tmp/build/spectra-ext checkout 0b8d774dcf863879aec915499f9ab5f7153dbc35 \
    && git clone https://github.com/SpectraSynthesizer/spectra-synt.git /tmp/build/spectra-synt \
    && git -C /tmp/build/spectra-synt checkout 2a6ac942cede083658495aa20e71910d84e6968d \
    && mkdir -p /tmp/build/toolbox \
    && { find /tmp/build/spectra-ext/tau.smlab.syntech.cores/src -name '*.java'; \
         find /tmp/build/spectra-synt/tau.smlab.syntech.checks/src/tau/smlab/syntech/checks/ddmin -name '*.java'; \
         find /opt/artifact/java/toolbox -name '*.java'; } > /tmp/build/toolbox.srcs \
    && javac -nowarn -d /tmp/build/toolbox -cp ${TOOLS}/spectra-cli/tau.smlab.syntech.Spectra.cli/lib/spectra-cli.jar @/tmp/build/toolbox.srcs \
    && jar cf ${TOOLS}/spectra_toolbox.jar -C /tmp/build/toolbox . \
    && rm -rf /tmp/build/spectra-ext /tmp/build/spectra-synt /tmp/build/toolbox /tmp/build/toolbox.srcs

# --- Python 3.10 packages, the versions of the paper's runs ----------------
COPY requirements.txt /opt/artifact/requirements.txt
RUN python3.10 -m pip install --no-cache-dir -r /opt/artifact/requirements.txt

# --- The artifact ------------------------------------------------------------
COPY code /opt/artifact/code
COPY experiments /opt/artifact/experiments
COPY tables /opt/artifact/tables
COPY results /opt/artifact/results
COPY *.md /opt/artifact/
COPY spec-repair.sh /opt/artifact/

# CUDD's native library is unpacked from the Spectra jar into ${TOOLS}/native at first use.
RUN mkdir -p ${TOOLS}/native && chmod 777 ${TOOLS}/native
ENV SPEC_REPAIR_TOOLS=${TOOLS} \
    SPEC_REPAIR_JVM=/opt/jdk/lib/server/libjvm.so \
    SPEC_REPAIR_FASTLAS_BIN=${TOOLS}/bin/FastLAS-multi \
    SPEC_REPAIR_LTLFILT=/usr/local/bin/ltlfilt \
    PATH=${TOOLS}/bin:/usr/local/bin:${PATH} \
    PYTHONPATH=/opt/artifact/code:/usr/local/lib/python3.10/site-packages
WORKDIR /opt/artifact
