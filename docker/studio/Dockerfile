FROM ubuntu:24.04
ARG BLENDER_VERSION=4.5.0
ARG BLENDER_SERIES=4.5
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl xz-utils libgl1 libegl1 libx11-6 libxi6 libxrender1 libxxf86vm1 libxfixes3 libxkbcommon0 libsm6 libice6 libgomp1 libxcursor1 libxrandr2 libxinerama1 libwayland-client0 libdbus-1-3 libfontconfig1 && rm -rf /var/lib/apt/lists/*
RUN set -eu; cd /tmp; archive="blender-${BLENDER_VERSION}-linux-x64.tar.xz"; base="https://download.blender.org/release/Blender${BLENDER_SERIES}"; \
    curl --fail --location --retry 5 --retry-all-errors "$base/$archive" -o "$archive"; \
    curl --fail --location --retry 5 --retry-all-errors "$base/blender-${BLENDER_VERSION}.sha256" -o checksums.txt; \
    grep -F "$archive" checksums.txt | sha256sum --check; \
    mkdir -p /opt/blender; tar -xf "$archive" -C /opt/blender --strip-components=1; rm "$archive" checksums.txt
WORKDIR /opt/studio
COPY engine/ engine/
COPY studio/ studio/
ENTRYPOINT ["/opt/blender/blender"]
