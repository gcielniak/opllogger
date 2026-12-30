# DOSBox with VGM recording, and tools to record DOS music without a screen.
# Build from the top folder of the repository:
#   docker build -t opllogger-dosbox -f dosbox/Dockerfile .

FROM ubuntu:24.04 AS dosbox
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates git build-essential automake autoconf libsdl1.2-dev libpng-dev zlib1g-dev
# DOSBox 0.74-3 with the VGM recording of NewRisingSun's DOSBox-VGM
ARG DOSBOX_REPO=https://github.com/SuperChai64/DOSBox-0.74-3-VGM-mod
ARG DOSBOX_COMMIT=c233cc586c2596dd0e827082df5aff40bae95424
RUN git clone "$DOSBOX_REPO" /src && git -C /src checkout "$DOSBOX_COMMIT"
WORKDIR /src
# configure looks for README. The recorder writes one byte past the 4 letters of "Vgm ", which does no
# harm as that byte is set afterwards, but Ubuntu's default checks stop the program there
RUN cp README.md README && sh ./autogen.sh && ./configure CXXFLAGS="-O2 -U_FORTIFY_SOURCE" \
    && make -j"$(nproc)" && strip src/dosbox

FROM ubuntu:24.04 AS dostools
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl xz-utils
RUN mkdir /ow && curl -fsSL \
    https://github.com/open-watcom/open-watcom-v2/releases/download/Current-build/ow-snapshot.tar.xz \
    | tar xJ -C /ow ./binl64 ./h ./lib286
ENV WATCOM=/ow INCLUDE=/ow/h PATH=/ow/binl64:/usr/bin:/bin
COPY games/laser-squad/capture/LSQTUNE.C /build/
RUN cd /build && wcl -zq -cc -bt=dos -mc -os -fe=LSQTUNE.EXE LSQTUNE.C

FROM ubuntu:24.04
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 xvfb xdotool imagemagick libsdl1.2debian libpng16-16t64 zlib1g libgl1 libstdc++6 \
    && rm -rf /var/lib/apt/lists/*
COPY --from=dosbox /src/src/dosbox /usr/local/bin/dosbox
COPY --from=dosbox /src/COPYING /usr/local/share/doc/dosbox/COPYING
COPY --from=dostools /build/LSQTUNE.EXE /opt/dos/LSQTUNE.EXE
COPY . /opllogger
ENV LSQTUNE=/opt/dos/LSQTUNE.EXE
WORKDIR /opllogger
CMD ["python3", "dosbox/record.py", "--help"]
